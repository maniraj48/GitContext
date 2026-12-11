import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.chunker import chunk_file  # noqa: E402

PYTHON_SRC = '''"""Auth module."""


def login(username, password):
    return verify(username, password)


class UserService:
    def get_user(self, user_id):
        return self.db.get(user_id)
'''

JS_SRC = """export function handleLogin(req, res) {
  return res.json({ ok: true });
}

export const logout = async (req, res) => {
  return res.json({ ok: true });
};
"""


class TestChunker(unittest.TestCase):
    def test_python_function_and_method_chunks(self):
        chunks = chunk_file("auth.py", PYTHON_SRC)
        symbols = {c.symbol for c in chunks}
        self.assertIn("login", symbols)
        self.assertIn("UserService", symbols)
        self.assertIn("UserService.get_user", symbols)
        login = next(c for c in chunks if c.symbol == "login")
        self.assertEqual(login.chunk_type, "function")
        self.assertLessEqual(login.start_line, login.end_line)

    def test_js_function_chunks(self):
        chunks = chunk_file("routes.js", JS_SRC)
        symbols = {c.symbol for c in chunks}
        self.assertIn("handleLogin", symbols)
        self.assertIn("logout", symbols)

    def test_markdown_sections(self):
        chunks = chunk_file("README.md", "# Title\nhello\n\n## Setup\nrun it\n")
        headings = {c.symbol for c in chunks}
        self.assertIn("Title", headings)
        self.assertIn("Setup", headings)


if __name__ == "__main__":
    unittest.main()
