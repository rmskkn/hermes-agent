"""Ctrl+C during the CLI's shutdown waits for teardown to finish, never a traceback or a hard exit.

Regression: Ctrl+C pressed during the TUI's "Shutting down… (finalizing session)" window raised
KeyboardInterrupt out of ``_run_cleanup`` (mid ``emergency_cleanup_all_sessions``), which nothing
catches, so the user got a raw traceback and the rest of the teardown (memory-provider shutdown,
exit summary) never ran.
"""

from __future__ import annotations

import signal
from types import SimpleNamespace

import pytest

import cli
from hermes_cli import cli_single_query


class _Exited(Exception):
    pass


def _fake_exit(code):
    raise _Exited(code)


@pytest.fixture
def sigint_handler(monkeypatch):
    handlers = {}
    interrupted = []
    monkeypatch.delenv("HERMES_KANBAN_TASK", raising=False)
    monkeypatch.setattr(signal, "signal", lambda signum, handler: handlers.__setitem__(signum, handler))
    monkeypatch.setattr(cli, "_signal_watchdog_armed", False)
    monkeypatch.setattr(cli, "_cleanup_in_progress", False)
    monkeypatch.setattr(cli, "_arm_exit_watchdog_on_shutdown_signal", lambda: None)
    monkeypatch.setattr(cli, "_flush_logging_and_stdio", lambda: None)
    monkeypatch.setattr(cli, "_interrupt_agent_for_signal", lambda agent, signum: interrupted.append(signum))
    monkeypatch.setattr(cli_single_query.os, "_exit", _fake_exit)

    def install(fake_cli):
        cli_single_query._install_single_query_signal_handlers(fake_cli)
        return handlers[signal.SIGINT], interrupted

    return install


def test_sigint_outside_shutdown_still_unwinds_with_keyboard_interrupt(sigint_handler):
    handler, interrupted = sigint_handler(SimpleNamespace(agent=None))
    with pytest.raises(KeyboardInterrupt):
        handler(signal.SIGINT, None)
    assert interrupted == [signal.SIGINT]


def test_sigint_during_run_cleanup_lets_cleanup_finish(sigint_handler, monkeypatch):
    handler, interrupted = sigint_handler(SimpleNamespace(agent=None))
    monkeypatch.setattr(cli, "_cleanup_in_progress", True)
    handler(signal.SIGINT, None)  # returns: no KeyboardInterrupt, no hard exit
    assert interrupted == []


def test_sigint_during_tui_shutdown_before_cleanup_lets_teardown_finish(sigint_handler):
    handler, interrupted = sigint_handler(SimpleNamespace(agent=None, _tui_shutdown_started=True))
    handler(signal.SIGINT, None)
    assert interrupted == []


def test_repeated_sigint_during_teardown_keeps_waiting(sigint_handler, monkeypatch):
    handler, _ = sigint_handler(SimpleNamespace(agent=None, _tui_shutdown_started=True))
    monkeypatch.setattr(cli, "_signal_watchdog_armed", True)  # an earlier press armed the backstop
    handler(signal.SIGINT, None)
    handler(signal.SIGINT, None)
