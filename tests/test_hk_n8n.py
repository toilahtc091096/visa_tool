"""n8n workflows of the HK flow (scripts/hk_build_n8n.py -> n8n-flow/patched-hk/, docs/hk_spec.md HK-F3).

- the files in n8n-flow/patched-hk/ (gitignored, what gets imported) match a fresh build (rebuild after editing hk/n8n_src/);
- wiring: every Switch output of WF-HK-01 reaches its reader and the Merge, errors go to Build Error;
- the Code nodes run in Node (tests/hk_n8n_lib_cases.js, tests/hk_n8n_flow_cases.js).
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import hk_build_n8n as build  # noqa: E402


class HkN8nTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wfs = {w["name"]: w for w in build.build_all().values()}

    @unittest.skipUnless(build.OUT.is_dir(), "n8n-flow/patched-hk/ not built here (n8n-flow/ is gitignored)")
    def test_built_files_are_fresh(self):
        built = build.build_all()
        for name, wf in built.items():
            path = build.OUT / name
            self.assertTrue(path.is_file(), f"thiếu {path.name}: chạy python scripts/hk_build_n8n.py")
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), wf, f"{name} cũ: chạy python scripts/hk_build_n8n.py")
        self.assertEqual({p.name for p in build.OUT.glob("*.json")}, set(built))

    def test_wf01_wiring(self):
        w = self.wfs["WF-HK-01 Classify"]
        nodes = {n["name"]: n for n in w["nodes"]}
        conn = w["connections"]
        lib = (ROOT / "hk" / "n8n_src" / "hk_lib.js").read_text(encoding="utf-8")
        self.assertIn("const HK_GROUPS = [" + ", ".join(f"'{g}'" for g in build.GROUPS) + "];", lib)
        outs = conn["Switch Group"]["main"]
        self.assertEqual(len(outs), len(build.GROUPS))
        self.assertEqual(nodes["Merge Read"]["parameters"]["numberInputs"], len(build.GROUPS))
        targets = [o[0]["node"] for o in outs]
        for i, (name, wf_id, _) in enumerate(build.READERS):
            self.assertEqual(targets[i], f"Call '{name}'")
            self.assertEqual(nodes[targets[i]]["parameters"]["workflowId"]["value"], wf_id)
            self.assertEqual(conn[targets[i]]["main"][0], [{"node": "Merge Read", "type": "main", "index": i}])
            self.assertEqual(conn[targets[i]]["main"][1][0]["node"], "Build Error")
        self.assertEqual(outs[-1], [{"node": "Merge Read", "type": "main", "index": len(build.GROUPS) - 1}])
        for n in w["nodes"]:                                        # every node that may route errors does so
            if n.get("onError") == "continueErrorOutput":
                self.assertEqual(conn[n["name"]]["main"][1][0]["node"], "Build Error", n["name"])
        # side branches above the main one (v1 order): progress before the work
        self.assertEqual(conn["Validate Input"]["main"][0][0]["node"], "Progress: start")
        self.assertEqual(conn["Build Error"]["main"][0][0]["node"], "Progress: error")

    def test_ids_and_webhook(self):
        ids = [w["id"] for w in self.wfs.values()]
        self.assertEqual(len(ids), len(set(ids)))
        hook = next(n for n in self.wfs["WF-HK-00 Web Start"]["nodes"] if n["type"].endswith("webhook"))
        self.assertEqual(hook["parameters"]["path"], "visa-hk-start")
        cred = next(n for n in self.wfs["WF-HK-10 Passport"]["nodes"] if n["name"] == "Read Document")["credentials"]
        self.assertIn("openAiApi", cred)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_code_nodes_in_node(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, wf in build.build_all().items():
                Path(tmp, name).write_text(json.dumps(wf, ensure_ascii=False), encoding="utf-8")
            for script, args in (("hk_n8n_lib_cases.js", []), ("hk_n8n_flow_cases.js", [tmp])):
                proc = subprocess.run(["node", str(ROOT / "tests" / script), *args], capture_output=True, text=True,
                                      encoding="utf-8", cwd=ROOT, timeout=60)
                self.assertEqual(proc.returncode, 0, script + ": " + proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
