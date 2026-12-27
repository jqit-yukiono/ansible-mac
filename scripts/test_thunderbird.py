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
        'user_pref("mail.identity.id2.sig_file", "/opt/data/shared/sig.txt");',
        'user_pref("ldap_2.servers.AddressBook.carddav.token", "sync-token-value");',
        'user_pref("ldap_2.servers.AddressBook.carddav.url", "https://dav.example.com/");',
        'user_pref("calendar.registry.abc.uri", "https://cal.example.com/");',
        'user_pref("calendar.registry.abc.lastsync", 12345);',
        'user_pref("app.update.lastUpdateTime.x", 1);',
        'user_pref("datareporting.policy.dataSubmissionPolicyAcceptedVersion", 2);',
        'user_pref("nimbus.profileId", "id-value");',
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
            "mail.identity.id2.sig_file",
            "ldap_2.servers.AddressBook.carddav.token",
            "calendar.registry.abc.lastsync",
            "app.update.lastUpdateTime.x",
            "datareporting.policy.dataSubmissionPolicyAcceptedVersion",
            "nimbus.profileId",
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
        self.settings = thunderbird.MARKER + '\nuser_pref("a.b", 1);\n'
        (self.src / "user.js").write_text(self.settings)
        stopped = mock.patch.object(thunderbird, "is_running", return_value=False)
        stopped.start()
        self.addCleanup(stopped.stop)

    def profile(self):
        return thunderbird.find_default_profile(self.root)

    def apply(self, *extra, root=None):
        root = root or self.root
        return run("--profile-root", str(root), "apply", "--src", str(self.src), *extra)

    def start(self, profile=None):
        """Pretend that Thunderbird has been started on the profile."""
        (profile or self.profile()).joinpath("times.json").write_text("{}")


