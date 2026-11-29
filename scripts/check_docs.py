# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Check the registers and documents under docs/.

Usage: uv run scripts/check_docs.py

Checks: duplicate IDs, references to unknown IDs, required fields and allowed values,
private issues without details, repository paths that do not exist, evidence line numbers,
broken relative links and anchors, and the header table of each design document.
Mermaid rendering, Markdown lint and Wiki differences are checked by other CI steps.
"""

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
REGISTERS = DOCS / "registers"

PREFIX = {
    "requirements": "REQ",
    "components": "CMP",
    "issues": "ISS",
    "changes": "CHG",
}
PUBLIC_ISSUE = {
    "id",
    "title",
    "severity",
    "type",
    "confirmation",
    "status",
    "evidence",
    "impact",
    "fix",
    "components",
    "prs",
}
PRIVATE_ISSUE = {"id", "title", "severity", "status", "visibility"}
REQUIRED = {
    "requirements": {"id", "type", "text", "basis", "priority", "components", "tests"},
    "components": {"id", "name", "role", "paths", "depends_on", "requirements"},
    "changes": {
        "id",
        "date",
        "type",
        "summary",
        "commit",
        "pr",
        "components",
        "resolved_issues",
    },
}
ENUMS = {
    "requirements": {
        "type": {"functional", "non-functional"},
        "basis": {"current", "agreed"},
    },
    "issues": {
        "severity": {"critical", "high", "medium", "low"},
        "type": {"bug", "weakness", "drift", "missing"},
        "confirmation": {"confirmed", "suspected"},
        "status": {"open", "fixing", "fixed", "accepted"},
        "visibility": {"private"},
    },
}
# field name -> register that its values point to
REFERENCES = {
    "requirements": {"components": "components"},
    "components": {"depends_on": "components", "requirements": "requirements"},
    "issues": {"components": "components"},
    "changes": {"components": "components", "resolved_issues": "issues"},
}
# fields that may be an empty list or null
MAY_BE_EMPTY = {
    "depends_on",
    "requirements",
    "prs",
    "pr",
    "components",
    "resolved_issues",
}
HEADER_ROWS = ("文書 ID", "対象", "確認日", "確認した版")
ID_IN_TEXT = re.compile(r"\b(REQ|CMP|ISS|CHG)-\d{3}\b")
PATH_LINE = re.compile(r"(?<![\w./-])([\w.-]+(?:/[\w.-]+)*\.(?:yml|yaml|sh|py|cfg)|Makefile):(\d+)")
LINK = re.compile(r"\]\(([^()\s]+)\)")

errors = []


def error(where, message):
    errors.append(f"{where}: {message}")


def load_registers():
    registers = {}
    for name, prefix in PREFIX.items():
        path = REGISTERS / f"{name}.yaml"
        entries = yaml.safe_load(path.read_text())[name]
        seen = {}
        for entry in entries:
            identifier = str(entry.get("id", ""))
            if not re.fullmatch(rf"{prefix}-\d{{3}}", identifier):
                error(path.name, f"invalid id: {identifier!r}")
            if identifier in seen:
                error(path.name, f"duplicate id: {identifier}")
            seen[identifier] = entry
        legacy = [e["legacy_id"] for e in entries if e.get("legacy_id")]
        for value in sorted({v for v in legacy if legacy.count(v) > 1}):
            error(path.name, f"duplicate legacy_id: {value}")
        registers[name] = seen
    return registers


def check_fields(registers):
    for name, entries in registers.items():
        for identifier, entry in entries.items():
            where = f"{name}.yaml {identifier}"
            if name == "issues" and entry.get("visibility") == "private":
                required = PRIVATE_ISSUE
                for field in sorted(set(entry) - PRIVATE_ISSUE - {"legacy_id"}):
                    error(where, f"private issue must not publish the field {field}")
            elif name == "issues":
                required = PUBLIC_ISSUE
            else:
                required = REQUIRED[name]
            for field in sorted(required):
                if field not in entry:
                    error(where, f"missing field: {field}")
                elif field not in MAY_BE_EMPTY and entry[field] in (None, "", []):
                    error(where, f"empty field: {field}")
            for field, allowed in ENUMS.get(name, {}).items():
                if field in entry and entry[field] not in allowed:
                    error(where, f"invalid {field}: {entry[field]}")
            for field, target in REFERENCES[name].items():
                for value in entry.get(field) or []:
                    if value not in registers[target]:
                        error(where, f"unknown reference in {field}: {value}")


def check_symmetry(registers):
    """components.requirements and requirements.components must agree."""
    components, requirements = registers["components"], registers["requirements"]
    left = {(c, r) for c, e in components.items() for r in e.get("requirements") or []}
    right = {(c, r) for r, e in requirements.items() for c in e.get("components") or []}
    for component, requirement in sorted(left ^ right):
        error("registers", f"{component} and {requirement} do not refer to each other")


def check_evidence(where, text):
    for match in PATH_LINE.finditer(text):
        path, line = ROOT / match.group(1), int(match.group(2))
        if not path.is_file():
            error(where, f"path not found: {match.group(1)}")
        elif line > len(path.read_text().splitlines()):
            error(where, f"line out of range: {match.group(0)}")


def check_paths(registers):
    for identifier, component in registers["components"].items():
        for path in component.get("paths") or []:
            if not (ROOT / path).exists():
                error(f"components.yaml {identifier}", f"path not found: {path}")
    for identifier, issue in registers["issues"].items():
        # Evidence of closed issues describes the past, so only pending ones are checked.
        if issue.get("status") in ("open", "fixing"):
            for text in issue.get("evidence") or []:
                check_evidence(f"issues.yaml {identifier}", text)
    tests = set(re.findall(r"\bTC-\d{2}\b", (DOCS / "design/testing.md").read_text()))
    for identifier, requirement in registers["requirements"].items():
        for test in requirement.get("tests") or []:
            if test != "review" and test not in tests:
                error(f"requirements.yaml {identifier}", f"unknown test: {test}")


def anchors(path):
    """GitHub style anchors of the headings in a Markdown file."""
    found, fenced = set(), False
    for line in path.read_text().splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        match = None if fenced else re.match(r"^#{1,6} (.+)$", line)
        if match:
            slug = re.sub(r"[^\w\- ]", "", match.group(1).strip().lower())
            slug = slug.replace(" ", "-")
            candidate, number = slug, 1
            while candidate in found:
                candidate, number = f"{slug}-{number}", number + 1
            found.add(candidate)
    return found


def check_markdown(registers):
    known = {i for entries in registers.values() for i in entries}
    document_ids = {}
    files = [ROOT / "README.md", *sorted(DOCS.rglob("*.md"))]
    for path in files:
        where = path.relative_to(ROOT).as_posix()
        text = path.read_text()
        fenced = False
        for line in text.splitlines():
            if line.lstrip().startswith("```"):
                fenced = not fenced
                continue
            if fenced:
                continue
            for target in LINK.findall(line):
                if re.match(r"^(https?://|mailto:)", target):
                    continue
                relative, _, anchor = target.partition("#")
                resolved = (path.parent / relative).resolve() if relative else path
                if not resolved.exists():
                    error(where, f"broken link: {target}")
                elif anchor and resolved.suffix == ".md" and anchor not in anchors(resolved):
                    error(where, f"missing anchor: {target}")
        for match in ID_IN_TEXT.finditer(text):
            if match.group(0) not in known:
                error(where, f"unknown id: {match.group(0)}")
        if path.parent == DOCS / "design":
            check_header(path, where, text, document_ids)


def check_header(path, where, text, document_ids):
    header = dict(re.findall(r"^\| ([^|]+?) \| (.+?) \|$", text.split("\n## ")[0], re.MULTILINE))
    for row in HEADER_ROWS:
        if row not in header:
            error(where, f"missing header row: {row}")
    identifier = header.get("文書 ID", "")
    if identifier in document_ids:
        error(where, f"duplicate document id: {identifier}")
    document_ids[identifier] = path
    for target in re.findall(r"`([^`]+)`", header.get("対象", "")):
        if not (ROOT / target).exists():
            error(where, f"header path not found: {target}")
    if "確認日" in header and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", header["確認日"]):
        error(where, "確認日 must be YYYY-MM-DD")
    if "確認した版" in header and not re.search(r"`[0-9a-f]{7,40}`", header["確認した版"]):
        error(where, "確認した版 must contain a commit id")


def main():
    registers = load_registers()
    check_fields(registers)
    check_symmetry(registers)
    check_paths(registers)
    check_markdown(registers)
    for message in errors:
        print(f"error: {message}")
    if errors:
        sys.exit(1)
    counts = ", ".join(f"{n} {len(e)}" for n, e in registers.items())
    print(f"ok ({counts})")


if __name__ == "__main__":
    main()
