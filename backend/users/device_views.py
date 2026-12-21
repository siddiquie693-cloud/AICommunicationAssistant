
import base64
import binascii
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from .models import RegisteredDevice, DeviceRegistrationChallenge


class DeviceChallengeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        device_id = request.data.get("device_id")

        if not isinstance(device_id, str) or not device_id.strip():
            return Response(
                {"error": "Valid device_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        device_id = device_id.strip()

        if len(device_id) > 128:
            return Response(
                {"error": "Invalid device_id length."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        existing = RegisteredDevice.objects.filter(
            device_id=device_id
        ).first()

        if existing and existing.user_id != request.user.id:
            return Response(
                {"error": "Device belongs to another account."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if existing and not existing.is_active:
            return Response(
                {"error": "Device registration is revoked."},
                status=status.HTTP_403_FORBIDDEN,
            )

        challenge = secrets.token_urlsafe(32)

        record = DeviceRegistrationChallenge.objects.create(
            user=request.user,
            device_id=device_id,
            challenge=challenge,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        return Response(
            {
                "challenge_id": str(record.id),
                "challenge": challenge,
                "expires_in": 300,
            },
            status=status.HTTP_200_OK,
        )


class DeviceRegistrationAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        device_id = request.data.get("device_id")
        challenge_id = request.data.get("challenge_id")
        public_key_b64 = request.data.get("public_key")
        signature_b64 = request.data.get("signature")

        values = [
            device_id,
            challenge_id,
            public_key_b64,
            signature_b64,
        ]

        if not all(isinstance(value, str) and value.strip() for value in values):
            return Response(
                {"error": "All device registration fields are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(device_id) > 128:
            return Response(
                {"error": "Invalid device_id length."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(public_key_b64) > 4096 or len(signature_b64) > 2048:
            return Response(
                {"error": "Registration data is too large."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                challenge_record = (
                    DeviceRegistrationChallenge.objects
                    .select_for_update()
                    .get(
                        id=challenge_id,
                        user=request.user,
                        device_id=device_id,
                    )
                )

                if challenge_record.used:
                    return Response(
                        {"error": "Challenge already used."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if challenge_record.is_expired():
                    return Response(
                        {"error": "Challenge expired."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                challenge_record.used = True
                challenge_record.save(update_fields=["used"])

                try:
                    public_key_der = base64.b64decode(
                        public_key_b64,
                        validate=True,
                    )
                    signature = base64.b64decode(
                        signature_b64,
                        validate=True,
                    )

                    public_key = serialization.load_der_public_key(
                        public_key_der
                    )

                except (
                    ValueError,
                    TypeError,
                    binascii.Error,
                ):
                    return Response(
                        {"error": "Invalid public key or signature encoding."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if not isinstance(public_key, ec.EllipticCurvePublicKey):
                    return Response(
                        {"error": "Unsupported public key type."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if not isinstance(public_key.curve, ec.SECP256R1):
                    return Response(
                        {"error": "Only P-256 keys are supported."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                try:
                    public_key.verify(
                        signature,
                        challenge_record.challenge.encode("utf-8"),
                        ec.ECDSA(hashes.SHA256()),
                    )
                except InvalidSignature:
                    return Response(
                        {"error": "Device signature verification failed."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                except ValueError:
                    return Response(
                        {"error": "Malformed device signature."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                existing = (
                    RegisteredDevice.objects
                    .select_for_update()
                    .filter(device_id=device_id)
                    .first()
                )

                if existing and existing.user_id != request.user.id:
                    return Response(
                        {"error": "Device belongs to another account."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                if existing and not existing.is_active:
                    return Response(
                        {"error": "Device registration is revoked."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                if existing:
                    if existing.public_key != public_key_b64:
                        return Response(
                            {"error": "Device key mismatch."},
                            status=status.HTTP_403_FORBIDDEN,
                        )

                    existing.last_verified_at = timezone.now()
                    existing.save(update_fields=["last_verified_at"])
                else:
                    RegisteredDevice.objects.create(
                        user=request.user,
                        device_id=device_id,
                        public_key=public_key_b64,
                        is_active=True,
                        last_verified_at=timezone.now(),
                    )

            return Response(
                {
                    "message": "Device registered successfully.",
                    "device_id": device_id,
                    "verified": True,
                },
                status=status.HTTP_201_CREATED,
            )

        except DeviceRegistrationChallenge.DoesNotExist:
            return Response(
                {"error": "Invalid registration challenge."},
                status=status.HTTP_404_NOT_FOUND,
            )
