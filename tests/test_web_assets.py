from pathlib import Path
import unittest

import pathengine.web


class WebAssetTests(unittest.TestCase):
    def test_dashboard_assets_exist(self) -> None:
        root = Path(pathengine.web.STATIC)
        for filename in ("index.html", "app.js", "styles.css"):
            self.assertTrue((root / filename).is_file(), filename)

    def test_dashboard_does_not_use_inline_script(self) -> None:
        html = (Path(pathengine.web.STATIC) / "index.html").read_text()
        self.assertNotIn("<script>", html)
        self.assertIn('src="/app.js"', html)


if __name__ == "__main__":
    unittest.main()
