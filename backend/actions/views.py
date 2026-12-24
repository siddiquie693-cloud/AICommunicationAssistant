
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import DeviceAction
from .serializers import (
    CreateDeviceActionSerializer,
    ActionChallengeSerializer,
    AuthorizeDeviceActionSerializer,
)
from .services import DeviceActionSecurityService


class DeviceActionCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CreateDeviceActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = DeviceActionSecurityService()

        try:
            action = service.create_confirmed_action(
                user=request.user,
                device_id=serializer.validated_data["device_id"],
                confirmation_id=serializer.validated_data["confirmation_id"],
            )
        except PermissionError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "action_id": str(action.id),
                "action_name": action.action_name,
                "status": action.status,
                "expires_at": action.expires_at,
            },
            status=status.HTTP_201_CREATED,
        )


class DeviceActionChallengeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ActionChallengeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = DeviceActionSecurityService()

        try:
            device = service.verify_device_ownership(
                user=request.user,
                device_id=serializer.validated_data["device_id"],
            )

            action = DeviceAction.objects.get(
                id=serializer.validated_data["action_id"],
                user=request.user,
                device=device,
            )

            challenge = service.issue_challenge(action=action)

        except DeviceAction.DoesNotExist:
            return Response(
                {"error": "Action not found for this device."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except PermissionError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "action_id": str(action.id),
                "challenge": challenge,
                "expires_in": int(
                    service.CHALLENGE_EXPIRY.total_seconds()
                ),
            },
            status=status.HTTP_200_OK,
        )


class DeviceActionAuthorizeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = AuthorizeDeviceActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = DeviceActionSecurityService()

        try:
            action = service.authorize_action(
                user=request.user,
                device_id=serializer.validated_data["device_id"],
                action_id=serializer.validated_data["action_id"],
                signature=serializer.validated_data["signature"],
            )
        except PermissionError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "action_id": str(action.id),
                "status": action.status,
                "authorized": True,
            },
            status=status.HTTP_200_OK,
        )