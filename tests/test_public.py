from contextlib import redirect_stdout
from io import StringIO
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "脚本"))
import check_public as public


class PublicFiles(unittest.TestCase):
    def test_patterns(self):
        samples = {
            "email": "reader" + "@example.org",
            "signed URL": "https://example.org/?" + "sig=" + "sample",
            "local path": "X" + ":/folder/report",
            "credential": "ghp_" + "a" * 20,
            "private host": ".".join(["192", "168", "1", "2"]),
            "private key": "-----BEGIN " + "PRIVATE KEY-----",
            "URL credentials": "https://" + "user:sample" + "@example.org",
            "assigned secret": (
                "api_key" + " = " + "synthetic"
            ),
        }
        for label, value in samples.items():
            with self.subTest(label=label):
                self.assertIn("2 " + label, public.inspect_file("demo.md", ("line\n" + value).encode()))
        self.assertEqual(public.inspect_file("demo.md", "毛利 12.345%".encode()), [])

    def test_restricted(self):
        for name in ("private/notes.md", "outputs/report.md", ".env.local", "id.pem"):
            self.assertEqual(public.inspect_file(name, b""), ["restricted path"])
        for raw in (b"\xff", b"file\0"):
            self.assertTrue(public.inspect_file("demo.md", raw))

    @unittest.skipUnless(shutil.which("git"), "Git integration requires Git")
    def test_index_is_independent(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            folder = Path(tmp)

            def git(*args):
                subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True)

            git("init", "-q")
            (folder / ".gitignore").write_text("*\n!*/\n!/.gitignore\n!/demo.md\n", "utf8")
            note = folder / "demo.md"
            value = "reader" + "@example.org"
            note.write_text(value, "utf8")
            git("add", ".gitignore", "demo.md")
            note.write_text("clean", "utf8")
            previous = public.ROOT
            self.addCleanup(setattr, public, "ROOT", previous)
            public.ROOT = folder
            with redirect_stdout(StringIO()) as log:
                self.assertEqual(public.check(False), 0)
                self.assertEqual(public.check(True), 1)
                git("add", "demo.md")
                self.assertEqual(public.check(True), 0)
                (folder / "private").mkdir()
                (folder / "private/note").write_text("fixture", "utf8")
                git("add", "-f", "private/note")
                self.assertEqual(public.check(True), 1)
            self.assertIn("1 email", log.getvalue())
            self.assertNotIn(value, log.getvalue())
