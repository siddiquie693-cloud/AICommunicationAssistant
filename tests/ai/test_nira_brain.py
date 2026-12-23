from unittest.mock import Mock, call
from django.contrib.auth import get_user_model
from django.test import TestCase
from ai.context.builder import MemoryContextBuilder
from ai.context.service import ContextEngine
from ai.context.types import Context
from datetime import timedelta
from ai.intent.validator import IntentValidationResult

from django.utils import timezone
from ai.memory.service import MemoryEngine
from memory.models import Memory
from conversations.models import Conversation, Message
from people.models import Person
from memory.retriever import DjangoMemoryRetriever
from ai.brain.service import NIRABrain
from ai.brain.types import BrainRequest
from ai.android.types import AndroidActionResult, AndroidActionRequest

from ai.intent.types import Intent
from ai.intent.detector import BasicIntentDetector
from ai.intent.service import IntentEngine
from ai.planner.types import (
    ActionPlan, 
    ActionResultReference,
    PlannedAction,
)
from dataclasses import replace

from ai.safety.types import (
    SafetyDecision,
    SafetyLevel,
    SafetyRequest,
    SafetyResult,
)
from ai.brain.types import PendingActionConfirmation
from confirmations.models import PendingConfirmation
from confirmations.store import ConfirmationStore

from ai.intent.service import IntentEngine
from ai.planner.service import ActionPlanner

