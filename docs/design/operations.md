# 運用手順書

| 項目 | 内容 |
| --- | --- |
| 文書 ID | DOC-005 |
| 対象 | `Makefile` `site.yml` `scripts` `.github/workflows` |
| 確認日 | 2026-11-29 |
| 確認した版 | `3a9da4b` |
| 関連 | 仕組みは [basic-design.md](basic-design.md)、既知の不具合は [issues.yaml](../registers/issues.yaml) |

## 1. 事前準備

実行前に、次を確認します。

- [ ] macOS（Apple Silicon）で、管理者権限を持つ通常ユーザーでログインしている（`sudo make ...` は不可）
- [ ] App Store アプリでサインイン済み。利用規約や支払い情報の確認が残っていない
- [ ] 社内 Nexus（`nexus.sk4869.info`）に到達できる（Pleiades / FileZilla の取得に必要）
- [ ] Vault にログインできる（`personal`、または `dev` で秘密情報を復元するとき）
- [ ] macOS のログインパスワードが分かる（実行の冒頭で 2 回入力する）

## 2. 初回セットアップ

### 2.1 手順

1. リポジトリを取得します。

   ```bash
   git clone git@github.com:jqit-yukiono/ansible-mac.git    # SSH
   # git clone https://github.com/jqit-yukiono/ansible-mac.git  # HTTPS
   cd ansible-mac
   ```

2. 前提ツール（Homebrew・Ansible・collection）を導入します。

   ```bash
   make init
   ```

   Homebrew を新規に導入した場合、`brew` は PATH に入っていません。続けて実行する前に PATH を通します。

   ```bash
   eval "$(/opt/homebrew/bin/brew shellenv)"
   ```

   dotfiles は非公開なので、続けて GitHub の認証を済ませます（ISS-038）。

   ```bash
   brew install gh && gh auth login && gh auth setup-git
   ```

3. 変数を確認します。他人の環境で使う場合は、`group_vars/all.yml` の `git_user_name` / `git_user_email` を自分の値に変更します。

4. プロファイルを選んで実行します。実行の冒頭で macOS のログインパスワードを尋ねられます。

   ```bash
   make dev        # 開発用（playbook + npm + uv）
   make personal   # 普段使い用（playbook のみ）
   ```

### 2.2 実行後の手作業

| 作業 | 対象 | 内容 |
| --- | --- | --- |
| Pleiades のインストール | `dev` | `~/Downloads/pleiades-*.dmg` を開いてインストールする |
| FileZilla の配置 | 共通 | `~/Downloads/FileZilla_*.app.tar.bz2` を展開し、`.app` を `/Applications` へ移動する |
| 秘密情報の復元 | `dev` | Vault にログインし、`cd ~/dotfiles && ./install.sh --restore-secrets` を実行する（ISS-018）。`personal` は自動 |
| 新しいシェルを開く | 共通 | dotfiles の `.zprofile` が Homebrew の PATH などを設定する |
| MCP の確認 | 共通 | `claude mcp list` で、登録されたサーバと接続状態を確認する |
| Xcode 依存 formula | `dev` | `swiftlint` が入っていなければ、Xcode の導入後に `make dev` を再実行する |

## 3. 日常運用

### 3.1 定義の変更を反映する

YAML を編集して、同じコマンドを再実行します。再実行しても、導入済みのものは変更されません。

```bash
make dev        # または make personal
```

### 3.2 部分的に実行する

`make <target>` の部分実行はプロファイルを引き継ぎません（ISS-006）。プロファイルを保つには `ansible-playbook` を直接使います。

