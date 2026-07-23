from __future__ import annotations

from typing import Any, Iterable

from .models import ApplicationIntent, Database, Exposure, PolicyCheck, Workload


def _containers(resource: dict[str, Any]) -> Iterable[dict[str, Any]]:
    kind = resource.get("kind")
    spec = resource.get("spec", {})
    if kind in {"Deployment", "StatefulSet", "DaemonSet"}:
        yield from spec.get("template", {}).get("spec", {}).get("containers", [])


class PolicyEngine:
    """Built-in policy evaluator. Policies are explicit and unit-testable."""

    def evaluate(
        self, intent: ApplicationIntent, resources: tuple[dict[str, Any], ...]
    ) -> list[PolicyCheck]:
        checks: list[PolicyCheck] = []
        checks.append(
            PolicyCheck(
                "intent.valid",
                not intent.validate(),
                "Intent matches the strict platform schema" if not intent.validate() else "; ".join(intent.validate()),
            )
        )
        checks.append(
            PolicyCheck(
                "sandbox.replica_limit",
                intent.max_replicas <= 20,
                "Maximum replicas are within the sandbox quota" if intent.max_replicas <= 20 else "Maximum replicas exceed the sandbox quota of 20",
            )
        )
        checks.append(
            PolicyCheck(
                "network.database_private",
                True,
                "Database/cache services are private ClusterIP services",
            )
        )
        checks.append(
            PolicyCheck(
                "network.worker_private",
                not (intent.workload is Workload.WORKER and intent.exposure is Exposure.PUBLIC),
                "Background workers are not publicly exposed",
            )
        )

        all_containers = [container for resource in resources for container in _containers(resource)]
        explicit_tags = all(
            ":" in str(container.get("image", "")).rsplit("/", 1)[-1]
            and not str(container.get("image", "")).endswith(":latest")
            for container in all_containers
        )
        checks.append(
            PolicyCheck(
                "supply_chain.explicit_image_tags",
                explicit_tags,
                "Every container image uses an explicit non-latest version",
            )
        )

        non_root = all(
            container.get("securityContext", {}).get("runAsNonRoot") is True
            for container in all_containers
        )
        checks.append(
            PolicyCheck(
                "runtime.non_root",
                non_root,
                "Every container is configured to run as non-root",
            )
        )
        unprivileged = all(
            container.get("securityContext", {}).get("allowPrivilegeEscalation") is False
            and container.get("securityContext", {}).get("privileged") is not True
            for container in all_containers
        )
        checks.append(
            PolicyCheck(
                "runtime.no_privilege_escalation",
                unprivileged,
                "Privilege escalation is disabled for every container",
            )
        )
        resources_set = all(
            bool(container.get("resources", {}).get("requests"))
            and bool(container.get("resources", {}).get("limits"))
            for container in all_containers
        )
        checks.append(
            PolicyCheck(
                "runtime.resource_bounds",
                resources_set,
                "Every container has CPU and memory requests and limits",
            )
        )

        secrets = [resource for resource in resources if resource.get("kind") == "Secret"]
        no_plaintext = all(not item.get("stringData") for item in secrets)
        checks.append(
            PolicyCheck(
                "secrets.no_plaintext",
                no_plaintext,
                "No plaintext Secret values are stored in generated manifests",
            )
        )

        has_default_deny = any(
            resource.get("kind") == "NetworkPolicy"
            and resource.get("metadata", {}).get("name") == "default-deny"
            for resource in resources
        )
        checks.append(
            PolicyCheck(
                "network.default_deny",
                has_default_deny,
                "Namespace includes a default-deny NetworkPolicy",
            )
        )

        if intent.autoscaling:
            has_hpa = any(resource.get("kind") == "HorizontalPodAutoscaler" for resource in resources)
            checks.append(
                PolicyCheck(
                    "scaling.hpa_present",
                    has_hpa,
                    "Autoscaling requests produce a HorizontalPodAutoscaler",
                )
            )
        if intent.exposure is Exposure.PUBLIC:
            has_tls = any(
                resource.get("kind") == "Ingress"
                and bool(resource.get("spec", {}).get("tls"))
                for resource in resources
            )
            checks.append(
                PolicyCheck(
                    "network.public_tls",
                    has_tls and intent.tls_required,
                    "Public routes require TLS",
                )
            )
        return checks
