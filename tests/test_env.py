"""Unit tests for common.env — per-server credential file handling."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common import env as envlib  # noqa: E402


class EnvTestBase(unittest.TestCase):
    """Provides an isolated secrets/ and servers/ directory per test."""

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

    def write_secret(self, name, text):
        path = os.path.join(self.secrets, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def make_server(self, name, example=None):
        path = os.path.join(self.servers, name)
        os.makedirs(path, exist_ok=True)
        if example is not None:
            with open(os.path.join(path, "env.example"), "w", encoding="utf-8") as fh:
                fh.write(example)
        return path


class TestLoadEnv(EnvTestBase):
    def test_basic(self):
        path = self.write_secret("s.env", "A=1\nB=2\n")
        self.assertEqual(envlib.load_env(path), {"A": "1", "B": "2"})

    def test_quotes_stripped(self):
        path = self.write_secret("s.env", 'PWD="p @ ss"\nX=\'q#1\'\n')
        self.assertEqual(envlib.load_env(path), {"PWD": "p @ ss", "X": "q#1"})

    def test_inline_comment_preserved_in_value(self):
        path = self.write_secret("s.env", "PW=abc#def\n")
        self.assertEqual(envlib.load_env(path)["PW"], "abc#def")

    def test_blank_and_comment_lines_ignored(self):
        path = self.write_secret("s.env", "\n# comment\n  A = 1  \nnoequals\n")
        self.assertEqual(envlib.load_env(path), {"A": "1"})

    def test_bom_is_tolerated(self):
        path = self.write_secret("s.env", "\ufeffA=1\n")
        self.assertEqual(envlib.load_env(path), {"A": "1"})

    def test_missing_file_raises(self):
        with self.assertRaises(envlib.ServerEnvError):
            envlib.load_env(os.path.join(self.secrets, "nope.env"))

    def test_read_value(self):
        self.write_secret("trendkey.env", "SSH_USER=root\n")
        self.assertEqual(envlib.read_value("trendkey", "SSH_USER"), "root")
        self.assertEqual(envlib.read_value("trendkey", "MISSING"), "")


class TestPathsAndAliases(EnvTestBase):
    def test_env_path_uses_secrets_override(self):
        self.assertEqual(
            envlib.env_path("trendkey"),
            os.path.join(self.secrets, "trendkey.env"),
        )

    def test_valid_aliases(self):
        for alias in ("trendkey", "srv-1", "a.b_c", "A9"):
            self.assertEqual(envlib.validate_alias(alias), alias)

    def test_invalid_aliases_rejected(self):
        for alias in ("", "..", "a/b", "../x", "a\\b", "-x"):
            with self.assertRaises(envlib.ServerEnvError):
                envlib.validate_alias(alias)

    def test_env_path_rejects_traversal(self):
        with self.assertRaises(envlib.ServerEnvError):
            envlib.env_path("../evil")


class TestWriteAndSet(EnvTestBase):
    def test_write_env_roundtrip(self):
        path = os.path.join(self.secrets, "s.env")
        envlib.write_env(path, {"A": "1", "B": "two"})
        self.assertEqual(envlib.load_env(path), {"A": "1", "B": "two"})

    def test_set_key_creates_file(self):
        envlib.set_key("trendkey", "SSH_HOST", "1.2.3.4")
        self.assertEqual(
            envlib.load_env(envlib.env_path("trendkey")), {"SSH_HOST": "1.2.3.4"}
        )

    def test_set_key_updates_in_place(self):
        self.write_secret("trendkey.env", "SSH_HOST=old\nSSH_USER=root\n")
        envlib.set_key("trendkey", "SSH_HOST", "new")
        self.assertEqual(
            envlib.load_env(envlib.env_path("trendkey")),
            {"SSH_HOST": "new", "SSH_USER": "root"},
        )

    def test_set_key_preserves_comments_and_order(self):
        self.write_secret("trendkey.env", "# head\nSSH_HOST=old\n\nSSH_USER=root\n")
        envlib.set_key("trendkey", "SSH_HOST", "new")
        with open(envlib.env_path("trendkey"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertTrue(text.startswith("# head\nSSH_HOST=new\n"))
        self.assertIn("SSH_USER=root", text)

    def test_set_key_appends_when_absent(self):
        self.write_secret("trendkey.env", "SSH_HOST=old\n")
        envlib.set_key("trendkey", "SSH_PORT", "22")
        self.assertEqual(
            envlib.load_env(envlib.env_path("trendkey")),
            {"SSH_HOST": "old", "SSH_PORT": "22"},
        )


class TestValidateSsh(EnvTestBase):
    def test_ok(self):
        envlib.validate_ssh(
            {"SSH_HOST": "h", "SSH_USER": "u", "SSH_PASSWORD": "p"}
        )

    def test_missing_reports_names_only(self):
        with self.assertRaises(envlib.ServerEnvError) as ctx:
            envlib.validate_ssh({"SSH_HOST": "h"})
        message = str(ctx.exception)
        self.assertIn("SSH_USER", message)
        self.assertIn("SSH_PASSWORD", message)


class TestDiscovery(EnvTestBase):
    def test_list_servers_sorted_and_filtered(self):
        self.make_server("beta")
        self.make_server("alpha")
        self.write_secret("note.txt", "x")  # not a dir under servers/
        self.assertEqual(envlib.list_servers(), ["alpha", "beta"])

    def test_has_secrets_and_servers_with_secrets(self):
        self.make_server("alpha")
        self.make_server("beta")
        self.write_secret("beta.env", "A=1\n")
        self.assertTrue(envlib.has_secrets("beta"))
        self.assertFalse(envlib.has_secrets("alpha"))
        self.assertEqual(envlib.servers_with_secrets(), ["beta"])


class TestInitFromExample(EnvTestBase):
    def test_init_creates_secrets_from_example(self):
        self.make_server("trendkey", "SSH_HOST=change_me\nSSH_USER=root\n")
        path = envlib.init_from_example("trendkey")
        self.assertEqual(path, envlib.env_path("trendkey"))
        self.assertEqual(
            envlib.load_env(path), {"SSH_HOST": "change_me", "SSH_USER": "root"}
        )

    def test_init_refuses_overwrite(self):
        self.make_server("trendkey", "A=1\n")
        envlib.init_from_example("trendkey")
        with self.assertRaises(envlib.ServerEnvError):
            envlib.init_from_example("trendkey")

    def test_init_force_overwrites(self):
        self.make_server("trendkey", "A=1\n")
        envlib.init_from_example("trendkey")
        envlib.set_key("trendkey", "A", "2")
        envlib.init_from_example("trendkey", overwrite=True)
        self.assertEqual(envlib.read_value("trendkey", "A"), "1")

    def test_init_missing_example_raises(self):
        self.make_server("trendkey")
        with self.assertRaises(envlib.ServerEnvError):
            envlib.init_from_example("trendkey")


if __name__ == "__main__":
    unittest.main()
