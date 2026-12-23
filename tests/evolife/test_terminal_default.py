from backend.lab.terminal_sandbox import TerminalSandbox


def test_terminal_execution_is_disabled_by_default(tmp_path):
    sandbox = TerminalSandbox(workspace_dir=tmp_path)
    result = sandbox.execute_python("print(42)")
    assert result["blocked"] is True
    assert result["ok"] is False
    assert not (tmp_path / "experiment.py").exists()
