"""Export, apply and restore Thunderbird settings. Standard library only (Python 3.9+).

Usage:
  thunderbird.py export --out DIR [--local-data] [--profile NAME]
  thunderbird.py apply --src DIR [--mode seed|enforce] [--check] [--profile NAME]
  thunderbird.py restore-local --src FILE [--check] [--quit-running] [--profile NAME]

- export: writes DIR/user.js (accounts, identities, SMTP, calendars, address books and UI
  settings taken from prefs.js) and, with --local-data, the encrypted DIR/local-data.tar.gz.enc.
  Secret-like keys, runtime state and absolute paths are left out.
- apply: puts the exported settings into the default profile (creating the profile when
  Thunderbird has none). It is safe while Thunderbird is running.
  seed (default): writes prefs.js of a profile that has never been started. Thunderbird then owns
  prefs.js as usual, so later changes (a new account, for example) are kept.
  enforce: writes user.js, which resets the exported values at every start.
- --profile: a profile directory name under Profiles/ or an absolute path. Needed only when
  profiles.ini lists several profiles and none of them is the default.
- restore-local: restores the local-only data (local folders, POP3 mail, local address book and
  calendar) into a profile that has never been started.
  The password is read from the environment variable THUNDERBIRD_BACKUP_PASSWORD.

Messages that end with "changed=true" / "changed=false" are read by the Ansible role.
Exit codes: 0 done, 2 usage or missing input, 3 skipped because Thunderbird is running,
4 skipped (no password, or the profile has been started), 5 failed (wrong password, broken archive).
"""

from __future__ import annotations

import argparse
import os
import re
import secrets
import shutil
import sqlite3
import string
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

MARKER = "// Managed by ansible-mac (scripts/thunderbird.py). Run the export again to change it."
PASSWORD_ENV = "THUNDERBIRD_BACKUP_PASSWORD"
LOCAL_DATA_FILE = "local-data.tar.gz.enc"
RESTORED_MARKER = ".ansible-local-data-restored"
PROFILE_NAME = "default-release"
# Thunderbird's hash of its install directory, for /Applications/Thunderbird.app (the cask).
INSTALL_HASH = "712DAF5A23ABECDC"
PBKDF2_ITERATIONS = "600000"

EXIT_USAGE = 2
EXIT_RUNNING = 3
EXIT_SKIPPED = 4
EXIT_FAILED = 5

# Files that Thunderbird creates when a profile is started. Their presence means "started".
STARTED_FILES = (
    "times.json",
    "compatibility.ini",
    "key4.db",
    "cert9.db",
    "places.sqlite",
    "xulstore.json",
    "extensions.json",
)

PREF_LINE = re.compile(r'^user_pref\("((?:[^"\\]|\\.)*)",\s*(.*)\);\s*$')
SECRET_KEY = re.compile(r"pass(word|wd)?|secret|token|api_?key|credential", re.IGNORECASE)
VOLATILE_KEY = re.compile(
    r"(last[a-z_]*|[a-z_]*timestamp[a-z_]*|[a-z_]*lastsync[a-z_]*|[a-z_]*seen[a-z_]*)$",
    re.IGNORECASE,
)
# Runtime state and per-install values that must not be carried to another Mac.
DENIED_PREFIXES = (
    "app.update.",
    "browser.region.",
    "browser.termsofuse",
    "datareporting.",
    "distribution.",
    "extensions.getAddons.",
    "extensions.lastApp",
    "extensions.databaseSchema",
    "extensions.webextensions.",
    "extensions.xpiState",
    "gfx.",
    "idle.",
    "media.gmp",
    "nimbus.",
    "pdfjs.",
    "network.cookie.",
    "security.",
    "services.settings.",
    "signon.",
    "storage.vacuum.",
    "toolkit.",
)
# A string value that is a path with two or more segments, for example "/Volumes/x/y".
ABSOLUTE_PATH = re.compile(r'"(?:/[^/"\s]+){2,}')


