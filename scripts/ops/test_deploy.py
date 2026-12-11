"""Regression tests for the root release worker's failure boundaries."""

from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock, call

import deploy as ops
import pytest


def release(run: int, attempt: int = 1) -> ops.Release:
    return ops.parse(["a" * 40, str(run), str(attempt), *["sha256:" + "b" * 64] * 3])


def test_reject_arbitrary_registry_or_bad_identity() -> None:
    good = "sha256:" + "b" * 64
    for fields in (
        ["a" * 40, "2", "1", good, good, "ghcr.io/wrong/image@" + good],
        ["a" * 40, "2", "1; sh", good, good, good],
        ["a" * 40, "02", "1", good, good, good],
        ["main", "2", "1", good, good, good],
    ):
        with pytest.raises(ValueError):
            ops.parse(fields)


def test_submit_gate_and_monotonicity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    old = release(4, 2)
    state: ops.Journal = {
        "current": old,
        "last": old,
        "pending": None,
        "status": "confirmed",
        "phase": "",
    }
    monkeypatch.setattr(ops, "CONFIG", tmp_path)
    monkeypatch.setattr(ops, "locked", nullcontext)
    monkeypatch.setattr(ops, "journal", lambda: state)
    save = Mock()
    start = Mock()
    monkeypatch.setattr(ops, "save", save)
    monkeypatch.setattr(ops, "run", start)
    with pytest.raises(RuntimeError, match="disabled"):
        ops.submit(release(5), bootstrap=False)
    (tmp_path / "cd-ready").touch()
    with pytest.raises(RuntimeError, match="Outdated"):
        ops.submit(release(4), bootstrap=False)
    ops.submit(old, bootstrap=False)
    save.assert_not_called()
    candidate = release(5)
    ops.submit(candidate, bootstrap=False)
    assert state["pending"] == candidate
    with pytest.raises(RuntimeError, match="active or blocked"):
        ops.submit(release(6), bootstrap=False)
    start.assert_called_once_with("systemctl", "start", "--no-block", "lovrenta-deploy.service")


def test_local_manual_update_does_not_open_the_ssh_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, candidate = release(4), release(5)
    state: ops.Journal = {
        "current": None,
        "last": None,
        "pending": None,
        "status": "idle",
        "phase": "",
    }
    monkeypatch.setattr(ops, "CONFIG", tmp_path)
    monkeypatch.setattr(ops, "locked", nullcontext)
    monkeypatch.setattr(ops, "journal", lambda: state)
    monkeypatch.setattr(ops, "save", Mock())
    monkeypatch.setattr(ops, "run", Mock())
    with pytest.raises(RuntimeError, match="confirmed"):
        ops.submit(candidate, bootstrap=False, manual=True)
    state.update(current=old, last=old, status="confirmed")
    ops.submit(candidate, bootstrap=False, manual=True)
    assert state["pending"] == candidate
    assert not (tmp_path / "cd-ready").exists()


@pytest.mark.parametrize("identical", [True, False])
def test_failed_after_migration_requires_matching_migration_tree(
    tmp_path: Path, identical: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    old, candidate = release(1), release(2)
    monkeypatch.setattr(ops, "STATE", tmp_path)
    for item, content in ((old, "a"), (candidate, "a" if identical else "b")):
        folder = ops.release_dir(item)
        folder.mkdir(parents=True)
        (folder / "migrations").write_text(content, encoding="utf-8")
    stop, start, compose, probe = Mock(), Mock(), Mock(), Mock()
    monkeypatch.setattr(ops, "stop", stop)
    monkeypatch.setattr(ops, "start", start)
    monkeypatch.setattr(ops, "compose", compose)
    monkeypatch.setattr(ops, "probe", probe)
    assert ops.try_restore(old, candidate, "migration") is identical
    stop.assert_called_once_with(candidate, *ops.APP)
    if identical:
        compose.assert_called_once_with(
            old,
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--pull",
            "never",
            "--entrypoint",
            "alembic",
            "backend",
            "check",
        )
        start.assert_called_once_with(old, *ops.APP)
        probe.assert_called_once()
    else:
        compose.assert_not_called()
        start.assert_not_called()
        probe.assert_not_called()


def test_failed_backup_never_starts_migration(monkeypatch: pytest.MonkeyPatch) -> None:
    old, candidate = release(1), release(2)
    state: ops.Journal = {
        "current": old,
        "last": candidate,
        "pending": candidate,
        "status": "pending",
        "phase": "snapshot",
    }
    stop, migrate, save, start = Mock(), Mock(), Mock(), Mock()
    monkeypatch.setattr(ops, "stop", stop)
    monkeypatch.setattr(ops, "migrate", migrate)
    monkeypatch.setattr(ops, "start", start)
    monkeypatch.setattr(ops, "save", save)
    monkeypatch.setattr(ops, "probe", Mock())
    monkeypatch.setattr(ops, "backup", Mock(side_effect=OSError("test I/O failure")))
    with pytest.raises(SystemExit) as failure:
        ops.deploy(state, candidate)
    assert failure.value.code == 1
    assert state["current"] == old and state["pending"] is None and state["status"] == "failed"
    assert stop.call_args_list == [call(old, "bot", "backend")]
    start.assert_called_once_with(old, *ops.APP)
    migrate.assert_not_called()
    save.assert_called_once()
