"""Unit tests for the tools/env.py credential-management CLI."""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common import env as envlib  # noqa: E402
from tools import env as envcli  # noqa: E402


def run_cli(argv, stdin=""):
    """Run the env CLI, returning (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with mock.patch("sys.stdin", io.StringIO(stdin)), \
            redirect_stdout(out), redirect_stderr(err):
        code = envcli.main(argv)
    return code, out.getvalue(), err.getvalue()


class EnvCliTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        self.secrets = os.path.join(self.root, "secrets")
        self.servers = os.path.join(self.root, "servers")
        os.makedirs(self.secrets)
        os.makedirs(self.servers)
        self._saved = {
            envlib.SECRETS_DIR_ENV: os.environ.get(envlib.SECRETS_DIR_ENV),
            envlib.SERVERS_DIR_ENV: os.environ.get(envlib.SERVERS_DIR_ENV),
        }
        os.environ[envlib.SECRETS_DIR_ENV] = self.secrets
        os.environ[envlib.SERVERS_DIR_ENV] = self.servers

    def tearDown(self):
        for key, old in self._saved.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old
        self._tmp.cleanup()

    def make_server(self, name, example="SSH_HOST=x\nSSH_USER=root\nSSH_PASSWORD=p\n"):
        path = os.path.join(self.servers, name)
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, "env.example"), "w", encoding="utf-8") as fh:
            fh.write(example)
        return path


class TestEnvCli(EnvCliTestBase):
    def test_path(self):
        code, out, _ = run_cli(["path", "trendkey"])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), envlib.env_path("trendkey"))

    def test_list_empty(self):
        code, out, _ = run_cli(["list"])
        self.assertEqual(code, 0)
        self.assertIn("No servers", out)

    def test_init_then_show_hides_values(self):
        self.make_server("trendkey")
        code, out, _ = run_cli(["init", "trendkey"])
        self.assertEqual(code, 0)
        code, out, _ = run_cli(["show", "trendkey"])
        self.assertEqual(code, 0)
        self.assertIn("SSH_PASSWORD = <set>", out)
        self.assertNotIn("= p", out)  # raw value must never be printed

    def test_check_missing_env_returns_1(self):
        self.make_server("trendkey")
        code, _, err = run_cli(["check", "trendkey"])
        self.assertEqual(code, 1)
        self.assertIn("FAIL", err)

    def test_check_ok_returns_0(self):
        self.make_server("trendkey")
        run_cli(["init", "trendkey"])
        code, out, _ = run_cli(["check", "trendkey"])
        self.assertEqual(code, 0)
        self.assertIn("OK", out)

    def test_set_reads_value_from_stdin(self):
        self.make_server("trendkey")
        run_cli(["init", "trendkey"])
        code, _, _ = run_cli(["set", "trendkey", "SSH_HOST"], stdin="10.0.0.1\n")
        self.assertEqual(code, 0)
        self.assertEqual(envlib.read_value("trendkey", "SSH_HOST"), "10.0.0.1")

    def test_set_empty_stdin_returns_1(self):
        self.make_server("trendkey")
        run_cli(["init", "trendkey"])
        code, _, err = run_cli(["set", "trendkey", "SSH_HOST"], stdin="")
        self.assertEqual(code, 1)
        self.assertIn("No value", err)


if __name__ == "__main__":
    unittest.main()
