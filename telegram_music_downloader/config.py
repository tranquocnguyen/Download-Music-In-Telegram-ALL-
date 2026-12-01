import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from dotenv import load_dotenv
from rich.console import Console
from rich.prompt import Prompt

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

load_dotenv(dotenv_path=PROJECT_ROOT / ".env")

SUPPORTED_EXTENSIONS: Final[set[str]] = {
    ".mp3",
    ".wav",
    ".flac",
    ".aac",
    ".m4a",
    ".ogg",
    ".zip",
    ".rar",
    ".7z",
}


@dataclass(slots=True)
class Config:
    api_id: int
    api_hash: str
    session_name: str
    downloads_dir: str
    max_retries: int = 5
    retry_delay: float = 3.0
    max_concurrent_downloads: int = 3


def _write_env_file(
    api_id: str,
    api_hash: str,
    download_dir: str,
    session_name: str,
    max_concurrent_downloads: str = "3",
) -> None:
    env_path = PROJECT_ROOT / ".env"
    env_path.write_text(
        "API_ID={api_id}\n"
        "API_HASH={api_hash}\n"
        "DOWNLOAD_DIR={download_dir}\n"
        "SESSION_NAME={session_name}\n"
        "MAX_CONCURRENT_DOWNLOADS={max_concurrent_downloads}\n".format(
            api_id=api_id,
            api_hash=api_hash,
            download_dir=download_dir,
            session_name=session_name,
            max_concurrent_downloads=max_concurrent_downloads,
        ),
        encoding="utf-8",
    )


def load_config(console: Console) -> Config:
    api_id_value = os.getenv("API_ID", "").strip()
    api_hash_value = os.getenv("API_HASH", "").strip()
    download_dir_value = os.getenv("DOWNLOAD_DIR", "downloads").strip() or "downloads"
    session_name_value = os.getenv("SESSION_NAME", "telegram_session").strip() or "telegram_session"
    max_concurrent_downloads_value = os.getenv("MAX_CONCURRENT_DOWNLOADS", "3").strip() or "3"

    if not api_id_value or not api_hash_value:
        console.print("[yellow]No Telegram credentials found. Please enter them.[/yellow]")
        api_id_value = Prompt.ask("API_ID", default="")
        api_hash_value = Prompt.ask("API_HASH", default="")

        if not api_id_value or not api_hash_value:
            console.print("No credentials provided. Exiting.")
            raise SystemExit(0)

        _write_env_file(
            api_id_value,
            api_hash_value,
            download_dir_value,
            session_name_value,
            max_concurrent_downloads_value,
        )

    if not api_id_value.isdigit():
        raise ValueError("API_ID must be a numeric value.")
    if not max_concurrent_downloads_value.isdigit() or int(max_concurrent_downloads_value) < 1:
        raise ValueError("MAX_CONCURRENT_DOWNLOADS must be a positive integer.")

    downloads_dir = Path(download_dir_value)
    if not downloads_dir.is_absolute():
        downloads_dir = PROJECT_ROOT / downloads_dir
    downloads_dir.mkdir(parents=True, exist_ok=True)

    return Config(
        api_id=int(api_id_value),
        api_hash=api_hash_value,
        session_name=session_name_value,
        downloads_dir=str(downloads_dir),
        max_concurrent_downloads=int(max_concurrent_downloads_value),
    )
