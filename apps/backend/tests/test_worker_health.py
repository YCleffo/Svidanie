from pathlib import Path

import pytest

from app.core import worker_health as health


def test_worker_health_requires_recent_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "ROOT", tmp_path / "health")
    names = {"polling": 120, "outbox": 90}
    health.reset(names)
    assert not health.fresh("polling", 120)
    health.pulse("polling")
    assert health.fresh("polling", 120)
    assert not health.fresh("outbox", 90)
    (health.ROOT / "polling").write_text("nan", encoding="ascii")
    assert not health.fresh("polling", 120)
    (health.ROOT / "polling").write_text(str(health.time.monotonic() - 121), encoding="ascii")
    assert not health.fresh("polling", 120)
    health.reset(names)
    assert not (health.ROOT / "polling").exists()


def test_disabled_bot_does_not_need_network(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "ROOT", tmp_path / "health")
    monkeypatch.setenv("BOT_ENABLED", "false")
    assert not health.check("bot")
    health.pulse("disabled")
    assert health.check("bot")
    monkeypatch.setenv("BOT_ENABLED", "true")
    assert not health.check("bot")
    for name in health.BOT:
        health.pulse(name)
    assert health.check("bot")
