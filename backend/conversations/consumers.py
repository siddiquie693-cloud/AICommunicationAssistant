from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from ai.services.ai_service import AIService
from .services.ai_conversation_service import AIConversationService
from .models import Conversation, Message
import base64
from .services.voice_conversation_service import (
    VoiceConversationService,
)
import asyncio


@database_sync_to_async
def get_user_conversation(conversation_id, user):
    return Conversation.objects.filter(
        id=conversation_id,
        user=user,
        deleted_at__isnull=True,
    ).first()

@database_sync_to_async
def create_user_message(conversation, content):
    return Message.objects.create(
        conversation=conversation,
        sender_type=Message.SENDER_USER,
        content=content,
    )

@database_sync_to_async
def generate_ai_response(conversation, user_message):
    service = AIConversationService()

    return service.generate_response(
        conversation,
        user_message,
    )

@database_sync_to_async
def process_voice_message(
    conversation,
    audio,
    input_language=None,
    target_language=None,
    voice=None,
):
    service = VoiceConversationService()

    return service.process_voice(
        conversation,
        audio,
        input_language=input_language,
        target_language=target_language,
        voice=voice,
    )


class ConversationConsumer(AsyncJsonWebsocketConsumer):

    async def connect(self):
        user = self.scope.get("user")

        if user is None or not user.is_authenticated:
            await self.close(code=4001)
            return

        conversation_id = self.scope["url_route"]["kwargs"].get(
            "conversation_id"
        )

        conversation = await get_user_conversation(
            conversation_id,
            user,
        )

        if conversation is None:
            await self.close(code=4004)
            return

        self.conversation = conversation
        self.group_name = f"conversation_{conversation_id}"

        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name,
        )

        await self.accept()

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(
                self.group_name,
                self.channel_name,
            )

    async def receive_json(self, content, **kwargs):
            if content.get("type") == "voice_message":
                await self.receive_voice_message(content)
                return
            message = content.get("message")

            if not isinstance(message, str) or not message.strip():
                await self.send_json(
                    {
                        "type": "error",
                        "code": "invalid_message",
                        "message": "Message cannot be empty.",
                    }
                )
                return

            if len(message) > 10000:
                await self.send_json(
                    {
                        "type": "error",
                        "code": "message_too_long",
                        "message": "Message exceeds the maximum allowed length.",
                    }
                )
                return

            conversation_id = self.scope["url_route"]["kwargs"].get(
                "conversation_id"
            )

            user_message = await create_user_message(
                self.conversation,
                message.strip(),
            )

            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "user_message",
                    "event": "user_message",
                    "message_id": user_message.id,
                    "conversation_id": int(conversation_id),
                    "message": user_message.content,
                    "sender_type": user_message.sender_type,
                    "created_at": user_message.created_at.isoformat(),
                }
            )

            asyncio.create_task(
                self.generate_and_broadcast_ai_response(
                    user_message,
                    conversation_id,
                )
            )
    
    async def generate_and_broadcast_ai_response(
        self,
        user_message,
        conversation_id,
    ):
        import logging

        logger = logging.getLogger(__name__)

        try:
            assistant_message = await generate_ai_response(
                self.conversation,
                user_message,
            )

            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "assistant_message",
                    "event": "assistant_message",
                    "message_id": assistant_message.id,
                    "conversation_id": int(conversation_id),
                    "response": assistant_message.content,
                    "sender_type": assistant_message.sender_type,
                    "created_at": assistant_message.created_at.isoformat(),
                },
            )

        except Exception:
            logger.exception("AI response failed")

            await self.send_json({
                "type": "error",
                "code": "ai_response_error",
                "message": "Unable to generate AI response.",
            })

    async def receive_voice_message(
        self,
        content,
    ):
        audio = content.get("audio")

        if not isinstance(audio, str) or not audio.strip():
            await self.send_json(
                {
                    "type": "error",
                    "code": "invalid_audio",
                    "message": "Audio cannot be empty.",
                }
            )
            return

        try:
            audio_data = base64.b64decode(
                audio,
                validate=True,
            )
        except (ValueError, TypeError):
            await self.send_json(
                {
                    "type": "error",
                    "code": "invalid_audio",
                    "message": "Invalid audio data.",
                }
            )
            return

        if not audio_data:
            await self.send_json(
                {
                    "type": "error",
                    "code": "invalid_audio",
                    "message": "Audio cannot be empty.",
                }
            )
            return

        input_language = content.get(
            "input_language"
        )
        target_language = content.get(
            "target_language"
        )
        voice = content.get(
            "voice"
        )

        try:
            result = await process_voice_message(
                self.conversation,
                audio_data,
                input_language=input_language,
                target_language=target_language,
                voice=voice,
            )
            audio_output = result["audio"]

        except Exception:
            await self.send_json(
                {
                    "type": "error",
                    "code": "voice_response_error",
                    "message": "Unable to process voice message.",
                }
            )
            return

        audio_output = result["audio"]

        if not isinstance(audio_output, bytes):
            await self.send_json(
                {
                    "type": "error",
                    "code": "invalid_audio_response",
                    "message": "Invalid audio response.",
                }
            )
            return
        try:
            transcript = result["transcript"]
            response_text = result["assistant_message"].content
        except (KeyError, AttributeError, TypeError):
            await self.send_json(
                {
                    "type": "error",
                    "code": "voice_response_error",
                    "message": "Unable to process voice message.",
                }
            )    
            return

        if not isinstance(transcript, str) or not transcript.strip():
            await self.send_json(
                {
                    "type": "error",
                    "code": "voice_response_error",
                    "message": "Unable to process voice message.",
                }
            )
            return

        await self.send_json(
            {
                "type": "voice_message",
                "conversation_id": self.conversation.id,
                "transcript": transcript,
                "response": response_text,
                "audio": base64.b64encode(
                    audio_output
                ).decode("ascii"),
            }
        )    

    async def user_message(self, event):
        await self.send_json(
            {
                "type": "user_message",
                "event": event["event"],
                "message_id": event["message_id"],
                "conversation_id": event["conversation_id"],
                "message": event["message"],
                "sender_type": event["sender_type"],
                "created_at": event["created_at"],
            }
        )

    async def assistant_message(self, event):
        await self.send_json(
            {
                "type": "assistant_message",
                "event": event["event"],
                "message_id": event["message_id"],
                "conversation_id": event["conversation_id"],
                "response": event["response"],
                "sender_type": event["sender_type"],
                "created_at": event["created_at"],
            }
        )