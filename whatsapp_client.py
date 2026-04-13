"""
WhatsApp chat export parser.

Parses a _chat.txt export into conversation windows. A new window starts
when the gap between consecutive messages exceeds WINDOW_GAP_MINUTES.
Each window is embedded as a single document (analogous to one email).
"""

import re
from dataclasses import dataclass, field
from datetime import datetime

from config import WHATSAPP_CHAT_FILE, WINDOW_GAP_MINUTES

# [02/10/2025, 2:34:49 PM] Sender: message text
_MSG_RE = re.compile(
    r"^\[(\d{2}/\d{2}/\d{4}, \d{1,2}:\d{2}:\d{2} [AP]M)\] ([^:]+): (.+)$"
)
_DATE_FMT = "%d/%m/%Y, %I:%M:%S %p"

_SKIP_PHRASES = (
    "messages and calls are end-to-end encrypted",
    "omitted",
    "you created this group",
    "joined using this group",
    "was added",
    "changed the group name",
    "changed this group",
    "changed the subject",
)


@dataclass
class Message:
    timestamp: datetime
    sender: str
    text: str


@dataclass
class ConversationWindow:
    id: str
    messages: list[Message] = field(default_factory=list)

    @property
    def start(self) -> datetime:
        return self.messages[0].timestamp

    @property
    def end(self) -> datetime:
        return self.messages[-1].timestamp

    @property
    def participants(self) -> list[str]:
        return list(dict.fromkeys(m.sender for m in self.messages))

    @property
    def text(self) -> str:
        return "\n".join(
            f"[{m.timestamp.strftime('%H:%M')}] {m.sender}: {m.text}"
            for m in self.messages
        )


def _should_skip(text: str) -> bool:
    lower = text.lower().strip()
    return not lower or any(p in lower for p in _SKIP_PHRASES)


def _parse_messages(filepath: str) -> list[Message]:
    messages: list[Message] = []
    current: Message | None = None

    with open(filepath, encoding="utf-8") as f:
        for raw in f:
            line = raw.rstrip("\n").lstrip("\u200e")  # strip LTR mark
            match = _MSG_RE.match(line)
            if match:
                ts_str, sender, text = match.groups()
                if _should_skip(text):
                    current = None
                    continue
                current = Message(
                    timestamp=datetime.strptime(ts_str, _DATE_FMT),
                    sender=sender.strip(),
                    text=text.strip(),
                )
                messages.append(current)
            elif current and line.strip():
                # multi-line message continuation
                current.text += "\n" + line.strip()

    return messages


def _to_windows(
    messages: list[Message], gap_minutes: int
) -> list[ConversationWindow]:
    if not messages:
        return []

    windows: list[ConversationWindow] = []
    current = ConversationWindow(
        id=f"wa-{messages[0].timestamp.strftime('%Y%m%d%H%M%S')}",
        messages=[messages[0]],
    )

    for msg in messages[1:]:
        gap = (msg.timestamp - current.messages[-1].timestamp).total_seconds() / 60
        if gap >= gap_minutes:
            windows.append(current)
            current = ConversationWindow(
                id=f"wa-{msg.timestamp.strftime('%Y%m%d%H%M%S')}",
                messages=[msg],
            )
        else:
            current.messages.append(msg)

    windows.append(current)
    return windows


def fetch_windows() -> list[ConversationWindow]:
    messages = _parse_messages(WHATSAPP_CHAT_FILE)
    windows = _to_windows(messages, WINDOW_GAP_MINUTES)
    print(
        f"Parsed {len(messages)} messages → "
        f"{len(windows)} conversation windows ({WINDOW_GAP_MINUTES}min gap)"
    )
    return windows
