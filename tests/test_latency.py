"""Unit tests cho Bài nâng cao C: observer đo latency tự động và lệnh voice-agent latency."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from pipecat.frames.frames import (
    BotStartedSpeakingFrame,
    UserStartedSpeakingFrame,
    UserStoppedSpeakingFrame,
)

from voice_agent.cli import main as cli_main
from voice_agent.latency import (
    build_latency_observer,
    extract_latencies,
    percentile,
    resolve_transcript_paths,
    summarize_latencies,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


def _push(frame, *, first_push: bool = True):
    return SimpleNamespace(frame=frame, first_push=first_push)


def test_percentile_and_summary():
    vals = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert percentile(vals, 50) == pytest.approx(3.0)
    assert percentile(vals, 90) == pytest.approx(4.6)
    stats = summarize_latencies([2.0, 1.0, 5.0, 3.0, 4.0])
    assert stats.count == 5
    assert stats.mean_secs == pytest.approx(3.0)
    assert stats.p50_secs == pytest.approx(3.0)
    assert stats.p90_secs == pytest.approx(4.6)
    assert stats.min_secs == pytest.approx(1.0)
    assert stats.max_secs == pytest.approx(5.0)


def test_summarize_rejects_empty():
    with pytest.raises(ValueError):
        summarize_latencies([])


async def test_turn_latency_observer_records_turns_and_ignores_greeting(tmp_path: Path):
    now = [100.0]
    wall = [1_700_000_000.0]

    def advance(dt: float) -> None:
        now[0] += dt
        wall[0] += dt

    log = TranscriptLogger("sess01", log_dir=tmp_path)
    obs = build_latency_observer(log, mono_clock=lambda: now[0], wall_clock=lambda: wall[0])
    assert obs.observe_every_push is False

    # 1) Greeting: BotStartedSpeakingFrame trước khi người dùng nói -> bỏ qua.
    await obs.on_push_frame(_push(BotStartedSpeakingFrame()))
    assert obs.recorded == []

    # 2) Lượt 1 bình thường: 1.45s.
    await obs.on_push_frame(_push(UserStartedSpeakingFrame()))
    advance(2.0)
    await obs.on_push_frame(_push(UserStoppedSpeakingFrame()))
    advance(1.45)
    await obs.on_push_frame(_push(BotStartedSpeakingFrame()))
    # Push lặp lại ở processor sau (first_push=False) -> bỏ qua.
    advance(0.1)
    await obs.on_push_frame(_push(BotStartedSpeakingFrame(), first_push=False))
    # Frame BotStartedSpeakingFrame thừa -> bỏ qua vì đã đóng lượt 1.
    await obs.on_push_frame(_push(BotStartedSpeakingFrame()))

    # 3) Lượt 2: người dùng ngập ngừng (stop -> start -> stop) rồi bot mới nói sau 1.85s.
    await obs.on_push_frame(_push(UserStoppedSpeakingFrame()))
    advance(0.3)
    await obs.on_push_frame(_push(UserStartedSpeakingFrame()))
    advance(0.5)
    await obs.on_push_frame(_push(UserStoppedSpeakingFrame()))
    advance(1.85)
    await obs.on_push_frame(_push(BotStartedSpeakingFrame()))

    assert obs.recorded == [1.45, 1.85]
    rows = read_transcript(log.path)
    assert len(rows) == 2
    assert rows[0]["role"] == "latency"
    assert rows[0]["turn"] == 1
    assert rows[0]["latency_secs"] == pytest.approx(1.45)
    assert rows[1]["turn"] == 2
    assert rows[1]["latency_secs"] == pytest.approx(1.85)
    assert extract_latencies([log.path]) == [1.45, 1.85]


def test_cli_latency_supports_glob_and_prints_mean_p90(tmp_path: Path, capsys):
    log1 = TranscriptLogger("a1", log_dir=tmp_path)
    log1.write("user", "mấy giờ phòng khám mở cửa")
    log1.write_latency(turn=1, user_stopped_ts=10.0, bot_started_ts=11.4, latency_secs=1.4)
    log1.write_latency(turn=2, user_stopped_ts=20.0, bot_started_ts=22.0, latency_secs=2.0)

    log2 = TranscriptLogger("a2", log_dir=tmp_path)
    log2.write_latency(turn=1, user_stopped_ts=30.0, bot_started_ts=31.6, latency_secs=1.6)

    pattern = str(tmp_path / "transcript-*.jsonl")
    assert len(resolve_transcript_paths([pattern])) == 2

    code = cli_main(["latency", pattern])
    out = capsys.readouterr().out
    assert code == 0
    assert "mean=1.667s" in out
    assert "p90=" in out


def test_cli_latency_fails_when_missing_or_no_records(tmp_path: Path, capsys):
    assert cli_main(["latency", str(tmp_path / "missing-*.jsonl")]) == 1

    empty = TranscriptLogger("empty", log_dir=tmp_path)
    empty.write("user", "chào bạn")
    assert cli_main(["latency", str(empty.path)]) == 1
    assert "Không có dữ liệu latency" in capsys.readouterr().out
