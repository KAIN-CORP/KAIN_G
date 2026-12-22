"""Multi-agent application-building subsystem running inside the isolated lab workspace."""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from backend.agents.llm_client import call_llm_chat, extract_json_object, llm_is_configured
from backend.db.base import BaseEvolifeRepository
from backend.lab.terminal_sandbox import TerminalSandbox, static_safety_check


class DevAgentOrchestrator:
    """
    Coordinates specialized development agents (Research, Architecture, Programming, Testing, Documentation)
    to design, generate (via optional LLM with deterministic fallback), test in multi-file sandbox isolation,
    and document a user-requested application.
    All artifacts carry origin='user_guided_dev_agent' and never masquerade as evolutionary discoveries.
    """

    def __init__(self, sandbox: TerminalSandbox, repo: Optional[BaseEvolifeRepository] = None):
        self.sandbox = sandbox
        self.repo = repo
        self.work_history: List[Dict[str, Any]] = repo.list_dev_builds(limit=25) if repo is not None else []

    def build_application(self, prompt: str, app_name: str = "evolife_app") -> Dict[str, Any]:
        safe_name = re.sub(r"[^a-zA-Z0-9_]", "_", app_name.strip().lower()) or "evolife_app"
        steps_trace: List[Dict[str, str]] = []

        # 1. Research Agent
        spec_focus = self._infer_focus(prompt)
        steps_trace.append({
            "agent": "ResearchAgent",
            "tool": "spec_analyzer",
            "summary": f"Analyzed objective '{prompt[:80]}' -> domain focus '{spec_focus}'.",
        })

        # 2. Architecture Agent
        files_plan = [f"{safe_name}_core.py", f"test_{safe_name}.py", f"{safe_name}_README.md"]
        steps_trace.append({
            "agent": "ArchitectureAgent",
            "tool": "module_planner",
            "summary": f"Designed multi-file modular layout: {', '.join(files_plan)}.",
        })

        # 3. Programming Agent (optional LLM synthesis with AST + sandbox fallback)
        generation_mode = "deterministic_fallback"
        core_code = ""
        test_code = ""
        exec_res: Optional[Dict[str, Any]] = None

        if llm_is_configured():
            llm_pair = self._try_llm_synthesis(safe_name, prompt, spec_focus)
            if llm_pair is not None:
                cand_core, cand_test, model_name = llm_pair
                v_core = static_safety_check(cand_core)
                v_test = static_safety_check(cand_test)
                if not v_core and not v_test:
                    self.sandbox.save_file(files_plan[0], cand_core)
                    llm_exec = self.sandbox.execute_python(cand_test, filename=files_plan[1])
                    if llm_exec["ok"]:
                        core_code, test_code = cand_core, cand_test
                        exec_res = llm_exec
                        generation_mode = f"llm:{model_name}"
                        steps_trace.append({
                            "agent": "ProgrammingAgent",
                            "tool": f"llm_synthesizer:{model_name}",
                            "summary": f"Generated and AST-validated {files_plan[0]} and {files_plan[1]} via LLM.",
                        })

        if exec_res is None:
            core_code, test_code = self._synthesize_app_code(safe_name, prompt, spec_focus)
            core_path = self.sandbox.save_file(files_plan[0], core_code)
            test_path = self.sandbox.save_file(files_plan[1], test_code)
            steps_trace.append({
                "agent": "ProgrammingAgent",
                "tool": "sandbox_file_writer",
                "summary": f"Generated {core_path.name} and {test_path.name} in isolated lab workspace (deterministic).",
            })
            # 4. Testing Agent (runs multi-file test directly inside isolated sandbox via sibling import staging)
            exec_res = self.sandbox.execute_python(test_code, filename=files_plan[1])

        steps_trace.append({
            "agent": "TestingAgent",
            "tool": "isolated_terminal_sandbox",
            "summary": f"Executed multi-file isolated test suite ({files_plan[1]} -> {files_plan[0]}): ok={exec_res['ok']}, exit={exec_res['exit_code']}.",
        })

        # 5. Documentation Agent
        readme_md = (
            f"# {safe_name}\n\n"
            f"- **Origin**: User-requested AI-assisted development workflow (NOT an evolutionary discovery)\n"
            f"- **Generation Mode**: `{generation_mode}`\n"
            f"- **Prompt**: {prompt}\n"
            f"- **Domain**: {spec_focus}\n"
            f"- **Verification**: `{'PASSED' if exec_res['ok'] else 'FAILED'}` ({exec_res['duration_ms']} ms)\n\n"
            f"## Files\n- `{files_plan[0]}`\n- `{files_plan[1]}`\n"
        )
        doc_path = self.sandbox.save_file(files_plan[2], readme_md)
        steps_trace.append({
            "agent": "DocumentationAgent",
            "tool": "markdown_generator",
            "summary": f"Wrote documentation to {doc_path.name}.",
        })

        record = {
            "id": f"dev_{uuid.uuid4().hex[:10]}",
            "app_name": safe_name,
            "prompt": prompt,
            "origin": "user_guided_dev_agent",
            "generation_mode": generation_mode,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "files": files_plan,
            "test_passed": bool(exec_res["ok"]),
            "test_output": exec_res["stdout"],
            "test_errors": exec_res["stderr"],
            "trace": steps_trace,
        }
        self.work_history.insert(0, record)
        self.work_history = self.work_history[:50]
        if self.repo is not None:
            self.repo.save_dev_build(record)
        return record

    @staticmethod
    def _try_llm_synthesis(safe_name: str, prompt: str, spec_focus: str) -> Optional[tuple[str, str, str]]:
        res = call_llm_chat(
            system_prompt=(
                "You are a Python software architect. Return ONLY a JSON object with two string keys: "
                "'core_code' and 'test_code'. "
                f"'test_code' must import from `{safe_name}_core`, assert correctness, and print 'ALL_TESTS_PASSED'. "
                "Use standard library only (no subprocess, socket, requests, eval, exec, open outside workspace)."
            ),
            user_prompt=f"Module name: {safe_name}_core.py\nDomain focus: {spec_focus}\nTask: {prompt}",
            max_tokens=900,
            temperature=0.2,
            timeout=15.0,
        )
        if not res:
            return None
        parsed = extract_json_object(res["text"])
        if not parsed:
            return None
        core = parsed.get("core_code")
        test = parsed.get("test_code")
        if isinstance(core, str) and isinstance(test, str) and core.strip() and test.strip():
            return core, test, res["model"]
        return None

    @staticmethod
    def _infer_focus(prompt: str) -> str:
        low = prompt.lower()
        if any(k in low for k in ("ecosys", "organ", "evol", "popul", "biodiv", "species")):
            return "ecosystem_telemetry"
        if any(k in low for k in ("stat", "analy", "metric", "data", "csv", "telemetry")):
            return "data_analytics"
        if any(k in low for k in ("calc", "math", "prime", "matrix", "equat", "solver")):
            return "scientific_computing"
        if any(k in low for k in ("task", "todo", "plan", "schedul", "queue")):
            return "task_organizer"
        return "general_utility"

    @staticmethod
    def _synthesize_app_code(safe_name: str, prompt: str, focus: str) -> tuple[str, str]:
        if focus == "scientific_computing":
            core = (
                f'"""Generated scientific utility for: {prompt[:60]}"""\n'
                "import math\n\n"
                "def summarize_series(values):\n"
                "    if not values:\n"
                "        return {'count': 0, 'mean': 0.0, 'std': 0.0}\n"
                "    n = len(values)\n"
                "    mean = sum(values) / n\n"
                "    var = sum((v - mean) ** 2 for v in values) / n\n"
                "    return {'count': n, 'mean': round(mean, 4), 'std': round(math.sqrt(var), 4)}\n\n"
                "def is_prime(n):\n"
                "    if n < 2:\n"
                "        return False\n"
                "    for d in range(2, int(math.isqrt(n)) + 1):\n"
                "        if n % d == 0:\n"
                "            return False\n"
                "    return True\n\n"
                "def solve_linear_system_2x2(a1, b1, c1, a2, b2, c2):\n"
                "    det = a1 * b2 - a2 * b1\n"
                "    if abs(det) < 1e-12:\n"
                "        raise ValueError('Singular 2x2 matrix')\n"
                "    return ((c1 * b2 - c2 * b1) / det, (a1 * c2 - a2 * c1) / det)\n"
            )
            test = (
                f"from {safe_name}_core import *\n"
                "res = summarize_series([2, 4, 4, 4, 5, 5, 7, 9])\n"
                "assert res['count'] == 8 and res['mean'] == 5.0 and res['std'] == 2.0\n"
                "assert is_prime(59) and not is_prime(57)\n"
                "x, y = solve_linear_system_2x2(2, 1, 5, 1, -1, 1)\n"
                "assert abs(x - 2.0) < 1e-9 and abs(y - 1.0) < 1e-9\n"
                "print('ALL_TESTS_PASSED', res)\n"
            )
            return core, test

        if focus == "data_analytics":
            core = (
                f'"""Generated telemetry & data analytics utility for: {prompt[:60]}"""\n'
                "import math\n\n"
                "def percentile(values, p):\n"
                "    if not values:\n"
                "        return 0.0\n"
                "    s = sorted(values)\n"
                "    idx = (len(s) - 1) * max(0.0, min(1.0, p / 100.0))\n"
                "    lo = int(math.floor(idx))\n"
                "    hi = min(len(s) - 1, lo + 1)\n"
                "    frac = idx - lo\n"
                "    return round(s[lo] * (1.0 - frac) + s[hi] * frac, 4)\n\n"
                "def moving_average(values, window=3):\n"
                "    if window <= 0 or not values:\n"
                "        return []\n"
                "    out = []\n"
                "    for i in range(len(values)):\n"
                "        sl = values[max(0, i - window + 1):i + 1]\n"
                "        out.append(round(sum(sl) / len(sl), 4))\n"
                "    return out\n\n"
                "def detect_zscore_outliers(values, z_thresh=1.5):\n"
                "    if len(values) < 2:\n"
                "        return []\n"
                "    mean = sum(values) / len(values)\n"
                "    std = math.sqrt(sum((v - mean) ** 2 for v in values) / len(values)) or 1e-9\n"
                "    return [i for i, v in enumerate(values) if abs(v - mean) / std > z_thresh]\n"
            )
            test = (
                f"from {safe_name}_core import *\n"
                "assert percentile([10, 20, 30, 40, 50], 50) == 30.0\n"
                "assert moving_average([2, 4, 6, 8], window=2) == [2.0, 3.0, 5.0, 7.0]\n"
                "assert detect_zscore_outliers([10, 10, 10, 10, 50], z_thresh=1.5) == [4]\n"
                "print('ALL_TESTS_PASSED analytics_ok')\n"
            )
            return core, test

        if focus == "ecosystem_telemetry":
            core = (
                f'"""Generated ecosystem population analytics tool for: {prompt[:60]}"""\n'
                "import math\n\n"
                "def shannon_diversity(counts):\n"
                "    total = sum(c for c in counts if c > 0)\n"
                "    if total <= 0:\n"
                "        return 0.0\n"
                "    h = 0.0\n"
                "    for c in counts:\n"
                "        if c > 0:\n"
                "            p = c / total\n"
                "            h -= p * math.log(p)\n"
                "    return round(h, 4)\n\n"
                "def carrying_pressure(alive, capacity):\n"
                "    ratio = alive / max(1, capacity)\n"
                "    return round(min(1.5, max(0.0, ratio)), 4)\n"
            )
            test = (
                f"from {safe_name}_core import *\n"
                "assert shannon_diversity([10, 10]) > shannon_diversity([19, 1])\n"
                "assert carrying_pressure(1100, 2200) == 0.5\n"
                "print('ALL_TESTS_PASSED ecosystem_ok')\n"
            )
            return core, test

        if focus == "task_organizer":
            core = (
                f'"""Generated priority task scheduler for: {prompt[:60]}"""\n'
                "class TaskScheduler:\n"
                "    def __init__(self):\n"
                "        self.tasks = []\n\n"
                "    def add_task(self, title, priority=1):\n"
                "        item = {'id': len(self.tasks) + 1, 'title': str(title), 'priority': int(priority), 'done': False}\n"
                "        self.tasks.append(item)\n"
                "        return item\n\n"
                "    def next_pending(self):\n"
                "        pending = [t for t in self.tasks if not t['done']]\n"
                "        return max(pending, key=lambda t: t['priority']) if pending else None\n\n"
                "    def complete(self, task_id):\n"
                "        for t in self.tasks:\n"
                "            if t['id'] == task_id:\n"
                "                t['done'] = True\n"
                "                return True\n"
                "        return False\n"
            )
            test = (
                f"from {safe_name}_core import *\n"
                "sched = TaskScheduler()\n"
                "t1 = sched.add_task('low', 1)\n"
                "t2 = sched.add_task('high', 5)\n"
                "assert sched.next_pending()['id'] == t2['id']\n"
                "assert sched.complete(t2['id'])\n"
                "assert sched.next_pending()['id'] == t1['id']\n"
                "print('ALL_TESTS_PASSED scheduler_ok')\n"
            )
            return core, test

        core = (
            f'"""Generated modular application ({focus}) for: {prompt[:60]}"""\n'
            "class WorkspaceApp:\n"
            "    def __init__(self):\n"
            "        self.records = []\n\n"
            "    def add_record(self, title, value=1.0):\n"
            "        item = {'id': len(self.records) + 1, 'title': str(title), 'value': float(value)}\n"
            "        self.records.append(item)\n"
            "        return item\n\n"
            "    def summary(self):\n"
            "        total = sum(r['value'] for r in self.records)\n"
            "        return {'count': len(self.records), 'total_value': round(total, 3)}\n"
        )
        test = (
            f"from {safe_name}_core import *\n"
            "app = WorkspaceApp()\n"
            "app.add_record('alpha', 2.5)\n"
            "app.add_record('beta', 3.5)\n"
            "s = app.summary()\n"
            "assert s == {'count': 2, 'total_value': 6.0}\n"
            "print('ALL_TESTS_PASSED', s)\n"
        )
        return core, test
