
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from types import SimpleNamespace
from rest_framework.test import APITestCase

from .services.google_routes import (
    GoogleRoutesError,
    compute_route,
    validate_coordinates,
)


class CoordinateValidationTests(SimpleTestCase):

    def test_valid_coordinates(self):
        result = validate_coordinates(
            {"latitude": 24.3, "longitude": 81.3},
            "origin",
        )
        self.assertEqual(result["latitude"], 24.3)
        self.assertEqual(result["longitude"], 81.3)

    def test_invalid_latitude(self):
        with self.assertRaises(GoogleRoutesError):
            validate_coordinates(
                {"latitude": 100, "longitude": 81},
                "origin",
            )

    def test_invalid_longitude(self):
        with self.assertRaises(GoogleRoutesError):
            validate_coordinates(
                {"latitude": 24, "longitude": 200},
                "destination",
            )

    def test_missing_coordinates(self):
        with self.assertRaises(GoogleRoutesError):
            validate_coordinates({}, "origin")


class GoogleRoutesServiceTests(SimpleTestCase):

    @patch("navigation.services.google_routes.requests.post")
    @patch("navigation.services.google_routes.settings.GOOGLE_ROUTES_API_KEY", "test-key")
    def test_compute_route_success(self, mock_post):
        mock_response = Mock()
        mock_response.json.return_value = {
            "routes": [{
                "duration": "600s",
                "staticDuration": "540s",
                "distanceMeters": 5000,
                "polyline": {
                    "encodedPolyline": "test-polyline"
                },
            }]
        }
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        result = compute_route(
            {"latitude": 24.3, "longitude": 81.3},
            {"latitude": 24.4, "longitude": 81.4},
        )

        self.assertEqual(result["duration"], "600s")
        self.assertEqual(result["distanceMeters"], 5000)
        self.assertEqual(result["encodedPolyline"], "test-polyline")
        mock_post.assert_called_once()

    @patch("navigation.services.google_routes.settings.GOOGLE_ROUTES_API_KEY", "")
    def test_missing_api_key(self):
        with self.assertRaises(GoogleRoutesError):
            compute_route(
                {"latitude": 24.3, "longitude": 81.3},
                {"latitude": 24.4, "longitude": 81.4},
            )

class RoutePlanAPITests(APITestCase):

    def test_route_requires_authentication(self):
        response = self.client.post(
            "/api/navigation/plan/",
            {
                "origin": {"latitude": 24.3, "longitude": 81.3},
                "destination": {"latitude": 24.4, "longitude": 81.4},
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    @patch("navigation.views.compute_route")
    def test_authenticated_route_success(self, mock_compute_route):
        self.client.force_authenticate(
            user=SimpleNamespace(is_authenticated=True)
        )

        mock_compute_route.return_value = {
            "duration": "600s",
            "staticDuration": "540s",
            "distanceMeters": 5000,
            "encodedPolyline": "test-polyline",
        }

        response = self.client.post(
            "/api/navigation/plan/",
            {
                "origin": {"latitude": 24.3, "longitude": 81.3},
                "destination": {"latitude": 24.4, "longitude": 81.4},
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "SUCCESS")
        self.assertEqual(response.data["route"]["distanceMeters"], 5000)
