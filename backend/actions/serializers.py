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