"""A stray KeyboardInterrupt inside a shutdown write must not abort the rest of the exit.

Ctrl+C landing mid-syscall (a plugin's sqlite COMMIT during session finalize, the
active-session registry's fsync) used to escape the Exception-only guards as a raw
traceback and skip the cleanup steps after it.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import cli


def _interrupt(*_a, **_k):
    raise KeyboardInterrupt


@pytest.fixture
def cleanup_env(monkeypatch):
    agent = MagicMock()
    agent.session_id = "cli-session-id"
    agent._session_messages = []
    monkeypatch.setattr(cli, "_active_agent_ref", agent)
    monkeypatch.setattr(cli, "_cleanup_done", False)
    monkeypatch.setattr(cli, "_cleanup_in_progress", False)
    monkeypatch.setattr(cli, "_arm_exit_watchdog", lambda: None)
    monkeypatch.setattr(cli, "_reset_terminal_input_modes_on_exit", lambda: None)
    monkeypatch.setattr(cli, "_should_emit_cleanup_session_finalize", lambda _sid: True)
    monkeypatch.setattr(cli, "_notify_session_finalize", lambda **_k: [])
    steps = []
    for name, _swallow in cli._CLEANUP_STEPS:
        monkeypatch.setattr(cli, name, lambda name=name: steps.append(name))
    return agent, steps


def test_interrupt_in_cleanup_step_runs_remaining_steps(cleanup_env, monkeypatch):
    agent, steps = cleanup_env
    first = cli._CLEANUP_STEPS[0][0]
    monkeypatch.setattr(cli, first, _interrupt)
    cli._run_cleanup()
    assert steps == [name for name, _ in cli._CLEANUP_STEPS[1:]]
    agent.shutdown_memory_provider.assert_called_once()


def test_interrupt_in_session_finalize_still_shuts_down_memory(cleanup_env, monkeypatch):
    agent, _ = cleanup_env
    monkeypatch.setattr(cli, "_notify_session_finalize", _interrupt)
    cli._run_cleanup()
    agent.shutdown_memory_provider.assert_called_once()
    assert cli._cleanup_in_progress is False


def test_interrupt_in_memory_shutdown_is_swallowed(cleanup_env):
    agent, _ = cleanup_env
    agent.shutdown_memory_provider.side_effect = KeyboardInterrupt
    cli._run_cleanup()  # must not raise
    agent.shutdown_memory_provider.assert_called_once()


def test_interrupt_in_lease_release_clears_the_lease():
    fake = object.__new__(cli.HermesCLI)
    fake._active_session_lease = SimpleNamespace(release=_interrupt)
    fake._release_active_session()  # must not raise
    assert fake._active_session_lease is None