def log(message):
    print(message)


def is_running():
    return subprocess.run(["pgrep", "-x", "thunderbird"], capture_output=True).returncode == 0


def quit_thunderbird(timeout=30):
    """Ask Thunderbird to quit and wait until it is gone."""
    subprocess.run(
        ["osascript", "-e", 'tell application "Thunderbird" to quit'],
        capture_output=True,
    )
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not is_running():
            return True
        time.sleep(1)
    return False


def parse_prefs(text):
    """Return [(key, raw value)] for the user_pref lines of a prefs.js text."""
    found = []
    for line in text.splitlines():
        match = PREF_LINE.match(line)
        if match:
            found.append((match.group(1), match.group(2)))
    return found


def skip_reason(key, value, home):
    """Why a pref is not exported, or None when it is."""
    if SECRET_KEY.search(key):
        return "secret-like name"
    if key.startswith(DENIED_PREFIXES) or VOLATILE_KEY.search(key.rsplit(".", 1)[-1]):
        return "runtime state"
    if home in value or ABSOLUTE_PATH.search(value):
        return "absolute path"
    return None


def build_user_js(prefs_text, home):
    """Return (user.js text, {reason: [key, ...]}) from the text of a prefs.js."""
    kept, skipped = [], {}
    for key, value in sorted(parse_prefs(prefs_text)):
        reason = skip_reason(key, value, home)
        if reason:
            skipped.setdefault(reason, []).append(key)
        else:
            kept.append('user_pref("%s", %s);' % (key, value))
    return MARKER + "\n" + "\n".join(kept) + "\n", skipped


def summarize(keys):
    """Count keys by their first two name segments, so that no value is ever shown."""
    counts = {}
    for key in keys:
        group = ".".join(key.split(".")[:2])
        counts[group] = counts.get(group, 0) + 1
    return ", ".join("%s x%d" % item for item in sorted(counts.items()))


def read_profiles_ini(root):
    """Return (list of profile sections, list of install default paths)."""
    ini = root / "profiles.ini"
    if not ini.is_file():
        return [], []
    sections, current = {}, None
    for raw in ini.read_text(errors="replace").splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections[current] = {}
        elif "=" in line and current is not None:
            name, _, value = line.partition("=")
            sections[current][name.strip()] = value.strip()
    profiles = [v for k, v in sections.items() if k.startswith("Profile")]
    installs = [
        v["Default"] for k, v in sections.items() if k.startswith("Install") and "Default" in v
    ]
    return profiles, installs


def find_default_profile(root):
    """The profile directory that Thunderbird uses by default, or None."""
    profiles, installs = read_profiles_ini(root)
    for relative in installs:
        candidate = root / relative
        if candidate.is_dir():
            return candidate
    for section in profiles:
        if section.get("Default") == "1" and section.get("Path"):
            path = Path(section["Path"])
            return path if section.get("IsRelative") == "0" else root / path
    if len(profiles) == 1 and profiles[0].get("Path"):
        return root / profiles[0]["Path"]
    return None


def has_started(profile):
    """True when Thunderbird has been started on this profile."""
    return any((profile / name).exists() for name in STARTED_FILES)


def resolve_profile(root, selected):
    """Return (profile or None, error message or None)."""
    if selected:
        chosen = Path(selected).expanduser()
        chosen = chosen if chosen.is_absolute() else root / "Profiles" / selected
        if chosen.is_dir():
            return chosen, None
        return None, "profile not found: " + str(chosen)
    profile = find_default_profile(root)
    if profile is None and read_profiles_ini(root)[0]:
        return None, (
            "profiles.ini lists profiles but none is the default. "
            "Choose one with --profile (a directory name under Profiles/)."
        )
    return profile, None