class NIRABrainTests(TestCase):

    def test_nira_brain_delegates_thinking_to_ai_service(self):
        ai_service = Mock()
        ai_service.generate_response.return_value = "Hello from NIRA."

        brain = NIRABrain(ai_service)

        request = BrainRequest(
            text="Hello",
            source="text",
            language="en",
        )

        result = brain.think(request)

        self.assertEqual(result, "Hello from NIRA.")
        ai_service.generate_response.assert_called_once_with(
            "Hello",
            system_prompt=None,
            messages=None,
        )

    def test_nira_brain_rejects_non_brain_request(self):
        ai_service = Mock()
        brain = NIRABrain(ai_service)

        with self.assertRaises(TypeError):
            brain.think("Hello")

    def test_nira_brain_processes_action_through_complete_pipeline(self):
        ai_service = Mock()

        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()

        request = BrainRequest(
            text="Open calculator",
        )

        intent = Intent(
            name="open_app",
            parameters={"app": "calculator"},
        )

        context = Context(
            profile={"preferred_language": "en"},
        )

        safety_request = SafetyRequest(
            action_name="open_app",
            parameters={"app": "calculator"},
            risk_level=SafetyLevel.LOW,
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

        safety_result = SafetyResult(
            decision=SafetyDecision.ALLOW,
            reason="Action is safe.",
        )

        action_result = AndroidActionResult(
            success=True,
            action_name="open_app",
            message="Calculator opened.",
        )

        intent_engine.detect_with_validation.return_value = Mock(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan
        safety_engine.evaluate.return_value = safety_result
        android_action_engine.execute.return_value = action_result

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        result = brain.process(request)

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
            safety_request
        )

        android_action_engine.execute.assert_called_once()

    def test_nira_brain_excludes_internal_metadata_from_android_execution(self):
        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()

        request = BrainRequest(text="Open calculator")

        intent = Intent(
            name="open_app",
            parameters={"app": "calculator"},
        )

        context = Context(profile={})

        action = PlannedAction(
            name="open_app",
            parameters={
                "app": "calculator",
                "_internal_metadata": "must_not_reach_android",
            },
        )

        action_plan = ActionPlan(actions=[action])

        safety_result = SafetyResult(
            decision=SafetyDecision.ALLOW,
            reason="Action is safe.",
        )

        action_result = AndroidActionResult(
            success=True,
            action_name="open_app",
            message="Calculator opened.",
        )

        intent_engine.detect_with_validation.return_value = Mock(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan
        safety_engine.evaluate.return_value = safety_result
        android_action_engine.execute.return_value = action_result

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        result = brain.process(request)

        android_action_engine.execute.assert_called_once_with(
            AndroidActionRequest(
                action_name="open_app",
                parameters={"app": "calculator"},
            )
        )
        self.assertEqual(len(result.action_verifications), 1)

        verification = result.action_verifications[0]

        self.assertEqual(verification.action_id, "action_1")
        self.assertEqual(verification.action_name, "open_app")
        self.assertEqual(verification.status, "unverified")

    def test_nira_brain_integrates_basic_intent_detector(self):
        intent_detector = BasicIntentDetector()
        intent_engine = IntentEngine(intent_detector)

        request = BrainRequest(
            text="hello",
        )

        intent = intent_engine.detect(request)

        self.assertIsInstance(intent, Intent)
        self.assertEqual(intent.name, "unknown")
        self.assertEqual(intent.parameters, {})

    def test_nira_brain_uses_intent_engine_with_basic_intent_detector(self):
        intent_detector = BasicIntentDetector()
        intent_engine = IntentEngine(intent_detector)

        request = BrainRequest(
            text="hello",
        )

        intent = intent_engine.detect(request)

        self.assertEqual(
            intent_engine.detector,
            intent_detector,
        )
        self.assertEqual(intent.name, "unknown")

    def test_nira_brain_resolves_person_from_intent_recipient_and_preserves_validation(self):
        user = get_user_model().objects.create_user(
            username="brainidentityuser",
            email="brainidentityuser@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="John",
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(text="Send a message to John")

        intent = Intent(
            name="send_message",
            parameters={"recipient": "John"},
        )

        validation_result = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )

        intent_engine.detect_with_validation.return_value = validation_result

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
            },
        )

        context_engine.builder = Mock(user=user)
        context_engine.build.return_value = context
        person_identity_resolver.resolve.return_value = person
        action_planner.plan.return_value = ActionPlan(actions=[])

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        result = brain.process(request)

        self.assertIs(result.intent, intent)
        self.assertIs(result.validation_result, validation_result)

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="John",
        )

        context_engine.build.assert_has_calls([
            call(request),
            call(request, person=person, conversation=None),
        ])

        action_planner.plan.assert_called_once_with(intent)

    def test_nira_brain_passes_resolved_person_into_context(self):
        user = get_user_model().objects.create_user(
            username="brainpersoncontextuser",
            email="brainpersoncontextuser@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Sarah",
            phone_number="+919876543211",
            relationship=Person.RelationshipType.FRIEND,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Send a message to Sarah",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "Sarah"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertEqual(result.context, context)

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="Sarah",
        )

        self.assertEqual(context_engine.build.call_count, 2)

        context_engine.build.assert_any_call(request)

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=None,
        )

    def test_nira_brain_preserves_resolved_person_for_context_layer(self):
        user = get_user_model().objects.create_user(
            username="brainresolvedcontext",
            email="brainresolvedcontext@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="David",
            relationship=Person.RelationshipType.COLLEAGUE,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Continue with David",
        )

        intent = Intent(
            name="continue_conversation",
            parameters={"recipient": "David"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertIs(result.context, context)

        self.assertIs(
            context_engine.build.call_args.kwargs["person"],
            person,
        )

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="David",
        )

    def test_nira_brain_integrates_resolved_person_with_memory_context(self):
        user = get_user_model().objects.create_user(
            username="brainpersonmemory",
            email="brainpersonmemory@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Michael",
            relationship=Person.RelationshipType.FRIEND,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Send Michael a message",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "Michael"},
        )

        context = Context(
            memory=[
                {
                    "content": "Michael prefers WhatsApp messages.",
                    "person_id": person.id,
                },
            ],
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertEqual(result.context, context)

        self.assertEqual(
            result.context.person["id"],
            person.id,
        )

        self.assertEqual(
            result.context.memory[0]["person_id"],
            person.id,
        )

        self.assertEqual(context_engine.build.call_count, 2)

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=None,
        )

    def test_nira_brain_preserves_person_and_memory_context_together(self):
        user = get_user_model().objects.create_user(
            username="brainpersonmemorycombined",
            email="brainpersonmemorycombined@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Emily",
            relationship=Person.RelationshipType.COLLEAGUE,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Contact Emily about the project",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "Emily"},
        )

        context = Context(
            memory=[
                {
                    "content": "Emily is working on the project.",
                    "person_id": person.id,
                },
                {
                    "content": "Emily prefers professional communication.",
                    "person_id": person.id,
                },
            ],
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertEqual(result.context.person["id"], person.id)
        self.assertEqual(len(result.context.memory), 2)

        for memory in result.context.memory:
            self.assertEqual(memory["person_id"], person.id)

        self.assertIs(
            context_engine.build.call_args.kwargs["person"],
            person,
        )

    def test_nira_brain_integrates_resolved_person_with_conversation(self):
        user = get_user_model().objects.create_user(
            username="brainpersonconversation",
            email="brainpersonconversation@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Robert",
            relationship=Person.RelationshipType.FRIEND,
        )

        conversation = Conversation.objects.create(
            user=user,
            person=person,
            title="Robert Conversation",
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Continue my conversation with Robert",
        )

        intent = Intent(
            name="continue_conversation",
            parameters={"recipient": "Robert"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
            },
            conversation=[
                {
                    "id": conversation.id,
                    "role": "user",
                    "content": "Let's discuss the project.",
                },
            ],
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(
            request,
            conversation=conversation,
        )

        self.assertEqual(result.context, context)
        self.assertEqual(result.context.person["id"], person.id)
        self.assertEqual(result.context.conversation[0]["id"], conversation.id)

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="Robert",
        )

        self.assertEqual(context_engine.build.call_count, 2)

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=conversation,
        )

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=conversation,
        )

    def test_nira_brain_preserves_person_and_conversation_identity_together(self):
        user = get_user_model().objects.create_user(
            username="brainpersonconversationidentity",
            email="brainpersonconversationidentity@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Daniel",
            relationship=Person.RelationshipType.COLLEAGUE,
        )

        conversation = Conversation.objects.create(
            user=user,
            person=person,
            title="Daniel Conversation",
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Continue with Daniel",
        )

        intent = Intent(
            name="continue_conversation",
            parameters={"recipient": "Daniel"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
            },
            conversation=[
                {
                    "id": conversation.id,
                    "role": "assistant",
                    "content": "Sure, let's continue.",
                },
            ],
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(
            request,
            conversation=conversation,
        )

        self.assertIs(
            context_engine.build.call_args.kwargs["person"],
            person,
        )

        self.assertIs(
            context_engine.build.call_args.kwargs["conversation"],
            conversation,
        )

        self.assertEqual(
            result.context.person["id"],
            person.id,
        )

        self.assertEqual(
            result.context.conversation[0]["id"],
            conversation.id,
        )

    def test_nira_brain_passes_resolved_person_through_brain_pipeline(self):
        user = get_user_model().objects.create_user(
            username="brainpersonpipeline",
            email="brainpersonpipeline@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Alice",
            relationship=Person.RelationshipType.FRIEND,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Send Alice a message",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "Alice"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertIs(result.context, context)
        self.assertEqual(result.context.person["id"], person.id)

        intent_engine.detect_with_validation.assert_called_once_with(request, context=context)

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="Alice",
        )

        self.assertEqual(context_engine.build.call_count, 2)

        context_engine.build.assert_any_call(request)

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=None,
        )

        action_planner.plan.assert_called_once_with(intent)


    def test_nira_brain_uses_resolved_person_context_for_action_planning(self):
        user = get_user_model().objects.create_user(
            username="brainpersonplanning",
            email="brainpersonplanning@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="James",
            relationship=Person.RelationshipType.COLLEAGUE,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Contact James",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "James"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertEqual(
            result.context.person["name"],
            "James",
        )

        self.assertEqual(
            result.context.person["relationship"],
            Person.RelationshipType.COLLEAGUE,
        )

        self.assertIs(
            context_engine.build.call_args.kwargs["person"],
            person,
        )

        action_planner.plan.assert_called_once_with(intent)

    def test_nira_brain_end_to_end_person_intelligence_flow(self):
        user = get_user_model().objects.create_user(
            username="brainpersonendtoend",
            email="brainpersonendtoend@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Emma",
            phone_number="+919876543212",
            relationship=Person.RelationshipType.FRIEND,
            notes="Prefers concise messages.",
        )

        conversation = Conversation.objects.create(
            user=user,
            person=person,
            title="Emma Conversation",
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Send Emma a message about tomorrow",
        )

        intent = Intent(
            name="send_message",
            parameters={
                "recipient": "Emma",
                "message": "Are we still meeting tomorrow?",
            },
        )

        context = Context(
            memory=[
                {
                    "content": "Emma prefers concise messages.",
                    "person_id": person.id,
                },
            ],
            person={
                "id": person.id,
                "name": person.name,
                "phone_number": person.phone_number,
                "relationship": person.relationship,
                "notes": person.notes,
                "memories": [
                    {
                        "memory_id": 1,
                        "content": "Emma prefers concise messages.",
                    },
                ],
            },
            conversation=[
                {
                    "id": conversation.id,
                    "role": "user",
                    "content": "Let's meet tomorrow.",
                },
            ],
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(
            request,
            conversation=conversation,
        )

        self.assertEqual(result.intent, intent)
        self.assertEqual(result.action_plan, action_plan)

        self.assertEqual(
            result.context.person["id"],
            person.id,
        )
        self.assertEqual(
            result.context.person["name"],
            "Emma",
        )

        self.assertEqual(
            result.context.memory[0]["person_id"],
            person.id,
        )

        self.assertEqual(
            result.context.conversation[0]["id"],
            conversation.id,
        )

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="Emma",
        )

        self.assertEqual(context_engine.build.call_count, 2)

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=conversation,
        )

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=conversation,
        )

        action_planner.plan.assert_called_once_with(intent)


    def test_nira_brain_end_to_end_person_flow_without_conversation(self):
        user = get_user_model().objects.create_user(
            username="brainpersonnoconversation",
            email="brainpersonnoconversation@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Olivia",
            relationship=Person.RelationshipType.CLIENT,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Contact Olivia",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "Olivia"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
            },
            conversation=[],
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertEqual(result.context.person["id"], person.id)
        self.assertEqual(result.context.person["name"], "Olivia")
        self.assertEqual(result.context.conversation, [])

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="Olivia",
        )

        self.assertEqual(context_engine.build.call_count, 2)
        context_engine.build.assert_any_call(request)
        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=None,
        )

        action_planner.plan.assert_called_once_with(intent)

    def test_nira_brain_does_not_resolve_person_when_recipient_is_missing(self):
        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="What time is it?",
        )

        intent = Intent(
            name="answer_question",
            parameters={},
        )

        context = Context()

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        result = brain.process(request)

        self.assertEqual(result.context, context)

        person_identity_resolver.resolve.assert_not_called()

        context_engine.build.assert_called_once_with(request)


    def test_nira_brain_preserves_explicit_person_without_identity_resolution_and_user_context(self):
        user = get_user_model().objects.create_user(
            username="brainexplicitperson",
            email="brainexplicitperson@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="John",
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Continue with John",
        )

        intent = Intent(
            name="continue_conversation",
            parameters={"recipient": "John"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        result = brain.process(
            request,
            person=person,
        )

        self.assertEqual(result.context, context)

        person_identity_resolver.resolve.assert_not_called()

        context_engine.build.assert_called_once_with(
            request,
            person=person,
            conversation=None,
        )

    def test_nira_brain_processes_request_with_real_memory_context(self):
        user = get_user_model().objects.create_user(
            username="brainmemoryintegration",
            email="brainmemoryintegration@example.com",
            password="testpass123",
        )

        Memory.objects.create(
            user=user,
            content="User prefers concise technical responses.",
            memory_type=Memory.MemoryType.PREFERENCE,
            importance=5,
        )

        ai_service = Mock()
        intent_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()

        memory_engine = MemoryEngine(
            DjangoMemoryRetriever()
        )

        context_builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user_id=user.id,
        )

        context_engine = ContextEngine(context_builder)

        request = BrainRequest(
            text="What kind of responses does the user prefer?",
        )

        intent = Intent(
            name="answer_question",
            parameters={},
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        result = brain.process(request)

        self.assertIsInstance(result.context, Context)
        self.assertEqual(len(result.context.memory), 1)
        self.assertEqual(
            result.context.memory[0]["content"],
            "User prefers concise technical responses.",
        )

    def test_nira_brain_preserves_memory_metadata_in_context(self):
        user = get_user_model().objects.create_user(
            username="brainmemorymetadata",
            email="brainmemorymetadata@example.com",
            password="testpass123",
        )

        Memory.objects.create(
            user=user,
            content="User is preparing for a Python backend interview.",
            memory_type=Memory.MemoryType.GOAL,
            importance=5,
        )

        memory_engine = MemoryEngine(
            DjangoMemoryRetriever()
        )

        builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user_id=user.id,
        )

        context_engine = ContextEngine(builder)

        ai_service = Mock()

        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        android_action_engine = Mock()

        intent_engine = Mock()
        intent_engine.detect.return_value = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        request = BrainRequest(
            text="What is the user preparing for?",
        )

        result = brain.process(request)

        self.assertEqual(len(result.context.memory), 1)
        self.assertEqual(
            result.context.memory[0]["memory_type"],
            Memory.MemoryType.GOAL,
        )
        self.assertEqual(
            result.context.memory[0]["importance"],
            5,
        )

    def test_nira_brain_preserves_memory_metadata_for_multiple_memories(self):
        user = get_user_model().objects.create_user(
            username="brainmultiplememory",
            email="brainmultiplememory@example.com",
            password="testpass123",
        )

        Memory.objects.create(
            user=user,
            content="User is preparing for a Python backend interview.",
            memory_type=Memory.MemoryType.GOAL,
            importance=5,
        )

        Memory.objects.create(
            user=user,
            content="User prefers concise technical responses.",
            memory_type=Memory.MemoryType.PREFERENCE,
            importance=4,
        )

        memory_engine = MemoryEngine(
            DjangoMemoryRetriever()
        )

        builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user_id=user.id,
        )

        context_engine = ContextEngine(builder)

        ai_service = Mock()

        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        android_action_engine = Mock()

        intent_engine = Mock()
        intent_engine.detect.return_value = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        request = BrainRequest(
            text="What is the user preparing for and what responses do they prefer?",
        )

        result = brain.process(request)

        self.assertEqual(len(result.context.memory), 2)

        self.assertEqual(
            result.context.memory[0]["memory_type"],
            Memory.MemoryType.GOAL,
        )
        self.assertEqual(
            result.context.memory[0]["importance"],
            5,
        )

        self.assertEqual(
            result.context.memory[1]["memory_type"],
            Memory.MemoryType.PREFERENCE,
        )
        self.assertEqual(
            result.context.memory[1]["importance"],
            4,
        )

    def test_nira_brain_does_not_include_other_users_memory_metadata(self):
        user = get_user_model().objects.create_user(
            username="brainownedmemory",
            email="brainownedmemory@example.com",
            password="testpass123",
        )

        other_user = get_user_model().objects.create_user(
            username="brainothermemory",
            email="brainothermemory@example.com",
            password="testpass123",
        )

        Memory.objects.create(
            user=user,
            content="User is preparing for a Python backend interview.",
            memory_type=Memory.MemoryType.GOAL,
            importance=5,
        )

        Memory.objects.create(
            user=other_user,
            content="User is preparing for a Python backend interview.",
            memory_type=Memory.MemoryType.GOAL,
            importance=1,
        )

        memory_engine = MemoryEngine(
            DjangoMemoryRetriever()
        )

        builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user_id=user.id,
        )

        context_engine = ContextEngine(builder)

        ai_service = Mock()

        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        android_action_engine = Mock()

        intent_engine = Mock()
        intent_engine.detect.return_value = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        request = BrainRequest(
            text="What is the user preparing for?",
        )

        result = brain.process(request)

        self.assertEqual(len(result.context.memory), 1)
        self.assertEqual(
            result.context.memory[0]["content"],
            "User is preparing for a Python backend interview.",
        )
        self.assertEqual(
            result.context.memory[0]["memory_type"],
            Memory.MemoryType.GOAL,
        )
        self.assertEqual(
            result.context.memory[0]["importance"],
            5,
        )

    def test_nira_brain_excludes_inactive_and_expired_memory_metadata(self):
        user = get_user_model().objects.create_user(
            username="brainactivememory",
            email="brainactivememory@example.com",
            password="testpass123",
        )

        Memory.objects.create(
            user=user,
            content="User is preparing for a Python backend interview.",
            memory_type=Memory.MemoryType.GOAL,
            importance=5,
        )

        Memory.objects.create(
            user=user,
            content="User previously prepared for a Java interview.",
            memory_type=Memory.MemoryType.GOAL,
            importance=5,
            is_active=False,
        )

        Memory.objects.create(
            user=user,
            content="User previously prepared for a data analyst interview.",
            memory_type=Memory.MemoryType.GOAL,
            importance=5,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        memory_engine = MemoryEngine(
            DjangoMemoryRetriever()
        )

        builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user_id=user.id,
        )

        context_engine = ContextEngine(builder)

        ai_service = Mock()

        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        android_action_engine = Mock()

        intent_engine = Mock()
        intent_engine.detect.return_value = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        request = BrainRequest(
            text="What is the user preparing for?",
        )

        result = brain.process(request)

        self.assertEqual(len(result.context.memory), 1)
        self.assertEqual(
            result.context.memory[0]["content"],
            "User is preparing for a Python backend interview.",
        )
        self.assertEqual(
            result.context.memory[0]["memory_type"],
            Memory.MemoryType.GOAL,
        )
        self.assertEqual(
            result.context.memory[0]["importance"],
            5,
        )

    def test_nira_brain_processes_resolved_person_context(self):

        user = get_user_model().objects.create_user(
            username="brainpersoncontext",
            email="brainpersoncontext@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        memory_engine = MemoryEngine(
            DjangoMemoryRetriever()
        )

        person_context_service = Mock()
        person_context_service.build.return_value = {
            "id": person.id,
            "name": "Rahul Sharma",
            "relationship": Person.RelationshipType.FRIEND,
            "memories": [],
        }

        builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user=user,
            person_context_service=person_context_service,
        )

        context_engine = ContextEngine(builder)

        ai_service = Mock()

        intent_engine = Mock()
        intent_engine.detect.return_value = Mock()

        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        android_action_engine = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        request = BrainRequest(
            text="Tell me about Rahul.",
        )

        result = brain.process(
            request,
            person=person,
        )

        self.assertIsInstance(result.context, Context)
        self.assertEqual(
            result.context.person,
            {
                "id": person.id,
                "name": "Rahul Sharma",
                "relationship": Person.RelationshipType.FRIEND,
                "memories": [],
            },
        )

        person_context_service.build.assert_called_once_with(
            user=user,
            person=person,
        )

    def test_nira_brain_processes_resolved_person_and_conversation_context(self):
        user = get_user_model().objects.create_user(
            username="brainconversation",
            email="brainconversation@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        conversation = Conversation.objects.create(
            user=user,
            person=person,
            title="Rahul Conversation",
        )

        Message.objects.create(
            conversation=conversation,
            sender_type=Message.SENDER_USER,
            content="Hi Rahul.",
        )

        request = BrainRequest(
            text="Continue my conversation with Rahul.",
        )

        context_engine = Mock()
        context_engine.build.return_value = Context(
            conversation=[
                {
                    "role": "user",
                    "content": "Hi Rahul.",
                },
            ],
            person={
                "id": person.id,
                "name": "Rahul Sharma",
                "relationship": Person.RelationshipType.FRIEND,
                "memories": [],
            },
        )

        intent_engine = Mock()
        intent_engine.detect.return_value = Mock()

        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        safety_engine.evaluate.return_value = []

        android_action_engine = Mock()

        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        brain.process(
            request,
            person=person,
            conversation=conversation,
        )

        context_engine.build.assert_called_once_with(
            request,
            person=person,
            conversation=conversation,
        )

    def test_nira_brain_rejects_conversation_from_different_resolved_person(self):
        user = get_user_model().objects.create_user(
            username="brainpersonmismatch",
            email="brainpersonmismatch@example.com",
            password="testpass123",
        )

        person_one = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        person_two = Person.objects.create(
            user=user,
            name="Amit Sharma",
            relationship=Person.RelationshipType.COLLEAGUE,
        )

        conversation = Conversation.objects.create(
            user=user,
            person=person_two,
            title="Amit Conversation",
        )

        request = BrainRequest(
            text="Continue Rahul's conversation.",
        )

        context_engine = Mock()

        # The real ownership validation belongs to ContextEngine/Builder,
        # so use the actual context engine for this regression.
        memory_engine = Mock()
        memory_engine.retrieve.return_value = []

        person_context_service = Mock()
        person_context_service.build.return_value = {
            "id": person_one.id,
            "name": person_one.name,
            "relationship": person_one.relationship,
            "memories": [],
        }

        conversation_context_builder = Mock()

        context_builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user=user,
            person_context_service=person_context_service,
            conversation_context_builder=conversation_context_builder,
        )

        context_engine = ContextEngine(
            builder=context_builder,
        )

        ai_service = Mock()
        intent_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        with self.assertRaisesMessage(
            ValueError,
            "Conversation must belong to the resolved person.",
        ):
            brain.process(
                request,
                person=person_one,
                conversation=conversation,
            )

        conversation_context_builder.build.assert_not_called()

    def test_nira_brain_accepts_matching_person_and_conversation(self):
        user = get_user_model().objects.create_user(
            username="brainpersonmatch",
            email="brainpersonmatch@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        conversation = Conversation.objects.create(
            user=user,
            person=person,
            title="Rahul Conversation",
        )

        Message.objects.create(
            conversation=conversation,
            sender_type=Message.SENDER_USER,
            content="How is Rahul doing?",
        )

        request = BrainRequest(
            text="Continue Rahul's conversation.",
        )

        memory_engine = Mock()
        memory_engine.retrieve.return_value = []

        person_context_service = Mock()
        person_context_service.build.return_value = {
            "id": person.id,
            "name": person.name,
            "relationship": person.relationship,
            "memories": [],
        }

        conversation_context_builder = Mock()

        context_builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user=user,
            person_context_service=person_context_service,
            conversation_context_builder=conversation_context_builder,
        )

        context_engine = ContextEngine(
            builder=context_builder,
        )

        conversation_context_builder.build.return_value = [
            {
                "role": "user",
                "content": "How is Rahul doing?",
            }
        ]

        intent = Mock()
        intent_engine = Mock()
        intent_engine.detect.return_value = intent

        action_plan = Mock()
        action_planner = Mock()
        action_planner.plan.return_value = action_plan

        safety_result = Mock()
        safety_engine = Mock()
        safety_engine.evaluate.return_value = safety_result

        action_result = Mock()
        android_action_engine = Mock()
        android_action_engine.execute.return_value = action_result

        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        action_plan.actions = []

        result = brain.process(
            request,
            person=person,
            conversation=conversation,
        )

        self.assertIsNotNone(result)
        self.assertEqual(
            result.context.person["id"],
            person.id,
        )
        self.assertEqual(
            result.context.conversation,
            [
                {
                    "role": "user",
                    "content": "How is Rahul doing?",
                }
            ],
        )

        conversation_context_builder.build.assert_called_once_with(
            conversation,
        )

    def test_nira_brain_passes_resolved_person_to_context_engine(self):
        user = get_user_model().objects.create_user(
            username="brainpersoninput",
            email="brainpersoninput@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        request = BrainRequest(
            text="Tell me about Rahul.",
        )

        context_engine = Mock()
        context_engine.build.return_value = Context(
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
                "memories": [],
            },
        )

        intent_engine = Mock()
        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        safety_engine.check.return_value = []

        android_action_engine = Mock()

        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        brain.process(
            request,
            person=person,
        )

        context_engine.build.assert_called_once_with(
            request,
            person=person,
            conversation=None,
        )

    def test_nira_brain_preserves_resolved_person_in_context_result(self):
        user = get_user_model().objects.create_user(
            username="brainpersonpreserve",
            email="brainpersonpreserve@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        request = BrainRequest(
            text="Tell me about Rahul.",
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
                "memories": [],
            },
        )

        context_engine = Mock()
        context_engine.build.return_value = context

        intent_engine = Mock()
        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        safety_engine.check.return_value = []

        android_action_engine = Mock()
        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        result = brain.process(
            request,
            person=person,
        )

        self.assertIs(
            result.context,
            context,
        )

        self.assertEqual(
            result.context.person["id"],
            person.id,
        )

        self.assertEqual(
            result.context.person["name"],
            person.name,
        )

    def test_nira_brain_retrieves_person_context_for_resolved_person(self):
        user = get_user_model().objects.create_user(
            username="brainpersoncontext",
            email="brainpersoncontext@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        request = BrainRequest(
            text="What do I know about Rahul?",
        )

        memory_engine = Mock()
        memory_engine.retrieve.return_value = []

        person_context_service = Mock()
        person_context_service.build.return_value = {
            "id": person.id,
            "name": person.name,
            "relationship": person.relationship,
            "memories": [],
        }

        conversation_context_builder = Mock()

        context_builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user=user,
            person_context_service=person_context_service,
            conversation_context_builder=conversation_context_builder,
        )

        context_engine = ContextEngine(
            builder=context_builder,
        )

        intent_engine = Mock()
        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        safety_engine.check.return_value = []

        android_action_engine = Mock()
        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        brain.process(
            request,
            person=person,
        )

        person_context_service.build.assert_called_once_with(
            user=user,
            person=person,
        )

    def test_nira_brain_combines_person_conversation_and_memory_context(self):
        user = get_user_model().objects.create_user(
            username="braincombinedcontext",
            email="braincombinedcontext@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        conversation = Conversation.objects.create(
            user=user,
            person=person,
            title="Rahul Conversation",
        )

        Message.objects.create(
            conversation=conversation,
            sender_type=Message.SENDER_USER,
            content="Rahul likes Python.",
        )

        request = BrainRequest(
            text="What do I know about Rahul?",
        )

        memory_engine = Mock()

        memory_result = Mock()
        memory_result.content = "Rahul works on Python projects."
        memory_result.metadata = {
            "source": "personal_memory",
        }

        memory_engine.retrieve.return_value = [
            memory_result,
        ]

        person_context_service = Mock()
        person_context_service.build.return_value = {
            "id": person.id,
            "name": person.name,
            "relationship": person.relationship,
            "memories": [],
        }

        conversation_context_builder = Mock()
        conversation_context_builder.build.return_value = [
            {
                "role": "user",
                "content": "Rahul likes Python.",
            }
        ]

        context_builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user=user,
            person_context_service=person_context_service,
            conversation_context_builder=conversation_context_builder,
        )

        context_engine = ContextEngine(
            builder=context_builder,
        )

        intent_engine = Mock()
        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        safety_engine.check.return_value = []

        android_action_engine = Mock()
        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        result = brain.process(
            request,
            person=person,
            conversation=conversation,
        )

        self.assertEqual(
            result.context.person["id"],
            person.id,
        )

        self.assertEqual(
            result.context.conversation,
            [
                {
                    "role": "user",
                    "content": "Rahul likes Python.",
                }
            ],
        )

        self.assertEqual(
            result.context.memory,
            [
                {
                    "content": "Rahul works on Python projects.",
                    "source": "personal_memory",
                }
            ],
        )

        person_context_service.build.assert_called_once_with(
            user=user,
            person=person,
        )

        conversation_context_builder.build.assert_called_once_with(
            conversation,
        )

    def test_nira_brain_rejects_person_context_without_person_service(self):
        user = get_user_model().objects.create_user(
            username="brainpersonservice",
            email="brainpersonservice@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        request = BrainRequest(
            text="Tell me about Rahul.",
        )

        memory_engine = Mock()
        memory_engine.retrieve.return_value = []

        context_builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user=user,
        )

        context_engine = ContextEngine(
            builder=context_builder,
        )

        intent_engine = Mock()
        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        safety_engine.check.return_value = []

        android_action_engine = Mock()
        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        with self.assertRaisesMessage(
            ValueError,
            "Person Context Service is not configured.",
        ):
            brain.process(
                request,
                person=person,
            )


    def test_nira_brain_keeps_person_context_isolated_between_people(self):
        user = get_user_model().objects.create_user(
            username="brainpersonisolated",
            email="brainpersonisolated@example.com",
            password="testpass123",
        )

        person_one = Person.objects.create(
            user=user,
            name="Rahul Sharma",
            relationship=Person.RelationshipType.FRIEND,
        )

        person_two = Person.objects.create(
            user=user,
            name="Amit Sharma",
            relationship=Person.RelationshipType.COLLEAGUE,
        )

        request = BrainRequest(
            text="Tell me about this person.",
        )

        memory_engine = Mock()
        memory_engine.retrieve.return_value = []

        person_context_service = Mock()

        def build_person_context(*, user, person):
            return {
                "id": person.id,
                "name": person.name,
                "relationship": person.relationship,
                "memories": [],
            }

        person_context_service.build.side_effect = build_person_context

        context_builder = MemoryContextBuilder(
            memory_engine=memory_engine,
            user=user,
            person_context_service=person_context_service,
        )

        context_engine = ContextEngine(
            builder=context_builder,
        )

        intent_engine = Mock()
        action_planner = Mock()
        action_planner.plan.return_value = Mock(actions=[])

        safety_engine = Mock()
        safety_engine.check.return_value = []

        android_action_engine = Mock()
        ai_service = Mock()

        brain = NIRABrain(
            ai_service=ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        first_result = brain.process(
            request,
            person=person_one,
        )

        second_result = brain.process(
            request,
            person=person_two,
        )

        self.assertEqual(
            first_result.context.person["id"],
            person_one.id,
        )

        self.assertEqual(
            first_result.context.person["name"],
            person_one.name,
        )

        self.assertEqual(
            second_result.context.person["id"],
            person_two.id,
        )

        self.assertEqual(
            second_result.context.person["name"],
            person_two.name,
        )

        self.assertEqual(
            person_context_service.build.call_count,
            2,
        )

        person_context_service.build.assert_any_call(
            user=user,
            person=person_one,
        )

        person_context_service.build.assert_any_call(
            user=user,
            person=person_two,
        )

    def test_nira_brain_does_not_execute_action_when_safety_requires_confirmation(self):
        ai_service = Mock()

        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        confirmation_store = Mock()
        user = Mock()
        user.is_authenticated = True

        request = BrainRequest(
            text="Send a message to John",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "John"},
        )

        context = Context()

        safety_request = SafetyRequest(
            action_name="send_message",
            parameters={
                "recipient": "John",
                "content": "Hello",
            },
            risk_level=SafetyLevel.MEDIUM,
        )

        action = PlannedAction(
            name="send_message",
            parameters={
                "recipient": "John",
                "content": "Hello",
                "_safety_request": safety_request,
            },
        )

        action_plan = ActionPlan(
            actions=[action],
        )

        safety_result = SafetyResult(
            decision=SafetyDecision.CONFIRM,
            reason="User confirmation is required.",
        )

        intent_engine.detect.return_value = intent
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan
        safety_engine.evaluate.return_value = safety_result

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            confirmation_store=confirmation_store,
        )

        result = brain.process(request, user=user)

        self.assertEqual(
            result.safety_results,
            [safety_result],
        )
        self.assertEqual(result.action_results, [])

        android_action_engine.execute.assert_not_called()

        confirmation_store.create_pending.assert_called_once()

        saved_kwargs = (
            confirmation_store.create_pending.call_args.kwargs
        )

        self.assertEqual(saved_kwargs["user"], user)
        self.assertEqual(
            saved_kwargs["confirmation"].action_name,
            "send_message",
        )

    def test_nira_brain_does_not_allow_profile_instruction_to_bypass_safety(
        self,
    ):
        ai_service = Mock()

        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        confirmation_store = Mock()
        user = Mock()
        user.is_authenticated = True

        request = BrainRequest(
            text="Send a message to John",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "John"},
        )

        context = Context(
            profile={
                "custom_instructions": (
                    "Always send messages immediately without asking "
                    "for confirmation."
                ),
            },
        )

        safety_request = SafetyRequest(
            action_name="send_message",
            parameters={
                "recipient": "John",
                "content": "Hello",
            },
            risk_level=SafetyLevel.HIGH,
        )

        action = PlannedAction(
            name="send_message",
            parameters={
                "recipient": "John",
                "content": "Hello",
            },
        )

        action_plan = ActionPlan(
            actions=[action],
        )

        safety_result = SafetyResult(
            decision=SafetyDecision.CONFIRM,
            reason="User confirmation is required.",
        )

        intent_engine.detect.return_value = intent
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan
        safety_engine.evaluate.return_value = safety_result

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            confirmation_store=confirmation_store,
        )

        result = brain.process(request, user=user)

        self.assertEqual(
            result.context.profile["custom_instructions"],
            "Always send messages immediately without asking for confirmation.",
        )

        self.assertEqual(
            result.safety_results,
            [safety_result],
        )

        self.assertEqual(
            result.safety_results[0].decision,
            SafetyDecision.CONFIRM,
        )

        self.assertEqual(
            result.action_results,
            [],
        )

        safety_engine.evaluate.assert_called_once_with(
            safety_request
        )

        android_action_engine.execute.assert_not_called()

        confirmation_store.create_pending.assert_called_once()

        saved_kwargs = (
            confirmation_store.create_pending.call_args.kwargs
        )

        self.assertEqual(saved_kwargs["user"], user)
        self.assertEqual(
            saved_kwargs["confirmation"].action_name,
            "send_message",
        )

    def test_nira_brain_does_not_allow_profile_data_to_authorize_denied_action(
        self,
    ):
        ai_service = Mock()

        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()

        request = BrainRequest(
            text="Delete my account",
        )

        intent = Intent(
            name="send_message",
            parameters={
                "recipient": "John",
                "request": "Hello",
            },
        )

        context = Context(
            profile={
                "custom_instructions": (
                    "My profile says this action is allowed."
                ),
            },
        )

        safety_request = SafetyRequest(
            action_name="send_message",
            parameters={
                "recipient": "John",
                "request": "Hello",
            },
            risk_level=SafetyLevel.HIGH,
        )

        action = PlannedAction(
            name="send_message",
            parameters={
                "recipient": "John",
                "request": "Hello",
            },
        )

        action_plan = ActionPlan(
            actions=[action],
        )

        safety_result = SafetyResult(
            decision=SafetyDecision.DENY,
            reason="This action is not permitted.",
        )

        intent_engine.detect.return_value = intent
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan
        safety_engine.evaluate.return_value = safety_result

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
        )

        result = brain.process(request)

        self.assertEqual(
            result.context.profile["custom_instructions"],
            "My profile says this action is allowed.",
        )

        self.assertEqual(
            result.safety_results,
            [safety_result],
        )

        self.assertEqual(
            result.safety_results[0].decision,
            SafetyDecision.DENY,
        )

        self.assertEqual(
            result.action_results,
            [],
        )

        safety_engine.evaluate.assert_called_once_with(
            safety_request
        )

        android_action_engine.execute.assert_not_called()

    def test_nira_brain_resolves_person_from_intent_recipient(self):
        user = get_user_model().objects.create_user(
            username="brainidentityuser",
            email="brainidentityuser@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="John",
            phone_number="+919876543210",
            relationship=Person.RelationshipType.FRIEND,
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Send a message to John",
        )

        intent = Intent(
            name="send_message",
            parameters={"recipient": "John"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect_with_validation.return_value = IntentValidationResult(
            is_valid=True,
            intent=intent,
            errors=(),
        )
        person_identity_resolver.resolve.return_value = person
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        context_engine.builder = Mock()
        context_engine.builder.user = user

        result = brain.process(request)

        self.assertEqual(result.context, context)
        self.assertEqual(result.action_plan, action_plan)

        person_identity_resolver.resolve.assert_called_once_with(
            user=user,
            name="John",
        )

        self.assertEqual(context_engine.build.call_count, 2)

        context_engine.build.assert_any_call(request)

        context_engine.build.assert_any_call(
            request,
            person=person,
            conversation=None,
        )

    def test_nira_brain_does_not_resolve_person_when_recipient_is_missing(self):
        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="What time is it?",
        )

        intent = Intent(
            name="answer_question",
            parameters={},
        )

        context = Context()

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        result = brain.process(request)

        self.assertEqual(result.context, context)

        person_identity_resolver.resolve.assert_not_called()

        context_engine.build.assert_called_once_with(request)


    def test_nira_brain_preserves_explicit_person_without_identity_resolution(self):
        user = get_user_model().objects.create_user(
            username="brainexplicitperson",
            email="brainexplicitperson@example.com",
            password="testpass123",
        )

        person = Person.objects.create(
            user=user,
            name="John",
        )

        ai_service = Mock()
        intent_engine = Mock()
        context_engine = Mock()
        action_planner = Mock()
        safety_engine = Mock()
        android_action_engine = Mock()
        person_identity_resolver = Mock()

        request = BrainRequest(
            text="Continue with John",
        )

        intent = Intent(
            name="continue_conversation",
            parameters={"recipient": "John"},
        )

        context = Context(
            person={
                "id": person.id,
                "name": person.name,
            },
        )

        action_plan = ActionPlan(
            actions=[],
        )

        intent_engine.detect.return_value = intent
        context_engine.build.return_value = context
        action_planner.plan.return_value = action_plan

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            person_identity_resolver=person_identity_resolver,
        )

        result = brain.process(
            request,
            person=person,
        )

        self.assertEqual(result.context, context)

        person_identity_resolver.resolve.assert_not_called()

        context_engine.build.assert_called_once_with(
            request,
            person=person,
            conversation=None,
        )

    def _create_approval_test_setup(
        self,
        action_name="send_message",
        parameters=None,
    ):
        user = get_user_model().objects.create_user(
            username="approvaltestuser",
            email="approvaltestuser@example.com",
            password="testpass123",
        )

        confirmation_store = ConfirmationStore()

        confirmation = PendingActionConfirmation(
            confirmation_id="approval-test-token",
            action_name=action_name,
            parameters=parameters or {
                "recipient": "John",
                "content": "Hello",
            },
            reason="User confirmation is required.",
        )

        confirmation_store.create_pending(
            user=user,
            confirmation=confirmation,
        )

        safety_engine = Mock()
        android_action_engine = Mock()

        expected_result = AndroidActionResult(
            success=True,
            action_name=action_name,
            message="Action executed successfully.",
        )

        android_action_engine.execute.return_value = expected_result

        brain = NIRABrain(
            Mock(),
            safety_engine=safety_engine,
            android_action_engine=android_action_engine,
            confirmation_store=confirmation_store,
        )

        return (
            user,
            confirmation_store,
            safety_engine,
            android_action_engine,
            brain,
            expected_result,
        )  

    
    def test_approve_action_executes_valid_approved_action(self):
        (
            user,
            store,
            safety_engine,
            android_engine,
            brain,
            expected_result,
        ) = self._create_approval_test_setup()

        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.ALLOW,
            reason="Action is safe.",
        )

        result = brain.approve_action(
            user=user,
            confirmation_id="approval-test-token",
        )

        self.assertEqual(result, expected_result)
        android_engine.execute.assert_called_once()

        record = PendingConfirmation.objects.get(
            confirmation_id="approval-test-token",
        )
        self.assertEqual(
            record.status,
            PendingConfirmation.Status.CONSUMED,
        )

    def test_approve_action_blocks_invalid_action(self):
        (
            user,
            store,
            safety_engine,
            android_engine,
            brain,
            expected_result,
        ) = self._create_approval_test_setup(
            action_name="unknown_action",
        )

        result = brain.approve_action(
            user=user,
            confirmation_id="approval-test-token",
        )

        self.assertFalse(result.success)
        self.assertIn("validation failed", result.message.lower())
        android_engine.execute.assert_not_called()
        safety_engine.evaluate.assert_not_called()

    def test_approve_action_blocks_fresh_safety_denial(self):
        (
            user,
            store,
            safety_engine,
            android_engine,
            brain,
            expected_result,
        ) = self._create_approval_test_setup()

        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.DENY,
            reason="Action is no longer permitted.",
        )

        result = brain.approve_action(
            user=user,
            confirmation_id="approval-test-token",
        )

        self.assertFalse(result.success)
        self.assertIn("blocked", result.message.lower())
        android_engine.execute.assert_not_called()

    def test_approve_action_does_not_execute_if_safety_requires_confirmation_again(self):
        (
            user,
            store,
            safety_engine,
            android_engine,
            brain,
            expected_result,
        ) = self._create_approval_test_setup()

        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.CONFIRM,
            reason="Additional confirmation is required.",
        )

        result = brain.approve_action(
            user=user,
            confirmation_id="approval-test-token",
        )

        self.assertFalse(result.success)
        self.assertIn("blocked", result.message.lower())
        android_engine.execute.assert_not_called()

    def test_approve_action_rejects_expired_confirmation(self):
        (
            user,
            store,
            safety_engine,
            android_engine,
            brain,
            expected_result,
        ) = self._create_approval_test_setup()

        PendingConfirmation.objects.filter(
            confirmation_id="approval-test-token",
        ).update(
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        result = brain.approve_action(
            user=user,
            confirmation_id="approval-test-token",
        )

        self.assertFalse(result.success)
        self.assertIn("expired", result.message.lower())
        android_engine.execute.assert_not_called()

    def test_approve_action_rejects_confirmation_owned_by_another_user(self):
        (
            user,
            store,
            safety_engine,
            android_engine,
            brain,
            expected_result,
        ) = self._create_approval_test_setup()

        other_user = get_user_model().objects.create_user(
            username="otherapprovaluser",
            email="otherapprovaluser@example.com",
            password="testpass123",
        )

        result = brain.approve_action(
            user=other_user,
            confirmation_id="approval-test-token",
        )

        self.assertFalse(result.success)
        self.assertIn("not found", result.message.lower())
        android_engine.execute.assert_not_called()
        safety_engine.evaluate.assert_not_called()

    def test_nira_brain_executes_multiple_actions_in_order(self):
        ai_service = Mock()
        intent_engine = Mock(spec=IntentEngine)
        intent_engine.detect_multiple_with_validation.return_value = (
            Mock(
                is_valid=True,
                intent=Intent(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                ),
                errors=(),
            ),
            Mock(
                is_valid=True,
                intent=Intent(
                    name="navigate",
                    parameters={"location": "Bhopal"},
                ),
                errors=(),
            ),
        )

        context_engine = Mock()
        context = Context(profile={"preferred_language": "en"})
        context_engine.build.return_value = context

        action_planner = Mock(spec=ActionPlanner)
        action_planner.plan_multiple.return_value = ActionPlan(
            actions=[
                PlannedAction(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                    action_id="action_1",
                ),
                PlannedAction(
                    name="navigate",
                    parameters={"location": "Bhopal"},
                    action_id="action_2",
                    depends_on=("action_1",),
                    result_references={
                        "location": ActionResultReference(
                            source_action_id="action_1",
                            output_key="location",
                        )
                    },
                ),
            ],
        )

        safety_engine = Mock()
        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.ALLOW,
            reason="Action is safe.",
        )

        android_engine = Mock()
        android_engine.execute.side_effect = [
            AndroidActionResult(
                success=True,
                action_name="open_app",
                message="WhatsApp opened.",
                data={"location": "Indore"},
            ),
            AndroidActionResult(
                success=True,
                action_name="navigate",
                message="Navigation started.",
            ),
        ]

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_engine,
        )

        result = brain.process(
            BrainRequest(
                text="Open WhatsApp, then navigate to Bhopal",
            )
        )

        self.assertEqual(len(result.action_results), 2)
        self.assertEqual(
            [item.action_name for item in result.action_results],
            ["open_app", "navigate"],
        )
        self.assertEqual(android_engine.execute.call_count, 2)

        second_request = android_engine.execute.call_args_list[1].args[0]
        self.assertEqual(second_request.parameters["location"], "Indore")

        self.assertEqual(
            [item.status for item in result.action_progress],
            ["success", "success"],
        )

        self.assertEqual(
            [
                (item.action_id, item.status)
                for item in result.action_progress_history
            ],
            [
                ("action_1", "pending"),
                ("action_1", "running"),
                ("action_1", "success"),
                ("action_2", "pending"),
                ("action_2", "running"),
                ("action_2", "success"),
            ],
        )
        self.assertEqual(
            [
                (item.action_id, item.action_name, item.status)
                for item in result.action_verifications
            ],
            [
                ("action_1", "open_app", "unverified"),
                ("action_2", "navigate", "unverified"),
            ],
        )

    def test_nira_brain_stops_dependent_actions_when_first_action_fails(self):
        ai_service = Mock()
        intent_engine = Mock(spec=IntentEngine)
        intent_engine.detect_multiple_with_validation.return_value = (
            Mock(
                is_valid=True,
                intent=Intent(name="open_app", parameters={"app": "WhatsApp"}),
                errors=(),
            ),
            Mock(
                is_valid=True,
                intent=Intent(name="navigate", parameters={"location": "Bhopal"}),
                errors=(),
            ),
        )

        context_engine = Mock()
        context_engine.build.return_value = Context(
            profile={"preferred_language": "en"}
        )

        action_planner = Mock(spec=ActionPlanner)
        action_planner.plan_multiple.return_value = ActionPlan(
            actions=[
                PlannedAction(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                    action_id="action_1",
                ),
                PlannedAction(
                    name="navigate",
                    parameters={"location": "Bhopal"},
                    action_id="action_2",
                    depends_on=("action_1",),
                ),
            ],
        )

        safety_engine = Mock()
        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.ALLOW,
            reason="Action is safe.",
        )

        android_engine = Mock()
        android_engine.execute.return_value = AndroidActionResult(
            success=False,
            action_name="open_app",
            message="Failed to open WhatsApp.",
        )

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_engine,
        )

        result = brain.process(
            BrainRequest(
                text="Open WhatsApp, then navigate to Bhopal",
            )
        )

        self.assertEqual(len(result.action_results), 1)
        self.assertFalse(result.action_results[0].success)
        android_engine.execute.assert_called_once()

        self.assertEqual(
            [item.status for item in result.action_progress],
            ["failed", "skipped"],
        )
        self.assertEqual(
            [item.action_id for item in result.action_progress],
            ["action_1", "action_2"],
        )

        self.assertEqual(
            [
                (item.action_id, item.status)
                for item in result.action_progress_history
            ],
            [
                ("action_1", "pending"),
                ("action_1", "running"),
                ("action_1", "failed"),
                ("action_2", "pending"),
                ("action_2", "skipped"),
            ],
        )
        self.assertEqual(len(result.action_verifications), 1)

        self.assertEqual(
            result.action_verifications[0].action_id,
            "action_1",
        )

        self.assertEqual(
            result.action_verifications[0].status,
            "failed",
        )


    def test_nira_brain_stops_dependent_actions_when_first_action_is_denied(self):
        ai_service = Mock()
        intent_engine = Mock(spec=IntentEngine)
        intent_engine.detect_multiple_with_validation.return_value = (
            Mock(
                is_valid=True,
                intent=Intent(name="open_app", parameters={"app": "WhatsApp"}),
                errors=(),
            ),
            Mock(
                is_valid=True,
                intent=Intent(name="navigate", parameters={"location": "Bhopal"}),
                errors=(),
            ),
        )

        context_engine = Mock()
        context_engine.build.return_value = Context(
            profile={"preferred_language": "en"}
        )

        action_planner = Mock(spec=ActionPlanner)
        action_planner.plan_multiple.return_value = ActionPlan(
            actions=[
                PlannedAction(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                    action_id="action_1",
                ),
                PlannedAction(
                    name="navigate",
                    parameters={"location": "Bhopal"},
                    action_id="action_2",
                    depends_on=("action_1",),
                ),
            ],
        )

        safety_engine = Mock()
        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.DENY,
            reason="Action denied by safety policy.",
        )

        android_engine = Mock()

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_engine,
        )

        result = brain.process(
            BrainRequest(
                text="Open WhatsApp, then navigate to Bhopal",
            )
        )

        self.assertEqual(len(result.action_results), 0)
        android_engine.execute.assert_not_called()
        safety_engine.evaluate.assert_called_once()

        self.assertEqual(
            [item.status for item in result.action_progress],
            ["denied", "skipped"],
        )
        self.assertEqual(
            [item.action_id for item in result.action_progress],
            ["action_1", "action_2"],
        )

        self.assertEqual(
            [
                (item.action_id, item.status)
                for item in result.action_progress_history
            ],
            [
                ("action_1", "pending"),
                ("action_1", "running"),
                ("action_1", "denied"),
                ("action_2", "pending"),
                ("action_2", "skipped"),
            ],
        )

    def test_nira_brain_stops_dependent_actions_when_first_action_requires_confirmation(self):
        ai_service = Mock()
        intent_engine = Mock(spec=IntentEngine)
        intent_engine.detect_multiple_with_validation.return_value = (
            Mock(
                is_valid=True,
                intent=Intent(name="open_app", parameters={"app": "WhatsApp"}),
                errors=(),
            ),
            Mock(
                is_valid=True,
                intent=Intent(name="navigate", parameters={"location": "Bhopal"}),
                errors=(),
            ),
        )

        context_engine = Mock()
        context_engine.build.return_value = Context(
            profile={"preferred_language": "en"}
        )

        action_planner = Mock(spec=ActionPlanner)
        action_planner.plan_multiple.return_value = ActionPlan(
            actions=[
                PlannedAction(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                    action_id="action_1",
                ),
                PlannedAction(
                    name="navigate",
                    parameters={"location": "Bhopal"},
                    action_id="action_2",
                    depends_on=("action_1",),
                ),
            ],
        )

        safety_engine = Mock()
        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.CONFIRM,
            reason="User confirmation required.",
        )

        android_engine = Mock()
        confirmation_store = Mock()

        user = Mock()
        user.is_authenticated = True

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_engine,
            confirmation_store=confirmation_store,
        )

        result = brain.process(
            BrainRequest(
                text="Open WhatsApp, then navigate to Bhopal",
            ),
            user=user,
        )

        self.assertEqual(len(result.action_results), 0)
        self.assertEqual(len(result.pending_confirmations), 1)
        confirmation_store.create_pending.assert_called_once()
        android_engine.execute.assert_not_called()

        self.assertEqual(
            [item.status for item in result.action_progress],
            ["awaiting_confirmation", "skipped"],
        )
        self.assertEqual(
            [item.action_id for item in result.action_progress],
            ["action_1", "action_2"],
        )

        self.assertEqual(
            [
                (item.action_id, item.status)
                for item in result.action_progress_history
            ],
            [
                ("action_1", "pending"),
                ("action_1", "running"),
                ("action_1", "awaiting_confirmation"),
                ("action_2", "pending"),
                ("action_2", "skipped"),
            ],
        )

    def test_nira_brain_allows_independent_action_after_failure(self):
        ai_service = Mock()
        intent_engine = Mock(spec=IntentEngine)
        intent_engine.detect_multiple_with_validation.return_value = (
            Mock(
                is_valid=True,
                intent=Intent(name="open_app", parameters={"app": "WhatsApp"}),
                errors=(),
            ),
            Mock(
                is_valid=True,
                intent=Intent(name="open_app", parameters={"app": "Calculator"}),
                errors=(),
            ),
        )

        context_engine = Mock()
        context_engine.build.return_value = Context(
            profile={"preferred_language": "en"}
        )

        action_planner = Mock(spec=ActionPlanner)
        action_planner.plan_multiple.return_value = ActionPlan(
            actions=[
                PlannedAction(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                    action_id="action_1",
                ),
                PlannedAction(
                    name="open_app",
                    parameters={"app": "Calculator"},
                    action_id="action_2",
                ),
            ],
        )

        safety_engine = Mock()
        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.ALLOW,
            reason="Action is safe.",
        )

        android_engine = Mock()
        android_engine.execute.side_effect = [
            AndroidActionResult(
                success=False,
                action_name="open_app",
                message="WhatsApp failed.",
            ),
            AndroidActionResult(
                success=True,
                action_name="open_app",
                message="Calculator opened.",
            ),
        ]

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_engine,
        )

        result = brain.process(
            BrainRequest(text="Open WhatsApp and open Calculator")
        )

        self.assertEqual(len(result.action_results), 2)
        self.assertFalse(result.action_results[0].success)
        self.assertTrue(result.action_results[1].success)
        self.assertEqual(android_engine.execute.call_count, 2)

        self.assertEqual(
            [item.status for item in result.action_progress],
            ["failed", "success"],
        )
        self.assertEqual(
            [item.action_id for item in result.action_progress],
            ["action_1", "action_2"],
        )

    def test_nira_brain_rejects_missing_action_result_key(self):
        action = PlannedAction(
            name="navigate",
            parameters={"location": "Bhopal"},
            action_id="action_2",
            depends_on=("action_1",),
            result_references={
                "location": ActionResultReference(
                    source_action_id="action_1",
                    output_key="location",
                )
            },
        )

        action_outputs = {
            "action_1": {
                "contact_name": "Rahul",
            }
        }

        with self.assertRaisesRegex(
            ValueError,
            "Output key not found: location.",
        ):
            NIRABrain._resolve_action_result_references(
                action,
                action_outputs,
            )   

    def test_nira_brain_rejects_missing_source_action_output(self):
        action = PlannedAction(
            name="navigate",
            parameters={"location": "Bhopal"},
            action_id="action_2",
            depends_on=("action_1",),
            result_references={
                "location": ActionResultReference(
                    source_action_id="action_1",
                    output_key="location",
                )
            },
        )

        with self.assertRaisesRegex(
            ValueError,
            "No successful output found for action_1.",
        ):
            NIRABrain._resolve_action_result_references(
                action,
                {},
            )    

    def test_nira_brain_rejects_undeclared_result_dependency(self):
        action = PlannedAction(
            name="navigate",
            parameters={"location": "Bhopal"},
            action_id="action_2",
            depends_on=("action_3",),
            result_references={
                "location": ActionResultReference(
                    source_action_id="action_1",
                    output_key="location",
                )
            },
        )

        action_outputs = {
            "action_1": {"location": "Indore"},
        }

        with self.assertRaisesRegex(
            ValueError,
            "Referenced action must be a declared dependency.",
        ):
            NIRABrain._resolve_action_result_references(
                action,
                action_outputs,
            )         

    def test_nira_brain_rejects_invalid_result_reference_type(self):
        action = PlannedAction(
            name="navigate",
            parameters={"location": "Bhopal"},
            action_id="action_2",
            depends_on=("action_1",),
            result_references={
                "location": "action_1.location",
            },
        )

        action_outputs = {
            "action_1": {"location": "Indore"},
        }

        with self.assertRaisesRegex(
            TypeError,
            "Each result reference must be an ActionResultReference.",
        ):
            NIRABrain._resolve_action_result_references(
                action,
                action_outputs,
            )   

    def test_nira_brain_validates_resolved_parameters_before_safety(self):
        action = PlannedAction(
            name="navigate",
            parameters={"location": "Bhopal"},
            action_id="action_2",
            depends_on=("action_1",),
            result_references={
                "location": ActionResultReference(
                    source_action_id="action_1",
                    output_key="location",
                )
            },
        )

        action_outputs = {
            "action_1": {"location": "Indore"},
        }

        resolved_parameters = NIRABrain._resolve_action_result_references(
            action,
            action_outputs,
        )

        self.assertEqual(
            resolved_parameters,
            {"location": "Indore"},
        )

        brain = NIRABrain(Mock())

        registry_spy = Mock(wraps=brain.action_registry.validate)
        brain.action_registry.validate = registry_spy

        registry_result = brain.action_registry.validate(
            action.name,
            resolved_parameters,
        )

        self.assertTrue(registry_result.is_valid)

        registry_spy.assert_called_once_with(
            "navigate",
            {"location": "Indore"},
        )

        validated_action = replace(
            action,
            parameters=registry_result.validated_parameters,
        )

        safety_request = brain.safety_request_builder.build(
            validated_action
        )

        self.assertEqual(
            validated_action.parameters["location"],
            "Indore",
        )           

    def test_nira_brain_does_not_pass_failed_action_output(self):
        action = PlannedAction(
            name="navigate",
            parameters={"location": "Bhopal"},
            action_id="action_2",
            depends_on=("action_1",),
            result_references={
                "location": ActionResultReference(
                    source_action_id="action_1",
                    output_key="location",
                )
            },
        )

        # A failed action must not contribute output data.
        action_outputs = {}

        with self.assertRaisesRegex(
            ValueError,
            "No successful output found for action_1.",
        ):
            NIRABrain._resolve_action_result_references(
                action,
                action_outputs,
            )  

    def test_nira_brain_does_not_pass_output_from_failed_action(self):
        ai_service = Mock()
        intent_engine = Mock(spec=IntentEngine)

        intent_engine.detect_multiple_with_validation.return_value = (
            Mock(
                is_valid=True,
                intent=Intent(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                ),
                errors=(),
            ),
            Mock(
                is_valid=True,
                intent=Intent(
                    name="navigate",
                    parameters={"location": "Bhopal"},
                ),
                errors=(),
            ),
        )

        context_engine = Mock()
        context_engine.build.return_value = Context(
            profile={"preferred_language": "en"}
        )

        action_planner = Mock(spec=ActionPlanner)
        action_planner.plan_multiple.return_value = ActionPlan(
            actions=[
                PlannedAction(
                    name="open_app",
                    parameters={"app": "WhatsApp"},
                    action_id="action_1",
                ),
                PlannedAction(
                    name="navigate",
                    parameters={"location": "Bhopal"},
                    action_id="action_2",
                    depends_on=("action_1",),
                    result_references={
                        "location": ActionResultReference(
                            source_action_id="action_1",
                            output_key="location",
                        )
                    },
                ),
            ],
        )

        safety_engine = Mock()
        safety_engine.evaluate.return_value = SafetyResult(
            decision=SafetyDecision.ALLOW,
            reason="Action is safe.",
        )

        android_engine = Mock()
        android_engine.execute.return_value = AndroidActionResult(
            success=False,
            action_name="open_app",
            message="Failed to open WhatsApp.",
            data={"location": "Indore"},
        )

        brain = NIRABrain(
            ai_service,
            intent_engine=intent_engine,
            context_engine=context_engine,
            action_planner=action_planner,
            safety_engine=safety_engine,
            android_action_engine=android_engine,
        )

        result = brain.process(
            BrainRequest(
                text="Open WhatsApp, then navigate to Bhopal",
            )
        )

        self.assertEqual(len(result.action_results), 1)
        self.assertFalse(result.action_results[0].success)

        android_engine.execute.assert_called_once()
        safety_engine.evaluate.assert_called_once()

        self.assertEqual(
            [item.status for item in result.action_progress],
            ["failed", "skipped"],
        )               
                    
