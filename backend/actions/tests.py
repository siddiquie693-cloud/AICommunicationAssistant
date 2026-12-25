import base64
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from users.models import RegisteredDevice
from .models import DeviceAction
from .services import DeviceActionSecurityService

from confirmations.models import PendingConfirmation
from .execution_service import DeviceActionExecutionService


User = get_user_model()


class DeviceActionSecurityServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(

            username="nira_test_user",
            email="nira_test_user@example.com",
            password="test-password",
        )
        self.other_user = User.objects.create_user(
            username="other_test_user",
            email="other_test_user@example.com",
            password="test-password",
        )

        self.private_key = ec.generate_private_key(ec.SECP256R1())
        public_key_der = self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        self.device = RegisteredDevice.objects.create(
            user=self.user,
            device_id="nira-test-device",
            public_key=base64.b64encode(public_key_der).decode("ascii"),
            is_active=True,
        )

        self.service = DeviceActionSecurityService()

        self.action = DeviceAction.objects.create(
            user=self.user,
            device=self.device,
            action_name="open_app",
            parameters={"package_name": "com.android.chrome"},
            expires_at=timezone.now() + timedelta(minutes=5),
        )

    def create_approved_confirmation(self, **overrides):
        data = {
            "user": self.user,
            "confirmation_id": "test-confirmation-123",
            "action_name": "open_app",
            "parameters": {"package_name": "com.android.chrome"},
            "reason": "User approved this action.",
            "status": PendingConfirmation.Status.APPROVED,
            "expires_at": timezone.now() + timedelta(minutes=5),
        }
        data.update(overrides)
        return PendingConfirmation.objects.create(**data)    

    def sign(self, challenge):
        signature = self.private_key.sign(
            challenge.encode("utf-8"),
            ec.ECDSA(hashes.SHA256()),
        )
        return base64.b64encode(signature).decode("ascii")

    def test_registered_device_ownership_is_verified(self):
        device = self.service.verify_device_ownership(
            user=self.user,
            device_id=self.device.device_id,
        )
        self.assertEqual(device, self.device)

    def test_device_owned_by_another_user_is_rejected(self):
        with self.assertRaises(PermissionError):
            self.service.verify_device_ownership(
                user=self.other_user,
                device_id=self.device.device_id,
            )

    def test_inactive_device_is_rejected(self):
        self.device.is_active = False
        self.device.save(update_fields=["is_active"])

        with self.assertRaises(PermissionError):
            self.service.verify_device_ownership(
                user=self.user,
                device_id=self.device.device_id,
            )

    def test_challenge_is_issued_for_queued_action(self):
        challenge = self.service.issue_challenge(action=self.action)

        self.action.refresh_from_db()
        self.assertTrue(challenge)
        self.assertEqual(self.action.challenge, challenge)
        self.assertEqual(self.action.status, DeviceAction.Status.QUEUED)

    def test_expired_action_is_persisted_when_challenge_is_requested(self):
        self.action.expires_at = timezone.now() - timedelta(seconds=1)
        self.action.save(update_fields=["expires_at"])

        with self.assertRaises(ValueError):
            self.service.issue_challenge(action=self.action)

        self.action.refresh_from_db()
        self.assertEqual(self.action.status, DeviceAction.Status.EXPIRED)

    def test_valid_signature_authorizes_action(self):
        challenge = self.service.issue_challenge(action=self.action)

        authorized = self.service.authorize_action(
            user=self.user,
            device_id=self.device.device_id,
            action_id=self.action.id,
            signature=self.sign(challenge),
        )

        self.assertEqual(
            authorized.status,
            DeviceAction.Status.AUTHORIZED,
        )
        self.assertIsNotNone(authorized.signature_verified_at)
        self.assertIsNone(authorized.challenge)

    def test_invalid_signature_is_rejected(self):
        challenge = self.service.issue_challenge(action=self.action)

        with self.assertRaises(PermissionError):
            self.service.authorize_action(
                user=self.user,
                device_id=self.device.device_id,
                action_id=self.action.id,
                signature=self.sign(challenge + "-tampered"),
            )

        self.action.refresh_from_db()
        self.assertEqual(self.action.status, DeviceAction.Status.QUEUED)

    def test_authorization_cannot_be_replayed(self):
        challenge = self.service.issue_challenge(action=self.action)
        signature = self.sign(challenge)

        self.service.authorize_action(
            user=self.user,
            device_id=self.device.device_id,
            action_id=self.action.id,
            signature=signature,
        )

        with self.assertRaises(ValueError):
            self.service.authorize_action(
                user=self.user,
                device_id=self.device.device_id,
                action_id=self.action.id,
                signature=signature,
            )

    def test_expired_action_is_persisted_during_authorization(self):
        challenge = self.service.issue_challenge(action=self.action)

        self.action.refresh_from_db()
        self.action.expires_at = timezone.now() - timedelta(seconds=1)
        self.action.save(update_fields=["expires_at"])

        with self.assertRaises(ValueError):
            self.service.authorize_action(
                user=self.user,
                device_id=self.device.device_id,
                action_id=self.action.id,
                signature=self.sign(challenge),
            )

        self.action.refresh_from_db()
        self.assertEqual(self.action.status, DeviceAction.Status.EXPIRED)

    def test_approved_confirmation_creates_and_consumes_action(self):
        confirmation = self.create_approved_confirmation()

        action = self.service.create_confirmed_action(
            user=self.user,
            device_id=self.device.device_id,
            confirmation_id=confirmation.confirmation_id,
        )

        confirmation.refresh_from_db()

        self.assertEqual(action.user, self.user)
        self.assertEqual(action.device, self.device)
        self.assertEqual(action.action_name, "open_app")
        self.assertEqual(
            action.parameters,
            {"package_name": "com.android.chrome"},
        )
        self.assertEqual(action.status, DeviceAction.Status.QUEUED)
        self.assertEqual(
            confirmation.status,
            PendingConfirmation.Status.CONSUMED,
        )  

    def test_pending_confirmation_cannot_create_action(self):
        confirmation = self.create_approved_confirmation(
            status=PendingConfirmation.Status.PENDING,
        )

        with self.assertRaises(PermissionError):
            self.service.create_confirmed_action(
                user=self.user,
                device_id=self.device.device_id,
                confirmation_id=confirmation.confirmation_id,
            )

        self.assertFalse(
            DeviceAction.objects.filter(
                confirmation_id=confirmation.confirmation_id,
            ).exists()
        )  

    def test_consumed_confirmation_cannot_create_action_again(self):
        confirmation = self.create_approved_confirmation(
            status=PendingConfirmation.Status.CONSUMED,
        )

        with self.assertRaises(PermissionError):
            self.service.create_confirmed_action(
                user=self.user,
                device_id=self.device.device_id,
                confirmation_id=confirmation.confirmation_id,
            )

        self.assertFalse(
            DeviceAction.objects.filter(
                confirmation_id=confirmation.confirmation_id,
            ).exists()
        )   

    def test_expired_confirmation_is_persisted_without_creating_action(self):
        confirmation = self.create_approved_confirmation(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        with self.assertRaises(ValueError):
            self.service.create_confirmed_action(
                user=self.user,
                device_id=self.device.device_id,
                confirmation_id=confirmation.confirmation_id,
            )

        confirmation.refresh_from_db()

        self.assertEqual(
            confirmation.status,
            PendingConfirmation.Status.EXPIRED,
        )
        self.assertFalse(
            DeviceAction.objects.filter(
                confirmation_id=confirmation.confirmation_id,
            ).exists()
        )  

    def test_another_users_confirmation_cannot_create_action(self):
        confirmation = self.create_approved_confirmation()

        with self.assertRaises(PermissionError):
            self.service.create_confirmed_action(
                user=self.other_user,
                device_id=self.device.device_id,
                confirmation_id=confirmation.confirmation_id,
            )

        confirmation.refresh_from_db()
        self.assertEqual(
            confirmation.status,
            PendingConfirmation.Status.APPROVED,
        )   

    def test_inactive_device_cannot_receive_confirmed_action(self):
        confirmation = self.create_approved_confirmation()

        self.device.is_active = False
        self.device.save(update_fields=["is_active"])

        with self.assertRaises(PermissionError):
            self.service.create_confirmed_action(
                user=self.user,
                device_id=self.device.device_id,
                confirmation_id=confirmation.confirmation_id,
            )

        confirmation.refresh_from_db()
        self.assertEqual(
            confirmation.status,
            PendingConfirmation.Status.APPROVED,
        )     

    def test_non_positive_action_expiry_is_rejected(self):
        confirmation = self.create_approved_confirmation()

        with self.assertRaises(ValueError):
            self.service.create_confirmed_action(
                user=self.user,
                device_id=self.device.device_id,
                confirmation_id=confirmation.confirmation_id,
                expires_in=timedelta(seconds=0),
            )

        confirmation.refresh_from_db()
        self.assertEqual(
            confirmation.status,
            PendingConfirmation.Status.APPROVED,
        )

class DeviceActionExecutionServiceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="execution_test_user",
            email="execution_test@example.com",
            password="test-password",
        )

        self.private_key = ec.generate_private_key(ec.SECP256R1())

        public_key_der = self.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )

        self.device = RegisteredDevice.objects.create(
            user=self.user,
            device_id="nira-execution-device",
            public_key=base64.b64encode(public_key_der).decode("ascii"),
            is_active=True,
        )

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

    def test_registered_device_can_fetch_authorized_actions(self):
        actions = self.service.get_authorized_actions(
            self.user,
            self.device.device_id,
        )
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0].id, self.action.id)

    def test_action_can_move_to_executing(self):
        action = self.service.start_execution(
            self.user,
            self.device.device_id,
            self.action.id,
            self.start_signature(),
        )
        self.assertEqual(action.status, DeviceAction.Status.EXECUTING)
        self.assertIsNotNone(action.started_at)

    def test_action_can_complete_successfully(self):
        self.service.start_execution(
            self.user,
            self.device.device_id,
            self.action.id,
            self.start_signature(),
        )

        result = {"launched": True}
        error_message = ""
        payload = self.service.build_complete_payload(
            self.device.device_id,
            self.action.id,
            True,
            result,
            error_message,
        )

        action = self.service.complete_execution(
            self.user,
            self.device.device_id,
            self.action.id,
            success=True,
            result=result,
            error_message=error_message,
            signature=self.sign(payload),
        )

        self.assertEqual(action.status, DeviceAction.Status.SUCCEEDED)
        self.assertEqual(action.result, result)

    def test_action_can_complete_with_failure(self):
        self.service.start_execution(
            self.user,
            self.device.device_id,
            self.action.id,
            self.start_signature(),
        )

        error_message = "Application not installed."
        payload = self.service.build_complete_payload(
            self.device.device_id,
            self.action.id,
            False,
            {},
            error_message,
        )

        action = self.service.complete_execution(
            self.user,
            self.device.device_id,
            self.action.id,
            success=False,
            error_message=error_message,
            signature=self.sign(payload),
        )

        self.assertEqual(action.status, DeviceAction.Status.FAILED)
        self.assertEqual(action.error_message, error_message)

    def test_unauthorized_user_cannot_start_execution(self):
        other_user = User.objects.create_user(
            username="execution_other_user",
            password="test-password",
        )

        with self.assertRaises(PermissionError):
            self.service.start_execution(
                other_user,
                self.device.device_id,
                self.action.id,
                self.start_signature(),
            )

    def test_execution_cannot_be_replayed(self):
        signature = self.start_signature()

        self.service.start_execution(
            self.user,
            self.device.device_id,
            self.action.id,
            signature,
        )

        with self.assertRaises(ValueError):
            self.service.start_execution(
                self.user,
                self.device.device_id,
                self.action.id,
                signature,
            )

    def test_invalid_start_signature_is_rejected(self):
        with self.assertRaises(PermissionError):
            self.service.start_execution(
                self.user,
                self.device.device_id,
                self.action.id,
                self.sign("tampered-payload"),
            )
