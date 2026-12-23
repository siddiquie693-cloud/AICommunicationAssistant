from unittest.mock import Mock, patch
from ai.intent.validator import IntentValidationResult
from django.test import SimpleTestCase

from ai.safety.types import SafetyLevel, SafetyRequest
from ai.planner.types import ActionPlan, PlannedAction
from ai.brain.types import BrainPipelineResult, BrainRequest
from ai.core.service import NIRACore
from ai.brain.service import NIRABrain
from ai.core.exceptions import (
    NIRACoreProcessingError,
    NIRACoreValidationError,
)
from ai.android.types import AndroidActionResult

class NIRACoreTests(SimpleTestCase):

    def test_nira_core_delegates_processing_to_brain(self):
        brain = Mock()

        expected_result = BrainPipelineResult(
            intent=Mock(),
            context=Mock(),
            action_plan=Mock(),
            safety_results=[],
            action_results=[],
        )

        brain.process.return_value = expected_result

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        result = core.process(request)

        self.assertEqual(result, expected_result)
        brain.process.assert_called_once_with(request)

    def test_nira_core_rejects_non_brain_request(self):
        brain = Mock()
        core = NIRACore(brain)

        with self.assertRaises(NIRACoreValidationError):
            core.process("Open calculator")

    def test_nira_core_rejects_non_brain_request_with_core_validation_error(self):
        brain = Mock()
        core = NIRACore(brain)

        with self.assertRaises(NIRACoreValidationError):
            core.process("Open calculator")        

    def test_nira_core_rejects_invalid_brain_result(self):
        brain = Mock()
        brain.process.return_value = "invalid result"

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        with self.assertRaises(NIRACoreProcessingError):
            core.process(request)   

    def test_nira_core_rejects_invalid_brain_result_with_core_processing_error(self):
        brain = Mock()
        brain.process.return_value = "invalid result"

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        with self.assertRaises(NIRACoreProcessingError):
            core.process(request)        

    def test_nira_core_propagates_brain_exception(self):
        brain = Mock()
        brain.process.side_effect = RuntimeError(
            "Brain processing failed."
        )

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Brain processing failed.",
        ):
            core.process(request)      

    def test_nira_core_rejects_missing_brain(self):
        with self.assertRaises(NIRACoreValidationError):
            NIRACore(None)   

    def test_nira_core_rejects_missing_brain_with_core_validation_error(self):
        with self.assertRaises(NIRACoreValidationError):
            NIRACore(None)       

    def test_nira_core_rejects_brain_without_process_method(self):
        brain = object()

        with self.assertRaisesRegex(
            NIRACoreValidationError,
            "brain must provide a callable process\\(\\) method.",
        ):
            NIRACore(brain)      

    def test_nira_core_accepts_brain_with_process_method(self):
        brain = Mock()

        expected_result = BrainPipelineResult(
            intent=Mock(),
            context=Mock(),
            action_plan=Mock(),
            safety_results=[],
            action_results=[],
        )

        brain.process.return_value = expected_result

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        result = core.process(request)

        self.assertIs(result, expected_result)     

    def test_nira_core_rejects_non_callable_process_attribute(self):
        brain = Mock()
        brain.process = "not callable"

        with self.assertRaisesRegex(
            NIRACoreValidationError,
            "brain must provide a callable process\\(\\) method.",
        ):
            NIRACore(brain)         

    def test_nira_core_missing_brain_error_message(self):
        with self.assertRaisesRegex(
            NIRACoreValidationError,
            "brain must be provided.",
        ):
            NIRACore(None)

    def test_nira_core_invalid_request_error_message(self):
        brain = Mock()
        core = NIRACore(brain)

        with self.assertRaisesRegex(
            NIRACoreValidationError,
            "request must be a BrainRequest.",
        ):
            core.process("Open calculator")

    def test_nira_core_invalid_brain_result_error_message(self):
        brain = Mock()
        brain.process.return_value = "invalid result"

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        with self.assertRaisesRegex(
            NIRACoreProcessingError,
            "brain.process\\(\\) must return a BrainPipelineResult.",
        ):
            core.process(request)  

    @patch("ai.core.service.logger")
    def test_nira_core_logs_request_source(
        self,
        mock_logger,
    ):
        brain = Mock()

        expected_result = BrainPipelineResult(
            intent=Mock(),
            context=Mock(),
            action_plan=Mock(),
            safety_results=[],
            action_results=[],
        )

        brain.process.return_value = expected_result

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
            source="voice",
        )

        core.process(request)

        mock_logger.info.assert_any_call(
            "NIRA Core processing request from source=%s",
            "voice",
        )

    @patch("ai.core.service.logger")
    def test_nira_core_logs_successful_processing(
        self,
        mock_logger,
    ):
        brain = Mock()

        expected_result = BrainPipelineResult(
            intent=Mock(),
            context=Mock(),
            action_plan=Mock(),
            safety_results=[],
            action_results=[],
        )

        brain.process.return_value = expected_result

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        core.process(request)

        mock_logger.info.assert_any_call(
            "NIRA Core processing completed successfully.",
        )

    @patch("ai.core.service.logger")
    def test_nira_core_logs_unexpected_processing_error(
        self,
        mock_logger,
    ):
        brain = Mock()
        brain.process.side_effect = RuntimeError(
            "Brain processing failed."
        )

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Brain processing failed.",
        ):
            core.process(request)

        mock_logger.exception.assert_called_once_with(
            "NIRA Core processing failed with an unexpected error.",
        )                             

    def test_nira_core_processes_request_through_real_brain(self):
        ai_service = Mock()

        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()

        intent = Mock()
        context = Mock()
        action_plan = Mock()
        safety_result = Mock()
        action_result = AndroidActionResult(
            success=True,
            action_name="open_app",
            message="Application launch requested.",
        )

        request = BrainRequest(
            text="Open calculator",
        )

        action = PlannedAction(
            name="open_app",
            parameters={
                "app": "calculator",
            },
        )

        action_plan = ActionPlan(
            actions=[action],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan
        safety_engine.evaluate.return_value = safety_result
        android_action_engine.execute.return_value = action_result

        safety_result.decision.value = "allow"

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        core = NIRACore(brain)

        result = core.process(request)

        safety_engine.evaluate.assert_called_once_with(
            SafetyRequest(
                action_name="open_app",
                parameters={"app": "calculator"},
                risk_level=SafetyLevel.LOW,
            )
        )

        self.assertEqual(result.intent, intent)
        self.assertEqual(result.context, context)
        self.assertEqual(result.action_plan, action_plan)
        self.assertEqual(
            result.safety_results,
            [safety_result],
        )
        self.assertEqual(
            result.action_results,
            [action_result],
        )

        intent_engine.detect_with_validation.assert_called_once_with(request, context=context)
        context_engine.build.assert_called_once_with(request)
        action_planner.plan.assert_called_once_with(intent)
        safety_engine.evaluate.assert_called_once_with(
            SafetyRequest(
                action_name="open_app",
                parameters={"app": "calculator"},
                risk_level=SafetyLevel.LOW,
            )
        )
        android_action_engine.execute.assert_called_once()   

    def test_nira_core_propagates_real_brain_exception(self):
        ai_service = Mock()

        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()

        intent_engine.detect_with_validation.side_effect = RuntimeError(
            "Intent detection failed."
        )

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        core = NIRACore(brain)

        request = BrainRequest(
            text="Open calculator",
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Intent detection failed.",
        ):
            core.process(request) 

    def test_nira_core_delegates_approval_to_brain(self):
        brain = Mock()
        expected_result = Mock()
        brain.approve_action.return_value = expected_result

        core = NIRACore(brain)
        user = Mock(is_authenticated=True)

        result = core.approve_action(
            user=user,
            confirmation_id="test-confirmation",
        )

        self.assertIs(result, expected_result)
        brain.approve_action.assert_called_once_with(
            user=user,
            confirmation_id="test-confirmation",
        )

    def test_nira_core_rejects_brain_without_approve_action(self):
        brain = Mock()
        brain.approve_action = None

        core = NIRACore(brain)

        with self.assertRaises(NIRACoreValidationError):
            core.approve_action(
                user=Mock(is_authenticated=True),
                confirmation_id="test-confirmation",
            )                      