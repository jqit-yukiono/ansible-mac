"""Tests for scripts/thunderbird.py. Run: python -m unittest discover -s scripts -p 'test_*.py'."""

import contextlib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import thunderbird  # noqa: E402

HOME = "/Users/example"
PREFS = "\n".join(
    [
        "// Mozilla User Preferences",
        'user_pref("mail.accountmanager.accounts", "account1,account2");',
        'user_pref("mail.server.server1.hostname", "imap.example.com");',
        'user_pref("mail.server.server1.userName", "someone@example.com");',
        'user_pref("mail.server.server1.authMethod", 10);',
        'user_pref("mail.server.server1.directory-rel", "[ProfD]ImapMail/imap.example.com");',
        'user_pref("mail.server.server1.directory", "/Users/example/Library/x/ImapMail");',
        'user_pref("mail.identity.id1.sig_file", "/Users/example/Documents/sig.txt");',
        'user_pref("ldap_2.servers.AddressBook.carddav.token", "sync-token-value");',
        'user_pref("ldap_2.servers.AddressBook.carddav.url", "https://dav.example.com/");',
        'user_pref("calendar.registry.abc.uri", "https://cal.example.com/");',
        'user_pref("calendar.registry.abc.lastsync", 12345);',
        'user_pref("app.update.lastUpdateTime.x", 1);',
        'user_pref("datareporting.policy.dataSubmissionPolicyAcceptedVersion", 2);',
        'user_pref("mail.pane_config.dynamic", 2);',
        'user_pref("some.service.password", "hunter2");',
    ]
)


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = thunderbird.main(list(argv))
    return code, out.getvalue()


class BuildUserJs(unittest.TestCase):
    def test_keeps_settings_and_drops_secrets_state_and_paths(self):
        content, skipped = thunderbird.build_user_js(PREFS, HOME)
        self.assertTrue(content.startswith(thunderbird.MARKER))
        for kept in (
            "mail.server.server1.hostname",
            "mail.server.server1.authMethod",
            "mail.server.server1.directory-rel",
            "ldap_2.servers.AddressBook.carddav.url",
            "calendar.registry.abc.uri",
            "mail.pane_config.dynamic",
        ):
            self.assertIn('user_pref("%s"' % kept, content)
        for dropped in (
            "mail.server.server1.directory",
            "mail.identity.id1.sig_file",
            "ldap_2.servers.AddressBook.carddav.token",
            "calendar.registry.abc.lastsync",
            "app.update.lastUpdateTime.x",
            "datareporting.policy.dataSubmissionPolicyAcceptedVersion",
            "some.service.password",
        ):
            self.assertNotIn('user_pref("%s"' % dropped, content)
        self.assertNotIn("hunter2", content)
        self.assertNotIn("sync-token-value", content)
        self.assertEqual(sorted(skipped), ["absolute path", "runtime state", "secret-like name"])

    def test_summary_never_contains_values(self):
        _, skipped = thunderbird.build_user_js(PREFS, HOME)
        text = " ".join(thunderbird.summarize(keys) for keys in skipped.values())
        self.assertNotIn("hunter2", text)
        self.assertNotIn("example.com", text)


