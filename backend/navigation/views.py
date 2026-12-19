
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from .services.google_routes import (
    compute_route, 
    geocode_address,
    GoogleRoutesError,
)


class RoutePlanAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        origin = request.data.get("origin")
        destination = request.data.get("destination")

        try:
            if isinstance(destination, str):
                destination = geocode_address(destination)

            route = compute_route(origin, destination)
            
        except GoogleRoutesError as exc:
            return Response(
                {"status": "FAILED", "message": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "status": "SUCCESS",
                "route": route,
            },
            status=status.HTTP_200_OK,
        )