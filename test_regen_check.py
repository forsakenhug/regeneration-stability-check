import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).with_name("regen_check.py")


class RegenCheckTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def snapshot(self, name, files):
        root = self.root / name
        root.mkdir()
        for relative, content in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        return root

    def check(self, *paths):
        return subprocess.run([sys.executable, "-B", str(CLI), *map(str, paths)],
                              capture_output=True, text=True, timeout=8)

    def test_repeated_generated_tail_changes_on_each_pass(self):
        snapshots = []
        for n in range(1, 4):
            # Synthetic output growth, not a C# parser implementation.
            text = b"#region ref:src.txt\n#region inner\nint a;\n#endregion\n"
            text += n * b"int b;\n#endregion\n" + b"class End;\n"
            snapshots.append(self.snapshot(str(n), {"m.cs": text}))
        proc = self.check(*snapshots)
        self.assertEqual(proc.returncode, 1)
        diffs = json.loads(proc.stdout)["drift"]
        self.assertEqual([(d["current"], d["changed"]) for d in diffs], [(2, ["m.cs"]), (3, ["m.cs"])])

    def test_same_generated_snapshot_content_is_stable(self):
        a = self.snapshot("one", {"sub/m.cs": b"generated\r\n"})
        b = self.snapshot("two", {"sub/m.cs": b"generated\r\n"})
        self.assertEqual(json.loads(self.check(a, b).stdout), {"stable": True, "drift": []})

    def test_new_removed_and_same_length_changed(self):
        a = self.snapshot("one", {"gone": b"1", "stay": b"xyz"})
        b = self.snapshot("two", {"new": b"1", "stay": b"abc"})
        self.assertEqual(json.loads(self.check(a, b).stdout)["drift"], [
            {"previous": 1, "current": 2, "added": ["new"], "removed": ["gone"], "changed": ["stay"]}])

    def test_ignores_base_snapshot_metadata_but_not_line_endings(self):
        a = self.snapshot("one", {"file": b"same\r\n"})
        b = self.snapshot("two", {"file": b"same\n"})
        self.assertEqual(self.check(a, b).returncode, 1)

    def test_empty_snapshot_cannot_report_success(self):
        a = self.snapshot("one", {})
        b = self.snapshot("two", {"file": b"x"})
        self.assertEqual(self.check(a, b).returncode, 2)

    def test_same_path_twice_is_not_two_runs(self):
        a = self.snapshot("one", {"file": b"x"})
        self.assertEqual(self.check(a, a).returncode, 2)

    def test_single_pass_has_no_comparison(self):
        a = self.snapshot("one", {"file": b"x"})
        self.assertEqual(self.check(a).returncode, 2)

    def test_change_past_first_read_chunk_is_detected(self):
        a = self.snapshot("one", {"file": b"x" * 65536 + b"a"})
        b = self.snapshot("two", {"file": b"x" * 65536 + b"b"})
        self.assertEqual(self.check(a, b).returncode, 1)