class Apply(Workspace):
    def test_seed_writes_prefs_js_of_a_new_profile_and_is_idempotent(self):
        code, out = self.apply()
        self.assertEqual(code, 0)
        self.assertIn("changed=true", out)
        self.assertEqual((self.profile() / "prefs.js").read_text(), self.settings)
        self.assertFalse((self.profile() / "user.js").exists())
        self.assertTrue(self.profile().name.endswith(".default-release"))
        self.assertIn("changed=false", self.apply()[1])

    def test_a_new_profile_is_the_default_of_the_install(self):
        self.apply()
        relative = "Profiles/" + self.profile().name
        for name in ("profiles.ini", "installs.ini"):
            text = (self.root / name).read_text()
            self.assertIn("Default=%s\nLocked=1" % relative, text)
            self.assertIn(thunderbird.INSTALL_HASH, text)
        self.assertEqual(thunderbird.read_profiles_ini(self.root)[1], [relative])

    def test_an_older_unstarted_profile_gets_the_install_entry(self):
        profile = self.root / "Profiles" / "abc.default-release"
        profile.mkdir(parents=True)
        ini = self.root / "profiles.ini"
        ini.write_text(
            "[Profile0]\nName=x\nIsRelative=1\nPath=Profiles/abc.default-release\nDefault=1\n"
        )
        (profile / "prefs.js").write_text(self.settings)
        before = ini.read_text()
        self.assertIn("changed=true", self.apply("--check")[1])
        self.assertEqual(ini.read_text(), before)
        self.assertIn("changed=true", self.apply()[1])
        for name in ("profiles.ini", "installs.ini"):
            self.assertIn("Default=Profiles/abc.default-release", (self.root / name).read_text())
        self.assertIn("changed=false", self.apply()[1])

    def test_check_mode_writes_nothing(self):
        _, out = self.apply("--check")
        self.assertIn("changed=true", out)
        self.assertFalse(self.root.exists())

    def test_backs_up_a_hand_written_prefs_js_before_the_first_start(self):
        self.apply()
        (self.profile() / "prefs.js").write_text('user_pref("mine", true);\n')
        _, out = self.apply()
        self.assertIn("backed up", out)
        self.assertEqual(len(list(self.profile().glob("prefs.js.bak-*"))), 1)

    def test_works_while_thunderbird_is_running(self):
        with mock.patch.object(thunderbird, "is_running", return_value=True):
            _, out = self.apply()
        self.assertIn("changed=true", out)
        self.assertIn("apply at the next start", out)

    def test_seed_never_touches_a_started_profile(self):
        self.apply()
        self.start()
        (self.profile() / "prefs.js").write_text('user_pref("a.b", 1);\n')
        (self.src / "user.js").write_text(thunderbird.MARKER + '\nuser_pref("a.b", 2);\n')
        _, out = self.apply()
        self.assertIn("changed=false", out)
        self.assertEqual((self.profile() / "prefs.js").read_text(), 'user_pref("a.b", 1);\n')

    def test_seed_removes_only_a_managed_user_js_left_by_enforce(self):
        self.apply()
        self.start()
        (self.profile() / "user.js").write_text(self.settings)
        self.assertIn("changed=true", self.apply()[1])
        self.assertFalse((self.profile() / "user.js").exists())
        (self.profile() / "user.js").write_text('user_pref("mine", true);\n')
        self.assertIn("changed=false", self.apply()[1])
        self.assertTrue((self.profile() / "user.js").exists())

    def test_enforce_writes_user_js_even_on_a_started_profile(self):
        self.apply()
        self.start()
        (self.src / "user.js").write_text(thunderbird.MARKER + '\nuser_pref("a.b", 2);\n')
        _, out = self.apply("--mode", "enforce")
        self.assertIn("changed=true", out)
        self.assertIn('"a.b", 2', (self.profile() / "user.js").read_text())
        self.assertIn("changed=false", self.apply("--mode", "enforce")[1])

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

    def test_refuses_to_replace_profiles_ini_when_no_default_is_known(self):
        ini = self.root / "profiles.ini"
        for name in ("one", "two"):
            (self.root / "Profiles" / name).mkdir(parents=True)
        ini.write_text(
            "[Profile0]\nName=one\nIsRelative=1\nPath=Profiles/one\n\n"
            "[Profile1]\nName=two\nIsRelative=1\nPath=Profiles/two\n"
        )
        before = ini.read_text()
        code, out = self.apply()
        self.assertEqual(code, thunderbird.EXIT_USAGE)
        self.assertIn("--profile", out)
        self.assertEqual(ini.read_text(), before)
        code, _ = self.apply("--profile", "two")
        self.assertEqual(code, 0)
        self.assertTrue((self.root / "Profiles" / "two" / "prefs.js").exists())
        self.assertFalse((self.root / "Profiles" / "one" / "prefs.js").exists())

    def test_unknown_profile_is_an_error(self):
        code, out = self.apply("--profile", "missing")
        self.assertEqual(code, thunderbird.EXIT_USAGE)
        self.assertIn("not found", out)


