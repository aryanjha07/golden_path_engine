from __future__ import annotations

import json
from pathlib import Path

from .catalog import GoldenPathCatalog
from .compiler import ManifestCompiler
from .models import Plan
from .parser import IntentParser
from .policy import PolicyEngine
from .state import StateStore


class Planner:
    def __init__(
        self,
        store: StateStore,
        output_root: Path | str = "generated",
    ) -> None:
        self.store = store
        self.output_root = Path(output_root).resolve()
        self.parser = IntentParser()
        self.catalog = GoldenPathCatalog()
        self.compiler = ManifestCompiler()
        self.policy = PolicyEngine()

    def create_plan(
        self,
        prompt: str,
        *,
        provider: str = "auto",
        name: str | None = None,
        model: str | None = None,
        persist: bool = True,
    ) -> Plan:
        parsed = self.parser.parse(prompt, provider=provider, name=name, model=model)
        path = self.catalog.resolve(parsed.intent)
        compiled = self.compiler.compile(parsed.intent, path)
        checks = self.policy.evaluate(parsed.intent, compiled.resources)
        plan = Plan.create(
            prompt=prompt,
            intent=parsed.intent,
            parser_provider=parsed.provider,
            golden_path=path.id,
            golden_path_version=path.version,
            manifest=compiled.manifest,
            resources=list(compiled.resource_names),
            checks=checks,
            warnings=list(parsed.warnings),
            prerequisites=list(compiled.prerequisites),
        )
        if persist:
            self.store.save_plan(plan)
            self.write_artifacts(plan)
        return plan

    def write_artifacts(self, plan: Plan) -> Path:
        destination = self.output_root / plan.id
        destination.mkdir(parents=True, exist_ok=True)
        (destination / "manifest.yaml").write_text(plan.manifest)
        (destination / "intent.json").write_text(
            json.dumps(plan.intent, indent=2, sort_keys=True) + "\n"
        )
        public_plan = plan.to_dict()
        public_plan.pop("manifest", None)
        (destination / "plan.json").write_text(
            json.dumps(public_plan, indent=2, sort_keys=True) + "\n"
        )
        return destination
