"""Security & permission boundary for external-world actions."""
from __future__ import annotations

import re
from typing import Any, Dict, Tuple
from urllib.parse import urlparse

from backend.config import SecurityParams, ROOT_DIR, WORKSPACE_SANDBOX_DIR
from backend.db.base import BaseEvolifeRepository


_VALID_PKG_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.\-]{0,63}$")


class PermissionGate:
    """Enforces explicit user approval, allowlists, audit logging, and emergency stop."""

    def __init__(self, security: SecurityParams, repo: BaseEvolifeRepository):
        self.security = security
        self.repo = repo

    def check_outbound_url(self, url: str, user_approved: bool = False) -> Tuple[bool, str]:
        if self.security.emergency_stop:
            self._audit("network_request", False, {"url": url, "reason": "emergency_stop"})
            return False, "Blocked: Emergency Stop is active."
        if not self.security.allow_outbound_network or not user_approved:
            self._audit("network_request", False, {"url": url, "reason": "outbound_not_authorized"})
            return False, "Blocked: Outbound network access requires explicit user authorization."
        parsed = urlparse(url)
        host = (parsed.hostname or "").lower()
        if parsed.scheme not in ("https", "http") or not host:
            self._audit("network_request", False, {"url": url, "reason": "invalid_url"})
            return False, "Blocked: Invalid URL scheme or host."
        allowed = any(host == a.lower() or host.endswith("." + a.lower()) for a in self.security.network_allowlist)
        if not allowed:
            self._audit("network_request", False, {"url": url, "host": host, "reason": "not_in_allowlist"})
            return False, f"Blocked: Host '{host}' is not in network_allowlist."
        self._audit("network_request", True, {"url": url, "host": host})
        return True, "Authorized"

    def check_software_install(self, package_name: str, user_approved: bool = False) -> Tuple[bool, str]:
        if self.security.emergency_stop:
            self._audit("software_install", False, {"package": package_name, "reason": "emergency_stop"})
            return False, "Blocked: Emergency Stop is active."
        if not self.security.allow_software_install or not user_approved:
            self._audit("software_install", False, {"package": package_name, "reason": "approval_required"})
            return False, "Blocked: Software installation requires explicit user approval."
        clean_pkg = (package_name or "").strip()
        if not _VALID_PKG_RE.match(clean_pkg):
            self._audit("software_install", False, {"package": package_name, "reason": "invalid_package_name"})
            return False, "Blocked: Invalid package identifier."
        self._audit("software_install", True, {"package": clean_pkg})
        return True, "Authorized"

    def check_file_write(self, target_path: str, user_approved: bool = False) -> Tuple[bool, str]:
        if self.security.emergency_stop:
            self._audit("file_write", False, {"path": target_path, "reason": "emergency_stop"})
            return False, "Blocked: Emergency Stop is active."
        from pathlib import Path
        resolved = Path(target_path).resolve()
        in_sandbox = WORKSPACE_SANDBOX_DIR.resolve() in resolved.parents or resolved == WORKSPACE_SANDBOX_DIR.resolve()
        if in_sandbox:
            self._audit("file_write", True, {"path": str(resolved), "scope": "lab_workspace"})
            return True, "Authorized inside designated lab workspace."
        if not self.security.allow_external_file_writes or not user_approved:
            self._audit("file_write", False, {"path": str(resolved), "reason": "outside_workspace_denied"})
            return False, "Blocked: File modifications outside the designated workspace require explicit approval."
        self._audit("file_write", True, {"path": str(resolved), "scope": "external_approved"})
        return True, "Authorized external write"

    def check_deployment(self, target: str, user_approved: bool = False) -> Tuple[bool, str]:
        if self.security.emergency_stop or not self.security.allow_deployments or not user_approved:
            self._audit("deployment", False, {"target": target, "reason": "deployment_denied"})
            return False, "Blocked: Deployments and external transactions require explicit approval."
        self._audit("deployment", True, {"target": target})
        return True, "Authorized"

    def trigger_emergency_stop(self) -> Dict[str, Any]:
        self.security.emergency_stop = True
        self.revoke_all_external_permissions()
        self._audit("emergency_stop", True, {"status": "triggered"})
        return {"emergency_stop": True, "permissions_revoked": True}

    def clear_emergency_stop(self) -> Dict[str, Any]:
        self.security.emergency_stop = False
        self._audit("emergency_stop_cleared", True, {"status": "cleared"})
        return {"emergency_stop": False}

    def revoke_all_external_permissions(self) -> Dict[str, Any]:
        self.security.allow_terminal_execution = False
        self.security.allow_outbound_network = False
        self.security.allow_software_install = False
        self.security.allow_external_file_writes = False
        self.security.allow_deployments = False
        self._audit("revoke_all_permissions", True, {"all_external_disabled": True})
        return self.security.model_dump()

    def _audit(self, action: str, allowed: bool, details: Dict[str, Any]) -> None:
        self.repo.log_audit(actor="PermissionGate", action=action, allowed=allowed, details=details)
