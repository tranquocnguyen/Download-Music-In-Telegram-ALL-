import asyncio
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from config import load_config
from downloader import DownloadService
from telegram_client import TelegramMusicClient
from topic_manager import choose_dialog, choose_topic
from utils import DialogOption, ForumTopicOption


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("main")


def build_dialog_table(dialogs: list[DialogOption]) -> Table:
    table = Table(title="Available groups and supergroups")
    table.add_column("#", justify="right", style="cyan", no_wrap=True)
    table.add_column("Title", style="magenta")
    table.add_column("ID", style="green")
    table.add_column("Forum", style="yellow")
    for index, dialog in enumerate(dialogs, start=1):
        table.add_row(str(index), dialog.title, str(dialog.dialog_id), "Yes" if dialog.is_forum else "No")
    return table


def build_topic_table(topics: list[ForumTopicOption]) -> Table:
    table = Table(title="Forum topics")
    table.add_column("#", justify="right", style="cyan", no_wrap=True)
    table.add_column("Topic", style="magenta")
    table.add_column("Topic ID", style="green")
    table.add_column("Messages", style="yellow")
    for index, topic in enumerate(topics, start=1):
        messages = "N/A" if topic.message_count is None else str(topic.message_count)
        table.add_row(str(index), topic.title, str(topic.topic_id), messages)
    return table


async def run() -> None:
    console = Console()
    try:
        config = load_config(console)
    except SystemExit:
        return

    client = TelegramMusicClient(config=config, console=console)
    try:
        await client.start()
        me = client.get_me()
        console.print(Panel.fit(f"Logged in as [bold]{me.first_name}[/bold]", style="green"))
        logger.info("Connected")

        dialogs = await client.list_group_dialogs()
        if not dialogs:
            console.print("No groups or supergroups were found.")
            return

        console.print(build_dialog_table(dialogs))
        selected_dialog = choose_dialog(dialogs, console)
        if selected_dialog is None:
            console.print("Cancelled.")
            return
        logger.info("Group selected: %s", selected_dialog.title)

        if selected_dialog.is_forum:
            logger.info("Forum detected")
        topics = await client.get_forum_topics(selected_dialog.entity)
        selected_topic = None
        if topics:
            console.print(build_topic_table(topics))
            selected_topic = choose_topic(topics, console)
            if selected_topic is None:
                console.print("Cancelled.")
                return
            logger.info("Topic selected: %s", selected_topic.title)
            topic_name = selected_topic.title
            topic_id = selected_topic.topic_id
        else:
            topic_name = selected_dialog.title
            topic_id = None

        downloader = DownloadService(client=client, config=config, console=console)
        summary = await downloader.download_topic(
            entity=selected_dialog.entity,
            topic_id=topic_id,
            topic_name=topic_name,
        )
        console.print(
            Panel.fit(
                f"Completed: {summary['downloaded']} downloaded, {summary['skipped']} skipped, {summary['failed']} failed.",
                style="green",
            )
        )
    except Exception as exc:
        logger.exception("Failure: %s", exc)
        console.print(f"[red]Startup failed: {exc}[/red]")
    finally:
        await client.disconnect()


if __name__ == "__main__":
    asyncio.run(run())
