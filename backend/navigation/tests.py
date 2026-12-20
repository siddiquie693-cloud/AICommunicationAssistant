
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from types import SimpleNamespace
from rest_framework.test import APITestCase

from .services.google_routes import (
    GoogleRoutesError,
    compute_route,
    geocode_address,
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


class OpenStreetMapGeocodingTests(SimpleTestCase):

    @patch("navigation.services.google_routes.requests.get")
    def test_geocode_address_success(self, mock_get):
        mock_response = Mock()
        mock_response.json.return_value = [{
            "lat": "24.3",
            "lon": "81.3",
        }]
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = geocode_address("Rewa, Madhya Pradesh")

        self.assertEqual(result["latitude"], 24.3)
        self.assertEqual(result["longitude"], 81.3)
        mock_get.assert_called_once()

    @patch("navigation.services.google_routes.requests.get")
    def test_geocode_address_not_found(self, mock_get):
        mock_response = Mock()
        mock_response.json.return_value = []
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        with self.assertRaises(GoogleRoutesError):
            geocode_address("Unknown place")

    def test_geocode_address_rejects_empty_input(self):
        with self.assertRaises(GoogleRoutesError):
            geocode_address("")


class OpenStreetMapRouteServiceTests(SimpleTestCase):

    @patch("navigation.services.google_routes.requests.get")
    def test_compute_route_success(self, mock_get):
        mock_response = Mock()
        mock_response.json.return_value = {
            "code": "Ok",
            "routes": [{
                "duration": 600,
                "distance": 5000,
                "geometry": "test-polyline",
            }],
        }
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = compute_route(
            {"latitude": 24.3, "longitude": 81.3},
            {"latitude": 24.4, "longitude": 81.4},
        )

        self.assertEqual(result["duration"], "600s")
        self.assertEqual(result["staticDuration"], "600s")
        self.assertEqual(result["distanceMeters"], 5000)
        self.assertEqual(result["encodedPolyline"], "test-polyline")
        mock_get.assert_called_once()

    @patch("navigation.services.google_routes.requests.get")
    def test_compute_route_not_found(self, mock_get):
        mock_response = Mock()
        mock_response.json.return_value = {
            "code": "NoRoute",
            "routes": [],
        }
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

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
            "staticDuration": "600s",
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