class Export(Workspace):
    def make_profile(self):
        profile = self.root / "Profiles" / "abc.default-release"
        (profile / "Mail" / "Local Folders").mkdir(parents=True)
        (profile / "Mail" / "Local Folders" / "Inbox").write_text("From: a\n\nbody\n")
        (profile / "Mail" / "Local Folders" / "Inbox.msf").write_text("index")
        (profile / "prefs.js").write_text(PREFS)
        (profile / "times.json").write_text("{}")
        self.root.joinpath("profiles.ini").write_text(
            "[Profile0]\nName=x\nIsRelative=1\nPath=Profiles/abc.default-release\nDefault=1\n"
        )
        return profile

    def export(self, out, *extra):
        return run("--profile-root", str(self.root), "export", "--out", str(out), *extra)

    def restore(self, root, archive, *extra):
        return run("--profile-root", str(root), "restore-local", "--src", str(archive), *extra)

    def test_export_writes_user_js_without_secrets(self):
        self.make_profile()
        out = self.tmp / "out"
        code, text = self.export(out)
        self.assertEqual(code, 0)
        content = (out / "user.js").read_text()
        self.assertIn("imap.example.com", content)
        self.assertNotIn("hunter2", content + text)
        self.assertEqual(oct((out / "user.js").stat().st_mode & 0o777), "0o600")
        self.assertIn("2 identities use a signature file", text)

    def test_export_fails_without_a_profile(self):
        code, _ = self.export(self.tmp / "o")
        self.assertEqual(code, thunderbird.EXIT_USAGE)

    @unittest.skipUnless(shutil.which("openssl"), "openssl is required")
    def test_local_data_round_trip(self):
        source = self.make_profile()
        out = self.tmp / "out"
        archive = out / thunderbird.LOCAL_DATA_FILE
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "pw-for-test"}):
            code, _ = self.export(out, "--local-data")
            self.assertEqual(code, 0)
            self.assertNotIn(b"body", archive.read_bytes())
            self.assertFalse(list(out.glob("*.tmp")))
            fresh_root = self.tmp / "fresh"
            self.apply(root=fresh_root)
            fresh = thunderbird.find_default_profile(fresh_root)
            code, text = self.restore(fresh_root, archive)
            again = self.restore(fresh_root, archive)
        self.assertEqual(code, 0, text)
        self.assertIn("changed=true", text)
        self.assertEqual((fresh / "Mail/Local Folders/Inbox").read_text(), "From: a\n\nbody\n")
        self.assertFalse((fresh / "Mail/Local Folders/Inbox.msf").exists())
        self.assertEqual((fresh / "prefs.js").read_text(), self.settings)
        self.assertTrue((fresh / thunderbird.RESTORED_MARKER).exists())
        self.assertIn("changed=false", again[1])
        self.assertTrue((source / "Mail").exists())

    @unittest.skipUnless(shutil.which("openssl"), "openssl is required")
    def test_a_failed_encryption_keeps_the_previous_archive(self):
        self.make_profile()
        out = self.tmp / "out"
        out.mkdir()
        archive = out / thunderbird.LOCAL_DATA_FILE
        archive.write_bytes(b"previous good archive")
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "pw"}):
            with mock.patch.object(thunderbird, "run_openssl", side_effect=RuntimeError("boom")):
                code, _ = self.export(out, "--local-data")
        self.assertEqual(code, thunderbird.EXIT_SKIPPED)
        self.assertEqual(archive.read_bytes(), b"previous good archive")
        self.assertFalse(list(out.glob("*.tmp")))

    @unittest.skipUnless(shutil.which("openssl"), "openssl is required")
    def test_restore_refusals(self):
        self.make_profile()
        out = self.tmp / "out"
        archive = out / thunderbird.LOCAL_DATA_FILE
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "right"}):
            self.export(out, "--local-data")
        code, text = self.restore(self.root, archive)
        self.assertEqual(code, thunderbird.EXIT_SKIPPED)
        self.assertIn("started before", text)
        fresh_root = self.tmp / "fresh"
        self.apply(root=fresh_root)
        with mock.patch.object(thunderbird, "is_running", return_value=True):
            code, _ = self.restore(fresh_root, archive)
        self.assertEqual(code, thunderbird.EXIT_RUNNING)
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "wrong"}):
            code, text = self.restore(fresh_root, archive)
        self.assertEqual(code, thunderbird.EXIT_FAILED)
        self.assertIn("error", text)
        fresh = thunderbird.find_default_profile(fresh_root)
        self.assertFalse((fresh / thunderbird.RESTORED_MARKER).exists())
        with mock.patch.dict(os.environ, {}):
            os.environ.pop(thunderbird.PASSWORD_ENV, None)
            code, text = self.restore(fresh_root, archive)
        self.assertEqual(code, thunderbird.EXIT_SKIPPED)
        self.assertIn("is not set", text)

    @unittest.skipUnless(shutil.which("openssl"), "openssl is required")
    def test_restore_checks_again_after_thunderbird_quits(self):
        self.make_profile()
        out = self.tmp / "out"
        archive = out / thunderbird.LOCAL_DATA_FILE
        with mock.patch.dict(os.environ, {thunderbird.PASSWORD_ENV: "pw"}):
            self.export(out, "--local-data")
            fresh_root = self.tmp / "fresh"
            self.apply(root=fresh_root)
            fresh = thunderbird.find_default_profile(fresh_root)

            def quit_and_write(*_):
                (fresh / "times.json").write_text("{}")
                return True

            with mock.patch.object(thunderbird, "is_running", return_value=True):
                with mock.patch.object(thunderbird, "quit_thunderbird", side_effect=quit_and_write):
                    code, text = self.restore(fresh_root, archive, "--quit-running")
        self.assertEqual(code, thunderbird.EXIT_SKIPPED)
        self.assertIn("started before", text)
        self.assertFalse((fresh / "Mail").exists())


if __name__ == "__main__":
    unittest.main()
