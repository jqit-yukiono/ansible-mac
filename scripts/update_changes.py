# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Append the commits of a branch to docs/registers/changes.yaml.

Usage: uv run scripts/update_changes.py [<ref>]   (default: origin/main)

Only what git records is generated: date, subject, pull request number and changed paths.
Entries that already exist (matched by commit) are kept as they are, so that hand-written
``resolved_issues`` values survive. Nothing is committed or pushed.
"""

import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CHANGES = ROOT / "docs/registers/changes.yaml"
COMPONENTS = ROOT / "docs/registers/components.yaml"

HEADER = """---
# 機能追加と修正の履歴。scripts/update_changes.py が git の履歴から生成する。
#   type            : コミットの件名の接頭辞。接頭辞のないコミットは other
#   components      : 変更したファイルのパスを components.yaml の paths に当てはめたもの
#   resolved_issues : この変更で解消した issues.yaml の ID。手で追記する（生成では上書きしない）
#   resolved_legacy : 件名に解消が書かれている、台帳より前の KI の ID
"""


class IndentedDumper(yaml.SafeDumper):
    """Indent list items under their key, as yamllint expects."""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def git(*args):
    result = subprocess.run(
        ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True
    )
    return result.stdout


def components_for(files, components):
    hit = set()
    for component in components:
        for path in component["paths"]:
            if any(f == path or f.startswith(path + "/") for f in files):
                hit.add(component["id"])
    return sorted(hit)


def describe(commit, components):
    date, subject = git("show", "-s", "--date=short", "--format=%ad%n%s", commit).split("\n")[:2]
    files = git("show", "--name-only", "--format=", "-m", "--first-parent", commit)
    pr = re.search(r"\(#(\d+)\)\s*$", subject)
    summary = re.sub(r"\s*\(#\d+\)\s*$", "", subject)
    kind = re.match(r"^([a-z]+)(\([^)]*\))?:\s*", summary)
    entry = {
        "id": None,
        "date": date,
        "type": kind.group(1) if kind else "other",
        "summary": summary[kind.end() :] if kind else summary,
        "commit": commit,
        "pr": int(pr.group(1)) if pr else None,
        "components": components_for(files.split(), components),
        "resolved_issues": [],
    }
    # Only an ID that the subject itself says was resolved; a mere mention is not enough.
    legacy = sorted(set(re.findall(r"(KI-\d+) (?:が解消|を削除)", summary)))
    if legacy:
        entry["resolved_legacy"] = legacy
    return entry


def main():
    ref = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    components = yaml.safe_load(COMPONENTS.read_text())["components"]
    existing = []
    if CHANGES.exists():
        existing = yaml.safe_load(CHANGES.read_text())["changes"]
    # Abbreviated hashes differ between machines (core.abbrev), so match them as prefixes.
    known = tuple(c["commit"] for c in existing)
    number = max((int(c["id"].split("-")[1]) for c in existing), default=0)
    added = 0
    for full in git("log", "--reverse", "--format=%H", ref).split():
        if full.startswith(known):
            continue
        commit = full[:7]
        number += 1
        added += 1
        entry = describe(commit, components)
        entry["id"] = f"CHG-{number:03d}"
        existing.append(entry)
    body = yaml.dump(
        {"changes": existing},
        Dumper=IndentedDumper,
        allow_unicode=True,
        sort_keys=False,
        width=100,
    )
    CHANGES.write_text(HEADER + body)
    print(f"added {added}, total {len(existing)}")


if __name__ == "__main__":
    main()
