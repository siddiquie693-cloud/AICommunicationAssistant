
import json

from django.db import transaction
from django.utils import timezone

from users.models import RegisteredDevice
from .models import DeviceAction
from .services import DeviceActionSecurityService


class DeviceActionExecutionService:
    """
    Secure lifecycle for authorized Android actions.
    """

    def __init__(self):
        self.security_service = DeviceActionSecurityService()

    @staticmethod
    def _get_device(user, device_id):
        if not user or not user.is_authenticated:
            raise PermissionError("Authentication required.")

        try:
            return RegisteredDevice.objects.get(
                user=user,
                device_id=device_id,
                is_active=True,
            )
        except RegisteredDevice.DoesNotExist:
            raise PermissionError("Registered device not found.")

    @staticmethod
    def build_start_payload(device_id, action_id):
        return f"START|{device_id}|{action_id}"

    @staticmethod
    def build_complete_payload(
        device_id,
        action_id,
        success,
        result,
        error_message,
    ):
        payload = {
            "operation": "COMPLETE",
            "device_id": device_id,
            "action_id": str(action_id),
            "success": success,
            "result": result or {},
            "error_message": error_message or "",
        }

        return json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

    def _verify_device_signature(self, device, payload, signature):
        valid = self.security_service.verify_signature(
            device=device,
            challenge=payload,
            signature_b64=signature,
        )

        if not valid:
            raise PermissionError("Invalid device signature.")

    def get_authorized_actions(self, user, device_id):
        device = self._get_device(user, device_id)
        now = timezone.now()

        with transaction.atomic():
            DeviceAction.objects.filter(
                user=user,
                device=device,
                status=DeviceAction.Status.AUTHORIZED,
                expires_at__lte=now,
            ).update(
                status=DeviceAction.Status.EXPIRED,
                completed_at=now,
            )

            return list(
                DeviceAction.objects.filter(
                    user=user,
                    device=device,
                    status=DeviceAction.Status.AUTHORIZED,
                    expires_at__gt=now,
                ).order_by("created_at")
            )

    def start_execution(
        self,
        user,
        device_id,
        action_id,
        signature,
    ):
        device = self._get_device(user, device_id)

        payload = self.build_start_payload(
            device_id,
            action_id,
        )
        self._verify_device_signature(device, payload, signature)

        with transaction.atomic():
            try:
                action = DeviceAction.objects.select_for_update().get(
                    id=action_id,
                    user=user,
                    device=device,
                )
            except DeviceAction.DoesNotExist:
                raise PermissionError("Action not found.")

            if action.status != DeviceAction.Status.AUTHORIZED:
                raise ValueError("Action is not authorized.")

            if action.is_expired():
                action.status = DeviceAction.Status.EXPIRED
                action.completed_at = timezone.now()
                action.save(
                    update_fields=["status", "completed_at"]
                )
                return None

            action.status = DeviceAction.Status.EXECUTING
            action.started_at = timezone.now()
            action.save(
                update_fields=["status", "started_at"]
            )

            return action

    def complete_execution(
        self,
        user,
        device_id,
        action_id,
        *,
        success,
        result=None,
        error_message="",
        signature,
    ):
        device = self._get_device(user, device_id)

        if not isinstance(success, bool):
            raise ValueError("success must be a boolean.")

        if result is not None and not isinstance(result, dict):
            raise ValueError("result must be a dictionary.")

        payload = self.build_complete_payload(
            device_id,
            action_id,
            success,
            result,
            error_message,
        )
        self._verify_device_signature(device, payload, signature)

        with transaction.atomic():
            try:
                action = DeviceAction.objects.select_for_update().get(
                    id=action_id,
                    user=user,
                    device=device,
                )
            except DeviceAction.DoesNotExist:
                raise PermissionError("Action not found.")

            if action.status != DeviceAction.Status.EXECUTING:
                raise ValueError(
                    "Action is not currently executing."
                )

            if action.is_expired():
                action.status = DeviceAction.Status.EXPIRED
                action.completed_at = timezone.now()
                action.save(
                    update_fields=["status", "completed_at"]
                )
                return action

            action.status = (
                DeviceAction.Status.SUCCEEDED
                if success
                else DeviceAction.Status.FAILED
            )

            action.result = result or {}
            action.error_message = (
                "" if success else error_message
            )
            action.completed_at = timezone.now()

            action.save(
                update_fields=[
                    "status",
                    "result",
                    "error_message",
                    "completed_at",
                ]
            )

            return action
