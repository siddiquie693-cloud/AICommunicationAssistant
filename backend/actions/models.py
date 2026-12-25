import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class DeviceAction(models.Model):

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        AUTHORIZED = "authorized", "Authorized"
        EXECUTING = "executing", "Executing"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        EXPIRED = "expired", "Expired"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="device_actions",
    )

    device = models.ForeignKey(
        "users.RegisteredDevice",
        on_delete=models.CASCADE,
        related_name="actions",
    )

    confirmation_id = models.CharField(
        max_length=128,
        blank=True,
    )

    action_name = models.CharField(max_length=100)

    parameters = models.JSONField(default=dict)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.QUEUED,
        db_index=True,
    )

    challenge = models.CharField(
        max_length=128,
        unique=True,
        null=True,
        blank=True,
    )

    challenge_expires_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    signature_verified_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    result = models.JSONField(
        default=dict,
        blank=True,
    )

    error_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField(db_index=True)

    started_at = models.DateTimeField(null=True, blank=True)

    completed_at = models.DateTimeField(null=True, blank=True)

    def is_expired(self):
        return timezone.now() >= self.expires_at

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(
                fields=["device", "status", "created_at"],
                name="action_device_status_idx",
            ),
        ]

class DevicePollChallenge(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="device_poll_challenges",
    )
    device = models.ForeignKey(
        "users.RegisteredDevice",
        on_delete=models.CASCADE,
        related_name="poll_challenges",
    )
    challenge = models.CharField(max_length=128, unique=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_expired(self):
        return timezone.now() >= self.expires_at

    class Meta:
        ordering = ["-created_at"]
