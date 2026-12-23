
from django.test import SimpleTestCase

from ai.brain.types import BrainRequest
from ai.intent.detector import BasicIntentDetector


class MultiIntentDetectionTests(SimpleTestCase):
    def setUp(self):
        self.detector = BasicIntentDetector()

    def test_detects_two_actions_connected_by_then(self):
        request = BrainRequest(
            text="Open WhatsApp, then call Rahul"
        )

        intents = self.detector.detect_multiple(request)

        self.assertEqual(
            [intent.name for intent in intents],
            ["open_app", "call_person"],
        )
        self.assertEqual(intents[0].parameters, {"app": "WhatsApp"})
        self.assertEqual(intents[1].parameters, {"recipient": "Rahul"})

    def test_detects_two_actions_connected_by_and(self):
        request = BrainRequest(
            text="Open WhatsApp and call Rahul"
        )

        intents = self.detector.detect_multiple(request)

        self.assertEqual(
            [intent.name for intent in intents],
            ["open_app", "call_person"],
        )

    def test_detects_navigation_after_opening_maps(self):
        request = BrainRequest(
            text="Open Google Maps, then navigate to Bhopal"
        )

        intents = self.detector.detect_multiple(request)

        self.assertEqual(
            [intent.name for intent in intents],
            ["open_app", "navigate"],
        )
        self.assertEqual(intents[1].parameters, {"location": "Bhopal"})

    def test_preserves_message_content_containing_and(self):
        request = BrainRequest(
            text="Send a message to Rahul saying tea and coffee are ready"
        )

        intents = self.detector.detect_multiple(request)

        self.assertEqual(len(intents), 1)
        self.assertEqual(intents[0].name, "send_message")
        self.assertEqual(
            intents[0].parameters["request"],
            "tea and coffee are ready",
        )

    def test_returns_single_intent_for_single_action(self):
        request = BrainRequest(text="Call Rahul")

        intents = self.detector.detect_multiple(request)

        self.assertEqual(len(intents), 1)
        self.assertEqual(intents[0].name, "call_person")

    def test_rejects_sequence_containing_unknown_action(self):
        request = BrainRequest(
            text="Open WhatsApp, then do something unknown"
        )

        intents = self.detector.detect_multiple(request)

        self.assertEqual(intents, [])

    def test_rejects_empty_request(self):
        with self.assertRaises(ValueError):
            request = BrainRequest(text="   ")
            self.detector.detect_multiple(request)

    def test_rejects_invalid_request_type(self):
        with self.assertRaises(TypeError):
            self.detector.detect_multiple("Open WhatsApp")
