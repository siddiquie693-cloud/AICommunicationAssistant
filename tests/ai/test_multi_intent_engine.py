
from unittest.mock import Mock

from django.test import SimpleTestCase

from ai.brain.types import BrainRequest
from ai.intent.service import IntentEngine
from ai.intent.types import Intent


class MultiIntentEngineTests(SimpleTestCase):

    def setUp(self):
        self.request = BrainRequest(
            text="Open WhatsApp and call Rahul"
        )

        self.intents = [
            Intent(
                name="open_app",
                parameters={"app": "WhatsApp"},
            ),
            Intent(
                name="call_person",
                parameters={"recipient": "Rahul"},
            ),
        ]

        self.detector = Mock()
        self.detector.detect_multiple.return_value = self.intents
        self.engine = IntentEngine(self.detector)

    def test_detects_and_validates_multiple_intents(self):
        results = self.engine.detect_multiple_with_validation(
            self.request
        )

        self.assertEqual(len(results), 2)
        self.assertTrue(all(result.is_valid for result in results))
        self.assertEqual(
            [result.intent.name for result in results],
            ["open_app", "call_person"],
        )

    def test_passes_context_to_detector(self):
        context = Mock()

        self.engine.detect_multiple_with_validation(
            self.request,
            context=context,
        )

        self.detector.detect_multiple.assert_called_once_with(
            self.request,
            context=context,
        )

    def test_rejects_invalid_request(self):
        with self.assertRaises(TypeError):
            self.engine.detect_multiple_with_validation(
                "Open WhatsApp"
            )

        self.detector.detect_multiple.assert_not_called()

    def test_rejects_invalid_detector_output(self):
        self.detector.detect_multiple.return_value = [
            {"name": "open_app"}
        ]

        with self.assertRaisesRegex(
            TypeError,
            "only Intent instances",
        ):
            self.engine.detect_multiple_with_validation(
                self.request
            )

    def test_rejects_detector_without_multi_detection_support(self):
        detector = Mock(spec=["detect"])
        engine = IntentEngine(detector)

        with self.assertRaisesRegex(
            TypeError,
            "implement detect_multiple",
        ):
            engine.detect_multiple_with_validation(
                self.request
            )

    def test_returns_validation_errors_for_invalid_intent(self):
        self.detector.detect_multiple.return_value = [
            Intent(
                name="open_app",
                parameters={},
            )
        ]

        results = self.engine.detect_multiple_with_validation(
            self.request
        )

        self.assertEqual(len(results), 1)
        self.assertFalse(results[0].is_valid)
        self.assertIn(
            "Missing or invalid required parameter: app.",
            results[0].errors,
        )