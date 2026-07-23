from __future__ import annotations

from dataclasses import asdict, dataclass

from .models import ApplicationIntent, Database, Runtime, Workload


@dataclass(frozen=True)
class GoldenPath:
    id: str
    version: str
    title: str
    description: str
    runtime: Runtime
    workload: Workload
    database: Database

    def matches(self, intent: ApplicationIntent) -> bool:
        return (
            self.runtime is intent.runtime
            and self.workload is intent.workload
            and self.database is intent.database
        )

    def to_dict(self) -> dict[str, str]:
        data = asdict(self)
        data["runtime"] = self.runtime.value
        data["workload"] = self.workload.value
        data["database"] = self.database.value
        return data


class GoldenPathCatalog:
    def __init__(self) -> None:
        self.paths = (
            GoldenPath(
                "python-api",
                "1.0.0",
                "Python API",
                "Secure Python API with health checks and optional autoscaling",
                Runtime.PYTHON,
                Workload.API,
                Database.NONE,
            ),
            GoldenPath(
                "python-api-postgres",
                "1.0.0",
                "Python API + PostgreSQL",
                "Python API with a private PostgreSQL StatefulSet",
                Runtime.PYTHON,
                Workload.API,
                Database.POSTGRES,
            ),
            GoldenPath(
                "python-worker-redis",
                "1.0.0",
                "Python worker + Redis",
                "Private Python worker backed by authenticated Redis",
                Runtime.PYTHON,
                Workload.WORKER,
                Database.REDIS,
            ),
            GoldenPath(
                "node-api",
                "1.0.0",
                "Node API",
                "Secure Node API with health checks and optional autoscaling",
                Runtime.NODE,
                Workload.API,
                Database.NONE,
            ),
            GoldenPath(
                "node-api-postgres",
                "1.0.0",
                "Node API + PostgreSQL",
                "Node API with a private PostgreSQL StatefulSet",
                Runtime.NODE,
                Workload.API,
                Database.POSTGRES,
            ),
        )

    def resolve(self, intent: ApplicationIntent) -> GoldenPath:
        for path in self.paths:
            if path.matches(intent):
                return path
        supported = ", ".join(item.id for item in self.paths)
        raise ValueError(
            f"no approved Golden Path supports {intent.runtime.value}/{intent.workload.value}/"
            f"{intent.database.value}; available paths: {supported}"
        )

    def list(self) -> list[dict[str, str]]:
        return [item.to_dict() for item in self.paths]
