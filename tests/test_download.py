import os
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DownloadScriptTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.work_dir = Path(self.temp_dir.name)
        self.bin_dir = self.work_dir / "bin"
        self.bin_dir.mkdir()
        self.source = self.work_dir / "download.pdf"
        self.source.write_bytes(b"%PDF original revision")

        curl = self.bin_dir / "curl"
        curl.write_text(
            "#!/usr/bin/env bash\n"
            "while [[ $# -gt 0 ]]; do\n"
            "  if [[ $1 == '-o' ]]; then\n"
            "    cp \"$FAKE_CURL_SOURCE\" \"$2\"\n"
            "    exit 0\n"
            "  fi\n"
            "  shift\n"
            "done\n"
            "exit 1\n"
        )
        curl.chmod(0o755)

        file_command = self.bin_dir / "file"
        file_command.write_text("#!/usr/bin/env bash\nprintf 'application/pdf\\n'\n")
        file_command.chmod(0o755)

        date = self.bin_dir / "date"
        date.write_text(
            "#!/usr/bin/env bash\n"
            "if [[ $* == '-u +%F' ]]; then printf '%s\\n' \"$FAKE_DATE\"; "
            "else exec /usr/bin/date \"$@\"; fi\n"
        )
        date.chmod(0o755)

        self.env = os.environ.copy()
        self.env.update(
            {
                "PATH": f"{self.bin_dir}{os.pathsep}{self.env['PATH']}",
                "FAKE_CURL_SOURCE": str(self.source),
                "FAKE_DATE": "2026-12-26",
            }
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def run_download(self):
        return subprocess.run(
            [str(ROOT / "download.sh"), "https://example.test/flyer.pdf"],
            cwd=self.work_dir,
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        )

    def test_skips_unchanged_pdf_and_saves_changed_revision(self):
        self.run_download()
        flyers = self.work_dir / "flyers"
        original = flyers / "2026-12-26.pdf"
        self.assertEqual(original.read_bytes(), b"%PDF original revision")

        self.env["FAKE_DATE"] = "2026-12-27"
        unchanged = self.run_download()
        self.assertIn("PDF is unchanged", unchanged.stdout)
        self.assertEqual(sorted(path.name for path in flyers.iterdir()), ["2026-12-26.pdf"])

        self.source.write_bytes(b"%PDF updated revision")
        self.env["FAKE_DATE"] = "2026-12-28"
        changed = self.run_download()
        self.assertIn("Saved", changed.stdout)
        self.assertEqual(
            sorted(path.name for path in flyers.iterdir()),
            ["2026-12-26.pdf", "2026-12-28.pdf"],
        )
        self.assertEqual((flyers / "2026-12-28.pdf").read_bytes(), b"%PDF updated revision")


if __name__ == "__main__":
    unittest.main()