| 対象 | 推奨コマンド | 補足 |
| --- | --- | --- |
| Homebrew | `ansible-playbook site.yml --tags homebrew -e @vars/dev.yml` | `xcode` role も実行される |
| App Store | `ansible-playbook site.yml --tags mas -e @vars/dev.yml` | |
| Xcode 依存 formula | `ansible-playbook site.yml --tags xcode -e @vars/dev.yml` | `make xcode` は何もしない（ISS-015） |
| Pleiades | `ansible-playbook site.yml --tags pleiades -e @vars/dev.yml` | `dev` のみ有効 |
| FileZilla | `make filezilla` | 共通で有効 |
| macOS 設定 | `ansible-playbook site.yml --tags macos -e @vars/dev.yml` | プロファイルを付けないとホスト名の用途名が消える |
| Git | `make git` | |
| dotfiles | `ansible-playbook site.yml --tags dotfiles -e @vars/personal.yml` | `personal` は `--restore-secrets` 付き |
| MCP | `ansible-playbook site.yml --tags mcp` | `make` ターゲットはない |
| アプリ設定の取り込み | `make import-settings` | 3.6 を参照 |
| Thunderbird の設定 | `make export-thunderbird`（書き出し）/ `make thunderbird`（配布） | 3.9 を参照 |
| npm / uv | `make npm` / `make uv` | `make dev` でも実行される |

`sudo` が不要な対象（`git`、`dotfiles` など）は、パスワードの入力で空のまま Enter でも動きます。

### 3.3 ドライランを使う

`make check-dev` / `make check-personal` は、パスワードを空にすると `/etc/hosts` を飛ばして実行します。
dotfiles を clone できないとき（ISS-038）と、`~/dotfiles` に未コミットの変更があるとき（ISS-014）は、`dotfiles` role で止まります。ほかの部分は、`ansible-playbook site.yml --check --skip-tags dotfiles -e @vars/personal.yml`（`dev` は `vars/dev.yml`）で確認できます。

```bash
# パスワード入力を省略し、git role だけを確認する例
ansible-playbook site.yml --check --tags git -e @vars/dev.yml -e ansible_become_password=
```

`homebrew` モジュールの結果は常に changed になるため、差分の確認には向きません。
実機への反映前の確認は、変更が小さいうちに実行して出力を読む運用になります。

### 3.4 パッケージ・アプリを追加・削除する

| 追加したいもの | 追記先 |
| --- | --- |
| 両プロファイルに入れる formula | `group_vars/all.yml` の `homebrew_packages_common` |
| 両プロファイルに入れる cask | `group_vars/all.yml` の `homebrew_casks_common` |
| 両プロファイルに入れる App Store アプリ | `group_vars/all.yml` の `mas_apps_common`（`id` と `name`） |
| `dev` だけ | `vars/dev.yml` の `homebrew_packages_dev_extra` / `homebrew_casks_dev_extra` / `mas_apps_dev_extra` |
| `personal` だけ | `vars/personal.yml` の `homebrew_casks_personal_extra` / `mas_apps_personal_extra` |

手順は次のとおりです。

1. 追記先の YAML を編集する（コメントで分類を揃える）
2. `yamllint .` と `ansible-playbook site.yml --syntax-check -e @vars/dev.yml`（`personal` も）で検査する
3. `ansible-playbook site.yml --tags homebrew -e @vars/dev.yml` などで反映する
4. 件数が変わったら、[catalog.md](catalog.md) の件数サマリと一覧を更新する

**YAML から消しても、アンインストールはされません。** 不要になったものは `brew uninstall`（cask は `--cask`）で手動削除します。

### 3.5 MCP サーバを追加・変更する

- **追加**: `roles/mcp/defaults/main.yml` の `mcp_servers` に `name` と `config` を足し、`ansible-playbook site.yml --tags mcp` を実行します。
  トークンはコマンドに書かず、`sh -c 'set -a; . "$HOME/.secrets.env"; set +a; exec ...'` の形で実行時に読み込ませます