class Workspace(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "Thunderbird"
        self.src = self.tmp / "settings"
        self.src.mkdir()
        (self.src / "user.js").write_text(thunderbird.MARKER + '\nuser_pref("a.b", 1);\n')
        stopped = mock.patch.object(thunderbird, "is_running", return_value=False)
        stopped.start()
        self.addCleanup(stopped.stop)

    def profile(self):
        return thunderbird.find_default_profile(self.root)


class Apply(Workspace):
    def test_creates_profile_when_missing_and_is_idempotent(self):
        code, out = run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        self.assertEqual(code, 0)
        self.assertIn("changed=true", out)
        self.assertEqual(
            (self.profile() / "user.js").read_text(), (self.src / "user.js").read_text()
        )
        self.assertTrue(self.profile().name.endswith(".default-release"))
        _, again = run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        self.assertIn("changed=false", again)

    def test_check_mode_writes_nothing(self):
        code, out = run(
            "--profile-root", str(self.root), "apply", "--src", str(self.src), "--check"
        )
        self.assertIn("changed=true", out)
        self.assertFalse(self.root.exists())

    def test_backs_up_a_hand_written_user_js(self):
        run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        (self.profile() / "user.js").write_text('user_pref("mine", true);\n')
        _, out = run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        self.assertIn("backed up", out)
        self.assertEqual(len(list(self.profile().glob("user.js.bak-*"))), 1)

    def test_works_while_thunderbird_is_running(self):
        with mock.patch.object(thunderbird, "is_running", return_value=True):
            _, out = run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        self.assertIn("changed=true", out)
        self.assertIn("apply at the next start", out)

    def test_seed_leaves_a_started_profile_alone_and_drops_the_managed_user_js(self):
        run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        (self.profile() / "prefs.js").write_text('user_pref("a.b", 1);\n')
        (self.src / "user.js").write_text(thunderbird.MARKER + '\nuser_pref("a.b", 2);\n')
        _, out = run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        self.assertIn("changed=true", out)
        self.assertFalse((self.profile() / "user.js").exists())
        self.assertEqual((self.profile() / "prefs.js").read_text(), 'user_pref("a.b", 1);\n')
        _, again = run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        self.assertIn("changed=false", again)

    def test_seed_keeps_a_hand_written_user_js_on_a_started_profile(self):
        run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        (self.profile() / "prefs.js").write_text("")
        (self.profile() / "user.js").write_text('user_pref("mine", true);\n')
        _, out = run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        self.assertIn("changed=false", out)
        self.assertTrue((self.profile() / "user.js").exists())

    def test_enforce_rewrites_user_js_on_a_started_profile(self):
        run("--profile-root", str(self.root), "apply", "--src", str(self.src))
        (self.profile() / "prefs.js").write_text("")
        (self.src / "user.js").write_text(thunderbird.MARKER + '\nuser_pref("a.b", 2);\n')
        _, out = run(
            "--profile-root", str(self.root), "apply", "--src", str(self.src), "--mode", "enforce"
        )
        self.assertIn("changed=true", out)
        self.assertIn('"a.b", 2', (self.profile() / "user.js").read_text())

    def test_uses_the_install_default_profile(self):
        other = self.root / "Profiles" / "zzz.other"
        chosen = self.root / "Profiles" / "abc.default-release"
        other.mkdir(parents=True)
        chosen.mkdir()
        (self.root / "profiles.ini").write_text(
            "[Profile0]\nName=other\nIsRelative=1\nPath=Profiles/zzz.other\n\n"
            "[Install1234]\nDefault=Profiles/abc.default-release\n"
        )
        self.assertEqual(self.profile(), chosen)


class Export(Workspace):
    def make_profile(self):
        profile = self.root / "Profiles" / "abc.default-release"
        (profile / "Mail" / "Local Folders").mkdir(parents=True)
        (profile / "Mail" / "Local Folders" / "Inbox").write_text("From: a\n\nbody\n")
        (profile / "Mail" / "Local Folders" / "Inbox.msf").write_text("index")
        (profile / "prefs.js").write_text(PREFS)
        self.root.joinpath("profiles.ini").write_text(
            "[Profile0]\nName=x\nIsRelative=1\nPath=Profiles/abc.default-release\nDefault=1\n"
        )
        return profile

    def test_export_writes_user_js_without_secrets(self):
        self.make_profile()
        out = self.tmp / "out"
        code, text = run("--profile-root", str(self.root), "export", "--out", str(out))
        self.assertEqual(code, 0)
        content = (out / "user.js").read_text()
        self.assertIn("imap.example.com", content)
        self.assertNotIn("hunter2", content + text)
        self.assertEqual(oct((out / "user.js").stat().st_mode & 0o777), "0o600")

    def test_export_fails_without_a_profile(self):
        code, _ = run("--profile-root", str(self.root), "export", "--out", str(self.tmp / "o"))
        self.assertEqual(code, thunderbird.EXIT_USAGE)

    @unittest.skipUnless(shutil.which("openssl"), "openssl is required")
    def test_local_data_round_trip(self):
        source = self.make_profile()
        out = self.tmp / "out"
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "pw-for-test"}):
            code, _ = run(
                "--profile-root", str(self.root), "export", "--out", str(out), "--local-data"
            )
            self.assertEqual(code, 0)
            archive = out / thunderbird.LOCAL_DATA_FILE
            self.assertNotIn(b"body", archive.read_bytes())
            fresh_root = self.tmp / "fresh"
            run("--profile-root", str(fresh_root), "apply", "--src", str(out))
            fresh = thunderbird.find_default_profile(fresh_root)
            code, text = run(
                "--profile-root", str(fresh_root), "restore-local", "--src", str(archive)
            )
        self.assertEqual(code, 0, text)
        self.assertIn("changed=true", text)
        self.assertEqual((fresh / "Mail/Local Folders/Inbox").read_text(), "From: a\n\nbody\n")
        self.assertFalse((fresh / "Mail/Local Folders/Inbox.msf").exists())
        self.assertTrue((fresh / thunderbird.RESTORED_MARKER).exists())
        self.assertTrue((source / "Mail").exists())

    @unittest.skipUnless(shutil.which("openssl"), "openssl is required")
    def test_restore_refuses_in_use_profile_wrong_password_and_running(self):
        self.make_profile()
        out = self.tmp / "out"
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "right"}):
            run("--profile-root", str(self.root), "export", "--out", str(out), "--local-data")
        archive = str(out / thunderbird.LOCAL_DATA_FILE)
        # The exported profile already has a prefs.js, so it counts as started before.
        code, text = run("--profile-root", str(self.root), "restore-local", "--src", archive)
        self.assertEqual(code, thunderbird.EXIT_SKIPPED)
        self.assertIn("started before", text)
        fresh_root = self.tmp / "fresh"
        run("--profile-root", str(fresh_root), "apply", "--src", str(out))
        with mock.patch.object(thunderbird, "is_running", return_value=True):
            code, text = run("--profile-root", str(fresh_root), "restore-local", "--src", archive)
        self.assertEqual(code, thunderbird.EXIT_RUNNING)
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "wrong"}):
            code, text = run("--profile-root", str(fresh_root), "restore-local", "--src", archive)
        self.assertEqual(code, thunderbird.EXIT_SKIPPED)
        self.assertIn("error", text)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(thunderbird.PASSWORD_ENV, None)
            code, text = run("--profile-root", str(fresh_root), "restore-local", "--src", archive)
        self.assertEqual(code, thunderbird.EXIT_SKIPPED)
        self.assertIn("is not set", text)


if __name__ == "__main__":
    unittest.main()
