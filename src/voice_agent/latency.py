"""Đo độ trễ hội thoại tự động (Bài nâng cao C).

Observer Pipecat theo dõi hai frame:
- ``UserStoppedSpeakingFrame``: thời điểm người dùng ngừng nói (sau VAD).
- ``BotStartedSpeakingFrame``: thời điểm bot bắt đầu phát âm thanh trả lời.

Khoảng thời gian giữa hai frame được ghi trực tiếp vào ``logs/transcript-*.jsonl``
và tổng hợp (trung bình, p50, p90, min, max) qua lệnh ``voice-agent latency``.
"""

from __future__ import annotations

import glob
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from loguru import logger

from .transcript import TranscriptLogger, read_transcript


@dataclass(frozen=True)
class LatencyStats:
    count: int
    mean_secs: float
    p50_secs: float
    p90_secs: float
    min_secs: float
    max_secs: float
    values: tuple[float, ...]


def percentile(sorted_values: Sequence[float], p: float) -> float:
    """Tính phân vị p (0..100) theo nội suy tuyến tính trên dãy đã sắp xếp tăng dần."""
    if not sorted_values:
        raise ValueError("Danh sách độ trễ rỗng")
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    rank = (p / 100.0) * (len(sorted_values) - 1)
    lo = int(rank)
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = rank - lo
    return float(sorted_values[lo] + frac * (sorted_values[hi] - sorted_values[lo]))


def summarize_latencies(values: Sequence[float]) -> LatencyStats:
    """Tính thống kê trung bình, p50, p90, min, max cho danh sách độ trễ (giây)."""
    if not values:
        raise ValueError("Không có mẫu độ trễ nào để thống kê")
    ordered = sorted(float(v) for v in values)
    mean = sum(ordered) / len(ordered)
    return LatencyStats(
        count=len(ordered),
        mean_secs=round(mean, 3),
        p50_secs=round(percentile(ordered, 50), 3),
        p90_secs=round(percentile(ordered, 90), 3),
        min_secs=round(ordered[0], 3),
        max_secs=round(ordered[-1], 3),
        values=tuple(round(v, 3) for v in values),
    )


def resolve_transcript_paths(patterns: Sequence[str]) -> list[Path]:
    """Mở rộng đường dẫn hoặc glob pattern (hỗ trợ cả Windows PowerShell lẫn bash)."""
    resolved: list[Path] = []
    seen: set[Path] = set()
    for raw in patterns:
        matches = sorted(glob.glob(raw))
        candidates = [Path(m) for m in matches] if matches else [Path(raw)]
        for path in candidates:
            if path.is_file():
                key = path.resolve()
                if key not in seen:
                    seen.add(key)
                    resolved.append(path)
    return resolved


def extract_latencies(paths: Sequence[Path]) -> list[float]:
    """Đọc các bản ghi ``latency_secs`` từ một hoặc nhiều file transcript JSONL."""
    values: list[float] = []
    for path in paths:
        for row in read_transcript(path):
            raw = row.get("latency_secs")
            if isinstance(raw, (int, float)) and raw >= 0:
                values.append(float(raw))
    return values


def build_latency_observer(
    transcript: TranscriptLogger,
    *,
    mono_clock: Callable[[], float] = time.monotonic,
    wall_clock: Callable[[], float] = time.time,
):
    """Tạo Pipecat BaseObserver ghi nhận độ trễ mỗi lượt hỏi đáp vào transcript."""
    from pipecat.frames.frames import (
        BotStartedSpeakingFrame,
        UserStartedSpeakingFrame,
        UserStoppedSpeakingFrame,
        VADUserStartedSpeakingFrame,
        VADUserStoppedSpeakingFrame,
    )
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class TurnLatencyObserver(BaseObserver):
        """Ghi độ trễ giữa UserStoppedSpeakingFrame và BotStartedSpeakingFrame."""

        def __init__(self) -> None:
            super().__init__(observe_every_push=False)
            self._transcript = transcript
            self._mono_clock = mono_clock
            self._wall_clock = wall_clock
            self._user_stopped_mono: float | None = None
            self._user_stopped_wall: float | None = None
            self._turn = 0
            self.recorded: list[float] = []

        async def on_push_frame(self, data: FramePushed) -> None:
            if not data.first_push:
                return
            frame = data.frame
            if isinstance(frame, (UserStartedSpeakingFrame, VADUserStartedSpeakingFrame)):
                # Người dùng bắt đầu lượt nói mới → huỷ mốc dừng cũ nếu bot chưa kịp phản hồi.
                self._user_stopped_mono = None
                self._user_stopped_wall = None
            elif isinstance(frame, VADUserStoppedSpeakingFrame):
                self._user_stopped_mono = self._mono_clock()
                self._user_stopped_wall = self._wall_clock()
            elif isinstance(frame, UserStoppedSpeakingFrame):
                if self._user_stopped_mono is None:
                    self._user_stopped_mono = self._mono_clock()
                    self._user_stopped_wall = self._wall_clock()
            elif isinstance(frame, BotStartedSpeakingFrame) and self._user_stopped_mono is not None:
                bot_started_wall = self._wall_clock()
                latency_secs = round(max(0.0, self._mono_clock() - self._user_stopped_mono), 3)
                self._turn += 1
                self.recorded.append(latency_secs)
                self._transcript.write_latency(
                    turn=self._turn,
                    user_stopped_ts=self._user_stopped_wall or bot_started_wall,
                    bot_started_ts=bot_started_wall,
                    latency_secs=latency_secs,
                )
                logger.info("Turn {} latency: {:.3f}s", self._turn, latency_secs)
                self._user_stopped_mono = None
                self._user_stopped_wall = None

    return TurnLatencyObserver()
