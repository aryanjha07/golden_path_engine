import copy
import unittest

from pathengine.catalog import GoldenPathCatalog
from pathengine.compiler import ManifestCompiler
from pathengine.models import ApplicationIntent, Database, Exposure
from pathengine.policy import PolicyEngine


class CompilerPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.intent = ApplicationIntent(
            name="orders-api",
            database=Database.POSTGRES,
            exposure=Exposure.PUBLIC,
            autoscaling=True,
            min_replicas=2,
            max_replicas=6,
        )
        path = GoldenPathCatalog().resolve(self.intent)
        self.compiled = ManifestCompiler().compile(self.intent, path)

    def test_expected_resources_are_generated(self) -> None:
        kinds = [resource["kind"] for resource in self.compiled.resources]
        self.assertIn("Deployment", kinds)
        self.assertIn("StatefulSet", kinds)
        self.assertIn("HorizontalPodAutoscaler", kinds)
        self.assertIn("Ingress", kinds)
        self.assertIn("NetworkPolicy", kinds)

    def test_manifest_contains_no_secret_value(self) -> None:
        self.assertNotIn("kind: \"Secret\"", self.compiled.manifest)
        self.assertNotIn("CHANGE_ME", self.compiled.manifest)
        self.assertIn("PATHENGINE_DB_PASSWORD", self.compiled.prerequisites[0])

    def test_generated_resources_pass_policies(self) -> None:
        checks = PolicyEngine().evaluate(self.intent, self.compiled.resources)
        failures = [check.message for check in checks if not check.passed]
        self.assertEqual(failures, [])

    def test_latest_image_is_denied(self) -> None:
        resources = list(copy.deepcopy(self.compiled.resources))
        deployment = next(item for item in resources if item["kind"] == "Deployment")
        deployment["spec"]["template"]["spec"]["containers"][0]["image"] = "example/app:latest"
        checks = PolicyEngine().evaluate(self.intent, tuple(resources))
        explicit_tag = next(check for check in checks if check.policy == "supply_chain.explicit_image_tags")
        self.assertFalse(explicit_tag.passed)

    def test_database_service_is_cluster_ip(self) -> None:
        service = next(
            item for item in self.compiled.resources
            if item["kind"] == "Service" and item["metadata"]["name"].endswith("postgres")
        )
        self.assertEqual(service["spec"]["type"], "ClusterIP")


if __name__ == "__main__":
    unittest.main()
