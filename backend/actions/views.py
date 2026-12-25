
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import DeviceAction
from .serializers import (
    CreateDeviceActionSerializer,
    ActionChallengeSerializer,
    AuthorizeDeviceActionSerializer,
    StartDeviceActionSerializer,
    CompleteDeviceActionSerializer,
    DevicePollChallengeSerializer,
    DeviceActionPollSerializer,   
)
from .execution_service import DeviceActionExecutionService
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

class DeviceActionStartAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = StartDeviceActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = DeviceActionExecutionService()

        try:
            action = service.start_execution(
                user=request.user,
                device_id=serializer.validated_data["device_id"],
                action_id=serializer.validated_data["action_id"],
                signature=serializer.validated_data["signature"],
            )

            if action is None:
                return Response(
                    {"error": "Action has expired."},
                    status=status.HTTP_410_GONE,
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
                "started": True,
            },
            status=status.HTTP_200_OK,
        )


class DeviceActionCompleteAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CompleteDeviceActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        service = DeviceActionExecutionService()

        try:
            action = service.complete_execution(
                user=request.user,
                device_id=data["device_id"],
                action_id=data["action_id"],
                success=data["success"],
                result=data.get("result", {}),
                error_message=data.get("error_message", ""),
                signature=data["signature"],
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
                "result": action.result,
                "error_message": action.error_message,
                "completed": action.status in (
                    DeviceAction.Status.SUCCEEDED,
                    DeviceAction.Status.FAILED,
                ),
            },
            status=status.HTTP_200_OK,
        )  

class DevicePollChallengeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DevicePollChallengeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = DeviceActionSecurityService()

        try:
            challenge = service.create_poll_challenge(
                user=request.user,
                device_id=serializer.validated_data["device_id"],
            )
        except PermissionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response(
            {
                "challenge_id": str(challenge.id),
                "challenge": challenge.challenge,
                "expires_at": challenge.expires_at,
            },
            status=status.HTTP_200_OK,
        )

class DeviceActionPollAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = DeviceActionPollSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        security_service = DeviceActionSecurityService()

        try:
            security_service.verify_poll_challenge(
                user=request.user,
                device_id=data["device_id"],
                challenge_id=data["challenge_id"],
                signature=data["signature"],
            )

            execution_service = DeviceActionExecutionService()
            actions = execution_service.get_authorized_actions(
                user=request.user,
                device_id=data["device_id"],
            )

        except PermissionError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_403_FORBIDDEN,
            )

        return Response(
            {
                "actions": [
                    {
                        "action_id": str(action.id),
                        "action_name": action.action_name,
                        "parameters": action.parameters,
                        "expires_at": action.expires_at,
                    }
                    for action in actions
                ]
            },
            status=status.HTTP_200_OK,
        )      