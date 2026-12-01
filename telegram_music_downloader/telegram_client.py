import logging
import sys
from pathlib import Path
from typing import Any

from telethon import TelegramClient, errors
from telethon.tl import functions
from telethon.tl.types import Message

from rich.console import Console

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config
from utils import DialogOption, ForumTopicOption


logger = logging.getLogger(__name__)


class TelegramMusicClient:
    def __init__(self, config: Config, console: Console) -> None:
        self.config = config
        self.console = console
        self.client = TelegramClient(
            session=str((Path(__file__).resolve().parent / config.session_name).resolve()),
            api_id=config.api_id,
            api_hash=config.api_hash,
        )
        self.me: Any | None = None

    @property
    def telethon_client(self) -> TelegramClient:
        return self.client

    async def start(self) -> None:
        await self.client.start()
        self.me = await self.client.get_me()
        logger.info("Connected")

    async def disconnect(self) -> None:
        await self.client.disconnect()

    def get_me(self) -> Any:
        if self.me is None:
            raise RuntimeError("Client is not connected.")
        return self.me

    async def list_group_dialogs(self) -> list[DialogOption]:
        dialogs = await self.client.get_dialogs()
        result: list[DialogOption] = []
        for dialog in dialogs:
            if not getattr(dialog, "is_group", False):
                continue
            entity = dialog.entity
            if getattr(entity, "broadcast", False):
                continue
            result.append(
                DialogOption(
                    title=dialog.title,
                    entity=entity,
                    dialog_id=getattr(entity, "id", 0),
                    is_forum=bool(getattr(entity, "forum", False)),
                )
            )
        return result

    async def get_forum_topics(self, entity: Any) -> list[ForumTopicOption]:
        if not getattr(entity, "forum", False):
            return []

        request_type = getattr(functions.messages, "GetForumTopicsRequest", None)
        if request_type is None:
            logger.error("Installed Telethon build does not expose messages.GetForumTopicsRequest.")
            return []

        try:
            result = await self.client(
                request_type(
                    peer=entity,
                    offset_date=None,
                    offset_id=0,
                    offset_topic=0,
                    limit=100,
                    q=None,
                )
            )
        except errors.FloodWaitError as exc:
            logger.warning("Retry later while loading topics due to FloodWait: %s", exc.seconds)
            return []
        except errors.RPCError as exc:
            logger.warning("Could not enumerate forum topics: %s", exc)
            return []

        topics: list[ForumTopicOption] = []
        for topic in getattr(result, "topics", []):
            topic_id = getattr(topic, "id", None)
            if topic_id is None:
                continue
            topics.append(
                ForumTopicOption(
                    topic_id=topic_id,
                    title=getattr(topic, "title", f"Topic {topic_id}"),
                    message_count=getattr(topic, "count", None),
                )
            )

        topics.sort(key=lambda item: item.title.lower())
        logger.info("Topics loaded: %s", len(topics))
        return topics

    async def get_topic_history(self, entity: Any, topic_id: int | None) -> list[Message]:
        try:
            history = await self.client.get_messages(entity, limit=1000)
            messages = list(history)
            if topic_id is None:
                return messages
            return [
                message
                for message in messages
                if getattr(message, "reply_to", None)
                and getattr(message.reply_to, "reply_to_top_id", None) == topic_id
            ]
        except Exception as exc:
            logger.warning("Could not fetch topic history for topic %s: %s", topic_id, exc)
            return []
