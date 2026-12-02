# ansible-mac

Ansible を使った Mac セットアップ自動化プロジェクトです。
Homebrew・App Store アプリ・macOS 設定・Git 設定・dotfiles・Claude Code の MCP サーバ登録までを、同じ手順で何度でも再現できます。

- **2 つのプロファイル**: 開発用（`dev`）と普段使い（`personal`）。共通セットに差分を足す構成
- **冪等**: 繰り返し実行しても同じ状態に収束
- **ローカル完結**: `localhost` への自己適用（SSH 不要）。入口は `make`

要件・設計・運用の詳細は **[docs/](docs/README.md)** にまとめています。

## 前提条件

- macOS（Apple Silicon 前提）
- 管理者権限を持つ通常ユーザー（`sudo make ...` は使えません）
- App Store にサインイン済み（`mas` を使うため）
- [Homebrew](https://brew.sh/ja/) と Ansible。未導入なら `make init` で導入できます

## クイックスタート

1. リポジトリをクローンします。

   ```bash
   git clone git@github.com:jqit-yukiono/ansible-mac.git     # SSH
   # git clone https://github.com/jqit-yukiono/ansible-mac.git   # HTTPS
   cd ansible-mac
   ```

2. 前提条件（Homebrew / Ansible / Ansible collection）をセットアップします。Homebrew を新規に導入した場合は、PATH も通します。

   ```bash
   make init
   eval "$(/opt/homebrew/bin/brew shellenv)"
   ```

3. 変数を確認します。自分の環境で使う場合は、`group_vars/all.yml` の Git の設定を書き換えます。

   ```yaml
   git_user_name: "Your Name"
   git_user_email: "your@email.com"
   ```

4. プロファイルを選んで実行します。実行の冒頭で macOS のログインパスワードを尋ねられます（理由は下の「実行時の注意」）。

   ```bash
   make dev        # 開発用（開発ツール + 共通セット）
   make personal   # 普段使い用（コミュニケーション / エンタメ + 共通セット、開発ツールなし）
   ```

実行後に、Pleiades / FileZilla の展開など、いくつか手作業が残ります。詳しくは [docs/design/operations.md](docs/design/operations.md) を参照してください。

## make ターゲット

| コマンド | 内容 |
| --- | --- |
| `make init` | 前提条件（Homebrew / Ansible / collection）のセットアップ |
| `make dev` | 開発用の全体適用（playbook + npm グローバルパッケージ + uv ツール） |
| `make personal` | 普段使い用の全体適用（playbook のみ） |
| `make check-dev` / `make check-personal` | ドライラン（現状は最後まで完走しません。[ISS-007](docs/registers/issues.yaml)） |
| `make homebrew` | Homebrew の formula / cask |
| `make mas` | App Store アプリ |
| `make pleiades` | Pleiades DMG の取得 |
| `make filezilla` | FileZilla アーカイブの取得 |
| `make macos` | macOS 設定、ホスト名、`/etc/hosts` |
| `make git` | Git のグローバル設定 |
| `make dotfiles` | dotfiles の clone/update と install |
| `make import-settings` | 現環境のアプリ設定を dotfiles に取り込み |
| `make export-thunderbird` / `make thunderbird` | Thunderbird の設定を書き出す / 配る（[運用手順書](docs/design/operations.md) の 3.9） |
| `make npm` / `make uv` | npm グローバルパッケージ / uv ツール |

> **部分実行のターゲットはプロファイルを引き継ぎません**（共通セットだけで動きます）。
> 特に `make macos` はホスト名の用途名が消え、`make pleiades` は何も取得しません。
> プロファイルを保つには `ansible-playbook site.yml --tags macos -e @vars/dev.yml` のように直接実行してください（[ISS-006](docs/registers/issues.yaml)）。
> また、`make xcode` は何も実行せず、MCP サーバ登録用のターゲットはありません（[ISS-015](docs/registers/issues.yaml)）。
> MCP は `ansible-playbook site.yml --tags mcp` で実行します。

ドライランや部分実行の使い分けは、[docs/design/operations.md](docs/design/operations.md) の 3 章にあります。

## プロファイル

2 つの違いは「開発に必要なものを入れるか」です。両者に共通する互換 CLI、エディタ、Office、AI ツールなどは、この環境を反映するために共通セットへ置いています。
個々のパッケージは [docs/design/catalog.md](docs/design/catalog.md) を参照してください。

| | 開発用 (`dev`) | 普段使い (`personal`) |
| --- | --- | --- |
| 共通 CLI（eza / bat / ripgrep / vim / ffmpeg など） | ✅ | ✅ |
| ansible / git / vault / mas | ✅ | ✅ |
| Node.js / nodenv / OpenJDK / jenv / uv | ✅ | ✅ |
| VS Code / wezterm / Chrome / qview / VLC | ✅ | ✅ |
| Microsoft Office / OneDrive | ✅ | ✅ |
| Discord / Slack | ✅ | ✅ |
| AI アシスタント（Claude / ChatGPT / Codex / Copilot の GUI・CLI） | ✅ | ✅ |
| Claude Code の MCP サーバ登録（11 件） | ✅ | ✅ |
| フォント（Nerd Font / HackGen など） | ✅ | ✅ |
| FileZilla（アーカイブの取得） | ✅ | ✅ |
| dotfiles | ✅ | ✅（Vault からの秘密情報の復元つき） |
| 開発系 CLI（gh / helm / maven / go など） | ✅ | ❌ |
| Docker / Postman / Sourcetree | ✅ | ❌ |
| swiftlint / Pleiades | ✅ | ❌ |
| App Store の開発系（Xcode / TestFlight / Developer） | ✅ | ❌ |
| npm / uv のグローバルツール | ✅ | ❌ |
| コミュニケーション（Webex） | ❌ | ✅ |
| エンタメ（Kindle / LINE） | ❌ | ✅ |
| ホスト名の用途名 | `DEV` | `OA` |

## 実行時の注意

**sudo のパスワード**: Microsoft Office、`docker-desktop`、`webex-meetings` のような pkg ベースの cask は、インストール中に内部で `sudo` を呼びます。
そのため playbook は実行の冒頭で **macOS のログインパスワード**を尋ね、Ansible の `become`（`/etc/hosts` の書き換え）と、Homebrew cask 用の askpass ヘルパの両方で使います。
`sudo make ...` は使わず、通常ユーザーで実行してください。`git` / `dotfiles` のように sudo が不要な対象だけを実行するときは、空のまま Enter で構いません。

**Mac App Store**: `mas` は App Store へのサインインが必要です。失敗する場合の確認事項は [docs/design/operations.md](docs/design/operations.md) の 6 章にあります。

**手作業が残るもの**: Pleiades（`~/Downloads` の DMG）と FileZilla（`.app.tar.bz2`）は、取得までを自動化しています。インストールは手作業です。

## ディレクトリ構成

```text
ansible-mac/
├── Makefile                  # エントリーポイント
├── ansible.cfg               # Ansible 設定
├── requirements.yml          # Ansible collection 依存関係
├── site.yml                  # メイン playbook
├── inventory/localhost       # ローカル実行用インベントリ
├── group_vars/all.yml        # 共通変数（共通 packages / casks / MAS / Git / dotfiles / 取得元）
├── vars/
│   ├── dev.yml               # 開発用プロファイル
│   └── personal.yml          # 普段使い用プロファイル
├── roles/
│   ├── homebrew/             # tap / formula / OpenJDK / cask / jenv
│   ├── mas/                  # Mac App Store アプリ
│   ├── xcode/                # Xcode 依存 formula
│   ├── pleiades/             # Pleiades All in One DMG の取得
│   ├── filezilla/            # FileZilla アーカイブの取得
│   ├── macos/                # macOS 設定 / ホスト名 / /etc/hosts
│   ├── git/                  # Git グローバル設定
│   ├── dotfiles/             # dotfiles の clone/update と install
│   ├── mcp/                  # Claude Code の MCP サーバ登録
│   └── thunderbird/          # Thunderbird の設定の配布
├── scripts/
│   ├── import-app-settings.sh  # 現環境のアプリ設定を dotfiles へ取り込み
│   ├── check_docs.py           # 台帳と文書の検査
│   ├── thunderbird.py          # Thunderbird の設定の書き出しと配布
│   ├── sync_wiki.py            # docs/ から GitHub Wiki を生成（--check で差分検出）
│   └── update_changes.py       # git の履歴から変更の台帳を生成
├── .github/workflows/        # CI、版数追従 PR の自動作成、docs/ の Wiki ミラー
└── docs/                     # 設計（design/）と台帳（registers/）。Wiki にも反映
```

## CI

GitHub Actions（`pull_request` と `main` への push）で、次のチェックを実行します。

| チェック | 内容 |
| --- | --- |
| `yamllint` | YAML のフォーマット・インデントチェック |
| `shfmt` | Shell スクリプトのフォーマットチェック |
| `shellcheck` | Shell スクリプトの静的チェック |
| `markdownlint-cli2` | Markdown（`README.md` と `docs/`）の静的チェック |
| `ruff`（pre-commit） | Python スクリプトの静的チェックと書式 |
| `unittest` | `scripts/test_*.py` のテスト |
| `scripts/check_docs.py` | 台帳の ID・参照・必須項目、パス、リンク、文書の見出し表 |
| `mermaid-cli` | Mermaid の図が描画できること |
| `scripts/sync_wiki.py` | Wiki の生成と、生成結果の再確認（`--check`） |
| `ansible-lint` | Ansible の静的チェック |
| `ansible-playbook --syntax-check` | Playbook の構文チェック |

別に、Pleiades / FileZilla の新版を `group_vars/all.yml` に反映する PR を自動作成するワークフローがあります
（Jenkins の Mirror Pipeline から `repository_dispatch` を受信。Secrets の `RELEASE_PAT` が必要です。[運用手順書](docs/design/operations.md)）。

## PR の自動レビュー

PR を作ると、Jenkins（`GitHub/ansible-mac-pr-review`）が Copilot / Claude Code でレビューし、`VERDICT` 付きのコメントを投稿します。
`VERDICT: APPROVE` なら `.github/workflows/copilot-review-handler.yml` が squash マージ（`--auto`）し、`REQUEST_CHANGES` なら `needs-human-review` ラベルを付けます。
レビューの前に、次の検査をすべて必須として実行します。1 つでも失敗すると、`APPROVE` でも `REQUEST_CHANGES` になります。

| 検査 | 内容 |
| --- | --- |
| gitleaks | PR が持ち込むコミットの secret scan |
| `yamllint --strict` | 警告も失敗にする |
| `actionlint` | GitHub Actions の workflow |
| `shellcheck` | 重大度の下限なし（style まで） |
| `shfmt -i 2 -ci` | Shell の書式 |
| `markdownlint-cli2` | すべての Markdown |
| `ansible-lint` | CI と同じ設定（`.ansible-lint`） |
| `ansible-playbook --syntax-check` | CI と同じ |
| opengrep | yaml / bash のルール。警告も失敗にする |

ローカルで先に確かめるときは、`yamllint --strict .`、`shellcheck scripts/*.sh`、`actionlint` などを使います。

また、`docs/` の変更は、`main` にマージすると GitHub Wiki へ自動で反映されます（`Sync docs to Wiki`。一方向で、正本は `docs/`）。
`docs/` を含む PR では、`Validate Wiki pages` が、Wiki 用の変換とリンクを検査します。

## ドキュメント

| 文書 | 内容 |
| --- | --- |
| [docs/README.md](docs/README.md) | 索引と、目的別の読み方 |
| [docs/AGENTS.md](docs/AGENTS.md) | AI が読む順番、更新の約束、用語 |
| [docs/design/](docs/design) | 要件定義、基本設計、詳細設計、データモデル、Q&A、カタログ、運用、テスト、設計判断 |
| [docs/registers/issues.yaml](docs/registers/issues.yaml) | 弱点と不具合の台帳 |
| [docs/registers/changes.yaml](docs/registers/changes.yaml) | 機能追加と修正の履歴 |

同じ内容は [GitHub Wiki](https://github.com/jqit-yukiono/ansible-mac/wiki) でも読めます（`docs/` から生成。編集は `docs/` に対して行ってください）。
