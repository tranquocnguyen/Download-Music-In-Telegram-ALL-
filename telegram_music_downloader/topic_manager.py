import logging
import sys
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.prompt import Prompt

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils import DialogOption, ForumTopicOption

logger = logging.getLogger(__name__)


def choose_dialog(dialogs: list[DialogOption], console: Console) -> DialogOption | None:
    if not dialogs:
        return None
    try:
        choice = int(Prompt.ask("Select a group or supergroup", default="1")) - 1
    except (ValueError, KeyboardInterrupt):
        console.print("Invalid selection.")
        return None
    if 0 <= choice < len(dialogs):
        return dialogs[choice]
    console.print("Selection out of range.")
    return None


def choose_topic(topics: list[ForumTopicOption], console: Console) -> ForumTopicOption | None:
    if not topics:
        return None
    try:
        choice = int(Prompt.ask("Select a topic", default="1")) - 1
    except (ValueError, KeyboardInterrupt):
        console.print("Invalid selection.")
        return None
    if 0 <= choice < len(topics):
        return topics[choice]
    console.print("Selection out of range.")
    return None
