"""Bounded real-world actions: fixed small hardcoded list, triggered via controlled function."""
import json
from pathlib import Path
from .config import REAL_WORLD_ACTIONS, DATA_DIR

ACTION_LOG = DATA_DIR / "real_world_actions.jsonl"

class RealWorldController:
    def __init__(self):
        self.allowed = set(REAL_WORLD_ACTIONS)
        self.log = []

    def execute(self, action_name, params=None, trigger_source=None):
        # strict allowlist
        if action_name not in self.allowed:
            return {"ok": False, "error": "action not allowed"}
        params = params or {}
        result = self._do(action_name, params)
        entry = {"action": action_name, "params": params, "source": trigger_source, "result": result}
        self.log.append(entry)
        with open(ACTION_LOG, "a") as f:
            f.write(json.dumps(entry, default=str) + "\n")
        return {"ok": True, "result": result}

    def _do(self, action_name, params):
        # stubbed real-world effects; no arbitrary code/network
        if action_name == "smart_light_toggle":
            return {"light": "toggled", "state": params.get("state","on")}
        if action_name == "play_sound":
            return {"sound": params.get("name","beep"), "played": True}
        if action_name == "send_notification":
            return {"message": params.get("message",""), "sent": True}
        return {"noop": True}

    def associate_signal(self, signal, action_name):
        # mapping signal->real world action, stored
        pass