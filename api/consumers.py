import json
from urllib.parse import parse_qs

from channels.generic.websocket import AsyncWebsocketConsumer
from rest_framework.authtoken.models import Token
from asgiref.sync import sync_to_async

from .models import UserProfile, Message, Conversation
from django.utils.timezone import now


class ChatConsumer(AsyncWebsocketConsumer):

    async def connect(self):

        query_string = self.scope["query_string"].decode()
        params = parse_qs(query_string)
        token_key = params.get("token")

        if not token_key or token_key[0] in ["null", "undefined"]:
            await self.close()
            return

        user = await self.get_user(token_key[0])

        if not user:
            await self.close()
            return

        self.scope["user"] = user

        self.conversation_id = self.scope["url_route"]["kwargs"]["conversation_id"]

        self.room_group_name = f"chat_{self.conversation_id}"

        await self.set_online()

        await self.channel_layer.group_add(

            self.room_group_name,

            self.channel_name

        )

        await self.accept()

        await self.channel_layer.group_send(

            self.room_group_name,

            {

                "type": "user_status",

                "is_online": True

            }

        )


    async def disconnect(self, close_code):

        await self.set_offline()

        await self.channel_layer.group_discard(

            self.room_group_name,

            self.channel_name

        )

        await self.channel_layer.group_send(

            self.room_group_name,

            {

                "type": "user_status",

                "is_online": False,

                "last_seen": str(now())

            }

        )


    async def receive(self, text_data):

        data = json.loads(text_data)


        # TEXT MESSAGE
        if data.get("message"):

            msg = await self.save_message(

                data["message"]

            )

            await self.channel_layer.group_send(

                self.room_group_name,

                {

                    "type": "chat_message",

                    "id": msg.id,

                    "message": msg.content,

                    "sender_id": msg.sender.id,

                    "sender_username": msg.sender.username,

                    "timestamp": str(msg.timestamp),

                    "is_read": False,

                },

            )


        # FILE MESSAGE
        if data.get("file"):

            await self.channel_layer.group_send(

                self.room_group_name,

                {

                    "type": "chat_file",
                     
                    "id": msg.id,

                    "file": data["file"],

                    "sender_id": self.scope["user"].id,

                    "sender_username": self.scope["user"].username,

                    "timestamp": str(now()),

                },

            )


        # MARK AS READ
        if data.get("mark_read"):

            await self.mark_messages_read()

            await self.channel_layer.group_send(

                self.room_group_name,

                {

                    "type": "read_update"

                }

            )


        # TYPING
        if data.get("typing") is not None:

            await self.channel_layer.group_send(

                self.room_group_name,

                {

                    "type": "typing_status",

                    "typing": data["typing"],

                    "username": self.scope["user"].username

                },

            )


    # SEND TO CLIENT

    async def chat_message(self, event):

        await self.send(

            text_data=json.dumps(event)

        )


    async def chat_file(self, event):

        await self.send(

            text_data=json.dumps(event)

        )


    async def read_update(self, event):

        await self.send(

            text_data=json.dumps(event)

        )


    async def typing_status(self, event):

        await self.send(

            text_data=json.dumps(event)

        )


    async def user_status(self, event):

        await self.send(

            text_data=json.dumps(event)

        )


    # DATABASE METHODS

    @sync_to_async
    def get_user(self, token_key):

        try:

            token = Token.objects.get(

                key=token_key

            )

            return token.user

        except Token.DoesNotExist:

            return None


    @sync_to_async
    def set_online(self):

        UserProfile.objects.filter(

            user=self.scope["user"]

        ).update(

            is_online=True

        )


    @sync_to_async
    def set_offline(self):

        UserProfile.objects.filter(

            user=self.scope["user"]

        ).update(

            is_online=False,

            last_seen=now()

        )


    @sync_to_async
    def save_message(self, message):

        conversation = Conversation.objects.get(

            id=self.conversation_id

        )

        msg = Message.objects.create(

            conversation=conversation,

            sender=self.scope["user"],

            content=message,

            is_read=False

        )

        return msg


    @sync_to_async
    def mark_messages_read(self):

        Message.objects.filter(

            conversation_id=self.conversation_id,

            is_read=False

        ).exclude(

            sender=self.scope["user"]

        ).update(

            is_read=True

        )