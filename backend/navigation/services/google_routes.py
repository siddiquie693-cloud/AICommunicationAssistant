
import requests
from django.conf import settings


GOOGLE_ROUTES_URL = (
    "https://routes.googleapis.com/directions/v2:computeRoutes"
)

FIELD_MASK = (
    "routes.duration,"
    "routes.staticDuration,"
    "routes.distanceMeters,"
    "routes.polyline.encodedPolyline"
)


class GoogleRoutesError(Exception):
    pass

def validate_coordinates(point, name):
    if not isinstance(point, dict):
        raise GoogleRoutesError(f"Invalid {name} coordinates.")

    try:
        latitude = float(point["latitude"])
        longitude = float(point["longitude"])
    except (KeyError, TypeError, ValueError):
        raise GoogleRoutesError(f"Invalid {name} coordinates.")

    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise GoogleRoutesError(f"Invalid {name} coordinates.")

    return {
        "latitude": latitude,
        "longitude": longitude,
    }
def geocode_address(address):
    if not isinstance(address, str) or not address.strip():
        raise GoogleRoutesError("A valid destination is required.")

    api_key = getattr(settings, "GOOGLE_ROUTES_API_KEY", "")

    if not api_key:
        raise GoogleRoutesError(
            "Google Maps API key is not configured."
        )

    try:
        response = requests.get(
            "https://maps.googleapis.com/maps/api/geocode/json",
            params={
                "address": address.strip(),
                "key": api_key,
            },
            timeout=15,
        )
        response.raise_for_status()
        data = response.json()

    except (requests.RequestException, ValueError) as exc:
        raise GoogleRoutesError(
            "Unable to find the destination."
        ) from exc

    if data.get("status") != "OK" or not data.get("results"):
        raise GoogleRoutesError(
            "Destination could not be found. Please check the place name."
        )

    location = data["results"][0]["geometry"]["location"]

    return validate_coordinates(
        {
            "latitude": location["lat"],
            "longitude": location["lng"],
        },
        "destination",
    )

def compute_route(origin, destination):
    origin = validate_coordinates(origin, "origin")
    destination = validate_coordinates(destination, "destination")

    api_key = getattr(settings, "GOOGLE_ROUTES_API_KEY", "")

    if not api_key:
        raise GoogleRoutesError("Google Routes API key is not configured.")

    payload = {
        "origin": {
            "location": {
                "latLng": {
                    "latitude": origin["latitude"],
                    "longitude": origin["longitude"],
                }
            }
        },
        "destination": {
            "location": {
                "latLng": {
                    "latitude": destination["latitude"],
                    "longitude": destination["longitude"],
                }
            }
        },
        "travelMode": "DRIVE",
        "routingPreference": "TRAFFIC_AWARE_OPTIMAL",
    }

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": FIELD_MASK,
    }

    try:
        response = requests.post(
            GOOGLE_ROUTES_URL,
            json=payload,
            headers=headers,
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise GoogleRoutesError(
            "Unable to retrieve a route from Google Maps."
        ) from exc

    data = response.json()
    routes = data.get("routes", [])

    if not routes:
        raise GoogleRoutesError("No route was found.")

    route = routes[0]

    return {
        "duration": route.get("duration"),
        "staticDuration": route.get("staticDuration"),
        "distanceMeters": route.get("distanceMeters"),
        "encodedPolyline": route.get("polyline", {}).get(
            "encodedPolyline"
        ),
        "destinationLatitude": destination["latitude"],
        "destinationLongitude": destination["longitude"],
    }