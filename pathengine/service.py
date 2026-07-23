from __future__ import annotations

from pathlib import Path

from .catalog import GoldenPathCatalog
from .executor import Executor
from .models import Deployment, ParseResult, Plan
from .parser import IntentParser
from .planner import Planner
from .state import StateStore


class PlatformEngine:
    def __init__(
        self,
        *,
        state_root: Path | str | None = None,
        output_root: Path | str = "generated",
    ) -> None:
        self.store = StateStore(state_root)
        self.parser = IntentParser()
        self.catalog = GoldenPathCatalog()
        self.planner = Planner(self.store, output_root)
        self.executor = Executor(self.store)

    def parse(self, prompt: str, **kwargs: object) -> ParseResult:
        return self.parser.parse(prompt, **kwargs)

    def plan(self, prompt: str, **kwargs: object) -> Plan:
        return self.planner.create_plan(prompt, **kwargs)

    def apply(self, plan_id: str, *, mode: str, approved: bool) -> Deployment:
        return self.executor.apply(self.store.get_plan(plan_id), mode=mode, approved=approved)

    def destroy(self, deployment_id: str, *, approved: bool) -> Deployment:
        return self.executor.destroy(self.store.get_deployment(deployment_id), approved=approved)
