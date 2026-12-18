import tempfile
import unittest
from pathlib import Path

import git

from browser import app as browser_app


class BrowserArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo_path = Path(self.temp_dir.name)
        self.repo = git.Repo.init(self.repo_path)
        with self.repo.config_writer() as config:
            config.set_value("user", "name", "Browser Test")
            config.set_value("user", "email", "browser@example.test")

        # Keep a legacy root-level PDF in Git history, while the active archive
        # contains both a tracked and an untracked date-only snapshot.
        flyers = self.repo_path / "flyers"
        flyers.mkdir()
        (flyers / "2026-12-17.pdf").write_bytes(b"%PDF tracked snapshot")
        (self.repo_path / "legacy.pdf").write_bytes(b"%PDF legacy snapshot")
        self.repo.index.add(["flyers/2026-12-17.pdf", "legacy.pdf"])
        self.repo.index.commit("Add earlier snapshots")
        (flyers / "2026-12-18.pdf").write_bytes(b"%PDF current snapshot")
        (flyers / "not-a-date.pdf").write_bytes(b"not a snapshot")

        self.previous_repo_path = browser_app.REPO_PATH
        browser_app.set_repo_path(str(self.repo_path))
        browser_app.app.config.update(TESTING=True)
        self.client = browser_app.app.test_client()

    def tearDown(self):
        browser_app.set_repo_path(self.previous_repo_path)
        self.temp_dir.cleanup()

    def test_index_lists_only_date_named_current_archive_files(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        page = response.get_data(as_text=True)
        self.assertLess(page.index("2026-12-18"), page.index("2026-12-17"))
        self.assertNotIn("legacy.pdf", page)
        self.assertNotIn("not-a-date.pdf", page)
        self.assertIn("/flyer/2026-12-18/preview", page)
        self.assertIn("/flyer/2026-12-18/download", page)

    def test_date_route_redirects_to_history_and_keeps_git_history(self):
        response = self.client.get("/flyer/2026-12-17")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/file/flyers/2026-12-17.pdf", response.headers["Location"])
        history = self.client.get(response.headers["Location"])
        self.assertEqual(history.status_code, 200)
        self.assertIn(b"Add earlier snapshots", history.data)

    def test_current_uncommitted_snapshot_can_be_previewed_and_downloaded(self):
        preview = self.client.get("/flyer/2026-12-18/preview")
        download = self.client.get("/flyer/2026-12-18/download")

        self.assertEqual(preview.status_code, 200)
        self.assertEqual(preview.mimetype, "application/pdf")
        self.assertEqual(preview.data, b"%PDF current snapshot")
        preview.close()
        self.assertEqual(download.status_code, 200)
        self.assertIn("attachment", download.headers["Content-Disposition"])
        self.assertIn("2026-12-18.pdf", download.headers["Content-Disposition"])
        download.close()

    def test_invalid_or_missing_date_is_not_served(self):
        self.assertEqual(self.client.get("/flyer/2026-13-40/preview").status_code, 404)
        self.assertEqual(self.client.get("/flyer/2026-12-19/download").status_code, 404)

    def test_legacy_git_history_route_remains_available(self):
        response = self.client.get("/file/legacy.pdf")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Add earlier snapshots", response.data)


if __name__ == "__main__":
    unittest.main()
