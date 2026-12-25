from rest_framework import serializers


class CreateDeviceActionSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)
    confirmation_id = serializers.CharField(max_length=128)


class ActionChallengeSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)
    action_id = serializers.UUIDField()


class AuthorizeDeviceActionSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)
    action_id = serializers.UUIDField()
    signature = serializers.CharField(max_length=2048)


class StartDeviceActionSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)
    action_id = serializers.UUIDField()
    signature = serializers.CharField(max_length=2048)


class CompleteDeviceActionSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)
    action_id = serializers.UUIDField()
    success = serializers.BooleanField()
    result = serializers.DictField(required=False, default=dict)
    error_message = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=2000,
    )
    signature = serializers.CharField(max_length=2048)

class DevicePollChallengeSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)


class DeviceActionPollSerializer(serializers.Serializer):
    device_id = serializers.CharField(max_length=128)
    challenge_id = serializers.UUIDField()
    signature = serializers.CharField(max_length=2048)