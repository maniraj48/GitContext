import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.repo_loader import is_indexable, parse_github_url  # noqa: E402


class TestRepoLoader(unittest.TestCase):
    def test_parse_github_url(self):
        self.assertEqual(
            parse_github_url("https://github.com/maniraj48/knowledge-vault-ai"),
            ("maniraj48", "knowledge-vault-ai"),
        )
        self.assertEqual(
            parse_github_url("https://github.com/owner/repo.git/"),
            ("owner", "repo"),
        )

    def test_parse_rejects_non_github(self):
        with self.assertRaises(ValueError):
            parse_github_url("https://gitlab.com/owner/repo")

    def test_secrets_and_deps_never_indexed(self):
        self.assertFalse(is_indexable(Path(".env"), 100))
        self.assertFalse(is_indexable(Path("node_modules/pkg/index.js"), 100))
        self.assertFalse(is_indexable(Path("package-lock.json"), 100))
        self.assertTrue(is_indexable(Path("app/main.py"), 100))
        self.assertFalse(is_indexable(Path("app/main.py"), 10 * 1024 * 1024))


if __name__ == "__main__":
    unittest.main()