- **変更**: 登録済みのサーバは更新されません。`claude mcp remove <name> --scope user` で削除してから、再実行します
- 行長が 120 文字を超えると `ansible-lint` が失敗します。長いコマンドは折り返します（YAML の複数行のクォート文字列や、シェルの `\` が使えます）

### 3.6 アプリ設定を dotfiles に取り込む

```bash
make dotfiles          # ~/dotfiles を用意
make import-settings   # 現環境の設定を ~/dotfiles/home/ へコピー
cd ~/dotfiles
git status && git diff # 秘密情報が含まれていないことを確認
```

確認後、dotfiles リポジトリ側でコミットします。`import-settings` は、対象のディレクトリをコピー先で一度削除してから置き換えます。
取り込み対象は [catalog.md](catalog.md) の 7 章にあります。

### 3.7 Wiki への反映

`docs/` の変更を `main` にマージすると、ワークフロー `Sync docs to Wiki` が [Wiki](https://github.com/jqit-yukiono/ansible-mac/wiki) を自動で更新します。
**Wiki 上の編集は次の同期で上書きされる**ため、文書の修正は `docs/` に対して行ってください。

- **確認**: Actions タブで `Sync docs to Wiki` の結果を見る。`github-actions[bot]` がマージした PR では起動しない（`RELEASE_PAT` が使えない状態。ISS-002）。その場合は手動で反映する
- **手動で反映**: Actions タブから `Sync docs to Wiki` を実行する（`workflow_dispatch`）。または下のコマンド
- **差分の確認**: Wiki を clone して `--check` を実行する（書き込まない）

```bash
gh workflow run sync-wiki.yml --repo jqit-yukiono/ansible-mac    # 手動で反映
git clone https://github.com/jqit-yukiono/ansible-mac.wiki.git /tmp/ansible-mac-wiki
uv run scripts/sync_wiki.py /tmp/ansible-mac-wiki --check          # 差分の確認
```

`docs/` 内のリンクは、リポジトリ内の相対パスで書きます。
文書を追加・改名したときは、`scripts/sync_wiki.py` の `PAGE_ORDER`（サイドバーの順序）も直します。
前提として、Wiki の最初のページが作成済みであること。

書き込みは `GITHUB_TOKEN` だけで行います（初回の同期で確認済み）。PAT は使わないため、Secrets に登録する必要はありません。
かつては `WIKI_TOKEN` を優先する作りでしたが、登録された PAT で push が 403 になり、同期が失敗したため、やめました（ADR-15）。
失敗時の対処は、6 章のトラブルシューティングを参照してください。

### 3.9 Thunderbird の設定を新しい Mac に移す

起動中でも使えます。ただし `Mail/` は終了してから書き出す方が確実です。

1. **書き出す（今の Mac）**

   ```bash
   make export-thunderbird                                        # 設定だけ
   THUNDERBIRD_BACKUP_PASSWORD='...' make export-thunderbird THUNDERBIRD_EXPORT_FLAGS=--local-data
   ```

   - 書き出し先は `~/dotfiles/apps/thunderbird`（`THUNDERBIRD_EXPORT_DIR` で変更）。`user.js` と、`--local-data` のときは暗号化したアーカイブができます
   - パスワードは、コマンドラインに直接書かず、`~/.secrets.env` に `THUNDERBIRD_BACKUP_PASSWORD` として Vault へ登録しておきます（シェルの履歴に残さないため）
   - 出力は、除外した項目の数だけを表示します（値は表示しません）
2. **dotfiles にコミットする。** `user.js` にはメールアドレス、サーバー名、カレンダーの URL が入ります。**非公開のリポジトリ**に置いてください。アーカイブは、履歴が増えるため dotfiles に置かず、NAS（SMB の共有 `Share`、`/Volumes/Share/local-data.tar.gz.enc`）に置きます。`make thunderbird` の前に、共有をマウントしてください（マウントされていないと、ローカルデータの復元だけを飛ばして理由を表示します）
3. **配る（新しい Mac）。** `make dotfiles` で dotfiles を取得し、`make thunderbird` を実行します。Thunderbird は、まだ起動しないでください
4. **起動して OAuth を再認証する。** OAuth のアカウントは、再認証が要ります。メール本体は IMAP から再取得されます（件数が多いと時間がかかります）

| 状況 | 動作 |
| --- | --- |
| すでに起動したことがあるプロファイル | 既定の `seed` では配りません。`thunderbird_settings_mode: enforce` で配ると、`user.js` に書き、起動のたびに値が戻ります |
| 起動したら、空の画面やアカウントの追加画面になる | Thunderbird が別のプロファイルを使っています（ISS-039）。終了して、`profiles.ini` と `installs.ini` の `[Install...]` / `[...]` の `Default=` を、配った `Profiles/<名前>.default-release` に直します |
| プロファイルが複数あり、既定が決まらない | `profiles.ini` を置き換えずに止まります。`-e thunderbird_profile=<Profiles/ の下のディレクトリ名>` で指定します |
| パスワードが違う、アーカイブが壊れている | 復元が失敗して、playbook が止まります。何も書かず、再実行できます |
| Thunderbird が起動中 | `user.js` は配れます（反映は次の起動）。ローカルデータの復元は止まります。`-e thunderbird_quit_running=true` で、終了を依頼してから復元します |
| パスワードがない | ローカルデータの復元だけを止めて、理由を表示します |

ローカルデータには、メール本体（ローカルフォルダー、POP3）が入ります。復元は、起動したことがないプロファイルにだけ行います。署名のファイルがプロファイルの外にある ID は、書き出しの出力に件数が表示されます。手でコピーしてください。

### 3.8 課題と変更の記録

| 場面 | すること |
| --- | --- |
| 弱点や不具合を見つけた | `issues.yaml` に次の番号で追加する。未修正のセキュリティ課題は `visibility: private` にして、詳細はリポジトリの外に書く |
| 直し始めた / 直した | `status` を `fixing` / `fixed` にして、`prs` に PR 番号を書く。項目は削除しない |
| 非公開の課題を直した | 詳細を公開側へ移し、`visibility` を外してよい |
| PR をマージした | `uv run scripts/update_changes.py` を実行し、`resolved_issues` を追記して PR にする |

## 4. 版数の更新（Pleiades / FileZilla）

### 4.1 自動（通常）

1. Jenkins の Mirror Pipeline が新版を Nexus に置き、`repository_dispatch` を送る
2. 更新ワークフローが `group_vars/all.yml` を書き換えた PR（`auto/filezilla-<version>` または `auto/pleiades-<release>-<buildDate>`）を作る
3. PR をレビューして、マージする
4. 各 Mac で再実行して新版を取得する（`ansible-playbook site.yml --tags filezilla`、`--tags pleiades -e @vars/dev.yml`）

手順 2 のワークフローは、Secrets の `RELEASE_PAT`（`repo` スコープの PAT）を使います。`GITHUB_TOKEN` で作った PR では、追従する CI が起動しないためです。
未登録のときは、最初の checkout が `Input required and not supplied: token` で失敗します。PAT が失効した場合も、ワークフローは失敗します。いずれの失敗も Jenkins には伝わりません。
登録と更新は、次のコマンドで行います。値は対話プロンプトに貼り付け、コマンドラインや会話には書きません。

```bash
gh secret set RELEASE_PAT --repo jqit-yukiono/ansible-mac
```

### 4.2 手動

1. 取得先に新版のファイルがあることを確認します（HTTP 200 になること）。

   ```bash
   curl -sfI "https://nexus.sk4869.info/repository/raw-tools/filezilla/<version>/FileZilla_<version>_macos-arm64.app.tar.bz2" | head -1
   ```

2. `group_vars/all.yml` の `filezilla_version`（または `pleiades_release` と `pleiades_version`）を書き換えます
3. PR を作ってマージし、各 Mac で再実行します。ファイル名に版数が含まれるため、新版は別のファイルとして取得されます

### 4.3 追従の動作確認（テスト用 dispatch）

`RELEASE_PAT` を登録・更新したあと、PR が作られることを確認できます。**実際に PR が作られる**ため、確認後は閉じてください。

```bash
echo '{"event_type":"update-filezilla","client_payload":{"version":"<現在と異なる版>","jenkins":"manual-test"}}' \
  | gh api repos/jqit-yukiono/ansible-mac/dispatches --input -
