"""
Chat digest for automatic capture (ADR-018).

Claude Code keeps every conversation as a JSONL file under ~/.claude/projects/<folder>/.
This module turns the conversations since a given time into a short, readable digest: the
user's own messages and Claude's written replies only. Tool calls, tool output, hidden
thinking and system messages are dropped (that is where file contents and secrets appear),
and anything that looks like a key, token, password or one-time code is masked.

The digest is read by Claude Code, which picks the lasting facts and saves them with
run_remember.py --auto. Nothing here sends data anywhere.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

logger = logging.getLogger(__name__)

USER_CHARS = 600
REPLY_CHARS = 400
SESSION_CHARS = 6000
# Automated jobs write conversations too; their prompts start like this and are skipped
DEFAULT_SKIP_PREFIXES = (
    "Update the user's private notes",
    "Do today's work on the user's Second Brain",
    "Do one small step of work on the user's Second Brain",
)
_SYSTEM_TEXT = re.compile(r"^\s*<(system-reminder|command-|local-command|task-notification|"
                          r"user-prompt-submit-hook|bash-|ide_)", re.I)

_SECRETS = [
    (re.compile(r"\b(sk|rk|pk)-[A-Za-z0-9_\-]{16,}"), "[key]"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), "[token]"),
    (re.compile(r"\bAIza[0-9A-Za-z_\-]{20,}"), "[key]"),
    (re.compile(r"\bAKIA[0-9A-Z]{12,}"), "[key]"),
    (re.compile(r"\b(?:xox[abpr]|ya29)\.?-?[A-Za-z0-9_\-.]{10,}"), "[token]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}"), "[token]"),
    (re.compile(r"(?i)\b(password|passwd|pwd|passcode|pin)\s*[:=]?\s*\S+"), r"\1 [hidden]"),
    (re.compile(r"(?i)\b(otp|one[- ]time code|verification code|code)\s*(?:is|:)?\s*\d{4,8}\b"),
     r"\1 [hidden]"),
    (re.compile(r"\b[A-Za-z0-9+/_\-]{40,}={0,2}"), "[long-secret-like-string]"),
]


@dataclass
class Message:
    time: datetime
    role: str  # "user" or "claude"
    text: str


@dataclass
class Session:
    folder: str
    session_id: str
    messages: List[Message] = field(default_factory=list)


def redact(text: str) -> str:
    """Mask things that look like keys, tokens, passwords and one-time codes."""
    for pattern, replacement in _SECRETS:
        text = pattern.sub(replacement, text)
    return text


def _parse_time(value: object) -> Optional[datetime]:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _texts(content: object, role: str) -> List[str]:
    """Readable text from a message's content: plain strings and text blocks only."""
    if isinstance(content, str):
        return [content]
    if not isinstance(content, list):
        return []
    return [b.get("text", "") for b in content
            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)]


def _shorten(text: str, limit: int) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit - 3].rstrip() + "..."


def read_session(path: Path, since: datetime) -> Session:
    """The user and Claude text messages of one conversation file, from `since` on."""
    session = Session(folder=path.parent.name, session_id=path.stem)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        logger.warning("Cannot read %s: %s", path.name, exc)
        return session
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("type") not in ("user", "assistant") or record.get("isMeta") \
                or record.get("isSidechain"):
            continue
        when = _parse_time(record.get("timestamp"))
        message = record.get("message")
        if when is None or when < since or not isinstance(message, dict):
            continue
        role = "user" if record["type"] == "user" else "claude"
        for text in _texts(message.get("content"), role):
            if text.strip() and not _SYSTEM_TEXT.match(text):
                session.messages.append(Message(when, role, text))
    return session


def find_sessions(projects_dir: Path, since: datetime,
                  skip_prefixes: Sequence[str] = DEFAULT_SKIP_PREFIXES) -> List[Session]:
    """Conversations with messages since `since`, oldest first; automated jobs skipped."""
    if not projects_dir.exists():
        return []
    since_ts = since.timestamp()
    sessions = []
    for path in projects_dir.glob("*/*.jsonl"):
        try:
            if path.stat().st_mtime < since_ts:
                continue
        except OSError:
            continue
        session = read_session(path, since)
        first_user = next((m.text for m in session.messages if m.role == "user"), "")
        if not session.messages or first_user.lstrip().startswith(tuple(skip_prefixes)):
            continue
        sessions.append(session)
    return sorted(sessions, key=lambda s: s.messages[0].time)


def folder_label(folder: str) -> str:
    """'C--Users-name-my-project' -> 'my-project'; scratch folders -> 'scratch'."""
    if "scratch" in folder.lower():
        return "scratch"
    parts = [p for p in folder.split("-") if p]
    return "-".join(parts[-2:]) if len(parts) >= 2 else folder


def format_digest(sessions: Iterable[Session], max_chars: int = 40000) -> str:
    """A compact Markdown digest, redacted, capped per conversation and in total."""
    blocks: List[str] = []
    total = 0
    for session in sessions:
        start = session.messages[0].time.astimezone()
        lines = [f"## {folder_label(session.folder)} — {start:%Y-%m-%d %H:%M}"]
        size = 0
        for message in session.messages:
            limit = USER_CHARS if message.role == "user" else REPLY_CHARS
            who = "You" if message.role == "user" else "Claude"
            line = f"- {who}: {_shorten(redact(message.text), limit)}"
            if size + len(line) > SESSION_CHARS:
                lines.append("- (rest of this conversation left out)")
                break
            lines.append(line)
            size += len(line)
        block = "\n".join(lines)
        if total + len(block) > max_chars:
            blocks.append("(more conversations left out: digest limit reached)")
            break
        blocks.append(block)
        total += len(block)
    return "\n\n".join(blocks) if blocks else "No conversations in this period."
