from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
from typing import Any, Iterator

from .models import Deployment, Plan

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None


class StateStore:
    def __init__(self, root: Path | str | None = None) -> None:
        configured = os.getenv("PATHENGINE_HOME")
        self.root = Path(root or configured or ".pathengine").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "state.json"
        self.lock_path = self.root / ".lock"
        if not self.path.exists():
            self._write({"plans": {}, "deployments": {}})

    @contextmanager
    def _locked(self) -> Iterator[None]:
        with self.lock_path.open("a+") as lock:
            if fcntl is not None:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                if fcntl is not None:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def _read(self) -> dict[str, Any]:
        try:
            return json.loads(self.path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {"plans": {}, "deployments": {}}

    def _write(self, state: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(prefix="state-", suffix=".json", dir=self.root)
        try:
            with os.fdopen(fd, "w") as handle:
                json.dump(state, handle, indent=2, sort_keys=True)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def save_plan(self, plan: Plan) -> None:
        with self._locked():
            state = self._read()
            state.setdefault("plans", {})[plan.id] = plan.to_dict()
            self._write(state)

    def get_plan(self, plan_id: str) -> Plan:
        state = self._read()
        try:
            return Plan.from_dict(state["plans"][plan_id])
        except KeyError as exc:
            raise KeyError(f"plan {plan_id!r} was not found") from exc

    def list_plans(self) -> list[Plan]:
        state = self._read()
        return sorted(
            (Plan.from_dict(item) for item in state.get("plans", {}).values()),
            key=lambda item: item.created_at,
            reverse=True,
        )

    def save_deployment(self, deployment: Deployment) -> None:
        with self._locked():
            state = self._read()
            state.setdefault("deployments", {})[deployment.id] = deployment.to_dict()
            self._write(state)

    def get_deployment(self, deployment_id: str) -> Deployment:
        state = self._read()
        try:
            return Deployment.from_dict(state["deployments"][deployment_id])
        except KeyError as exc:
            raise KeyError(f"deployment {deployment_id!r} was not found") from exc

    def list_deployments(self) -> list[Deployment]:
        state = self._read()
        return sorted(
            (Deployment.from_dict(item) for item in state.get("deployments", {}).values()),
            key=lambda item: item.created_at,
            reverse=True,
        )
