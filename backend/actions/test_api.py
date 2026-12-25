
import base64
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from rest_framework.test import APIClient

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from users.models import RegisteredDevice
from confirmations.models import PendingConfirmation
from .models import DeviceAction
from .execution_service import DeviceActionExecutionService

User = get_user_model()


class DeviceActionAPITests(TestCase):

    def setUp(self):
        self.client = APIClient()

        self.user = User.objects.create_user(
            username="api_test_user",
            email="api_test@example.com",
            password="test-password",
        )

        self.other_user = User.objects.create_user(
            username="api_other_user",
            email="api_other@example.com",
            password="test-password",
        )

        self.private_key = ec.generate_private_key(ec.SECP256R1())

        public_key_der = self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        self.device = RegisteredDevice.objects.create(
            user=self.user,
            device_id="nira-api-test-device",
            public_key=base64.b64encode(public_key_der).decode("ascii"),
            is_active=True,
        )

        self.client.force_authenticate(user=self.user)

    def create_approved_confirmation(self):
        return PendingConfirmation.objects.create(
            user=self.user,
            confirmation_id="api-confirmation-123",
            action_name="open_app",
            parameters={"package_name": "com.android.chrome"},
            reason="User approved this action.",
            status=PendingConfirmation.Status.APPROVED,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

    def create_action(self):
        return DeviceAction.objects.create(
            user=self.user,
            device=self.device,
            action_name="open_app",
            parameters={"package_name": "com.android.chrome"},
            expires_at=timezone.now() + timedelta(minutes=5),
        )

    def sign(self, challenge):
        signature = self.private_key.sign(
            challenge.encode("utf-8"),
            ec.ECDSA(hashes.SHA256()),
        )
        return base64.b64encode(signature).decode("ascii")

    def test_unauthenticated_action_creation_is_rejected(self):
        self.client.force_authenticate(user=None)

        response = self.client.post(
            "/api/actions/create/",
            {
                "device_id": self.device.device_id,
                "confirmation_id": "api-confirmation-123",
            },
            format="json",
        )

        self.assertIn(response.status_code, (401, 403))

    def test_authenticated_user_can_create_confirmed_action(self):
        confirmation = self.create_approved_confirmation()

        response = self.client.post(
            "/api/actions/create/",
            {
                "device_id": self.device.device_id,
                "confirmation_id": confirmation.confirmation_id,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(
            DeviceAction.objects.filter(
                confirmation_id=confirmation.confirmation_id,
                user=self.user,
                device=self.device,
            ).exists()
        )

        confirmation.refresh_from_db()
        self.assertEqual(
            confirmation.status,
            PendingConfirmation.Status.CONSUMED,
        )

    def test_user_cannot_request_another_users_action_challenge(self):
        action = self.create_action()

        self.client.force_authenticate(user=self.other_user)

        response = self.client.post(
            "/api/actions/challenge/",
            {
                "device_id": self.device.device_id,
                "action_id": str(action.id),
            },
            format="json",
        )

        self.assertIn(response.status_code, (403, 404))

    def test_valid_signature_authorizes_action_through_api(self):
        action = self.create_action()

        challenge_response = self.client.post(
            "/api/actions/challenge/",
            {
                "device_id": self.device.device_id,
                "action_id": str(action.id),
            },
            format="json",
        )

        self.assertEqual(challenge_response.status_code, 200)

        challenge = challenge_response.data["challenge"]

        authorize_response = self.client.post(
            "/api/actions/authorize/",
            {
                "device_id": self.device.device_id,
                "action_id": str(action.id),
                "signature": self.sign(challenge),
            },
            format="json",
        )

        self.assertEqual(authorize_response.status_code, 200)

        action.refresh_from_db()

        self.assertEqual(
            action.status,
            DeviceAction.Status.AUTHORIZED,
        )
        self.assertIsNotNone(action.signature_verified_at)

    def test_invalid_signature_is_rejected_through_api(self):
        action = self.create_action()

        challenge_response = self.client.post(
            "/api/actions/challenge/",
            {
                "device_id": self.device.device_id,
                "action_id": str(action.id),
            },
            format="json",
        )

        self.assertEqual(challenge_response.status_code, 200)

        challenge = challenge_response.data["challenge"]

        invalid_signature = self.sign(challenge + "-tampered")

        authorize_response = self.client.post(
            "/api/actions/authorize/",
            {
                "device_id": self.device.device_id,
                "action_id": str(action.id),
                "signature": invalid_signature,
            },
            format="json",
        )

        self.assertEqual(authorize_response.status_code, 403)

        action.refresh_from_db()
        self.assertEqual(
            action.status,
            DeviceAction.Status.QUEUED,
        )

class DeviceActionExecutionAPITests(TestCase):
    def setUp(self):
        User = get_user_model()

        self.user = User.objects.create_user(
            username="execution_api_user",
            email="execution_api_user@example.com",
            password="test-password",
        )

        self.other_user = User.objects.create_user(
            username="execution_api_other",
            email="execution_api_other@example.com",
            password="test-password",
        )

        self.private_key = ec.generate_private_key(ec.SECP256R1())

        public_key_der = self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        self.device = RegisteredDevice.objects.create(
            user=self.user,
            device_id="nira-api-execution-device",
            public_key=base64.b64encode(public_key_der).decode("ascii"),
            is_active=True,
        )

        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

        self.service = DeviceActionExecutionService()

        self.action = DeviceAction.objects.create(
            user=self.user,
            device=self.device,
            action_name="open_app",
            parameters={"package_name": "com.android.chrome"},
            status=DeviceAction.Status.AUTHORIZED,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

    def sign(self, payload):
        signature = self.private_key.sign(
            payload.encode("utf-8"),
            ec.ECDSA(hashes.SHA256()),
        )
        return base64.b64encode(signature).decode("ascii")

    def start_signature(self):
        payload = self.service.build_start_payload(
            self.device.device_id,
            self.action.id,
        )
        return self.sign(payload)

    def complete_signature(self, success, result, error_message):
        payload = self.service.build_complete_payload(
            self.device.device_id,
            self.action.id,
            success,
            result,
            error_message,
        )
        return self.sign(payload)

    def start_action(self):
        return self.client.post(
            "/api/actions/start/",
            {
                "device_id": self.device.device_id,
                "action_id": str(self.action.id),
                "signature": self.start_signature(),
            },
            format="json",
        )

    def test_valid_signature_starts_action(self):
        response = self.start_action()

        self.assertEqual(response.status_code, 200)

        self.action.refresh_from_db()
        self.assertEqual(
            self.action.status,
            DeviceAction.Status.EXECUTING,
        )

    def test_invalid_signature_is_rejected(self):
        response = self.client.post(
            "/api/actions/start/",
            {
                "device_id": self.device.device_id,
                "action_id": str(self.action.id),
                "signature": self.sign("tampered-payload"),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    def test_other_user_cannot_start_action(self):
        self.client.force_authenticate(user=self.other_user)

        response = self.start_action()

        self.assertEqual(response.status_code, 403)

    def test_action_can_be_completed_successfully(self):
        start_response = self.start_action()
        self.assertEqual(start_response.status_code, 200)

        result = {"launched": True}
        error_message = ""

        response = self.client.post(
            "/api/actions/complete/",
            {
                "device_id": self.device.device_id,
                "action_id": str(self.action.id),
                "success": True,
                "result": result,
                "error_message": error_message,
                "signature": self.complete_signature(
                    True, result, error_message
                ),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.action.refresh_from_db()
        self.assertEqual(
            self.action.status,
            DeviceAction.Status.SUCCEEDED,
        )
        self.assertEqual(self.action.result, result)

    def test_action_can_be_completed_with_failure(self):
        start_response = self.start_action()
        self.assertEqual(start_response.status_code, 200)

        result = {}
        error_message = "Application not installed."

        response = self.client.post(
            "/api/actions/complete/",
            {
                "device_id": self.device.device_id,
                "action_id": str(self.action.id),
                "success": False,
                "result": result,
                "error_message": error_message,
                "signature": self.complete_signature(
                    False, result, error_message
                ),
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)

        self.action.refresh_from_db()
        self.assertEqual(
            self.action.status,
            DeviceAction.Status.FAILED,
        )
        self.assertEqual(self.action.error_message, error_message)

    def test_start_request_cannot_be_replayed(self):
        first_response = self.start_action()
        self.assertEqual(first_response.status_code, 200)

        replay_response = self.client.post(
            "/api/actions/start/",
            {
                "device_id": self.device.device_id,
                "action_id": str(self.action.id),
                "signature": self.start_signature(),
            },
            format="json",
        )

        self.assertEqual(replay_response.status_code, 400)

    def test_completion_request_cannot_be_replayed(self):
        self.assertEqual(self.start_action().status_code, 200)

        result = {"launched": True}
        error_message = ""
        signature = self.complete_signature(
            True, result, error_message
        )

        payload = {
            "device_id": self.device.device_id,
            "action_id": str(self.action.id),
            "success": True,
            "result": result,
            "error_message": error_message,
            "signature": signature,
        }

        first_response = self.client.post(
            "/api/actions/complete/",
            payload,
            format="json",
        )
        self.assertEqual(first_response.status_code, 200)

        replay_response = self.client.post(
            "/api/actions/complete/",
            payload,
            format="json",
        )
        self.assertEqual(replay_response.status_code, 400)