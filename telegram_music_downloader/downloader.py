import asyncio
import logging
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from telethon import errors
from telethon.tl.types import DocumentAttributeFilename, InputDocumentFileLocation, Message
from tqdm import tqdm

from rich.console import Console

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from config import Config, SUPPORTED_EXTENSIONS
from telegram_client import TelegramMusicClient
from utils import sanitize_filename

logger = logging.getLogger(__name__)

DOWNLOAD_PART_SIZE_KB = 512
PROGRESS_UPDATE_INTERVAL_SECONDS = 0.5
PROGRESS_UPDATE_MIN_BYTES = 1024 * 1024


@dataclass(slots=True)
class DownloadStats:
    matching_files: int = 0
    downloaded: int = 0
    skipped: int = 0
    skipped_duplicates: int = 0
    failed: int = 0
    active_downloads: int = 0


class DownloadService:
    def __init__(self, client: TelegramMusicClient, config: Config, console: Console) -> None:
        self.client = client
        self.config = config
        self.console = console
        self.download_root = Path(self.config.downloads_dir).resolve()
        self.download_root.mkdir(parents=True, exist_ok=True)

    async def download_topic(self, entity: Any, topic_id: int | None, topic_name: str) -> dict[str, int]:
        topic_folder = self.download_root / sanitize_filename(topic_name)
        topic_folder.mkdir(parents=True, exist_ok=True)

        max_parallel = max(1, self.config.max_concurrent_downloads)
        self.console.print(
            f"Scanning and downloading supported files into [bold]{topic_folder}[/bold] "
            f"with up to [bold]{max_parallel}[/bold] parallel downloads."
        )
        logger.info("Starting download pipeline for topic: %s", topic_name)

        stats = DownloadStats()
        state_lock = asyncio.Lock()
        pending_downloads: set[asyncio.Task[None]] = set()
        claimed_targets: set[Path] = set()

        with tqdm(
            total=0,
            desc=topic_name,
            unit="file",
            dynamic_ncols=True,
            leave=True,
        ) as progress_bar:
            async for message in self.iter_topic_messages(entity=entity, topic_id=topic_id):
                candidate = self._detect_supported_media(message)
                if candidate is None:
                    continue

                filename, file_extension = candidate
                target_path = self._resolve_target_path(topic_folder, filename, file_extension)

                async with state_lock:
                    stats.matching_files += 1
                    progress_bar.total = stats.matching_files
                    if target_path.exists():
                        logger.info("Skipped existing file: %s", target_path.name)
                        stats.skipped += 1
                        progress_bar.update(1)
                        self._update_progress_display(progress_bar, stats, f"skipped {target_path.name}")
                        continue

                    if target_path in claimed_targets:
                        logger.info("Skipped duplicate filename in current run: %s", target_path.name)
                        stats.skipped += 1
                        stats.skipped_duplicates += 1
                        progress_bar.update(1)
                        self._update_progress_display(progress_bar, stats, f"duplicate {target_path.name}")
                        continue

                    claimed_targets.add(target_path)
                    self._update_progress_display(progress_bar, stats, f"queued {target_path.name}")
                    progress_bar.refresh()

                while len(pending_downloads) >= max_parallel:
                    pending_downloads = await self._wait_for_some_downloads(pending_downloads)

                task = asyncio.create_task(
                    self._download_with_retries(
                        message=message,
                        target_path=target_path,
                        progress_bar=progress_bar,
                        stats=stats,
                        state_lock=state_lock,
                        byte_progress_enabled=max_parallel == 1,
                    )
                )
                pending_downloads.add(task)

            while pending_downloads:
                pending_downloads = await self._wait_for_some_downloads(pending_downloads)

            async with state_lock:
                self._update_progress_display(progress_bar, stats, "completed")

        logger.info("Files found: %s", stats.matching_files)
        return {
            "downloaded": stats.downloaded,
            "skipped": stats.skipped,
            "failed": stats.failed,
        }

    async def _wait_for_some_downloads(self, pending_downloads: set[asyncio.Task[None]]) -> set[asyncio.Task[None]]:
        done, still_pending = await asyncio.wait(pending_downloads, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            await task
        return set(still_pending)

    async def _download_with_retries(
        self,
        message: Message,
        target_path: Path,
        progress_bar: tqdm,
        stats: DownloadStats,
        state_lock: asyncio.Lock,
        byte_progress_enabled: bool,
    ) -> None:
        temp_path = target_path.with_name(f"{target_path.name}.{message.id}.part")

        async with state_lock:
            stats.active_downloads += 1
            self._update_progress_display(progress_bar, stats, f"downloading {target_path.name}")

        try:
            for attempt in range(self.config.max_retries):
                try:
                    logger.info("Downloading: %s", target_path.name)
                    self._cleanup_partial_file(temp_path)
                    await self._download_message(
                        message=message,
                        target_path=temp_path,
                        progress_bar=progress_bar if byte_progress_enabled else None,
                    )
                    temp_path.replace(target_path)
                    logger.info("Completed: %s", target_path.name)
                    async with state_lock:
                        stats.downloaded += 1
                        progress_bar.update(1)
                        self._update_progress_display(progress_bar, stats, f"completed {target_path.name}")
                    return
                except errors.FloodWaitError as exc:
                    logger.warning("Retry due to FloodWait for %s seconds", exc.seconds)
                    await asyncio.sleep(exc.seconds)
                except (errors.RPCError, TimeoutError, OSError) as exc:
                    self._cleanup_partial_file(temp_path)
                    if attempt == self.config.max_retries - 1:
                        logger.exception("Failure downloading %s: %s", target_path.name, exc)
                    else:
                        logger.warning("Retry %s after error: %s", target_path.name, exc)
                        await asyncio.sleep(self.config.retry_delay)
                except Exception as exc:
                    self._cleanup_partial_file(temp_path)
                    logger.exception("Failure downloading %s: %s", target_path.name, exc)
                    break

            async with state_lock:
                stats.failed += 1
                progress_bar.update(1)
                self._update_progress_display(progress_bar, stats, f"failed {target_path.name}")
        finally:
            async with state_lock:
                stats.active_downloads = max(0, stats.active_downloads - 1)
                self._update_progress_display(progress_bar, stats, target_path.name)

    async def iter_topic_messages(self, entity: Any, topic_id: int | None):
        logger.info("Scanning topic messages")
        client = self.client.telethon_client
        try:
            if topic_id not in (None, 1):
                async for message in client.iter_messages(entity, limit=None, reverse=True, reply_to=topic_id):
                    yield message
                return

            async for message in client.iter_messages(entity, limit=None, reverse=True):
                if topic_id is None or self._message_belongs_to_topic(message, topic_id):
                    yield message
        except errors.FloodWaitError as exc:
            logger.warning("Retry later while scanning messages due to FloodWait: %s", exc.seconds)
        except errors.RPCError as exc:
            logger.warning("Could not iterate history: %s", exc)

    def _message_belongs_to_topic(self, message: Message, topic_id: int) -> bool:
        reply_to = getattr(message, "reply_to", None)
        if reply_to is None:
            return False
        top_id = getattr(reply_to, "reply_to_top_id", None)
        if top_id is not None:
            return top_id == topic_id
        forum_topic = getattr(reply_to, "forum_topic", None)
        if forum_topic and getattr(message, "id", None) == topic_id:
            return True
        return getattr(message, "id", None) == topic_id

    def _detect_supported_media(self, message: Message) -> tuple[str, str] | None:
        document = getattr(message, "document", None)
        if document is None:
            return None

        mime_type = (getattr(document, "mime_type", "") or "").lower()
        extension = self._extension_from_mime(mime_type)
        if extension is None:
            extension = self._extension_from_attributes(getattr(document, "attributes", []))
        if extension is None and getattr(message, "file", None):
            extension = Path(getattr(message.file, "name", "")).suffix.lower() or None
        if extension is None or extension not in SUPPORTED_EXTENSIONS:
            return None

        filename = self._extract_filename(message)
        return filename, extension

    def _extension_from_mime(self, mime_type: str) -> str | None:
        mapping = {
            "audio/mpeg": ".mp3",
            "audio/x-wav": ".wav",
            "audio/wav": ".wav",
            "audio/flac": ".flac",
            "audio/x-flac": ".flac",
            "audio/aac": ".aac",
            "audio/mp4": ".m4a",
            "audio/x-m4a": ".m4a",
            "audio/ogg": ".ogg",
            "application/zip": ".zip",
            "application/x-zip-compressed": ".zip",
            "application/x-rar-compressed": ".rar",
            "application/vnd.rar": ".rar",
            "application/x-7z-compressed": ".7z",
        }
        return mapping.get(mime_type)

    def _extension_from_attributes(self, attributes: list[Any]) -> str | None:
        for item in attributes:
            if isinstance(item, DocumentAttributeFilename):
                suffix = Path(item.file_name).suffix.lower()
                if suffix:
                    return suffix
            file_name = getattr(item, "file_name", "")
            if file_name:
                suffix = Path(file_name).suffix.lower()
                if suffix:
                    return suffix
        return None

    def _extract_filename(self, message: Message) -> str:
        document = getattr(message, "document", None)
        if document is not None:
            for attribute in getattr(document, "attributes", []):
                if isinstance(attribute, DocumentAttributeFilename) and attribute.file_name:
                    return attribute.file_name
                file_name = getattr(attribute, "file_name", "")
                if file_name:
                    return file_name
        if getattr(message, "file", None) and getattr(message.file, "name", None):
            return str(message.file.name)
        suffix = Path(getattr(message.file, "name", "")).suffix.lower() if getattr(message, "file", None) else ""
        return f"{message.id}{suffix or '.bin'}"

    def _resolve_target_path(self, folder: Path, filename: str, extension: str) -> Path:
        original_name = sanitize_filename(Path(filename).name or f"download{extension}")
        if not Path(original_name).suffix:
            original_name = f"{original_name}{extension}"
        return folder / original_name

    def _cleanup_partial_file(self, partial_path: Path) -> None:
        try:
            if partial_path.exists():
                partial_path.unlink(missing_ok=True)
        except PermissionError as exc:
            logger.warning("Could not remove partial file %s: %s", partial_path, exc)

    def _update_progress_display(self, progress_bar: tqdm, stats: DownloadStats, current: str) -> None:
        progress_bar.set_postfix_str(
            f"found={stats.matching_files} active={stats.active_downloads} "
            f"downloaded={stats.downloaded} skipped={stats.skipped} dup={stats.skipped_duplicates} "
            f"failed={stats.failed} current={current}"
        )

    async def _download_message(
        self,
        message: Message,
        target_path: Path,
        progress_bar: tqdm | None,
    ) -> None:
        last_progress_time = 0.0
        last_progress_bytes = 0

        def progress(current: int, total: int) -> None:
            nonlocal last_progress_time, last_progress_bytes
            if progress_bar is None or total <= 0:
                return

            now = time.monotonic()
            should_refresh = (
                current >= total
                or current - last_progress_bytes >= PROGRESS_UPDATE_MIN_BYTES
                or now - last_progress_time >= PROGRESS_UPDATE_INTERVAL_SECONDS
            )
            if not should_refresh:
                return

            last_progress_time = now
            last_progress_bytes = current
            progress_bar.set_postfix_str(f"current={target_path.name} | {current}/{total}")

        document = getattr(message, "document", None)
        low_level_download = getattr(self.client.telethon_client, "_download_file", None)

        if document is not None and callable(low_level_download):
            msg_data = (message.input_chat, message.id) if getattr(message, "input_chat", None) else None
            location = InputDocumentFileLocation(
                id=document.id,
                access_hash=document.access_hash,
                file_reference=document.file_reference,
                thumb_size="",
            )
            await low_level_download(
                input_location=location,
                file=str(target_path),
                part_size_kb=DOWNLOAD_PART_SIZE_KB,
                file_size=getattr(document, "size", None),
                progress_callback=progress if progress_bar is not None else None,
                msg_data=msg_data,
            )
            return

        await self.client.telethon_client.download_media(
            message=message,
            file=str(target_path),
            progress_callback=progress if progress_bar is not None else None,
        )
