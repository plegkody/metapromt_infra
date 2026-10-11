"""Unit tests for the tools/ssh.py CLI argument handling and offline paths.

Only code paths that never open a real SSH connection are exercised here
(--list, --check, alias validation, argument parsing).
"""

import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common import env as envlib  # noqa: E402
from tools import ssh as sshcli  # noqa: E402


def run_cli(argv):
    """Run the SSH CLI, returning (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = sshcli.main(argv)
    return code, out.getvalue(), err.getvalue()


class SshCliTestBase(unittest.TestCase):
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

    def make_server(self, name):
        os.makedirs(os.path.join(self.servers, name), exist_ok=True)

    def write_secret(self, name, text):
        with open(os.path.join(self.secrets, f"{name}.env"), "w", encoding="utf-8") as fh:
            fh.write(text)


class TestParser(SshCliTestBase):
    def test_positional_command(self):
        ns = sshcli.build_parser().parse_args(["trendkey", "uptime"])
        self.assertEqual(ns.server, "trendkey")
        self.assertEqual(ns.command, "uptime")
        self.assertFalse(ns.check)

    def test_flag_before_server(self):
        ns = sshcli.build_parser().parse_args(["--check", "trendkey"])
        self.assertTrue(ns.check)
        self.assertEqual(ns.server, "trendkey")

    def test_flag_after_server_not_swallowed(self):
        ns = sshcli.build_parser().parse_args(["trendkey", "--shell"])
        self.assertTrue(ns.shell)
        self.assertIsNone(ns.command)

    def test_command_flag(self):
        ns = sshcli.build_parser().parse_args(["trendkey", "-c", "df -h"])
        self.assertEqual(ns.command_flag, "df -h")
        self.assertIsNone(ns.command)

    def test_list_flag(self):
        ns = sshcli.build_parser().parse_args(["--list"])
        self.assertTrue(ns.list)

    def test_batch_flag(self):
        ns = sshcli.build_parser().parse_args(["trendkey", "--batch", "run.sh"])
        self.assertEqual(ns.batch, "run.sh")


class TestOfflinePaths(SshCliTestBase):
    def test_list_reports_state(self):
        self.make_server("trendkey")
        self.make_server("other")
        self.write_secret("trendkey", "SSH_HOST=h\n")
        code, out, _ = run_cli(["--list"])
        self.assertEqual(code, 0)
        self.assertIn("trendkey\tenv", out)
        self.assertIn("other\tno-env", out)

    def test_check_missing_env_returns_1(self):
        self.make_server("trendkey")
        code, _, err = run_cli(["trendkey", "--check"])
        self.assertEqual(code, 1)
        self.assertIn("Missing environment file", err)

    def test_check_ok_returns_0(self):
        self.make_server("trendkey")
        self.write_secret("trendkey", "SSH_HOST=h\nSSH_USER=root\nSSH_PASSWORD=p\n")
        code, out, _ = run_cli(["trendkey", "--check"])
        self.assertEqual(code, 0)
        self.assertIn("SSH_PASSWORD = <set>", out)
        self.assertNotIn("= p", out)

    def test_check_reports_missing_required_keys(self):
        self.make_server("trendkey")
        self.write_secret("trendkey", "SSH_HOST=h\n")
        code, _, err = run_cli(["--check", "trendkey"])
        self.assertEqual(code, 1)
        self.assertIn("SSH_USER", err)

    def test_invalid_alias_returns_2(self):
        code, _, _ = run_cli(["..", "--check"])
        self.assertEqual(code, 2)

    def test_missing_command_reaches_connect_stage(self):
        # With a valid env the tool would try to connect; we only assert that
        # argument handling gets that far by checking a missing env error first.
        self.make_server("trendkey")
        code, _, err = run_cli(["trendkey"])
        self.assertEqual(code, 1)
        self.assertIn("Missing environment file", err)

    def test_batch_missing_script_returns_1(self):
        # A missing --batch script must fail before any SSH connection is opened.
        self.make_server("trendkey")
        self.write_secret("trendkey", "SSH_HOST=h\nSSH_USER=root\nSSH_PASSWORD=p\n")
        missing = os.path.join(self.root, "nope.sh")
        code, _, err = run_cli(["trendkey", "--batch", missing])
        self.assertEqual(code, 1)
        self.assertIn("Cannot read script", err)


if __name__ == "__main__":
    unittest.main()
