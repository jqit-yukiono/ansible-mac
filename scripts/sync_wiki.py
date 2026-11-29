# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Mirror docs/ into a cloned GitHub Wiki directory (one-way: docs/ is the source of truth).

Usage: uv run scripts/sync_wiki.py <wiki-dir> [--check]

  <wiki-dir>  a clone of <repo>.wiki.git. Committing and pushing are left to the caller.
  --check     write nothing; exit 1 when <wiki-dir> differs from what would be generated.

- docs/README.md becomes Home. docs/AGENTS.md and docs/design/<name>.md become the page <name>.
- docs/registers/*.yaml are rendered as pages (see REGISTER_PAGES).
- Relative links become Wiki page links, or repository URLs for files outside the pages.
- Only generated pages are written. A page carrying MARKER_ID that is no longer generated is
  removed. Pages without the marker (written by hand) are left alone.
- Nothing is written when a page links to a missing target.
"""

import argparse
import os
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "jqit-yukiono/ansible-mac")
REF = os.environ.get("DOCS_REF", "main")
REPO_URL = f"https://github.com/{REPOSITORY}"

MARKER_ID = "mirrored-from-docs"
MARKER = (
    f"<!-- {MARKER_ID}: generated from docs/ by scripts/sync_wiki.py. "
    "Edit docs/ in the repository, not this page. -->"
)

# Sidebar order of the pages. Pages that are not listed follow in alphabetical order.
PAGE_ORDER = [
    "known-issues",
    "changes",
    "requirements",
    "basic-design",
    "detailed-design",
    "data-model",
    "qa",
    "catalog",
    "operations",
    "testing",
    "design-decisions",
    "requirements-register",
    "components",
    "AGENTS",
]

# register file name -> page name
REGISTER_PAGES = {
    "issues.yaml": "known-issues",
    "changes.yaml": "changes",
    "requirements.yaml": "requirements-register",
    "components.yaml": "components",
}

SEVERITIES = ["critical", "high", "medium", "low"]
RECENT_CHANGES = 15
LINK = re.compile(r"\]\(([^()\s]+)\)")
FENCE = re.compile(r"^\s*```")


def load(name):
    key = name.removesuffix(".yaml")
    return yaml.safe_load((DOCS / "registers" / name).read_text())[key]


def cell(value):
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    text = "" if value is None else str(value)
    return text.replace("|", "\\|").replace("\n", " ").strip()


def table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + " --- |" * len(headers)]
    lines += ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def render_issues():
    issues = load("issues.yaml")
    pending = [i for i in issues if i["status"] in ("open", "fixing")]
    out = ["# 既知の課題", "", "重大度ごとの未対応（open / fixing）の件数です。", ""]
    out.append(
        table(
            ["重大度", "件数"],
            [(s, sum(i["severity"] == s for i in pending)) for s in SEVERITIES],
        )
    )
    for severity in SEVERITIES:
        group = [i for i in pending if i["severity"] == severity]
        if not group:
            continue
        out += ["", f"## {severity}", ""]
        for i in group:
            out += [f"### {i['id']} {i['title']}", ""]
            if i.get("visibility") == "private":
                out += [f"状態: {i['status']}。詳細は非公開です。", ""]
                continue
            rows = [
                ("状態", i["status"]),
                ("種別", f"{i['type']} / {i['confirmation']}"),
                ("起きること", i["impact"]),
                ("直し方の案", i["fix"]),
                ("根拠", " / ".join(i["evidence"])),
                ("構成要素", i["components"]),
            ]
            if i.get("legacy_id"):
                rows.append(("旧 ID", i["legacy_id"]))
            out += [table(["項目", "内容"], rows), ""]
    closed = [i for i in issues if i["status"] in ("fixed", "accepted")]
    if closed:
        out += ["", "## 解消した課題と、受け入れた課題", ""]
        out.append(
            table(
                ["ID", "題名", "重大度", "状態"],
                [(i["id"], i["title"], i["severity"], i["status"]) for i in closed],
            )
        )
    return "\n".join(out).rstrip() + "\n"


def change_rows(changes):
    rows = []
    for c in changes:
        pr = f"[#{c['pr']}]({REPO_URL}/pull/{c['pr']})" if c["pr"] else ""
        resolved = c["resolved_issues"] + c.get("resolved_legacy", [])
        rows.append(
            (
                c["id"],
                c["date"],
                c["type"],
                c["summary"],
                pr,
                c["components"],
                resolved,
            )
        )
    return table(["ID", "日付", "種別", "要約", "PR", "構成要素", "解消した課題"], rows)


def render_changes():
    changes = list(reversed(load("changes.yaml")))
    out = [
        "# 変更の履歴",
        "",
        "## 最近の変更",
        "",
        change_rows(changes[:RECENT_CHANGES]),
    ]
    if changes[RECENT_CHANGES:]:
        out += ["", "## それより前の変更", "", change_rows(changes[RECENT_CHANGES:])]
    return "\n".join(out) + "\n"


def render_requirements():
    rows = [
        (
            r["id"],
            r["type"],
            r["text"],
            r["priority"],
            r["basis"],
            r["components"],
            r["tests"],
            r.get("legacy_id"),
        )
        for r in load("requirements.yaml")
    ]
    headers = ["ID", "種別", "内容", "優先度", "値の根拠", "構成要素", "確認", "旧 ID"]
    return "# 要件の一覧\n\n" + table(headers, rows) + "\n"


def render_components():
    components = load("components.yaml")
    rows = [
        (c["id"], c["name"], c["role"], c["paths"], c["depends_on"], c["requirements"])
        for c in components
    ]
    headers = ["ID", "名前", "役割", "パス", "依存先", "要件"]
    graph = ["```mermaid", "flowchart LR"]
    graph += [f'  {c["id"].replace("-", "")}["{c["id"]} {c["name"]}"]' for c in components]
    for c in components:
        graph += [f"  {c['id'].replace('-', '')} --> {d.replace('-', '')}" for d in c["depends_on"]]
    graph.append("```")
    return (
        "# 構成要素\n\n矢印は依存先を指します。\n\n"
        + "\n".join(graph)
        + "\n\n"
        + table(headers, rows)
        + "\n"
    )


RENDERERS = {
    "known-issues": render_issues,
    "changes": render_changes,
    "requirements-register": render_requirements,
    "components": render_components,
}


def sources():
    """Map page name to the Markdown source file."""
    pages = {"Home": DOCS / "README.md", "AGENTS": DOCS / "AGENTS.md"}
    for path in sorted((DOCS / "design").glob("*.md")):
        pages[path.stem] = path
    return pages


def rewrite(text, source, by_path, errors):
    """Rewrite relative links outside fenced code blocks."""

    def replace(match):
        target = match.group(1)
        if re.match(r"^(https?://|mailto:|#)", target):
            return match.group(0)
        path, _, anchor = target.partition("#")
        resolved = (source.parent / path).resolve()
        suffix = f"#{anchor}" if anchor else ""
        if resolved in by_path:
            return f"]({by_path[resolved]}{suffix})"
        if resolved.exists() and resolved.is_relative_to(ROOT):
            kind = "tree" if resolved.is_dir() else "blob"
            relative = resolved.relative_to(ROOT).as_posix()
            return f"]({REPO_URL}/{kind}/{REF}/{relative}{suffix})"
        errors.append(f"{source.relative_to(ROOT)}: broken link: {target}")
        return match.group(0)

    lines, fenced = [], False
    for line in text.split("\n"):
        if FENCE.match(line):
            fenced = not fenced
        lines.append(line if fenced else LINK.sub(replace, line))
    return "\n".join(lines)


def title_of(content, name):
    match = re.search(r"^# (.+)$", content, re.MULTILINE)
    return match.group(1) if match else name


def generate():
    """Return {file name: content} for every generated page, and the list of errors."""
    pages = sources()
    by_path = {path.resolve(): name for name, path in pages.items()}
    for register, name in REGISTER_PAGES.items():
        by_path[(DOCS / "registers" / register).resolve()] = name
    errors, bodies = [], {}
    clash = set(pages) & set(RENDERERS)
    if clash:
        errors.append(f"page names used twice: {sorted(clash)}")
    for name, path in pages.items():
        bodies[name] = rewrite(path.read_text(), path, by_path, errors)
    for name, render in RENDERERS.items():
        bodies[name] = render()
    order = [n for n in PAGE_ORDER if n in bodies]
    order += sorted(set(bodies) - set(order) - {"Home"})
    sidebar = ["**[ホーム](Home)**", ""]
    sidebar += [f"- [{title_of(bodies[n], n)}]({n})" for n in order]
    sidebar += [
        "",
        "---",
        "",
        f"[リポジトリ]({REPO_URL}) / [docs/]({REPO_URL}/tree/{REF}/docs)",
    ]
    bodies["_Sidebar"] = "\n".join(sidebar) + "\n"
    bodies["_Footer"] = (
        f"このページは [docs/]({REPO_URL}/tree/{REF}/docs) から自動生成されています。"
        "Wiki 上で編集しても、次回の同期で上書きされます。\n"
    )
    return {f"{n}.md": f"{MARKER}\n\n{body}" for n, body in bodies.items()}, errors


def differences(files, wiki):
    """Return (pages to write, stale generated pages to remove)."""
    write = [
        name
        for name, content in sorted(files.items())
        if not (wiki / name).is_file() or (wiki / name).read_text() != content
    ]
    stale = [
        path.name
        for path in sorted(wiki.glob("*.md"))
        if path.name not in files and MARKER_ID in path.read_text()
    ]
    return write, stale


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("wiki_dir", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if not args.wiki_dir.is_dir():
        sys.exit(f"error: wiki directory not found: {args.wiki_dir}")
    files, errors = generate()
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        sys.exit("error: link check failed. Nothing was written")
    write, stale = differences(files, args.wiki_dir)
    if args.check:
        for name in write:
            print(f"differs: {name}")
        for name in stale:
            print(f"stale: {name}")
        if write or stale:
            sys.exit(1)
        print("no differences")
        return
    for name in write:
        (args.wiki_dir / name).write_text(files[name])
        print(f"write: {name}")
    for name in stale:
        (args.wiki_dir / name).unlink()
        print(f"remove: {name}")
    print("done")


if __name__ == "__main__":
    main()
