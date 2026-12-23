from unittest import TestCase

from ai.android.types import AndroidActionResult
from ai.brain.verification import ActionCompletionVerifier


class TestActionCompletionVerifier(TestCase):

    def setUp(self):
        self.verifier = ActionCompletionVerifier()

    def test_valid_location_is_verified(self):
        result = AndroidActionResult(
            success=True,
            action_name="get_current_location",
            message="Location retrieved.",
            data={
                "latitude": 22.7196,
                "longitude": 75.8577,
            },
        )

        verification = self.verifier.verify("action_1", result)

        self.assertEqual(verification.action_id, "action_1")
        self.assertEqual(verification.status, "verified")

    def test_successful_app_launch_is_unverified(self):
        result = AndroidActionResult(
            success=True,
            action_name="open_app",
            message="Application launch requested.",
        )

        verification = self.verifier.verify("action_1", result)

        self.assertEqual(verification.status, "unverified")

    def test_failed_action_returns_failed(self):
        result = AndroidActionResult(
            success=False,
            action_name="open_app",
            message="Application not found.",
        )

        verification = self.verifier.verify("action_1", result)

        self.assertEqual(verification.status, "failed")
        self.assertEqual(
            verification.message,
            "Application not found.",
        )

    def test_missing_coordinates_are_unverified(self):
        result = AndroidActionResult(
            success=True,
            action_name="get_current_location",
            message="Location requested.",
            data={},
        )

        verification = self.verifier.verify("action_1", result)

        self.assertEqual(verification.status, "unverified")

    def test_invalid_coordinates_are_unverified(self):
        invalid_coordinates = [
            {"latitude": 91, "longitude": 75},
            {"latitude": 22, "longitude": 181},
            {"latitude": float("nan"), "longitude": 75},
            {"latitude": 22, "longitude": float("inf")},
            {"latitude": "22", "longitude": 75},
            {"latitude": True, "longitude": 75},
            {"latitude": 22},
        ]

        for coordinates in invalid_coordinates:
            with self.subTest(coordinates=coordinates):
                result = AndroidActionResult(
                    success=True,
                    action_name="get_current_location",
                    message="Location returned.",
                    data=coordinates,
                )

                verification = self.verifier.verify(
                    "action_1",
                    result,
                )

                self.assertEqual(
                    verification.status,
                    "unverified",
                )

    def test_failed_location_is_not_verified(self):
        result = AndroidActionResult(
            success=False,
            action_name="get_current_location",
            message="Location retrieval failed.",
            data={
                "latitude": 22.7196,
                "longitude": 75.8577,
            },
        )

        verification = self.verifier.verify("action_1", result)

        self.assertEqual(verification.status, "failed")

    def test_coordinates_do_not_verify_other_actions(self):
        result = AndroidActionResult(
            success=True,
            action_name="navigate",
            message="Navigation requested.",
            data={
                "latitude": 22.7196,
                "longitude": 75.8577,
            },
        )

        verification = self.verifier.verify("action_1", result)

        self.assertEqual(verification.status, "unverified")

    def test_invalid_result_type_is_rejected(self):
        with self.assertRaises(TypeError):
            self.verifier.verify("action_1", None)