"""Tests for terminal isolation, AST sandbox guardrails, permission gate, and emergency stop."""
from __future__ import annotations

from pathlib import Path
from backend.agents.permissions import PermissionGate
from backend.config import SecurityParams
from backend.db.repository import EvolifeRepository
from backend.lab.terminal_sandbox import TerminalSandbox


def test_terminal_sandbox_blocks_forbidden_imports_and_timeouts(tmp_path: Path):
    sec = SecurityParams(terminal_timeout_seconds=1, allow_terminal_execution=True)
    sb = TerminalSandbox(workspace_dir=tmp_path / "ws", security=sec)

    bad = sb.execute_python("import subprocess\nprint('escape')\n", filename="bad.py")
    assert bad["ok"] is False
    assert bad["blocked"] is True
    assert "Forbidden import" in bad["stderr"]

    ok = sb.execute_python("print(2 + 40)\n", filename="good.py")
    assert ok["ok"] is True
    assert ok["blocked"] is False
    assert "42" in ok["stdout"]

    timeout_res = sb.execute_python("while True:\n    pass\n", filename="loop.py")
    assert timeout_res["ok"] is False
    assert "timed out" in timeout_res["stderr"].lower()


def test_permission_gate_and_emergency_stop(tmp_path: Path):
    repo = EvolifeRepository(tmp_path / "sec.sqlite")
    sec = SecurityParams(allow_outbound_network=False, network_allowlist=["docs.python.org"])
    gate = PermissionGate(sec, repo)

    ok, msg = gate.check_outbound_url("https://docs.python.org/3/", user_approved=True)
    assert ok is False and "authorization" in msg.lower()

    sec.allow_outbound_network = True
    ok_unlisted, _ = gate.check_outbound_url("https://evil.example.com/", user_approved=True)
    assert ok_unlisted is False

    ok_listed, _ = gate.check_outbound_url("https://docs.python.org/3/", user_approved=True)
    assert ok_listed is True

    # Outside workspace denied by default
    ok_file, _ = gate.check_file_write("C:/Windows/System32/test.txt", user_approved=False)
    assert ok_file is False

    # Emergency stop revokes all external permissions
    gate.trigger_emergency_stop()
    assert sec.emergency_stop is True
    assert sec.allow_outbound_network is False
    ok_after, _ = gate.check_outbound_url("https://docs.python.org/3/", user_approved=True)
    assert ok_after is False
    assert len(repo.get_audit_logs()) >= 4
    repo.close()