```

Nexus に新版があるのに PR が作られていないとき（通知の取りこぼしなど）は、同じ方法で最新の版を指定して dispatch すると、その版への追従 PR が作られます。この場合の PR は閉じずに、レビューしてマージします。
Pleiades は `release` と `buildDate` を指定します。値は、Nexus の格納物（4.2 の `curl -sfI`）と合わせます。

```bash
echo '{"event_type":"update-pleiades","client_payload":{"release":"<リリース>","buildDate":"<build date>","jenkins":"manual"}}' \
  | gh api repos/jqit-yukiono/ansible-mac/dispatches --input -
```

## 5. 変更の進め方

1. `main` から作業ブランチを作ります。`main` へ直接コミットしません
2. 変更して、ローカルで検査します。

   ```bash
   yamllint .
   ansible-playbook site.yml --syntax-check -e @vars/dev.yml
   ansible-playbook site.yml --syntax-check -e @vars/personal.yml
   ansible-lint                                   # 要インストール（brew install ansible-lint）
   shfmt -d -i 2 -ci scripts/*.sh
   shellcheck scripts/*.sh                        # 要インストール（brew install shellcheck）
   npx --yes markdownlint-cli2@0.18.1 README.md "docs/**/*.md"
   pre-commit run --all-files
   uv run scripts/check_docs.py
   ```

3. コミットメッセージは `<type>: <日本語の説明>` にします（`feat` / `fix` / `chore` / `docs` / `refactor` / `test` / `style` / `perf`）
4. push して PR を作ります。CI の結果を確認します。すべて通ることを見てください
5. squash マージします
6. 設計に関わる変更なら、[AGENTS.md](../AGENTS.md) の「更新の約束」に従って文書も更新します

## 6. トラブルシューティング

| 症状 | 原因 | 対処 |
| --- | --- | --- |
| `sudo: a terminal is required to read the password` / `sudo: a password is required`（cask の導入中） | パスワードを空で実行した、または `sudo make` で実行した | 通常ユーザーで `make dev` を実行し、冒頭でパスワードを入力する。特定の cask だけ失敗するときは `brew install --cask docker-desktop webex-meetings` を手動で実行してから再実行する |
| cask が失敗しているのに play が止まらない | `Install Homebrew casks` は `ignore_errors: true` | 出力の `...ignoring` を確認し、該当の cask を手動で導入する |
| `Error running command 'install' on app '<app-id>':`（以降が空） | App Store の状態 | App Store アプリでサインインしているか、利用規約・支払い情報の確認が残っていないか、`mas config` で `store` / `region` が表示されるかを確認する。`mas list` が固まる場合は App Store アプリを開いて状態を直すか `mas reset` を実行する。直したら `make mas` を再実行する |
| `command not found: brew` / `ansible-playbook` | PATH に Homebrew がない | `eval "$(/opt/homebrew/bin/brew shellenv)"` を実行する |
| `Do not run this Makefile with sudo.` | root で実行した | `sudo` を外して実行する |
| `make xcode` が何も起きない | ターゲットがない（ISS-015） | `ansible-playbook site.yml --tags xcode -e @vars/dev.yml` |
| `make macos` の後にホスト名が変わった | プロファイルが引き継がれない（ISS-006） | `ansible-playbook site.yml --tags macos -e @vars/dev.yml` で戻す |
| `make pleiades` で何も取得されない | `pleiades_enabled` が `false`（ISS-006） | `ansible-playbook site.yml --tags pleiades -e @vars/dev.yml` |
| `Refusing to load formula ... from untrusted tap` | 信頼していない tap の formula | `homebrew` role が自動で信頼します。`brew` を手で使うときは `brew trust --formula <owner/tap/formula>` |
| `could not read Username for 'https://github.com'` | dotfiles を clone する認証がない（ISS-038） | 2.1 の GitHub の認証を済ませる |
| `Local modifications exist in the destination` | `~/dotfiles` に未コミットの変更がある（ISS-014） | 変更をコミットするか退避する。今回だけなら `-e dotfiles_update=false` |
| `curl: (22) The requested URL returned error: 404` | Nexus に該当の版数・ファイルがない、または到達できない | 4.2 の `curl -sfI` で URL を確認する。`*_version` / `*_release` を Nexus の内容に合わせる |
| FileZilla が Intel Mac で動かない | 取得するのは arm64 用 | `filezilla_filename` と `filezilla_url` を x86 用（`..._macos-x86.app.tar.bz2`）に差し替える。Nexus にも x86 用が格納されている（2026-10-24 に確認） |
| `claude CLI が見つからないため MCP 登録をスキップします` | `claude-code` cask が未導入、または PATH にない | `homebrew` を実行して導入し、新しいシェルで `mcp` を再実行する |
| MCP サーバが認証エラー、または起動しない | `~/.secrets.env` がない（ISS-018）、または Docker がない（ISS-019） | 2.2 の手順で復元する。`claude mcp list` で状態を見る |
| MCP の定義を変えたのに反映されない | 登録済みは更新しない仕様 | `claude mcp remove <name> --scope user` の後に再実行する |
| CI が赤い | 新しい lint 違反、または CI の環境の変化 | ログで違反箇所を確認する。`Install Ansible collections` で Python の `AttributeError` が出る場合は、`ci.yml` の `python-version` が ansible-core の未対応の版に解決されている。対応する版に固定する（現在は `3.13`） |
| 更新ワークフローが失敗する。未登録のときは `Input required and not supplied: token` | `RELEASE_PAT` が未登録、空、または失効している（ISS-001） | 4.1 の手順で登録・更新する。取り残された更新は、4.3 の dispatch で最新の版を指定して反映する（失敗した実行の再実行は、30 日を過ぎるとできない） |
| `Sync docs to Wiki` が `Wiki を clone できません` で失敗 | Wiki の最初のページが未作成、または `GITHUB_TOKEN` の権限が足りない | Web 画面で Wiki の最初のページを作る。`Permission ... denied`（403）のときは、ワークフローの `permissions: contents: write` と、リポジトリの Settings にある Actions の Workflow permissions を確認する |
| PR の `Validate Wiki pages` が `broken link` で失敗 | `docs/` 内のリンク先がない | 相対パスを直す。`uv run scripts/check_docs.py` で場所を確認する |
| Wiki の表示が `docs/` と違う | 同期が起動していない（ISS-002）、または Wiki 上で直接編集した | `Sync docs to Wiki` を手動で実行する |

## 7. 元に戻す

この playbook は「入れる」ことだけを宣言します。戻すときは、対象ごとに手動で行います。

| 対象 | 方法 |
| --- | --- |
| Homebrew のパッケージ | `brew uninstall <formula>` / `brew uninstall --cask <cask>` |
| macOS 設定 | `defaults delete <domain> <key>` の後 `killall Dock Finder` |
| ホスト名 | `sudo scutil --set ComputerName <旧名>`（`HostName` / `LocalHostName` も同様） |
| `/etc/hosts` | 下記 |
| Git 設定 | `git config --global --unset user.name`（`user.email` なども同様） |
| dotfiles | リンクを削除し、`~/.dotfiles-backup/<timestamp>/` に退避された元のファイルを戻す |
| MCP サーバ | `claude mcp remove <name> --scope user` |

`/etc/hosts` の管理ブロックは、`macos_internal_dns_entries` を空にしても削除されません。
バックアップを取ってから、マーカーの間を削除します。

```bash
sudo cp /etc/hosts /etc/hosts.bak
sudo sed -i '' '/BEGIN ANSIBLE MANAGED: internal sk4869.info/,/END ANSIBLE MANAGED: internal sk4869.info/d' /etc/hosts
```
