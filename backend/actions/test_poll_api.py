
import base64
from datetime import timedelta

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from users.models import RegisteredDevice
from .models import DeviceAction, DevicePollChallenge


User = get_user_model()


class DeviceActionPollingAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="poll_test_user",
            email="poll_user@example.com",
            password="TestPassword123!",
        )
        self.other_user = User.objects.create_user(
            username="poll_test_other",
            email="poll_other@example.com",
            password="TestPassword123!",
        )

        self.private_key = ec.generate_private_key(ec.SECP256R1())
        public_key = self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        self.device_id = "nira-poll-test-device"

        self.device = RegisteredDevice.objects.create(
            user=self.user,
            device_id=self.device_id,
            public_key=base64.b64encode(public_key).decode("utf-8"),
            is_active=True,
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.action = DeviceAction.objects.create(
            user=self.user,
            device=self.device,
            action_name="open_app",
            parameters={"app": "Chrome"},
            status=DeviceAction.Status.AUTHORIZED,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

    def _create_challenge(self, expires_at=None):
        return DevicePollChallenge.objects.create(
            user=self.user,
            device=self.device,
            challenge="poll-test-challenge-" + str(timezone.now().timestamp()),
            expires_at=expires_at or timezone.now() + timedelta(minutes=2),
        )

    def _sign(self, challenge):
        signature = self.private_key.sign(
            challenge.encode("utf-8"),
            ec.ECDSA(hashes.SHA256()),
        )
        return base64.b64encode(signature).decode("utf-8")

    def _poll(self, challenge, signature=None):
        return self.client.post(
            "/api/actions/poll/",
            {
                "device_id": self.device_id,
                "challenge_id": str(challenge.id),
                "signature": signature or self._sign(challenge.challenge),
            },
            format="json",
        )

    def test_valid_signature_returns_authorized_actions(self):
        challenge = self._create_challenge()

        response = self._poll(challenge)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["actions"]), 1)
        self.assertEqual(
            response.data["actions"][0]["action_name"],
            "open_app",
        )
        challenge.refresh_from_db()
        self.assertTrue(challenge.used)

    def test_invalid_signature_is_rejected(self):
        challenge = self._create_challenge()

        response = self._poll(challenge, signature="invalid-signature")

        self.assertEqual(response.status_code, 403)
        challenge.refresh_from_db()
        self.assertFalse(challenge.used)

    def test_reusing_poll_challenge_is_rejected(self):
        challenge = self._create_challenge()

        first_response = self._poll(challenge)
        second_response = self._poll(challenge)

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 403)

    def test_expired_poll_challenge_is_rejected(self):
        challenge = self._create_challenge(
            expires_at=timezone.now() - timedelta(seconds=10),
        )

        response = self._poll(challenge)

        self.assertEqual(response.status_code, 403)

    def test_another_user_cannot_poll_registered_device(self):
        challenge = self._create_challenge()

        self.client.force_authenticate(user=self.other_user)

        response = self._poll(challenge)

        self.assertEqual(response.status_code, 403)
