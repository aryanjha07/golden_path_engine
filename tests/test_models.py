import unittest

from pathengine.models import ApplicationIntent, Database, Exposure, Runtime, Workload


class ApplicationIntentTests(unittest.TestCase):
    def test_defaults_are_valid(self) -> None:
        self.assertEqual(ApplicationIntent().validate(), [])

    def test_rejects_unknown_fields(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown intent fields"):
            ApplicationIntent.from_dict({"name": "valid", "shell_command": "rm -rf /"})

    def test_rejects_public_worker(self) -> None:
        intent = ApplicationIntent(workload=Workload.WORKER, exposure=Exposure.PUBLIC)
        self.assertIn("background workers cannot be publicly exposed", intent.validate())

    def test_requires_explicit_image_tag(self) -> None:
        intent = ApplicationIntent(image="docker.io/library/python")
        self.assertIn("image must use an explicit version tag", intent.validate())

    def test_round_trip(self) -> None:
        original = ApplicationIntent(
            name="orders-api",
            runtime=Runtime.NODE,
            framework="express",
            database=Database.POSTGRES,
            port=3000,
        )
        self.assertEqual(ApplicationIntent.from_dict(original.to_dict()), original)


if __name__ == "__main__":
    unittest.main()
