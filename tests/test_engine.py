from pathlib import Path
import tempfile
import unittest

from pathengine.service import PlatformEngine


class EngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        self.engine = PlatformEngine(
            state_root=root / "state",
            output_root=root / "generated",
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_end_to_end_simulation(self) -> None:
        plan = self.engine.plan(
            "Create a private Python API called catalog-api",
            provider="rules",
        )
        self.assertEqual(plan.status, "PLANNED")
        deployment = self.engine.apply(plan.id, mode="simulate", approved=True)
        self.assertEqual(deployment.status, "READY")
        destroyed = self.engine.destroy(deployment.id, approved=True)
        self.assertEqual(destroyed.status, "DESTROYED")

    def test_apply_requires_approval(self) -> None:
        plan = self.engine.plan("Create a Python API called safe-api", provider="rules")
        with self.assertRaises(PermissionError):
            self.engine.apply(plan.id, mode="simulate", approved=False)

    def test_plan_artifacts_are_written(self) -> None:
        plan = self.engine.plan("Create a Node API called web-api", provider="rules")
        directory = Path(self.temporary.name) / "generated" / plan.id
        self.assertTrue((directory / "manifest.yaml").is_file())
        self.assertTrue((directory / "intent.json").is_file())
        self.assertTrue((directory / "plan.json").is_file())

    def test_same_input_has_stable_plan_id(self) -> None:
        prompt = "Create a Python API called stable-api"
        first = self.engine.plan(prompt, provider="rules")
        second = self.engine.plan(prompt, provider="rules")
        self.assertEqual(first.id, second.id)

    def test_unknown_catalog_combination_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "no approved Golden Path"):
            self.engine.plan(
                "Create a Node background worker called jobs with Redis",
                provider="rules",
            )


if __name__ == "__main__":
    unittest.main()
