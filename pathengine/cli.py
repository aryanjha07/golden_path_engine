from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from .service import PlatformEngine


def _json(value: Any) -> None:
    print(json.dumps(value, indent=2, sort_keys=True))


def _prompt(parts: list[str]) -> str:
    return " ".join(parts).strip()


def _summary(plan: Any) -> None:
    print(f"Plan {plan.id}  [{plan.status}]")
    print(f"Golden Path: {plan.golden_path}@{plan.golden_path_version}")
    print(f"Parser: {plan.parser_provider}")
    print("\nIntent")
    for key, value in plan.intent.items():
        print(f"  {key:20} {value}")
    print("\nResources")
    for resource in plan.resources:
        print(f"  + {resource}")
    print("\nPolicy checks")
    for check in plan.checks:
        mark = "PASS" if check["passed"] else "DENY"
        print(f"  [{mark}] {check['policy']}: {check['message']}")
    if plan.warnings:
        print("\nWarnings")
        for warning in plan.warnings:
            print(f"  ! {warning}")
    if plan.prerequisites:
        print("\nApply prerequisites")
        for prerequisite in plan.prerequisites:
            print(f"  - {prerequisite}")
    print(f"\nArtifacts: generated/{plan.id}/")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pathengine",
        description="Natural-language, policy-controlled Golden Path platform engine",
    )
    parser.add_argument("--state-root", help="state directory (default: .pathengine)")
    parser.add_argument("--output-root", default="generated", help="generated artifact directory")
    sub = parser.add_subparsers(dest="command", required=True)

    catalog = sub.add_parser("catalog", help="list approved Golden Paths")
    catalog.add_argument("--json", action="store_true", dest="as_json")

    parse = sub.add_parser("parse", help="translate a request into a strict intent")
    parse.add_argument("prompt", nargs="+")
    parse.add_argument("--name")
    parse.add_argument("--provider", choices=["auto", "rules", "ollama"], default="auto")
    parse.add_argument("--model")

    plan = sub.add_parser("plan", help="generate and validate an infrastructure plan")
    plan.add_argument("prompt", nargs="+")
    plan.add_argument("--name")
    plan.add_argument("--provider", choices=["auto", "rules", "ollama"], default="auto")
    plan.add_argument("--model")
    plan.add_argument("--json", action="store_true", dest="as_json")

    create = sub.add_parser("create", help="plan and optionally apply a request")
    create.add_argument("prompt", nargs="+")
    create.add_argument("--name")
    create.add_argument("--provider", choices=["auto", "rules", "ollama"], default="auto")
    create.add_argument("--model")
    create.add_argument("--apply", action="store_true")
    create.add_argument("--mode", choices=["simulate", "kubernetes"], default="simulate")
    create.add_argument("--yes", action="store_true", help="approve the apply operation")

    apply = sub.add_parser("apply", help="apply an approved plan")
    apply.add_argument("plan_id")
    apply.add_argument("--mode", choices=["simulate", "kubernetes"], default="simulate")
    apply.add_argument("--yes", action="store_true", help="required explicit approval")

    plans = sub.add_parser("plans", help="list plans")
    plans.add_argument("--json", action="store_true", dest="as_json")

    deployments = sub.add_parser("deployments", help="list deployments")
    deployments.add_argument("--json", action="store_true", dest="as_json")

    status = sub.add_parser("status", help="show a deployment")
    status.add_argument("deployment_id")

    destroy = sub.add_parser("destroy", help="destroy a deployment")
    destroy.add_argument("deployment_id")
    destroy.add_argument("--yes", action="store_true", help="required explicit approval")

    serve = sub.add_parser("serve", help="run the local dashboard")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8787)
    return parser


def run(args: argparse.Namespace) -> int:
    engine = PlatformEngine(state_root=args.state_root, output_root=args.output_root)
    if args.command == "catalog":
        paths = engine.catalog.list()
        if args.as_json:
            _json(paths)
        else:
            for path in paths:
                print(f"{path['id']:24} {path['version']:8} {path['description']}")
        return 0
    if args.command == "parse":
        result = engine.parse(
            _prompt(args.prompt), provider=args.provider, name=args.name, model=args.model
        )
        _json(result.to_dict())
        return 0
    if args.command in {"plan", "create"}:
        plan = engine.plan(
            _prompt(args.prompt), provider=args.provider, name=args.name, model=args.model
        )
        if args.command == "plan" and args.as_json:
            data = plan.to_dict()
            data.pop("manifest", None)
            _json(data)
        else:
            _summary(plan)
        if args.command == "create" and args.apply:
            deployment = engine.apply(plan.id, mode=args.mode, approved=args.yes)
            print("\nDeployment")
            _json(deployment.to_dict())
        return 0 if plan.status != "POLICY_DENIED" else 2
    if args.command == "apply":
        deployment = engine.apply(args.plan_id, mode=args.mode, approved=args.yes)
        _json(deployment.to_dict())
        return 0
    if args.command == "plans":
        plans = engine.store.list_plans()
        if args.as_json:
            _json([{k: v for k, v in item.to_dict().items() if k != "manifest"} for item in plans])
        else:
            for item in plans:
                print(f"{item.id}  {item.status:14} {item.golden_path:24} {item.intent['name']}")
        return 0
    if args.command == "deployments":
        deployments = engine.store.list_deployments()
        if args.as_json:
            _json([item.to_dict() for item in deployments])
        else:
            for item in deployments:
                print(f"{item.id}  {item.status:10} {item.mode:10} {item.application}")
        return 0
    if args.command == "status":
        _json(engine.store.get_deployment(args.deployment_id).to_dict())
        return 0
    if args.command == "destroy":
        _json(engine.destroy(args.deployment_id, approved=args.yes).to_dict())
        return 0
    if args.command == "serve":
        from .web import serve

        serve(engine, host=args.host, port=args.port)
        return 0
    return 1


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        raise SystemExit(run(args))
    except (KeyError, ValueError, RuntimeError, PermissionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