def create_profile(root):
    """Create an empty default profile. Thunderbird fills it in at the first start."""
    if read_profiles_ini(root)[0]:
        raise RuntimeError("profiles.ini already lists profiles; not replacing it")
    suffix = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(8))
    relative = "Profiles/%s.%s" % (suffix, PROFILE_NAME)
    (root / relative).mkdir(parents=True, exist_ok=True)
    # "Default=1" alone is not enough: without an entry for its install, Thunderbird creates
    # another, empty profile at the first start and uses that one.
    install = "Default=%s\nLocked=1\n" % relative
    contents = {
        "profiles.ini": "[General]\nStartWithLastProfile=1\nVersion=2\n\n"
        "[Profile0]\nName=%s\nIsRelative=1\nPath=%s\nDefault=1\n\n"
        "[Install%s]\n%s" % (PROFILE_NAME, relative, INSTALL_HASH, install),
        "installs.ini": "[%s]\n%s" % (INSTALL_HASH, install),
    }
    for name, content in contents.items():
        ini = root / name
        if ini.exists():
            shutil.copy2(ini, str(ini) + ".bak-" + time.strftime("%Y%m%d%H%M%S"))
        ini.write_text(content)
    return root / relative


def ensure_install_default(root, profile, check):
    """Name an unstarted profile as the default of the install, when no default is named yet.

    Profiles made by earlier versions of this script only had "Default=1". Returns True when a
    change is needed (or was made).
    """
    profiles_ini = root / "profiles.ini"
    text = profiles_ini.read_text(errors="replace") if profiles_ini.is_file() else ""
    if "[Install%s]" % INSTALL_HASH in text or profile.parent != root / "Profiles":
        return False
    if check:
        return True
    entry = "Default=Profiles/%s\nLocked=1\n" % profile.name
    installs_ini = root / "installs.ini"
    installs = installs_ini.read_text(errors="replace") if installs_ini.is_file() else ""
    write_atomic(profiles_ini, text.rstrip("\n") + "\n\n[Install%s]\n%s" % (INSTALL_HASH, entry))
    if "[%s]" % INSTALL_HASH not in installs:
        head = installs.rstrip("\n") + "\n\n" if installs.strip() else ""
        write_atomic(installs_ini, head + "[%s]\n%s" % (INSTALL_HASH, entry))
    return True


def write_atomic(path, text):
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text)
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def sqlite_copy(source, destination):
    """Consistent copy of a SQLite file, also while Thunderbird has it open."""
    source_db = sqlite3.connect(str(source))
    try:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination_db = sqlite3.connect(str(destination))
        try:
            source_db.backup(destination_db)
        finally:
            destination_db.close()
    finally:
        source_db.close()


def openssl_binary():
    return "/usr/bin/openssl" if Path("/usr/bin/openssl").exists() else "openssl"


def run_openssl(mode, source, destination):
    command = [openssl_binary(), "enc", "-aes-256-cbc", "-salt", "-pbkdf2"]
    command += ["-iter", PBKDF2_ITERATIONS, "-in", str(source), "-out", str(destination)]
    command += ["-pass", "env:" + PASSWORD_ENV]
    if mode == "decrypt":
        command.insert(2, "-d")
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError("openssl failed (wrong password?): " + result.stderr.strip()[:200])


def collect_local_data(profile, staging):
    """Copy the data that exists only on this Mac into the staging directory."""
    found = []
    mail = profile / "Mail"
    if mail.is_dir():
        shutil.copytree(mail, staging / "Mail", ignore=shutil.ignore_patterns("*.msf", "*.lock"))
        found.append("Mail")
    for relative in ("abook.sqlite", "calendar-data/local.sqlite"):
        if (profile / relative).is_file():
            sqlite_copy(profile / relative, staging / relative)
            found.append(relative)
    for filters in profile.glob("ImapMail/*/msgFilterRules.dat"):
        target = staging / filters.relative_to(profile)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(filters, target)
        found.append(str(filters.relative_to(profile)))
    return found


