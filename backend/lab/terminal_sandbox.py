"""Isolated execution sandbox for the Civilization Development Terminal."""
from __future__ import annotations

import ast
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List

from backend.config import SecurityParams, WORKSPACE_SANDBOX_DIR

FORBIDDEN_IMPORTS = {
    "subprocess",
    "socket",
    "urllib",
    "requests",
    "httpx",
    "ctypes",
    "winreg",
    "shutil",
    "multiprocessing",
    "pty",
    "fcntl",
}

FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "open"}


def static_safety_check(code: str, allow_sandbox_file_io: bool = True) -> List[str]:
    """AST static analyzer preventing host escape or unauthorized network/process calls."""
    violations: List[str] = []
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [f"SyntaxError at line {exc.lineno}: {exc.msg}"]

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".")[0]
                if root_pkg in FORBIDDEN_IMPORTS:
                    violations.append(f"Forbidden import '{alias.name}' blocked by sandbox policy.")
        elif isinstance(node, ast.ImportFrom):
            root_pkg = (node.module or "").split(".")[0]
            if root_pkg in FORBIDDEN_IMPORTS:
                violations.append(f"Forbidden import from '{node.module}' blocked by sandbox policy.")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_CALLS:
                    if node.func.id == "open" and allow_sandbox_file_io:
                        continue
                    violations.append(f"Forbidden builtin call '{node.func.id}()' blocked by sandbox policy.")
            elif isinstance(node.func, ast.Attribute):
                if node.func.attr in {"system", "popen", "spawn", "remove", "rmdir", "unlink"}:
                    violations.append(f"Forbidden OS operation '.{node.func.attr}()' blocked by sandbox policy.")
    return violations


