from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import re
from typing import Any


DNS_LABEL = re.compile(r"^[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$")
CPU_PATTERN = re.compile(r"^(?:[1-9][0-9]*m|[1-9][0-9]*)$")
MEMORY_PATTERN = re.compile(r"^[1-9][0-9]*(?:Mi|Gi)$")
IMAGE_PATTERN = re.compile(
    r"^[a-zA-Z0-9][a-zA-Z0-9._/-]*(?::[a-zA-Z0-9][a-zA-Z0-9._-]*)?$"
)


class Runtime(str, Enum):
    PYTHON = "python"
    NODE = "node"


class Workload(str, Enum):
    API = "api"
    WORKER = "worker"


class Database(str, Enum):
    NONE = "none"
    POSTGRES = "postgres"
    REDIS = "redis"


class Exposure(str, Enum):
    PRIVATE = "private"
    PUBLIC = "public"


@dataclass(frozen=True)
class ApplicationIntent:
    name: str = "generated-app"
    runtime: Runtime = Runtime.PYTHON
    framework: str = "fastapi"
    workload: Workload = Workload.API
    port: int = 8000
    exposure: Exposure = Exposure.PRIVATE
    database: Database = Database.NONE
    autoscaling: bool = False
    min_replicas: int = 1
    max_replicas: int = 3
    target_cpu_percent: int = 70
    cpu_request: str = "250m"
    cpu_limit: str = "500m"
    memory_request: str = "256Mi"
    memory_limit: str = "512Mi"
    health_path: str = "/health"
    image: str = "docker.io/library/python:3.13-alpine"
    tls_required: bool = True

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not DNS_LABEL.fullmatch(self.name):
            errors.append(
                "name must be a lowercase Kubernetes DNS label (letters, numbers, hyphens)"
            )
        if not 1 <= self.port <= 65535:
            errors.append("port must be between 1 and 65535")
        if self.workload is Workload.WORKER and self.exposure is Exposure.PUBLIC:
            errors.append("background workers cannot be publicly exposed")
        if self.min_replicas < 1:
            errors.append("min_replicas must be at least 1")
        if self.max_replicas < self.min_replicas:
            errors.append("max_replicas must be greater than or equal to min_replicas")
        if self.max_replicas > 20:
            errors.append("sandbox max_replicas cannot exceed 20")
        if not 1 <= self.target_cpu_percent <= 100:
            errors.append("target_cpu_percent must be between 1 and 100")
        if not CPU_PATTERN.fullmatch(self.cpu_request):
            errors.append("cpu_request must be an integer core count or millicpu value")
        if not CPU_PATTERN.fullmatch(self.cpu_limit):
            errors.append("cpu_limit must be an integer core count or millicpu value")
        if not MEMORY_PATTERN.fullmatch(self.memory_request):
            errors.append("memory_request must use Mi or Gi, for example 256Mi")
        if not MEMORY_PATTERN.fullmatch(self.memory_limit):
            errors.append("memory_limit must use Mi or Gi, for example 512Mi")
        if not self.health_path.startswith("/") or " " in self.health_path:
            errors.append("health_path must be an absolute URL path without spaces")
        if not IMAGE_PATTERN.fullmatch(self.image):
            errors.append("image contains unsupported characters")
        if ":" not in self.image.rsplit("/", 1)[-1]:
            errors.append("image must use an explicit version tag")
        return errors

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["runtime"] = self.runtime.value
        data["workload"] = self.workload.value
        data["database"] = self.database.value
        data["exposure"] = self.exposure.value
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ApplicationIntent":
        allowed = {item.name for item in cls.__dataclass_fields__.values()}
        unknown = set(data) - allowed
        if unknown:
            raise ValueError(f"unknown intent fields: {', '.join(sorted(unknown))}")
        values = dict(data)
        conversions = {
            "runtime": Runtime,
            "workload": Workload,
            "database": Database,
            "exposure": Exposure,
        }
        for key, enum_type in conversions.items():
            if key in values:
                values[key] = enum_type(values[key])
        intent = cls(**values)
        errors = intent.validate()
        if errors:
            raise ValueError("; ".join(errors))
        return intent

    def fingerprint(self) -> str:
        canonical = json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode()).hexdigest()[:12]

    @staticmethod
    def json_schema() -> dict[str, Any]:
        return {
            "type": "object",
            "additionalProperties": False,
            "properties": {
                "name": {"type": "string", "pattern": DNS_LABEL.pattern},
                "runtime": {"type": "string", "enum": ["python", "node"]},
                "framework": {"type": "string", "enum": ["fastapi", "flask", "express", "node"]},
                "workload": {"type": "string", "enum": ["api", "worker"]},
                "port": {"type": "integer", "minimum": 1, "maximum": 65535},
                "exposure": {"type": "string", "enum": ["private", "public"]},
                "database": {"type": "string", "enum": ["none", "postgres", "redis"]},
                "autoscaling": {"type": "boolean"},
                "min_replicas": {"type": "integer", "minimum": 1, "maximum": 20},
                "max_replicas": {"type": "integer", "minimum": 1, "maximum": 20},
                "target_cpu_percent": {"type": "integer", "minimum": 1, "maximum": 100},
                "cpu_request": {"type": "string"},
                "cpu_limit": {"type": "string"},
                "memory_request": {"type": "string"},
                "memory_limit": {"type": "string"},
                "health_path": {"type": "string"},
                "image": {"type": "string"},
                "tls_required": {"type": "boolean"},
            },
            "required": [
                "name", "runtime", "framework", "workload", "port", "exposure",
                "database", "autoscaling", "min_replicas", "max_replicas",
                "target_cpu_percent", "cpu_request", "cpu_limit", "memory_request",
                "memory_limit", "health_path", "image", "tls_required"
            ],
        }


