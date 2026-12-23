"""Tests for multi-file TerminalSandbox imports, file management, PermissionGate workflows, and LLM fallback/mocked paths."""
from __future__ import annotations

from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from backend.agents.console import CreatorConsole
from backend.agents.dev_agents import DevAgentOrchestrator
from backend.api.app import create_app
from backend.config import SecurityParams
from backend.lab.terminal_sandbox import TerminalSandbox


def test_multifile_workspace_imports_and_sibling_safety(tmp_path: Path):
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    sb.save_file("math_helpers.py", "def cube(x):\n    return x * x * x\n")
    sb.save_file("pkg/submod.py", "def double(x):\n    return x * 2\n")

    res = sb.execute_python(
        "from math_helpers import cube\nfrom pkg.submod import double\nprint(cube(3), double(7))\n",
        filename="runner.py",
    )
    assert res["ok"] is True, res["stderr"]
    assert res["stdout"].strip() == "27 14"

    # Malicious sibling module must be caught by static AST check before execution
    sb.save_file("evil_sibling.py", "import subprocess\n")
    blocked = sb.execute_python("print('hi')\n", filename="runner2.py")
    assert blocked["ok"] is False
    assert blocked["blocked"] is True
    assert "evil_sibling.py" in blocked["stderr"]


def test_workspace_file_management_and_traversal_blocks(tmp_path: Path):
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    sb.save_file("alpha.py", "print('a')\n")
    assert any(f["name"] == "alpha.py" for f in sb.list_files())

    ren = sb.rename_file("alpha.py", "beta.py")
    assert ren["new_name"] == "beta.py"
    assert sb.read_file("beta.py").strip() == "print('a')"

    with pytest.raises(PermissionError):
        sb.rename_file("beta.py", "../escape.py")
    with pytest.raises(PermissionError):
        sb.delete_file("/etc/passwd")
    with pytest.raises(PermissionError):
        sb.save_file("C:\\evil.py", "x=1")

    deleted = sb.delete_file("beta.py")
    assert deleted["deleted"] is True
    assert not any(f["name"] == "beta.py" for f in sb.list_files())


def test_api_file_ops_and_permission_gated_install_deploy(temp_sim, monkeypatch):
    monkeypatch.setattr("backend.api.app.save_config", lambda *_args, **_kwargs: None)
    app = create_app(sim=temp_sim, auto_start=False)
    with TestClient(app) as client:
        # File exec -> rename -> delete -> traversal block
        ex = client.post("/api/terminal/exec", json={"filename": "mod_one.py", "code": "print('ok')"})
        assert ex.status_code == 200 and ex.json()["ok"] is True

        ren = client.post("/api/terminal/file/rename", json={"old_name": "mod_one.py", "new_name": "mod_two.py"})
        assert ren.status_code == 200 and ren.json()["new_name"] == "mod_two.py"

        trav = client.delete("/api/terminal/file?name=../escape.py")
        assert trav.status_code == 403

        delf = client.delete("/api/terminal/file?name=mod_two.py")
        assert delf.status_code == 200 and delf.json()["deleted"] is True

        # Software install & deploy must be blocked by default
        inst_denied = client.post("/api/bridge/install-package", json={"package_name": "numpy", "user_approved": False})
        assert inst_denied.status_code == 403

        dep_denied = client.post("/api/bridge/deploy", json={"app_name": "smoke_math", "user_approved": False})
        assert dep_denied.status_code == 403

        # Enable security permissions and explicitly approve
        client.post("/api/settings/security", json={"allow_software_install": True, "allow_deployments": True})
        inst_ok = client.post("/api/bridge/install-package", json={"package_name": "numpy", "user_approved": True, "dry_run": True})
        assert inst_ok.status_code == 200 and inst_ok.json()["authorized"] is True

        # Shell injection in package name must still be rejected
        inst_bad = client.post("/api/bridge/install-package", json={"package_name": "numpy; rm -rf /", "user_approved": True})
        assert inst_bad.status_code == 403

        client.post("/api/dev/build-app", json={"prompt": "Build a math app", "app_name": "deploy_demo"})
        dep_ok = client.post("/api/bridge/deploy", json={"app_name": "deploy_demo", "target": "local_staging", "user_approved": True})
        assert dep_ok.status_code == 200 and dep_ok.json()["authorized"] is True
        assert "deploy_demo_core.py" in dep_ok.json()["staged_files"]


def test_dev_agents_and_console_llm_with_graceful_fallback(temp_sim, tmp_path: Path, monkeypatch):
    # 1. Mocked valid LLM response for DevAgentOrchestrator
    monkeypatch.setattr("backend.agents.dev_agents.llm_is_configured", lambda: True)
    monkeypatch.setattr(
        "backend.agents.dev_agents.call_llm_chat",
        lambda **_kw: {
            "model": "mock-llm",
            "text": '{"core_code": "def add_two(a, b):\\n    return a + b\\n", "test_code": "from llm_calc_core import add_two\\nassert add_two(2, 3) == 5\\nprint(\'ALL_TESTS_PASSED\')\\n"}',
        },
    )
    sb = TerminalSandbox(workspace_dir=tmp_path, security=SecurityParams(allow_terminal_execution=True))
    dev = DevAgentOrchestrator(sb)
    res_llm = dev.build_application("Build an adder", app_name="llm_calc")
    assert res_llm["test_passed"] is True
    assert res_llm["generation_mode"] == "llm:mock-llm"

    # 2. Unsafe LLM code must be rejected and fall back cleanly to deterministic sandboxed app
    monkeypatch.setattr(
        "backend.agents.dev_agents.call_llm_chat",
        lambda **_kw: {
            "model": "mock-llm",
            "text": '{"core_code": "import subprocess\\ndef bad(): pass\\n", "test_code": "print(\'ALL_TESTS_PASSED\')\\n"}',
        },
    )
    res_fallback = dev.build_application("Build a math stats helper", app_name="safe_fallback")
    assert res_fallback["test_passed"] is True
    assert res_fallback["generation_mode"] == "deterministic_fallback"

    # 3. CreatorConsole LLM failure falls back gracefully to deterministic summary
    monkeypatch.setattr("backend.agents.console.llm_is_configured", lambda: True)
    monkeypatch.setattr("backend.agents.console.call_llm_chat", lambda **_kw: None)
    console = CreatorConsole(temp_sim, dev)
    ans = console.handle_query("Summarize the ecosystem right now")
    assert "living organisms" in ans["answer"]
    assert ans["data"]["mode"] == "deterministic_fallback"