def make_local_archive(profile, destination):
    if not os.environ.get(PASSWORD_ENV):
        raise RuntimeError("set %s to encrypt the local data" % PASSWORD_ENV)
    with tempfile.TemporaryDirectory() as work:
        staging = Path(work) / "data"
        staging.mkdir()
        found = collect_local_data(profile, staging)
        plain = Path(work) / "data.tar.gz"
        with tarfile.open(plain, "w:gz") as archive:
            for item in sorted(staging.iterdir()):
                archive.add(item, arcname=item.name)
        # Encrypt next to the target and replace it at the end, so that a failure or an
        # interruption never leaves a broken file in place of the previous good archive.
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            run_openssl("encrypt", plain, temporary)
            os.chmod(temporary, 0o600)
            os.replace(temporary, destination)
        finally:
            if temporary.exists():
                temporary.unlink()
    return found


def safe_extract(archive_path, destination):
    """Extract a tar file, refusing absolute paths, parent references and links."""
    with tarfile.open(archive_path, "r:gz") as archive:
        base = destination.resolve()
        for member in archive.getmembers():
            target = (destination / member.name).resolve()
            if not (target == base or str(target).startswith(str(base) + os.sep)):
                raise RuntimeError("unsafe path in the archive: " + member.name)
            if member.issym() or member.islnk() or member.isdev():
                raise RuntimeError("unexpected entry in the archive: " + member.name)
        # The "data" filter (Python 3.12+) is an extra guard on top of the checks above.
        extra = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
        archive.extractall(destination, **extra)


def cmd_export(args):
    root = Path(args.profile_root).expanduser()
    profile, problem = resolve_profile(root, args.profile)
    if problem:
        log("error: " + problem)
        return EXIT_USAGE
    if profile is None or not (profile / "prefs.js").is_file():
        log("error: no Thunderbird profile with a prefs.js under " + str(root))
        return EXIT_USAGE
    content, skipped = build_user_js(
        (profile / "prefs.js").read_text(errors="replace"), str(Path.home())
    )
    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    write_atomic(out / "user.js", content)
    kept = content.count("\nuser_pref(")
    log("user.js: %d prefs exported to %s" % (kept, out / "user.js"))
    for reason, keys in sorted(skipped.items()):
        log("  left out (%s): %d - %s" % (reason, len(keys), summarize(keys)))
    signatures = [k for k in skipped.get("absolute path", []) if k.endswith(".sig_file")]
    if signatures:
        log(
            "  note: %d identities use a signature file outside the profile. Copy it by hand."
            % len(signatures)
        )
    if is_running():
        log("  note: Thunderbird is running. prefs.js on disk may lack the latest changes.")
    if args.local_data:
        try:
            found = make_local_archive(profile, out / LOCAL_DATA_FILE)
        except RuntimeError as error:
            log("error: " + str(error))
            return EXIT_SKIPPED
        log("local data: %s -> %s" % (", ".join(found) or "nothing", out / LOCAL_DATA_FILE))
    return 0