class TerminalSandbox:
    """
    Executes user/organism code inside an isolated temporary workspace directory
    with stripped environment variables, AST guardrails, and strict timeout.
    """

    def __init__(self, workspace_dir: Path | None = None, security: SecurityParams | None = None):
        self.workspace_dir = (workspace_dir or WORKSPACE_SANDBOX_DIR).resolve()
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.security = security or SecurityParams()
        self.history: List[Dict[str, Any]] = []

    def _safe_workspace_path(self, filename: str) -> Path:
        raw = (filename or "").strip().replace("\\", "/")
        if not raw or raw.startswith("/") or ":" in raw:
            raise PermissionError("Absolute paths or drive-qualified paths are blocked outside lab workspace.")
        rel = Path(raw)
        if any(part in ("..", ".", "") for part in rel.parts):
            raise PermissionError("Path traversal outside isolated lab workspace is blocked.")
        target = (self.workspace_dir / rel).resolve()
        try:
            target.relative_to(self.workspace_dir)
        except ValueError as exc:
            raise PermissionError("Path traversal outside isolated lab workspace is blocked.") from exc
        if target == self.workspace_dir:
            raise ValueError("Invalid filename")
        return target

    def save_file(self, filename: str, content: str) -> Path:
        target = self._safe_workspace_path(filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return target

    def list_files(self) -> List[Dict[str, Any]]:
        files = []
        for p in sorted(self.workspace_dir.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                rel = p.relative_to(self.workspace_dir).as_posix()
                files.append({"name": rel, "size_bytes": p.stat().st_size})
        return files

    def read_file(self, filename: str) -> str:
        target = self._safe_workspace_path(filename)
        if not target.is_file():
            raise FileNotFoundError(f"Workspace file '{filename}' not found")
        return target.read_text(encoding="utf-8")

    def rename_file(self, old_name: str, new_name: str) -> Dict[str, Any]:
        src = self._safe_workspace_path(old_name)
        dst = self._safe_workspace_path(new_name)
        if not src.is_file():
            raise FileNotFoundError(f"Workspace file '{old_name}' not found")
        if dst.exists():
            raise FileExistsError(f"Destination '{new_name}' already exists")
        dst.parent.mkdir(parents=True, exist_ok=True)
        src.rename(dst)
        return {
            "renamed": True,
            "old_name": src.relative_to(self.workspace_dir).as_posix(),
            "new_name": dst.relative_to(self.workspace_dir).as_posix(),
        }

    def delete_file(self, filename: str) -> Dict[str, Any]:
        target = self._safe_workspace_path(filename)
        if not target.is_file():
            raise FileNotFoundError(f"Workspace file '{filename}' not found")
        rel = target.relative_to(self.workspace_dir).as_posix()
        target.unlink()
        return {"deleted": True, "name": rel}

    def _stage_workspace_into(self, tmp_path: Path, exclude_rel: Path) -> List[str]:
        """Stage safe sibling Python modules and small data files into the isolated execution dir."""
        allowed_suffixes = {".py", ".json", ".txt", ".csv", ".md"}
        staged_count = 0
        for p in sorted(self.workspace_dir.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(self.workspace_dir)
            if rel == exclude_rel:
                continue
            if p.suffix.lower() not in allowed_suffixes:
                continue
            if p.stat().st_size > 256 * 1024 or staged_count >= 120:
                continue
            if p.suffix.lower() == ".py":
                sibling_code = p.read_text(encoding="utf-8", errors="ignore")
                sib_violations = static_safety_check(sibling_code)
                if sib_violations:
                    return [f"Sibling module '{rel.as_posix()}': {v}" for v in sib_violations]
            dest = tmp_path / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(p.read_bytes())
            staged_count += 1
        return []

    def execute_python(self, code: str, filename: str = "experiment.py") -> Dict[str, Any]:
        if not self.security.allow_terminal_execution:
            return {
                "ok": False, "blocked": True, "filename": filename,
                "stdout": "", "stderr": "Host code execution is disabled by configuration.",
                "exit_code": -1, "duration_ms": 0.0,
            }
        if self.security.emergency_stop:
            return {
                "ok": False,
                "blocked": True,
                "stdout": "",
                "stderr": "Blocked: Emergency Stop is active.",
                "exit_code": -1,
                "duration_ms": 0.0,
            }

        try:
            saved_path = self._safe_workspace_path(filename)
        except (PermissionError, ValueError) as exc:
            return {
                "ok": False,
                "blocked": True,
                "filename": str(filename),
                "stdout": "",
                "stderr": str(exc),
                "exit_code": -1,
                "duration_ms": 0.0,
            }

        rel_name = saved_path.relative_to(self.workspace_dir)
        violations = static_safety_check(code)
        if violations:
            rec = {
                "ok": False,
                "blocked": True,
                "filename": rel_name.as_posix(),
                "stdout": "",
                "stderr": "\n".join(violations),
                "exit_code": -1,
                "duration_ms": 0.0,
            }
            self.history.append(rec)
            return rec

        saved_path = self.save_file(rel_name.as_posix(), code)

        with tempfile.TemporaryDirectory(prefix="evolife_exec_") as tmp_dir:
            tmp_path = Path(tmp_dir)
            sib_violations = self._stage_workspace_into(tmp_path, exclude_rel=rel_name)
            if sib_violations:
                rec = {
                    "ok": False,
                    "blocked": True,
                    "filename": rel_name.as_posix(),
                    "stdout": "",
                    "stderr": "\n".join(sib_violations),
                    "exit_code": -1,
                    "duration_ms": 0.0,
                }
                self.history.append(rec)
                return rec

            exec_file = tmp_path / rel_name
            exec_file.parent.mkdir(parents=True, exist_ok=True)
            exec_file.write_text(code, encoding="utf-8")

            # Minimal sanitized environment: strip API keys, tokens, and user paths,
            # while enabling workspace-relative imports from tmp_path.
            safe_env = {
                "PYTHONIOENCODING": "utf-8",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": str(tmp_path),
                "SYSTEMROOT": os.environ.get("SYSTEMROOT", r"C:\Windows"),
                "TEMP": str(tmp_path),
                "TMP": str(tmp_path),
            }

            t0 = time.perf_counter()
            try:
                proc = subprocess.run(
                    [sys.executable, "-s", str(exec_file)],
                    cwd=str(tmp_path),
                    env=safe_env,
                    capture_output=True,
                    text=True,
                    timeout=self.security.terminal_timeout_seconds,
                )
                dt = (time.perf_counter() - t0) * 1000.0
                rec = {
                    "ok": proc.returncode == 0,
                    "blocked": False,
                    "filename": rel_name.as_posix(),
                    "stdout": proc.stdout[:8000],
                    "stderr": proc.stderr[:4000],
                    "exit_code": proc.returncode,
                    "duration_ms": round(dt, 2),
                }
            except subprocess.TimeoutExpired:
                dt = (time.perf_counter() - t0) * 1000.0
                rec = {
                    "ok": False,
                    "blocked": False,
                    "filename": rel_name.as_posix(),
                    "stdout": "",
                    "stderr": f"Execution timed out after {self.security.terminal_timeout_seconds}s.",
                    "exit_code": -2,
                    "duration_ms": round(dt, 2),
                }

        self.history.append(rec)
        if len(self.history) > 100:
            self.history = self.history[-100:]
        return rec
