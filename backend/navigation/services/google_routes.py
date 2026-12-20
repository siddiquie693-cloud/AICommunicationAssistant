
import requests


NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving"

HEADERS = {
    "User-Agent": "NIRA-AI/1.0"
}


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

    try:
        response = requests.get(
            NOMINATIM_URL,
            params={
                "q": address.strip(),
                "format": "jsonv2",
                "limit": 1,
            },
            headers=HEADERS,
            timeout=15,
        )
        response.raise_for_status()
        results = response.json()

    except (requests.RequestException, ValueError) as exc:
        raise GoogleRoutesError(
            "Unable to find the destination."
        ) from exc

    if not results:
        raise GoogleRoutesError(
            "Destination could not be found. Please check the place name."
        )

    return validate_coordinates(
        {
            "latitude": results[0]["lat"],
            "longitude": results[0]["lon"],
        },
        "destination",
    )


def compute_route(origin, destination):
    origin = validate_coordinates(origin, "origin")
    destination = validate_coordinates(destination, "destination")

    coordinates = (
        f"{origin['longitude']},{origin['latitude']};"
        f"{destination['longitude']},{destination['latitude']}"
    )

    try:
        response = requests.get(
            f"{OSRM_URL}/{coordinates}",
            params={
                "overview": "full",
                "geometries": "polyline",
                "steps": "true",
            },
            headers=HEADERS,
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()

    except (requests.RequestException, ValueError) as exc:
        raise GoogleRoutesError(
            "Unable to retrieve a route from the routing service."
        ) from exc

    if data.get("code") != "Ok" or not data.get("routes"):
        raise GoogleRoutesError("No route was found.")

    route = data["routes"][0]
    duration = route.get("duration")

    if duration is None:
        raise GoogleRoutesError("Route duration is unavailable.")

    return {
        "duration": f"{duration}s",
        "staticDuration": f"{duration}s",
        "distanceMeters": route.get("distance"),
        "encodedPolyline": route.get("geometry"),
        "destinationLatitude": destination["latitude"],
        "destinationLongitude": destination["longitude"],
    }