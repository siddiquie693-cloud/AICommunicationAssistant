import base64
import binascii
import secrets
from datetime import timedelta
from confirmations.models import PendingConfirmation

from django.db import transaction
from django.utils import timezone
from secrets import token_urlsafe

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from users.models import RegisteredDevice
from .models import DeviceAction
from .models import DevicePollChallenge

class DeviceActionSecurityService:
    CHALLENGE_EXPIRY = timedelta(minutes=2)

    @staticmethod
    def verify_device_ownership(*, user, device_id):
        if user is None or not user.is_authenticated:
            raise PermissionError("Authentication required.")

        try:
            device = RegisteredDevice.objects.get(
                device_id=device_id,
                user=user,
                is_active=True,
            )
        except RegisteredDevice.DoesNotExist:
            raise PermissionError("Device is not registered to this account.")

        return device

    def create_confirmed_action(
        self,
        *,
        user,
        device_id,
        confirmation_id,
        expires_in=timedelta(minutes=5),
    ):
        if user is None or not user.is_authenticated:
            raise PermissionError("Authentication required.")

        if (
            not isinstance(expires_in, timedelta)
            or expires_in.total_seconds() <= 0
        ):
            raise ValueError("expires_in must be a positive timedelta.")
        
        expired = False
        action = None

        with transaction.atomic():
            device = self.verify_device_ownership(
                user=user,
                device_id=device_id,
            )

            confirmation = (
                PendingConfirmation.objects
                .select_for_update()
                .filter(
                    user=user,
                    confirmation_id=confirmation_id,
                    status=PendingConfirmation.Status.APPROVED,
                )
                .first()
            )

            if confirmation is None:
                raise PermissionError(
                    "Approved confirmation not found."
                )

            now = timezone.now()

            if now >= confirmation.expires_at:
                confirmation.status = PendingConfirmation.Status.EXPIRED
                confirmation.save(update_fields=["status"])
                expired = True
            else:
                action = DeviceAction.objects.create(
                    user=user,
                    device=device,
                    confirmation_id=confirmation.confirmation_id,
                    action_name=confirmation.action_name,
                    parameters=confirmation.parameters,
                    expires_at=now + expires_in,
                )

                confirmation.status = PendingConfirmation.Status.CONSUMED
                confirmation.save(update_fields=["status"])
        if expired:
            raise ValueError("Confirmation has expired.")

        return action        
            
    def issue_challenge(self, *, action):
        expired = False
        challenge = None

        with transaction.atomic():
            record = (
                DeviceAction.objects
                .select_for_update()
                .get(id=action.id)
            )

            if record.status != DeviceAction.Status.QUEUED:
                raise ValueError("Action is not awaiting authorization.")

            if record.is_expired():
                record.status = DeviceAction.Status.EXPIRED
                record.save(update_fields=["status"])
                expired = True
            else:
                challenge = secrets.token_urlsafe(32)
                record.challenge = challenge
                record.challenge_expires_at = (
                    timezone.now() + self.CHALLENGE_EXPIRY
                )
                record.save(
                    update_fields=[
                        "challenge",
                        "challenge_expires_at",
                    ]
                )

        if expired:
            raise ValueError("Action has expired.")

        return challenge

    @staticmethod
    def verify_signature(*, device, challenge, signature_b64):
        if not isinstance(signature_b64, str) or not signature_b64:
            return False

        try:
            public_key_der = base64.b64decode(
                device.public_key,
                validate=True,
            )
            signature = base64.b64decode(
                signature_b64,
                validate=True,
            )

            public_key = serialization.load_der_public_key(
                public_key_der
            )

            if not isinstance(public_key, ec.EllipticCurvePublicKey):
                return False

            if not isinstance(public_key.curve, ec.SECP256R1):
                return False

            public_key.verify(
                signature,
                challenge.encode("utf-8"),
                ec.ECDSA(hashes.SHA256()),
            )

            return True

        except (
            ValueError,
            TypeError,
            binascii.Error,
            InvalidSignature,
        ):
            return False

    def authorize_action(
        self,
        *,
        user,
        device_id,
        action_id,
        signature,
    ):
        if user is None or not user.is_authenticated:
            raise PermissionError("Authentication required.")

        expired = False
        action = None

        with transaction.atomic():
            device = self.verify_device_ownership(
                user=user,
                device_id=device_id,
            )

            try:
                action = (
                    DeviceAction.objects
                    .select_for_update()
                    .get(
                        id=action_id,
                        user=user,
                        device=device,
                    )
                )
            except DeviceAction.DoesNotExist:
                raise PermissionError("Action not found for this device.")

            now = timezone.now()

            if action.status != DeviceAction.Status.QUEUED:
                raise ValueError("Action is not awaiting authorization.")

            if action.is_expired():
                action.status = DeviceAction.Status.EXPIRED
                action.save(update_fields=["status"])
                expired = True
            else:
                if (
                    not action.challenge
                    or not action.challenge_expires_at
                    or now >= action.challenge_expires_at
                ):
                    raise ValueError("Action challenge is missing or expired.")

                if not self.verify_signature(
                    device=device,
                    challenge=action.challenge,
                    signature_b64=signature,
                ):
                    raise PermissionError(
                        "Device signature verification failed."
                    )

                action.status = DeviceAction.Status.AUTHORIZED
                action.signature_verified_at = now
                action.challenge = None
                action.challenge_expires_at = None

                action.save(
                    update_fields=[
                        "status",
                        "signature_verified_at",
                        "challenge",
                        "challenge_expires_at",
                    ]
                )

        if expired:
            raise ValueError("Action has expired.")

        return action

    POLL_CHALLENGE_EXPIRY = timedelta(minutes=2)

    def create_poll_challenge(self, user, device_id):
        device = DeviceActionSecurityService.verify_device_ownership(
            user=user,
            device_id=device_id,
        )

        challenge = token_urlsafe(32)

        poll_challenge = DevicePollChallenge.objects.create(
            user=user,
            device=device,
            challenge=challenge,
            expires_at=timezone.now() + self.POLL_CHALLENGE_EXPIRY,
        )

        return poll_challenge


    def verify_poll_challenge(
        self,
        user,
        device_id,
        challenge_id,
        signature,
    ):
        device = self.verify_device_ownership(
            user=user, 
            device_id=device_id,
        )

        with transaction.atomic():
            try:
                poll_challenge = (
                    DevicePollChallenge.objects
                    .select_for_update()
                    .get(
                        id=challenge_id,
                        user=user,
                        device=device,
                    )
                )
            except DevicePollChallenge.DoesNotExist:
                raise PermissionError("Polling challenge not found.")

            if poll_challenge.used:
                raise PermissionError("Polling challenge already used.")

            if poll_challenge.is_expired():
                raise PermissionError("Polling challenge expired.")

            valid = self.verify_signature(
                device=device,
                challenge=poll_challenge.challenge,
                signature_b64=signature,
            )

            if not valid:
                raise PermissionError("Invalid device polling signature.")

            poll_challenge.used = True
            poll_challenge.save(update_fields=["used"])

        return device