@dataclass(frozen=True)
class ParseResult:
    intent: ApplicationIntent
    provider: str
    warnings: tuple[str, ...] = ()
    questions: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent.to_dict(),
            "provider": self.provider,
            "warnings": list(self.warnings),
            "questions": list(self.questions),
        }


@dataclass(frozen=True)
class PolicyCheck:
    policy: str
    passed: bool
    message: str
    severity: str = "error"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Plan:
    id: str
    created_at: str
    prompt: str
    intent: dict[str, Any]
    parser_provider: str
    golden_path: str
    golden_path_version: str
    manifest: str
    resources: list[str]
    checks: list[dict[str, Any]]
    warnings: list[str] = field(default_factory=list)
    prerequisites: list[str] = field(default_factory=list)
    status: str = "PLANNED"

    @classmethod
    def create(
        cls,
        *,
        prompt: str,
        intent: ApplicationIntent,
        parser_provider: str,
        golden_path: str,
        golden_path_version: str,
        manifest: str,
        resources: list[str],
        checks: list[PolicyCheck],
        warnings: list[str],
        prerequisites: list[str],
    ) -> "Plan":
        identity = {
            "intent": intent.to_dict(),
            "golden_path": golden_path,
            "golden_path_version": golden_path_version,
            "manifest": manifest,
        }
        digest = hashlib.sha256(
            json.dumps(identity, sort_keys=True).encode()
        ).hexdigest()[:12]
        status = "PLANNED" if all(c.passed or c.severity != "error" for c in checks) else "POLICY_DENIED"
        return cls(
            id=digest,
            created_at=datetime.now(timezone.utc).isoformat(),
            prompt=prompt,
            intent=intent.to_dict(),
            parser_provider=parser_provider,
            golden_path=golden_path,
            golden_path_version=golden_path_version,
            manifest=manifest,
            resources=resources,
            checks=[item.to_dict() for item in checks],
            warnings=warnings,
            prerequisites=prerequisites,
            status=status,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Plan":
        return cls(**data)


@dataclass
class Deployment:
    id: str
    plan_id: str
    application: str
    mode: str
    status: str
    created_at: str
    updated_at: str
    endpoint: str | None = None
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Deployment":
        return cls(**data)
