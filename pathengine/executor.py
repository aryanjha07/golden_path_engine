from __future__ import annotations

from datetime import datetime, timezone
import os
import shutil
import subprocess
from typing import Any

from .compiler import dump_yaml_documents
from .models import Database, Deployment, Plan
from .state import StateStore


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Executor:
    def __init__(self, store: StateStore) -> None:
        self.store = store

    def apply(self, plan: Plan, *, mode: str = "simulate", approved: bool = False) -> Deployment:
        if plan.status == "POLICY_DENIED":
            raise ValueError("policy-denied plans cannot be applied")
        if not approved:
            raise PermissionError("explicit approval is required before apply")
        if mode not in {"simulate", "kubernetes"}:
            raise ValueError("mode must be simulate or kubernetes")

        deployment_id = f"dep-{plan.id}"
        created = _now()
        if mode == "simulate":
            deployment = Deployment(
                deployment_id,
                plan.id,
                plan.intent["name"],
                mode,
                "READY",
                created,
                created,
                endpoint=f"http://{plan.intent['name']}.sandbox.local" if plan.intent["exposure"] == "public" else None,
                message="Simulation completed; no external infrastructure was changed",
            )
            self.store.save_deployment(deployment)
            return deployment

        kubectl = shutil.which("kubectl")
        if not kubectl:
            raise RuntimeError("kubectl is not installed; use --mode simulate or install kubectl")
        manifest = self._with_runtime_secret(plan)
        process = subprocess.run(
            [kubectl, "apply", "-f", "-"],
            input=manifest,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        if process.returncode != 0:
            raise RuntimeError(f"kubectl apply failed: {process.stderr.strip()}")
        endpoint = None
        if plan.intent["workload"] == "api":
            endpoint = (
                f"https://{plan.intent['name']}.sandbox.local"
                if plan.intent["exposure"] == "public"
                else f"kubectl -n gp-{plan.intent['name']} port-forward service/{plan.intent['name']} 8080:80"
            )
        deployment = Deployment(
            deployment_id,
            plan.id,
            plan.intent["name"],
            mode,
            "APPLIED",
            created,
            _now(),
            endpoint=endpoint,
            message=process.stdout.strip(),
        )
        self.store.save_deployment(deployment)
        return deployment

    def _with_runtime_secret(self, plan: Plan) -> str:
        database = Database(plan.intent["database"])
        if database is Database.NONE:
            return plan.manifest
        if database is Database.POSTGRES:
            env_name = "PATHENGINE_DB_PASSWORD"
            secret_name = f"{plan.intent['name']}-db-credentials"
        else:
            env_name = "PATHENGINE_REDIS_PASSWORD"
            secret_name = f"{plan.intent['name']}-redis-credentials"
        value = os.getenv(env_name)
        if not value:
            raise RuntimeError(f"{env_name} must be set for Kubernetes apply")
        if len(value) < 12:
            raise RuntimeError(f"{env_name} must contain at least 12 characters")
        resource: dict[str, Any] = {
            "apiVersion": "v1",
            "kind": "Secret",
            "metadata": {"name": secret_name, "namespace": f"gp-{plan.intent['name']}"},
            "type": "Opaque",
            "stringData": {"password": value},
        }
        return plan.manifest + "---\n" + dump_yaml_documents([resource])

    def destroy(self, deployment: Deployment, *, approved: bool = False) -> Deployment:
        if not approved:
            raise PermissionError("explicit approval is required before destroy")
        if deployment.status == "DESTROYED":
            return deployment
        if deployment.mode == "kubernetes":
            kubectl = shutil.which("kubectl")
            if not kubectl:
                raise RuntimeError("kubectl is required to destroy this deployment")
            process = subprocess.run(
                [kubectl, "delete", "namespace", f"gp-{deployment.application}", "--wait=false"],
                text=True,
                capture_output=True,
                timeout=60,
                check=False,
            )
            if process.returncode != 0:
                raise RuntimeError(f"kubectl delete failed: {process.stderr.strip()}")
            message = process.stdout.strip()
        else:
            message = "Simulation destroyed; no external infrastructure was changed"
        deployment.status = "DESTROYED"
        deployment.updated_at = _now()
        deployment.message = message
        self.store.save_deployment(deployment)
        return deployment
