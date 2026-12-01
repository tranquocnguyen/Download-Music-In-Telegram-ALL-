# Telegram Music Downloader

## Architecture overview

- `main.py` is the orchestration entrypoint. It loads config, starts the Telegram client, lists groups, loads forum topics, lets the user choose a target, then delegates downloading to `DownloadService`.
- `config.py` owns environment loading, credential prompting, download directory resolution, and immutable supported-extension policy.
- `telegram_client.py` wraps Telethon `TelegramClient` for app-level operations: connect, disconnect, current user lookup, group enumeration, and forum topic loading.
- `topic_manager.py` contains the terminal selection UI helpers for groups and topics.
- `downloader.py` streams messages with async iteration, filters supported media, skips existing files, and downloads media to disk with retry handling.
- `utils.py` defines the small data carrier types used between modules and the filename sanitization helper.

## Dependency graph

- `main.py` -> `config.py`
- `main.py` -> `telegram_client.py`
- `main.py` -> `topic_manager.py`
- `main.py` -> `downloader.py`
- `main.py` -> `utils.py`
- `telegram_client.py` -> `config.py`
- `telegram_client.py` -> `utils.py`
- `downloader.py` -> `config.py`
- `downloader.py` -> `telegram_client.py`
- `downloader.py` -> `utils.py`
- `topic_manager.py` -> `utils.py`

## Data flow

- `main.py` calls `load_config()` to construct `Config`.
- `main.py` creates `TelegramMusicClient`.
- `TelegramMusicClient.start()` authenticates with Telethon and caches `me`.
- `TelegramMusicClient.list_group_dialogs()` returns `DialogOption` objects to `main.py`.
- `choose_dialog()` returns the selected `DialogOption`.
- `TelegramMusicClient.get_forum_topics()` returns `ForumTopicOption` objects when the selected group is a forum-enabled supergroup.
- `choose_topic()` returns the selected `ForumTopicOption`.
- `main.py` constructs `DownloadService` with the already-connected `TelegramMusicClient`.
- `DownloadService.iter_topic_messages()` streams messages directly from the underlying Telethon client.
- `DownloadService._detect_supported_media()` filters allowed file types.
- `DownloadService._download_message()` writes files into the topic folder.

## Classes

- `config.py: Config`
- `utils.py: DialogOption`
- `utils.py: ForumTopicOption`
- `telegram_client.py: TelegramMusicClient`
- `downloader.py: DownloadService`

## Public methods and functions

- `config.py: load_config`
- `utils.py: sanitize_filename`
- `telegram_client.py: TelegramMusicClient.start`
- `telegram_client.py: TelegramMusicClient.disconnect`
- `telegram_client.py: TelegramMusicClient.get_me`
- `telegram_client.py: TelegramMusicClient.list_group_dialogs`
- `telegram_client.py: TelegramMusicClient.get_forum_topics`
- `telegram_client.py: TelegramMusicClient.get_topic_history`
- `topic_manager.py: choose_dialog`
- `topic_manager.py: choose_topic`
- `downloader.py: DownloadService.download_topic`
- `downloader.py: DownloadService.count_supported_files`
- `downloader.py: DownloadService.iter_topic_messages`

## Call relationships

- `main.run` -> `load_config`
- `main.run` -> `TelegramMusicClient.start`
- `main.run` -> `TelegramMusicClient.get_me`
- `main.run` -> `TelegramMusicClient.list_group_dialogs`
- `main.run` -> `choose_dialog`
- `main.run` -> `TelegramMusicClient.get_forum_topics`
- `main.run` -> `choose_topic`
- `main.run` -> `DownloadService.download_topic`
- `DownloadService.download_topic` -> `DownloadService.count_supported_files`
- `DownloadService.download_topic` -> `DownloadService.iter_topic_messages`
- `DownloadService.download_topic` -> `DownloadService._detect_supported_media`
- `DownloadService.download_topic` -> `DownloadService._resolve_target_path`
- `DownloadService.download_topic` -> `DownloadService._download_message`
- `DownloadService.count_supported_files` -> `DownloadService.iter_topic_messages`
- `DownloadService.iter_topic_messages` -> `TelegramMusicClient.telethon_client.iter_messages`
- `DownloadService._download_message` -> `TelegramMusicClient.telethon_client.download_media`

## Dead code

- `TelegramMusicClient.get_topic_history()` is currently unused by the runtime flow.
- Several `sys.path` bootstrap blocks are redundant across modules because the project is already flat and run from the repo root.

## Duplicate or weak abstractions

- Repeated `PROJECT_ROOT` and `sys.path.insert` blocks exist in nearly every file.
- The wrapper/client boundary was inconsistent: some logic used `self.client.client`, while `_download_message()` attempted to call `self.client.download_media()` on the wrapper itself.

## Detected bugs

- Forum topic discovery previously guessed topic names by scanning replies and rendered fake names like `Topic 12345`.
- Downloader called `self.client.download_media(...)` even though `DownloadService.client` was a `TelegramMusicClient` wrapper, not a Telethon `TelegramClient`.
- Existing-file handling was broken because `_resolve_target_path()` renamed duplicates instead of preserving filenames and skipping them.
- History scanning used `limit=10000`, which violates the large-history requirement and could miss older files.
- Topic filtering logic was too weak and could miss the root topic message or incorrectly include unrelated messages.
- Retry accounting could double-count failures because both the final `except` and the loop `else` path incremented `failed`.
- The requested debug instrumentation was incomplete across connection, selection, scan, skip, retry, and completion steps.

## Incorrect Telethon usages fixed

- Replaced inferred topic-name discovery with raw MTProto `messages.GetForumTopicsRequest` through Telethon.
- Routed downloads through the actual Telethon client via `TelegramMusicClient.telethon_client.download_media(...)`.
- Kept message traversal on `iter_messages(...)` async iteration rather than collecting full history into memory.

## Proposed fixes implemented

- Exposed the underlying Telethon client safely with `TelegramMusicClient.telethon_client`.
- Loaded real forum topic metadata from MTProto and displayed actual titles.
- Switched downloader traversal to `limit=None` async streaming for large chats.
- Preserved source filenames and skipped already-existing files without auto-renaming.
- Improved media detection using filename attributes plus MIME fallbacks.
- Added logging for connected, group selected, forum detected, topics loaded, topic selected, messages scanned, files found, downloading, completed, skipped, retry, and failure.