def cmd_apply(args):
    root = Path(args.profile_root).expanduser()
    source = Path(args.src).expanduser() / "user.js"
    if not source.is_file():
        log("error: %s not found" % source)
        return EXIT_USAGE
    profile, problem = resolve_profile(root, args.profile)
    if problem:
        log("error: " + problem)
        return EXIT_USAGE
    new = source.read_text()
    if profile is not None and args.mode == "seed" and has_started(profile):
        # prefs.js is Thunderbird's own now. Only drop a user.js that an earlier enforce left.
        leftover = profile / "user.js"
        removable = leftover.is_file() and leftover.read_text().startswith(MARKER)
        if removable and not args.check:
            leftover.unlink()
        log("this profile has been started before, so the settings are not seeded")
        log("changed=" + ("true" if removable else "false"))
        return 0
    target_name = "prefs.js" if args.mode == "seed" else "user.js"
    old = None
    if profile is not None and (profile / target_name).is_file():
        old = (profile / target_name).read_text(errors="replace")
    changed = profile is None or old != new
    # A new profile gets the entry from create_profile. An older, unstarted one may lack it.
    named = (
        profile is not None
        and not has_started(profile)
        and ensure_install_default(root, profile, args.check)
    )
    if named:
        log("named the profile as the default of this Thunderbird install")
    if changed and not args.check:
        if profile is None:
            profile = create_profile(root)
            log("created a profile: " + str(profile))
        profile.mkdir(parents=True, exist_ok=True)
        target = profile / target_name
        if old is not None and not old.startswith(MARKER):
            backup = profile / (target_name + ".bak-" + time.strftime("%Y%m%d%H%M%S"))
            shutil.copy2(target, backup)
            log("backed up the existing %s: %s" % (target_name, backup.name))
        write_atomic(target, new)
        if is_running():
            log("Thunderbird is running. The settings apply at the next start.")
    log("changed=" + ("true" if changed or named else "false"))
    return 0


def cmd_restore_local(args):
    root = Path(args.profile_root).expanduser()
    archive = Path(args.src).expanduser()
    if not archive.is_file():
        log("error: %s not found" % archive)
        return EXIT_USAGE
    profile, problem = resolve_profile(root, args.profile)
    if problem:
        log("error: " + problem)
        return EXIT_USAGE
    if profile is None:
        log("skipped: no profile yet. Apply the settings first.")
        return EXIT_SKIPPED
    if (profile / RESTORED_MARKER).exists():
        log("changed=false")
        return 0
    started_message = (
        "skipped: this profile has been started before. Restoring would overwrite data."
    )
    if has_started(profile):
        log(started_message)
        return EXIT_SKIPPED
    if is_running() and not args.quit_running:
        log("skipped: Thunderbird is running. Quit it, or use --quit-running.")
        return EXIT_RUNNING
    if args.check:
        log("changed=true")
        return 0
    if not os.environ.get(PASSWORD_ENV):
        log("skipped: %s is not set" % PASSWORD_ENV)
        return EXIT_SKIPPED
    if is_running() and not quit_thunderbird():
        log("error: Thunderbird did not quit")
        return EXIT_RUNNING
    # Thunderbird writes its files while it quits, so look at the profile again.
    if has_started(profile):
        log(started_message)
        return EXIT_SKIPPED
    with tempfile.TemporaryDirectory() as work:
        plain = Path(work) / "data.tar.gz"
        extracted = Path(work) / "data"
        extracted.mkdir()
        try:
            run_openssl("decrypt", archive, plain)
            safe_extract(plain, extracted)
        except (RuntimeError, tarfile.TarError, OSError) as error:
            log("error: " + str(error))
            return EXIT_FAILED
        restored, kept = 0, 0
        for item in sorted(p for p in extracted.rglob("*") if p.is_file()):
            target = profile / item.relative_to(extracted)
            if target.exists():
                kept += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)
            restored += 1
    (profile / RESTORED_MARKER).write_text(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    log("restored %d files into %s (%d existing files kept)" % (restored, profile.name, kept))
    log("changed=true")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--profile-root", default="~/Library/Thunderbird", help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export")
    export.add_argument("--out", required=True)
    export.add_argument("--local-data", action="store_true")
    apply = sub.add_parser("apply")
    apply.add_argument("--src", required=True)
    apply.add_argument("--mode", choices=("seed", "enforce"), default="seed")
    apply.add_argument("--check", action="store_true")
    restore = sub.add_parser("restore-local")
    restore.add_argument("--src", required=True)
    restore.add_argument("--check", action="store_true")
    restore.add_argument("--quit-running", action="store_true")
    for command in (export, apply, restore):
        command.add_argument("--profile", default="")
        command.add_argument("--profile-root", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    handler = {"export": cmd_export, "apply": cmd_apply, "restore-local": cmd_restore_local}
    return handler[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
