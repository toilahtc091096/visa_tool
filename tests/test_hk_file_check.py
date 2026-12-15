"""web/js/hk_file_check.js (docs/hk_spec.md 3.1 + 4, step HK-F2): folder + customer form check of /web/hk.

The cases are in tests/hk_file_check_cases.js (Node); this runs them inside unittest.
Skipped when Node is not installed.
"""

import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class HkFileCheckTest(unittest.TestCase):
    def test_cases(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "hk_file_check_cases.js")],
            capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_scripts_valid_and_loaded_in_order(self):
        for name in ("hk_file_check.js", "hk_new.js"):
            proc = subprocess.run(["node", "--check", str(ROOT / "web" / "js" / name)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
        html = (ROOT / "web" / "hk.html").read_text(encoding="utf-8")
        order = [html.index(f'src="/web/js/{n}"') for n in ("hk_file_check.js", "hk.js", "hk_new.js")]
        self.assertEqual(order, sorted(order))


if __name__ == "__main__":
    unittest.main()
