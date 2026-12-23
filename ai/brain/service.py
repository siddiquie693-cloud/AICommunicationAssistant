
from django.db import models
from dataclasses import replace
from secrets import token_urlsafe

from ai.android.service import AndroidActionEngine
from ai.android.types import AndroidActionRequest
from ai.brain.types import (
    ActionProgress,
    BrainPipelineResult,
    BrainRequest,
    PendingActionConfirmation,
)
from ai.android.types import AndroidActionRequest, AndroidActionResult
from ai.planner.types import (
    ActionPlan,
    ActionResultReference,
    PlannedAction,
)

from ai.context.service import ContextEngine
from ai.intent.service import IntentEngine
from ai.memory.service import MemoryEngine
from ai.planner.service import ActionPlanner
from ai.safety.service import SafetyEngine
from ai.safety.request_builder import ActionSafetyRequestBuilder
from ai.android.registry import ActionRegistry
from people.services import PersonIdentityResolver
from ai.android.registry_types import ActionDefinition
from ai.safety.types import SafetyLevel

import re
from ai.brain.verification import ActionCompletionVerifier

class NIRABrain:
    """
    Top-level orchestration boundary for NIRA AI.

    The Brain coordinates understanding, context, validation,
    planning, safety evaluation, and authorized Android execution.
    """

    def __init__(
        self,
        ai_service,
        *,
        intent_engine: IntentEngine | None = None,
        context_engine: ContextEngine | None = None,
        action_planner: ActionPlanner | None = None,
        safety_engine: SafetyEngine | None = None,
        android_action_engine: AndroidActionEngine | None = None,
        action_registry: ActionRegistry | None = None,
        person_identity_resolver=None,
        safety_request_builder=None,
        confirmation_store=None,
    ):
        self.ai_service = ai_service
        self.intent_engine = intent_engine
        self.context_engine = context_engine
        self.action_planner = action_planner
        self.action_registry = action_registry or ActionRegistry()
        self._register_default_actions()
        self.safety_engine = safety_engine
        self.android_action_engine = android_action_engine
        self.action_completion_verifier = ActionCompletionVerifier()
        self.confirmation_store = confirmation_store
        self.person_identity_resolver = (
            person_identity_resolver
            or PersonIdentityResolver
        )
        self.safety_request_builder = (
            safety_request_builder or ActionSafetyRequestBuilder()
        )

    def _register_default_actions(self) -> None:
        definitions = (
            ActionDefinition(
                name="open_app",
                required_parameters=("app",),
                parameter_types={"app": str},
                risk_level=SafetyLevel.LOW,
            ),
            ActionDefinition(
                name="navigate",
                required_parameters=("location",),
                parameter_types={"location": str},
                risk_level=SafetyLevel.LOW,
            ),
            ActionDefinition(
                name="play_media",
                required_parameters=("request",),
                parameter_types={"request": str},
                risk_level=SafetyLevel.LOW,
            ),
            ActionDefinition(
                name="create_reminder",
                required_parameters=("request",),
                parameter_types={"request": str},
                risk_level=SafetyLevel.MEDIUM,
            ),
            ActionDefinition(
                name="send_message",
                required_parameters=("recipient",),
                optional_parameters=("request", "content"),
                parameter_types={
                    "recipient": str,
                    "request": str,
                    "content": str,
                },
                risk_level=SafetyLevel.HIGH,
            ),
            ActionDefinition(
                name="call_person",
                required_parameters=("recipient",),
                parameter_types={"recipient": str},
                risk_level=SafetyLevel.HIGH,
            ),
        )

        for definition in definitions:
            if self.action_registry.get(definition.name) is None:
                self.action_registry.register(definition)
    
    def approve_action(self, *, user, confirmation_id):
        """
        Approve and execute a pending action after fresh safety validation.

        A confirmation can be consumed only once.
        """

        if user is None or not user.is_authenticated:
            raise ValueError("An authenticated user is required.")

        if self.confirmation_store is None:
            raise ValueError("Confirmation Store is not configured.")

        if self.safety_engine is None:
            raise ValueError("Safety Engine is not configured.")

        if self.android_action_engine is None:
            raise ValueError("Android Action Engine is not configured.")

        # First, resolve the pending confirmation.
        record = self.confirmation_store.resolve(
            user=user,
            confirmation_id=confirmation_id,
            approved=True,
        )

        if record is None:
            return AndroidActionResult(
                success=False,
                action_name="confirmation",
                message="Confirmation not found or no longer pending.",
            )

        if record.status != record.Status.APPROVED:
            return AndroidActionResult(
                success=False,
                action_name=record.action_name,
                message="Confirmation has expired.",
            )

        # Consume approval before any execution attempt.
        consumed_record = self.confirmation_store.consume_approved(
            user=user,
            confirmation_id=confirmation_id,
        )

        if consumed_record is None:
            return AndroidActionResult(
                success=False,
                action_name=record.action_name,
                message="Confirmation expired or has already been consumed.",
            )

        # Revalidate the stored action.
        planned_action = PlannedAction(
            name=consumed_record.action_name,
            parameters=consumed_record.parameters,
        )

        registry_result = self.action_registry.validate(
            planned_action.name,
            planned_action.parameters,
        )

        if not registry_result.is_valid:
            return AndroidActionResult(
                success=False,
                action_name=planned_action.name,
                message="Action validation failed: "
                + "; ".join(registry_result.errors),
            )

        validated_action = replace(
            planned_action,
            parameters=registry_result.validated_parameters,
        )

        # Perform a fresh safety evaluation.
        safety_request = self.safety_request_builder.build(
            validated_action
        )

        safety_result = self.safety_engine.evaluate(safety_request)

        if safety_result.decision.value != "allow":
            return AndroidActionResult(
                success=False,
                action_name=validated_action.name,
                message="Execution blocked by safety engine: "
                + safety_result.reason,
            )

        # Execute only after all checks pass.
        android_request = AndroidActionRequest(
            action_name=validated_action.name,
            parameters=registry_result.validated_parameters,
        )

        return self.android_action_engine.execute(android_request)
            
    def think(
        self,
        request: BrainRequest,
        *,
        system_prompt: str | None = None,
        messages: list[dict[str, str]] | None = None,
    ) -> str:
        """
        Process a structured request through the configured AI service.
        """
        if not isinstance(request, BrainRequest):
            raise TypeError("request must be a BrainRequest.")

        return self.ai_service.generate_response(
            request.text,
            system_prompt=system_prompt,
            messages=messages,
        )

    @staticmethod
    def _is_multi_action_request(request: BrainRequest) -> bool:
        text = request.text.strip()

        action_prefixes = (
            "open ",
            "start ",
            "launch ",
            "call ",
            "phone ",
            "ring ",
            "dial ",
            "send ",
            "message ",
            "text ",
            "navigate ",
            "go to ",
            "take me to ",
            "directions to ",
            "play ",
            "remind me ",
            "set a reminder ",
            "create a reminder ",
        )

        parts = re.split(
            r"\s*,?\s+(?:then|and)\s+",
            text,
            maxsplit=1,
            flags=re.IGNORECASE,
        )

        if len(parts) != 2:
            return False

        return all(
            part.strip().lower().startswith(action_prefixes)
            for part in parts
        )

    @staticmethod
    def _resolve_action_result_references(action, action_outputs):
        parameters = dict(action.parameters)

        if not isinstance(action.result_references, dict):
            raise TypeError("result_references must be a dictionary.")

        for parameter, reference in action.result_references.items():
            if not isinstance(parameter, str) or not parameter.strip():
                raise ValueError("Referenced parameter must be non-empty.")

            if not isinstance(reference, ActionResultReference):
                raise TypeError(
                    "Each result reference must be an ActionResultReference."
                )
            if reference.source_action_id not in action.depends_on:
                raise ValueError(
                    "Referenced action must be a declared dependency."
                )

            source_output = action_outputs.get(reference.source_action_id)

            if not isinstance(source_output, dict):
                raise ValueError(
                    f"No successful output found for "
                    f"{reference.source_action_id}."
                )

            if reference.output_key not in source_output:
                raise ValueError(
                    f"Output key not found: {reference.output_key}."
                )

            parameters[parameter] = source_output[reference.output_key]

        return parameters
    
    def _process_multiple_actions(
        self,
        request,
        context,
        user,
        person,
        conversation,
    ):
        
        validation_results = (
            self.intent_engine.detect_multiple_with_validation(
                request,
                context=context,
            )
        )

        if not validation_results:
            return BrainPipelineResult(
                intent=None,
                context=context,
                action_plan=None,
                safety_results=[],
                action_results=[],
                validation_result=None,
            )

        intent = validation_results[0].intent

        invalid_results = [
            result for result in validation_results
            if not result.is_valid
        ]

        if invalid_results:
            return BrainPipelineResult(
                intent=intent,
                context=context,
                action_plan=None,
                safety_results=[],
                action_results=[],
                validation_result=tuple(validation_results),
            )

        if self.action_planner is None:
            raise ValueError("Action Planner is not configured.")

        if self.safety_engine is None:
            raise ValueError("Safety Engine is not configured.")

        if self.android_action_engine is None:
            raise ValueError("Android Action Engine is not configured.")

        action_plan = self.action_planner.plan_multiple(
            [result.intent for result in validation_results],
            context=context,
        )

        if action_plan.requires_clarification:
            return BrainPipelineResult(
                intent=intent,
                context=context,
                action_plan=action_plan,
                safety_results=[],
                action_results=[],
                validation_result=tuple(validation_results),
            )

        safety_results = []
        action_results = []
        pending_confirmations = []
        action_progress = []
        action_progress_history = []
        action_verifications = []
        errors = []
        action_status = {}
        action_outputs = {}


        def update_progress(
            action_id,
            action_name,
            status,
            message="",
        ):
            progress = ActionProgress(
                action_id=action_id,
                action_name=action_name,
                status=status,
                message=message,
            )

            action_progress_history.append(progress)

            for index, existing in enumerate(action_progress):
                if existing.action_id == action_id:
                    action_progress[index] = progress
                    break
            else:

                action_progress.append(progress)

        for action_index, action in enumerate(action_plan.actions):

            update_progress(
                action.action_id,
                action.name,
                "pending",
                "Action is waiting to execute.",
            )

            if any(
                action_status.get(dependency) is not True
                for dependency in action.depends_on
            ):
                action_status[action.action_id] = False

                update_progress(
                    action.action_id,
                    action.name,
                    "skipped",
                    "A required dependency did not succeed.",
                )
                continue

            update_progress(
                action.action_id,
                action.name,
                "running",
                "Action execution has started.",
            )

            try:
                resolved_parameters = (
                    self._resolve_action_result_references(
                        action,
                        action_outputs,
                    )
                )
            except (TypeError, ValueError) as error:
                errors.append(str(error))
                action_status[action.action_id] = False

                update_progress(
                    action.action_id,
                    action.name,
                    "failed",
                    str(error),
                )
                continue
                
            registry_result = self.action_registry.validate(
                action.name,
                resolved_parameters,
            )

            if not registry_result.is_valid:
                errors.extend(registry_result.errors)
                action_status[action.action_id] = False

                update_progress(
                    action.action_id,
                    action.name,
                    "failed",
                    "; ".join(registry_result.errors),
                )
                continue
            
            validated_action = replace(
                action,
                parameters=registry_result.validated_parameters,
            )

            safety_request = self.safety_request_builder.build(
                validated_action
            )
            safety_result = self.safety_engine.evaluate(safety_request)
            safety_results.append(safety_result)

            decision = safety_result.decision.value

            if decision == "confirm":
                if self.confirmation_store is None:
                    raise ValueError(
                        "Confirmation Store is required for pending actions."
                    )

                if user is None or not user.is_authenticated:
                    raise ValueError(
                        "An authenticated user is required for confirmation."
                    )

                confirmation = PendingActionConfirmation(
                    confirmation_id=token_urlsafe(32),
                    action_name=action.name,
                    parameters=registry_result.validated_parameters,
                    reason=safety_result.reason,
                )

                self.confirmation_store.create_pending(
                    user=user,
                    confirmation=confirmation,
                )
                pending_confirmations.append(confirmation)
                action_status[action.action_id] = False

                update_progress(
                    action.action_id,
                    action.name,
                    "awaiting_confirmation",
                    safety_result.reason,
                )

                for remaining_action in action_plan.actions[action_index + 1:]:
                    action_status[remaining_action.action_id] = False

                    update_progress(
                        remaining_action.action_id,
                        remaining_action.name,
                        "pending",
                        "waiting for the preceding action.",
                    )

                    update_progress(
                        remaining_action.action_id,
                        remaining_action.name,
                        "skipped",
                        "Execution paused while awaiting user confirmation.",
                    )
                break

            if decision != "allow":
                action_status[action.action_id] = False

                update_progress(
                    action.action_id,
                    action.name,
                    "denied",
                    safety_result.reason,
                )
                continue

            android_request = AndroidActionRequest(
                action_name=action.name,
                parameters=registry_result.validated_parameters,
            )

            result = self.android_action_engine.execute(android_request)
            action_results.append(result)
            action_status[action.action_id] = result.success

            verification = self.action_completion_verifier.verify(
                action_id=action.action_id,
                result=result,
            )
            action_verifications.append(verification)

            if result.success and isinstance(result.data, dict):
                action_outputs[action.action_id] = dict(result.data)

            update_progress(
                action.action_id,
                action.name,
                "success" if result.success else "failed",
                result.message,
            )

        if errors:
            action_plan = replace(
                action_plan,
                errors=action_plan.errors + tuple(errors),
            )

        return BrainPipelineResult(
            intent=intent,
            context=context,
            action_plan=action_plan,
            safety_results=safety_results,
            action_results=action_results,
            validation_result=tuple(validation_results),
            pending_confirmations=pending_confirmations,
            action_progress=action_progress,
            action_progress_history=action_progress_history,
            action_verifications=action_verifications,
        )

    def process(
        self,
        request: BrainRequest,
        *,
        user=None,
        person=None,
        conversation=None,
    ) -> BrainPipelineResult:
        """
        Process a request through the complete NIRA action pipeline.

        Request
        -> Context
        -> Intent Detection
        -> Intent Validation
        -> Action Plan
        -> Safety
        -> Android Execution
        """
        if not isinstance(request, BrainRequest):
            raise TypeError("request must be a BrainRequest.")

        if self.intent_engine is None:
            raise ValueError("Intent Engine is not configured.")

        if self.context_engine is None:
            raise ValueError("Context Engine is not configured.")

        if person is None and conversation is None:
            context = self.context_engine.build(request)
        else:
            context = self.context_engine.build(
                request,
                person=person,
                conversation=conversation,
            )
        if self._is_multi_action_request(request):
            return self._process_multiple_actions(
                request=request,
                context=context,
                user=user,
                person=person,
                conversation=conversation,
            )

        validation_result = (
            self.intent_engine.detect_with_validation(
                request,
                context=context,
            )
        )

        intent = validation_result.intent

        # Stop invalid intents before planning or execution.
        if not validation_result.is_valid:
            return BrainPipelineResult(
                intent=intent,
                context=context,
                action_plan=None,
                safety_results=[],
                action_results=[],
                validation_result=validation_result,
            )

        if self.action_planner is None:
            raise ValueError("Action Planner is not configured.")

        if self.safety_engine is None:
            raise ValueError("Safety Engine is not configured.")

        if self.android_action_engine is None:
            raise ValueError(
                "Android Action Engine is not configured."
            )

        if person is None:
            recipient = intent.parameters.get("recipient")
            context_user = getattr(
                self.context_engine.builder,
                "user",
                None,
            )

            if (
                recipient
                and self.person_identity_resolver is not None
                and isinstance(context_user, models.Model)
            ):
                person = self.person_identity_resolver.resolve(
                    user=context_user,
                    name=recipient,
                )

                if person is not None:
                    context = self.context_engine.build(
                        request,
                        person=person,
                        conversation=conversation,
                    )
        clarification_method = getattr(
            type(self.action_planner),
            "plan_with_clarification",
            None,
        )

        if callable(clarification_method):
            action_plan = self.action_planner.plan_with_clarification(intent)
        else:
            action_plan = self.action_planner.plan(intent)

        if action_plan.requires_clarification:
            return BrainPipelineResult(
                intent=intent,
                context=context,
                action_plan=action_plan,
                safety_results=[],
                action_results=[],
                validation_result=validation_result,
            )

        safety_results = []
        action_results = []
        registry_errors = []
        pending_confirmations = []
        action_verifications = []

        for action_index, action in enumerate(action_plan.actions):
            registry_result = self.action_registry.validate(
                action.name,
                action.parameters,
            )

            if not registry_result.is_valid:
                registry_errors.extend(registry_result.errors)
                continue

            validated_action = replace(
                action,
                parameters=registry_result.validated_parameters,
            )

            safety_request = self.safety_request_builder.build(validated_action)

            safety_result = self.safety_engine.evaluate(
                safety_request
            )

            safety_results.append(safety_result)

            decision = safety_result.decision.value

            if decision == "confirm":
                if self.confirmation_store is None:
                    raise ValueError("Confirmation Store is required for pending actions.")

                if user is None or not user.is_authenticated:
                    raise ValueError(
                        "An authenticated user is required for action confirmation."
                    )

            if decision == "confirm":
                if self.confirmation_store is None:
                    raise ValueError(
                        "Confirmation Store is required for pending actions."
                    )

                if user is None or not user.is_authenticated:
                    raise ValueError(
                        "An authenticated user is required for action confirmation."
                    )

                pending_confirmation = PendingActionConfirmation(
                    confirmation_id=token_urlsafe(32),
                    action_name=action.name,
                    parameters=registry_result.validated_parameters,
                    reason=safety_result.reason,
                )

                self.confirmation_store.create_pending(
                    user=user,
                    confirmation=pending_confirmation,
                )

                pending_confirmations.append(pending_confirmation)
                break

            if decision != "allow":
                continue

            android_request = AndroidActionRequest(
                action_name=action.name,
                parameters=registry_result.validated_parameters,
            )

            action_result = self.android_action_engine.execute(android_request)

            action_results.append(action_result)

            verification = self.action_completion_verifier.verify(
                action_id=action.action_id or f"action_{action_index + 1}",
                result=action_result,
            )
            action_verifications.append(verification)

        if registry_errors:
            action_plan = replace(
                action_plan,
                errors=action_plan.errors + tuple(registry_errors),
            )    

        return BrainPipelineResult(
            intent=intent,
            context=context,
            action_plan=action_plan,
            safety_results=safety_results,
            action_results=action_results,
            validation_result=validation_result,
            pending_confirmations=pending_confirmations,
            action_verifications=action_verifications,
        )
