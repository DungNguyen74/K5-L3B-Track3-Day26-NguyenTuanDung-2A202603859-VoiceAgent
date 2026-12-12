"""Ghi transcript hội thoại ra JSONL — dùng để đánh giá (docs/EVALUATION.md)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from .config import PROJECT_ROOT

LOG_DIR = PROJECT_ROOT / "logs"


class TranscriptLogger:
    """Mỗi dòng: {"ts", "session", "role", "text", ...extra}. Không ghi audio, không ghi key."""

    def __init__(self, session_id: str, log_dir: Path = LOG_DIR):
        self.session_id = session_id
        log_dir.mkdir(parents=True, exist_ok=True)
        self.path = log_dir / f"transcript-{session_id}.jsonl"

    def write(self, role: str, text: str | None, **extra: object) -> None:
        if not text:
            return
        self._append({"role": role, "text": text, **extra})

    def write_latency(
        self,
        *,
        turn: int,
        user_stopped_ts: float,
        bot_started_ts: float,
        latency_secs: float,
    ) -> None:
        """Ghi độ trễ đo được từ lúc người dùng ngừng nói đến lúc bot bắt đầu nói."""
        self._append(
            {
                "role": "latency",
                "turn": turn,
                "user_stopped_ts": round(user_stopped_ts, 3),
                "bot_started_ts": round(bot_started_ts, 3),
                "latency_secs": round(latency_secs, 3),
            }
        )

    def _append(self, fields: dict[str, object]) -> None:
        record = {
            "ts": round(time.time(), 3),
            "session": self.session_id,
            **fields,
        }
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_transcript(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
