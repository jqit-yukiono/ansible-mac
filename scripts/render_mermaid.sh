#!/usr/bin/env bash
# Render every Mermaid block in README.md and docs/ to make sure that it can be drawn.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MERMAID_CLI="@mermaid-js/mermaid-cli@12.2.0"

work="$(mktemp -d)"
trap 'rm -rf "${work}"' EXIT

# The CI runner cannot use the Chromium sandbox.
printf '{"args": ["--no-sandbox"]}\n' >"${work}/puppeteer.json"

status=0
while IFS= read -r -d '' file; do
  if ! grep -q '^```mermaid' "${ROOT}/${file}"; then
    continue
  fi
  printf 'render: %s\n' "${file}"
  if ! npx --yes "${MERMAID_CLI}" --quiet --puppeteerConfigFile "${work}/puppeteer.json" \
    --input "${ROOT}/${file}" --output "${work}/rendered.md"; then
    printf 'error: Mermaid rendering failed: %s\n' "${file}" >&2
    status=1
  fi
done < <(git -C "${ROOT}" ls-files -z --cached --others --exclude-standard README.md docs | grep -z '\.md$')

# Diagrams generated from the registers only exist in the Wiki pages.
mkdir "${work}/wiki"
if command -v uv >/dev/null 2>&1; then
  uv run --quiet "${ROOT}/scripts/sync_wiki.py" "${work}/wiki" >/dev/null
elif python3 -c 'import yaml' 2>/dev/null; then
  python3 "${ROOT}/scripts/sync_wiki.py" "${work}/wiki" >/dev/null
else
  printf 'error: install uv, or PyYAML for python3, to render the generated pages\n' >&2
  exit 1
fi
printf 'render: generated components page\n'
if ! npx --yes "${MERMAID_CLI}" --quiet --puppeteerConfigFile "${work}/puppeteer.json" \
  --input "${work}/wiki/components.md" --output "${work}/rendered.md"; then
  printf 'error: Mermaid rendering failed: generated components page\n' >&2
  status=1
fi

exit "${status}"
