#!/usr/bin/env bash
set -euo pipefail

DOTFILES_DIR="${DOTFILES_DIR:-${HOME}/dotfiles}"
DOTFILES_HOME="${DOTFILES_DIR}/home"

log() {
  printf '%s\n' "$*"
}

copy_file() {
  local source="$1"
  local relative_target="$2"
  local target="${DOTFILES_HOME}/${relative_target}"

  if [[ ! -f "${source}" ]]; then
    return
  fi

  mkdir -p "$(dirname "${target}")"
  cp "${source}" "${target}"
  log "copied: ${source} -> ${target}"
}

copy_dir() {
  local source="$1"
  local relative_target="$2"
  local target="${DOTFILES_HOME}/${relative_target}"

  if [[ ! -d "${source}" ]]; then
    return
  fi

  mkdir -p "$(dirname "${target}")"
  rm -rf "${target}"
  cp -R "${source}" "${target}"
  log "copied: ${source} -> ${target}"
}

if [[ ! -d "${DOTFILES_DIR}" ]]; then
  log "dotfiles directory not found: ${DOTFILES_DIR}"
  log "Run make dotfiles first, or set DOTFILES_DIR=/path/to/dotfiles."
  exit 1
fi

log "==> Importing VS Code settings"
VSCODE_USER_DIR="${HOME}/Library/Application Support/Code/User"
copy_file "${VSCODE_USER_DIR}/settings.json" "Library/Application Support/Code/User/settings.json"
copy_file "${VSCODE_USER_DIR}/keybindings.json" "Library/Application Support/Code/User/keybindings.json"
copy_file "${VSCODE_USER_DIR}/tasks.json" "Library/Application Support/Code/User/tasks.json"
copy_dir "${VSCODE_USER_DIR}/snippets" "Library/Application Support/Code/User/snippets"
copy_dir "${VSCODE_USER_DIR}/prompts" "Library/Application Support/Code/User/prompts"

# Thunderbird is handled by scripts/thunderbird.py (make export-thunderbird), which leaves out
# sync tokens, runtime state and absolute paths. prefs.js is not copied as it is.

log "==> Importing FileZilla settings"
# Only the window layout. The rest of ~/.config/filezilla is left out on purpose:
# sitemanager.xml holds the saved servers and users, filezilla.xml the open tabs and proxy
# settings, and queue.sqlite3 the transfer queue.
copy_file "${HOME}/.config/filezilla/layout.xml" ".config/filezilla/layout.xml"
copy_file "${HOME}/Library/Preferences/org.filezilla-project.filezilla.plist" \
  "Library/Preferences/org.filezilla-project.filezilla.plist"

log "==> Importing Eclipse/Pleiades lightweight settings"
copy_file "${HOME}/Library/Application Support/setup-pleiades/Preferences" \
  "Library/Application Support/setup-pleiades/Preferences"
find "${HOME}/Library/Preferences" -maxdepth 1 -type f -iname '*eclipse*' -print0 2>/dev/null |
  while IFS= read -r -d '' preference_file; do
    copy_file "${preference_file}" "Library/Preferences/$(basename "${preference_file}")"
  done

# Earlier versions copied whole directories. Files that are no longer imported stay in the
# dotfiles checkout until someone removes them, so point them out.
leftovers=()
while IFS= read -r -d '' leftover; do
  leftovers+=("${leftover}")
done < <(find "${DOTFILES_HOME}/.config/filezilla" -mindepth 1 -maxdepth 1 ! -name layout.xml -print0 2>/dev/null)
if [[ -e "${DOTFILES_HOME}/Library/Thunderbird" ]]; then
  leftovers+=("${DOTFILES_HOME}/Library/Thunderbird")
fi
if ((${#leftovers[@]} > 0)); then
  log "warning: these are no longer imported and may hold credentials. Check and remove them:"
  printf '  %s\n' "${leftovers[@]}"
  log "If they were ever committed, they stay in the git history: change the passwords as well."
fi

log "==> Done"
log "Review ${DOTFILES_HOME} before committing. Secrets such as cert DBs, mail stores, FileZilla servers, and VS Code globalStorage are intentionally skipped. Thunderbird: make export-thunderbird."
