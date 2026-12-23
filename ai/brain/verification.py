from math import isfinite

from ai.android.types import AndroidActionResult
from ai.brain.types import ActionVerification


class ActionCompletionVerifier:
    """
    Verifies completion using available action result evidence.
    Execution success alone does not prove completion.
    """

    def verify(
        self,
        action_id: str,
        result: AndroidActionResult,
    ) -> ActionVerification:
        if not isinstance(result, AndroidActionResult):
            raise TypeError(
                "result must be an AndroidActionResult."
            )

        if not result.success:
            return ActionVerification(
                action_id=action_id,
                action_name=result.action_name,
                status="failed",
                message=result.message,
            )

        if result.action_name == "get_current_location":
            if self._has_valid_coordinates(result.data):
                return ActionVerification(
                    action_id=action_id,
                    action_name=result.action_name,
                    status="verified",
                    message="Valid location coordinates returned.",
                )

        return ActionVerification(
            action_id=action_id,
            action_name=result.action_name,
            status="unverified",
            message="Completion evidence is not available.",
        )

    @staticmethod
    def _has_valid_coordinates(data: dict) -> bool:
        if not isinstance(data, dict):
            return False

        latitude = data.get("latitude")
        longitude = data.get("longitude")

        if (
            type(latitude) not in (int, float)
            or type(longitude) not in (int, float)
        ):
            return False

        return (
            isfinite(latitude)
            and isfinite(longitude)
            and -90 <= latitude <= 90
            and -180 <= longitude <= 180
        )