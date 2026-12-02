# データモデル

| 項目 | 内容 |
| --- | --- |
| 文書 ID | DOC-008 |
| 対象 | `group_vars/all.yml` `vars` `roles` `docs/registers` |
| 確認日 | 2026-11-29 |
| 確認した版 | `3a9da4b` |

このリポジトリにはデータベースがありません。ここでは、扱う情報の関係と、情報ごとの正本をまとめます。

## 1. 構成の情報

```mermaid
erDiagram
  PROFILE ||--o{ EXTRA_LIST : "差分を持つ"
  COMMON_LIST ||--|{ ITEM : "含む"
  EXTRA_LIST ||--o{ ITEM : "含む"
  PROFILE ||--|{ EFFECTIVE_LIST : "合成する"
  COMMON_LIST ||--o{ EFFECTIVE_LIST : "元になる"
  EFFECTIVE_LIST }o--|| ROLE : "入力になる"

  PROFILE {
    string name "dev / personal"
    string macos_hostname_purpose "DEV / OA"
  }
  ITEM {
    string name "formula / cask / App Store の id"
  }
  ROLE {
    string name "homebrew / mas など"
  }
```

合成の規則は [basic-design.md](basic-design.md) の 4 章、変数の一覧は [detailed-design.md](detailed-design.md) の 3 章です。

## 2. 台帳の情報

```mermaid
erDiagram
  REQUIREMENT }o--o{ COMPONENT : "関係する"
  COMPONENT }o--o{ COMPONENT : "依存する"
  ISSUE }o--o{ COMPONENT : "影響する"
  CHANGE }o--o{ COMPONENT : "変更する"
  CHANGE }o--o{ ISSUE : "解消する"
  REQUIREMENT }o--o{ TEST_CASE : "確認する"
```

非公開の課題（`visibility: private`）は、公開側では構成要素との関係を持ちません。

## 3. 情報ごとの正本

| 情報 | 正本 | 写し・派生 | 書き換える主体 |
| --- | --- | --- | --- |
| 導入する formula / cask / App Store アプリ | `group_vars/all.yml`、`vars/*.yml` | [catalog.md](catalog.md) | 人（PR） |
| Pleiades / FileZilla の版数 | `group_vars/all.yml` | なし | 版数追従ワークフロー、人 |
| 配布物 | 社内 Nexus（`raw-tools`） | 各 Mac の `~/Downloads` | Jenkins |
| macOS の設定値 | `roles/macos/defaults/main.yml` | 各 Mac の `defaults` | `macos` role |
| ホスト名 | `macos` role の生成規則 | 各 Mac | `macos` role |
| `/etc/hosts` の管理ブロック | `roles/macos/defaults/main.yml` | 各 Mac の `/etc/hosts` | `macos` role |
| Git のユーザー設定 | `group_vars/all.yml` と dotfiles の `.gitconfig` の二重（ISS-017） | `~/.gitconfig` | `git` role、dotfiles |
| dotfiles | `jqit-yukiono/dotfiles` | `~/dotfiles` | 人、`import-app-settings.sh` |
| Thunderbird の設定 | 今の Mac の `prefs.js`（書き出し時点） | dotfiles の `apps/thunderbird/user.js`（非公開）、各 Mac のプロファイル | `thunderbird.py`、人（dotfiles へのコミット） |
| Thunderbird のローカルだけのデータ | 今の Mac のプロファイル | NAS の暗号化アーカイブ（`/Volumes/Share/local-data.tar.gz.enc`）、各 Mac のプロファイル | `thunderbird.py` |
| MCP サーバの定義 | `roles/mcp/defaults/main.yml` | `~/.claude.json`（登録後は更新されない。ISS-010） | `mcp` role |
| 秘密情報 | Vault | `~/.secrets.env`、`~/.claude.json` は参照のみ | dotfiles の復元 |
| 要件、構成要素、課題 | `docs/registers/*.yaml` | Wiki | 人（PR） |
| 変更の履歴 | git の履歴 | `changes.yaml`、Wiki | `update_changes.py` |
| 文書 | `docs/` | Wiki | `sync_wiki.py` |
