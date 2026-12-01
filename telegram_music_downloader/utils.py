import sys
from pathlib import Path
from typing import Any

from dataclasses import dataclass

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@dataclass(slots=True)
class DialogOption:
    title: str
    entity: Any
    dialog_id: int
    is_forum: bool


@dataclass(slots=True)
class ForumTopicOption:
    topic_id: int
    title: str
    message_count: int | None = None


def sanitize_filename(name: str) -> str:
    invalid_chars = "\\/:*?\"<>|"
    cleaned = "".join(char if char not in invalid_chars else "_" for char in name)
    return cleaned.strip() or "download"
