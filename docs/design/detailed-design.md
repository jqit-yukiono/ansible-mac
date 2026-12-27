# 詳細設計書

| 項目 | 内容 |
| --- | --- |
| 文書 ID | DOC-003 |
| 対象 | `Makefile` `roles` `scripts` `.github/workflows` |
| 確認日 | 2026-11-29 |
| 確認した版 | `3a9da4b` |
| 上位文書 | [basic-design.md](basic-design.md)（構成・実行モデル・セキュリティ） |

> 値は作成時点のものです。正は各 YAML です。版数（FileZilla / Pleiades）は自動更新されるため、ここには書きません。

## 1. Makefile

### 1.1 変数

| 変数 | 値 | 用途 |
| --- | --- | --- |
| `PLAYBOOK` | `ansible-playbook site.yml` | 全ターゲットが使う実行コマンド |
| `NPM_PACKAGES` | `@github/copilot @redocly/cli mcp-proxy multi-file-swagger pnpm yarn` | `make npm` の対象 |
| `UV_TOOLS` | `serena-agent` | `make uv` の対象 |

### 1.2 ターゲット

| ターゲット | 実行内容 | プロファイル | root ガード |
| --- | --- | --- | --- |
| `help`（`all`） | 使い方の表示 | — | — |
| `init` | 前提ツールの導入（1.4） | — | なし |
| `dev` | `ansible-playbook site.yml -e @vars/dev.yml` → `make npm` → `make uv` | `dev` | あり |
| `personal` | `ansible-playbook site.yml -e @vars/personal.yml` | `personal` | あり |
| `check-dev` | `ansible-playbook site.yml -e @vars/dev.yml --check` | `dev` | なし |
| `check-personal` | `ansible-playbook site.yml -e @vars/personal.yml --check` | `personal` | なし |
| `homebrew` | `--tags homebrew` | **なし** | あり |
| `mas` | `--tags mas` | **なし** | あり |
| `pleiades` | `--tags pleiades` | **なし** | なし |
| `filezilla` | `--tags filezilla` | **なし** | なし |
| `macos` | `--tags macos` | **なし** | あり |
| `git` | `--tags git` | **なし** | なし |
| `dotfiles` | `--tags dotfiles` | **なし** | なし |
| `import-settings` | `scripts/import-app-settings.sh` | — | なし |
| `export-thunderbird` | `python3 scripts/thunderbird.py export --out $(THUNDERBIRD_EXPORT_DIR) $(THUNDERBIRD_EXPORT_FLAGS)` | — | なし |
| `thunderbird` | `--tags thunderbird` | **なし** | なし |
| `npm` | `NPM_PACKAGES` を `npm list -g` で確認し、未導入のものだけ `npm install -g` | — | なし |
| `uv` | `UV_TOOLS` を `uv tool list` で確認し、未導入のものだけ `uv tool install` | — | なし |
| `ensure-not-root` | `id -u` が 0 なら中止（内部用） | — | — |

`.PHONY` と `help` には `xcode` も載っていますが、`xcode:` のレシピは `Makefile` にありません。
`make xcode` は何も実行せずに成功します。`mcp` のターゲットは存在しません（[issues.yaml](../registers/issues.yaml) の ISS-015）。

### 1.3 プロファイルと部分実行

部分実行ターゲットは `-e @vars/<profile>.yml` を渡しません。このため `group_vars/all.yml` と role の既定値だけが見え、
プロファイルの上書きは効きません。

| ターゲット | 実際に起きること |
| --- | --- |
| `make homebrew` | 共通の formula 21 / cask 24 だけを導入する。`dev` 追加分は入らない。`xcode` role も走るが `xcode_homebrew_packages` は空 |
| `make mas` | 共通の 4 アプリだけを取得する |
| `make pleiades` | `pleiades_enabled` が `false` のため何もしない |
| `make filezilla` | 共通で有効なので取得する |
| `make macos` | `macos_hostname_purpose` が空になり、ホスト名が `<デバイス名><シリアル>` に変わる（`DEV` / `OA` が消える） |
| `make git` | 影響なし（`group_vars/all.yml` の値だけを使う） |
| `make dotfiles` | `personal` でも `--restore-secrets` を付けない |

プロファイルを保ったまま部分実行するには、直接 `ansible-playbook` を使います。

```bash
ansible-playbook site.yml --tags macos -e @vars/dev.yml
ansible-playbook site.yml --tags mcp           # make ターゲットがないため
```

### 1.4 `make init` の処理

1. `uname -s` が `Darwin` でなければ中止する
2. `brew` が無ければ、Homebrew の公式インストーラ（`install.sh`）を取得して実行する
3. `brew`（`command -v`、無ければ `/opt/homebrew/bin/brew`、さらに `/usr/local/bin/brew`）を探し、見つからなければ中止する
4. `ansible` が未導入なら `brew install ansible`
5. `ansible-galaxy collection install -r requirements.yml`（`ansible-galaxy` は PATH、無ければ `$(brew --prefix)/bin` から探す）

## 2. Ansible 設定・インベントリ・playbook

### 2.1 `ansible.cfg`

| 設定 | 値 | 意図 |
| --- | --- | --- |
| `inventory` | `inventory/localhost` | 引数なしで `localhost` に実行する |
| `roles_path` | `roles` | リポジトリ内の role を使う |
| `host_key_checking` | `False` | SSH のホスト鍵確認を無効にする。本リポジトリは `local` 接続なので実質的な効果はない |
| `retry_files_enabled` | `False` | `.retry` ファイルを作らない |
| `stdout_callback` / `result_format` | `default` / `yaml` | 結果を YAML 形式で出力する。`yaml` コールバックから移行した（コミット `4afb00b`） |
| `[privilege_escalation] become` | `False` | 昇格は必要なタスクだけが明示する |
| `inject_facts_as_vars` | `False` | facts は `ansible_facts[...]` で参照する（`ansible_facts['env']` などの自動注入は ansible-core 2.24 で廃止されるため） |

### 2.2 インベントリ

`inventory/localhost` に `[local]` グループ 1 つと `localhost ansible_connection=local ansible_python_interpreter=/usr/bin/python3` のみです。

### 2.3 `site.yml`

| 項目 | 値 |
| --- | --- |
| `hosts` / `connection` | `local` / `local` |
| `gather_facts` | `true`（`ansible_facts['architecture']`、`ansible_facts['env']['HOME']` などを使う） |
| `vars_prompt` | `ansible_become_password`（`private: true`、`unsafe: true`、`confirm: true`） |
| `roles` | `homebrew` → `mas` → `xcode` → `pleiades` → `filezilla` → `macos` → `git` → `dotfiles` → `mcp` |

タグは role 名と同じです。`xcode` role だけは `homebrew` と `xcode` の 2 つを持ちます。

`ansible_become_password` を `-e` で渡すと `vars_prompt` は表示されません（自動化やテストで使えます）。

### 2.4 `requirements.yml`

`community.general` のみです。`homebrew`、`homebrew_tap`、`homebrew_cask`、`osx_defaults`、`git_config` を使います。

## 3. 変数一覧

### 3.1 共通（`group_vars/all.yml`）

| 変数 | 値 | 使う role | 説明 |
| --- | --- | --- | --- |
| `homebrew_taps` | `[hashicorp/tap]` | homebrew | 共通の tap |
| `homebrew_packages_common` | 21 formula | （合成用） | 共通 formula |
| `homebrew_packages` | `homebrew_packages_common` | homebrew | プロファイル未指定のときの既定 |
| `homebrew_casks_common` | 24 cask | （合成用） | 共通 cask |
| `homebrew_casks` | `homebrew_casks_common` | homebrew | 同上 |
| `mas_apps_common` | 4 アプリ | （合成用） | 共通の App Store アプリ |
| `mas_apps` | `mas_apps_common` | mas | 同上 |
| `git_user_name` / `git_user_email` | 値は YAML を参照 | git | `user.name` / `user.email` |
| `git_default_branch` | `main` | git | `init.defaultBranch` |
| `git_core_editor` | `vim` | git | `core.editor` |
| `dotfiles_repo` | `https://github.com/jqit-yukiono/dotfiles.git` | dotfiles | dotfiles リポジトリ |
| `dotfiles_dest` | `~/dotfiles` | dotfiles | clone 先 |
| `dotfiles_version` | `main` | dotfiles | ブランチ / タグ / コミット |
| `dotfiles_update` | `true` | dotfiles | 既存 clone を更新する |
| `dotfiles_install_command` | `./install.sh` | dotfiles | clone 後に実行するコマンド（空なら実行しない） |
| `homebrew_java_packages` | `openjdk`, `openjdk@8`, `@11`, `@17`, `@21` | homebrew | jenv に登録する OpenJDK |
| `xcode_homebrew_packages` | `[]` | xcode | `dev` で上書き |
| `pleiades_enabled` | `false` | pleiades | `dev` で `true` |
| `pleiades_release` / `pleiades_version` | 自動更新 | pleiades | リリース表記（例 `2026-03`）と build date（例 `20260322`） |
| `pleiades_filename` | `pleiades-<release>-java-mac-jre_<version>.dmg` | pleiades | ファイル名 |
| `pleiades_url` | Nexus `raw-tools/eclipse/<release>/<filename>` | pleiades | 取得元 |
| `pleiades_download_dest` | `~/Downloads/<filename>` | pleiades | 保存先 |
| `filezilla_enabled` | `true` | filezilla | 取得するか |
| `filezilla_version` | 自動更新 | filezilla | クライアントの版数 |
| `filezilla_filename` | `FileZilla_<version>_macos-arm64.app.tar.bz2` | filezilla | ファイル名（Apple Silicon 用） |
| `filezilla_url` | Nexus `raw-tools/filezilla/<version>/<filename>` | filezilla | 取得元 |
| `filezilla_download_dest` | `~/Downloads/<filename>` | filezilla | 保存先 |

### 3.2 プロファイル

| 変数 | `vars/dev.yml` | `vars/personal.yml` |
| --- | --- | --- |
| `macos_hostname_purpose` | `DEV` | `OA` |
| `homebrew_taps` | `[hashicorp/tap]`（共通と同じ） | 未定義（共通を使う） |
| `homebrew_packages` | `homebrew_packages_common + homebrew_packages_dev_extra` | 未定義（共通を使う） |
| `homebrew_packages_dev_extra` | 17 formula | — |
| `xcode_homebrew_packages` | `[swiftlint]` | 未定義（共通の `[]`） |
| `pleiades_enabled` | `true` | 未定義（共通の `false`） |
| `homebrew_casks` | `homebrew_casks_common + homebrew_casks_dev_extra` | `homebrew_casks_common + homebrew_casks_personal_extra` |
| `homebrew_casks_*_extra` | dev: 4 cask | personal: 3 cask |
| `mas_apps` | `mas_apps_common + mas_apps_dev_extra` | `mas_apps_common + mas_apps_personal_extra` |
| `mas_apps_*_extra` | dev: 4 アプリ | personal: 2 アプリ |
| `dotfiles_install_command` | 未定義（共通の `./install.sh`） | `./install.sh --restore-secrets` |

### 3.3 role の既定値

| role | 変数 | 既定値 | 備考 |
| --- | --- | --- | --- |
| homebrew | `homebrew_packages` / `homebrew_casks` / `homebrew_taps` / `homebrew_java_packages` | `[]` | |
| homebrew | `homebrew_upgrade_all` | `false` | **どのタスクも参照していない**（ISS-024） |
| mas | `mas_apps` | `[]` | |
| xcode | `xcode_homebrew_packages` | `[]` | |
| pleiades | `pleiades_enabled` / `pleiades_url` / `pleiades_download_dest` | `false` / `""` / `~/Downloads/pleiades-all-in-one.dmg` | 共通で上書きされる |
| filezilla | `filezilla_enabled` / `filezilla_url` / `filezilla_download_dest` | `false` / `""` / `~/Downloads/filezilla-macos.tar.bz2` | 共通で上書きされる |
| macos | 4.6 を参照 | | |
| git | `git_user_name` / `git_user_email` / `git_default_branch` / `git_core_editor` | `""` / `""` / `main` / `vim` | 共通で上書きされる |
| dotfiles | `dotfiles_repo` / `dotfiles_dest` / `dotfiles_version` / `dotfiles_update` / `dotfiles_install_command` | 共通と同じ値 | |
| mcp | `mcp_enabled` / `mcp_scope` / `mcp_servers` | `true` / `user` / 11 サーバ | |
| thunderbird | `thunderbird_enabled` / `thunderbird_settings_dir` / `thunderbird_profile_root` / `thunderbird_profile` / `thunderbird_settings_mode` / `thunderbird_restore_local_data` / `thunderbird_local_data_archive` / `thunderbird_quit_running` | `true` / `~/dotfiles/apps/thunderbird` / `~/Library/Thunderbird` / 空 / `seed` / `true` / `<設定のディレクトリ>/local-data.tar.gz.enc` / `false` | |

## 4. role 詳細

### 4.1 `homebrew`

**目的**: Homebrew の tap・formula・OpenJDK・cask を導入し、OpenJDK を jenv に登録する。

| 順 | タスク | モジュール | 条件・要点 |
| --- | --- | --- | --- |
| 1 | Check Homebrew is installed | `stat` | `/opt/homebrew/bin/brew` の有無 |
| 2 | Install Homebrew | `shell` | 1 で無いときだけ。公式インストーラを実行。`changed_when: true` |
| 3 | Add Homebrew taps | `homebrew_tap` | `homebrew_taps` をループ |
| 3a | Read trusted Homebrew formulae | `command` | `brew trust --json=v1`。`--check` でも実行する |
| 3b | Trust formulae from third-party taps | `command` | `homebrew_packages` のうち完全修飾名（`/` を含む）で、未信頼のものだけ `brew trust --formula` |
| 4 | Install Homebrew packages | `homebrew` | `homebrew_packages` を一括で `present`。`update_homebrew: true` |
| 5 | Build OpenJDK package list for this Mac | `set_fact` | `ansible_facts['architecture']` が `x86_64` 以外なら `openjdk@8` を除外 |
| 6 | Install OpenJDK packages | `homebrew` | 5 の結果が空でないとき。`update_homebrew: true` |
| 7 | Create askpass work directory for pkg-based casks | `tempfile` | `ansible_become_password` が空でないとき（`--check` では飛ばす）。ディレクトリ、接尾辞 `askpass` |
| 8 | Write sudo password file and askpass helper | `copy` | 同上。`secret`（0600）と `askpass.sh`（0700）を作成。`no_log: true` |
| 9 | Install Homebrew casks | `homebrew_cask` | `homebrew_casks` を 1 件ずつ。パスワードがあれば `SUDO_ASKPASS` を設定（`--check` を除く）。`ignore_errors: true` |
| 10 | Remove askpass work directory | `file` | 7 を実行したとき。ディレクトリを削除 |
| 11 | Get Homebrew prefix | `command` | `brew --prefix` |
| 12 | Add OpenJDK versions to jenv | `command` | 5 の各 formula に `jenv add <prefix>/opt/<formula>/libexec/openjdk.jdk/Contents/Home` |

- `askpass.sh` の中身は `cat '<作業ディレクトリ>/secret'` だけです。パスワードを埋め込まないので特殊文字で壊れません
- 12 は、出力に `added` を含むときだけ changed。終了コードが 0 以外でも、出力に `already` を含めば失敗にしません
- cask を 1 件ずつ導入するため、1 つの失敗が他に波及しません（失敗は無視されるので、出力で確認します）
- 手順 4・6 と、[xcode](#43-xcode) role の導入タスクは `update_homebrew: true` のため、それぞれ `brew update` を実行します

### 4.2 `mas`

**目的**: Mac App Store の無料アプリを取得する。

| タスク | モジュール | 要点 |
| --- | --- | --- |
| Install free App Store apps | `command` | `mas get <id>` を `mas_apps` の各要素に対して実行 |

- `--check` では実行しません（`when: not ansible_check_mode`）
- `changed_when: rc == 0` のため、成功すると常に changed になります
- `rc != 0` かつ標準エラーに `sudo: a password is required` が**含まれない**ときだけ失敗です。含まれる場合は失敗扱いにならず、取得されないまま進みます（ISS-016）
- ループのラベルは `<name> (<id>)`

### 4.3 `xcode`

**目的**: Xcode が必要な formula を、Xcode の導入後に入れる。

| 順 | タスク | モジュール | 条件・要点 |
| --- | --- | --- | --- |
| 1 | Check Xcode app is installed | `stat` | `/Applications/Xcode.app` |
| 2 | Install Xcode dependent Homebrew packages | `homebrew` | 1 が存在し、`xcode_homebrew_packages` が空でないとき。`update_homebrew: true` |

`dev` では `swiftlint` が対象です。Xcode が未導入のときは何もせず、導入後に再実行すれば入ります。

### 4.4 `pleiades`

**目的**: Pleiades All in One の DMG を取得する（インストールは手作業）。

| 順 | タスク | モジュール | 条件 |
| --- | --- | --- | --- |
| 1 | Create Pleiades download directory | `file` | `pleiades_enabled` |
| 2 | Download Pleiades All in One DMG | `command`（`curl --fail --location --output <dest> <url>`） | `pleiades_enabled` かつ `pleiades_url` が空でない。`creates: <dest>` で取得済みならスキップ |

`# noqa: command-instead-of-module` を付けています（`get_url` でなく `curl` を使うため）。

### 4.5 `filezilla`

`pleiades` role と同じ構成です（変数は `filezilla_*`）。取得するのは Apple Silicon 用の
`.app.tar.bz2` です。Intel Mac では `filezilla_filename` / `filezilla_url` の差し替えが必要です。

### 4.6 `macos`

**目的**: macOS のシステム設定、ホスト名、内部 DNS（`/etc/hosts`）を管理する。

| 順 | タスク | 要点 |
| --- | --- | --- |
| 1 〜 7 | `osx_defaults` | Finder の隠しファイル / 拡張子、自動修正、キーリピート速度 / 遅延、Dock の自動非表示 / アイコンサイズ |
| 8 〜 9 | `file` / `osx_defaults` | スクリーンショットの保存先を作成して設定 |
| 10 〜 11 | `command` / `shell` | `sysctl -n hw.model` と、`ioreg` から取った `IOPlatformSerialNumber`（`macos_hostname_manage` のとき） |
| 12 〜 13 | `set_fact` | デバイス名の判定とホスト名の生成（下記） |
| 14 〜 15 | `command` | `scutil --get` で現在値を取得し、異なるものだけ `scutil --set`（`become: true`） |
| 16 | `blockinfile` | `/etc/hosts` の管理ブロック（`become: true`、`macos_internal_dns_entries` が空でないとき。パスワードが空の `--check` では飛ばす） |
| 17 〜 18 | `command` | `killall Finder` / `killall Dock`（`ignore_errors`、`changed_when: false`） |

設定値の詳細は [catalog.md](catalog.md) の「管理対象の設定」を参照してください。

#### ホスト名の生成

```mermaid
flowchart TD
  A["sysctl -n hw.model"] --> B{"macos_hostname_device_name が空でない?"}
  B -->|"はい"| C["指定値を使う"]
  B -->|"いいえ"| D["hw.model の接頭辞で判定<br/>macmini は MACM, macbook は MACB, imac は IMAC<br/>macstudio は MACS, macpro は MACP, その他は MAC"]
  C --> E["デバイス名"]
  D --> E
  F["macos_hostname_purpose<br/>dev は DEV, personal は OA, 未指定は空"] --> G["用途名"]
  H["ioreg の IOPlatformSerialNumber"] --> I{"macos_hostname_serial_suffix_length が 1 以上?"}
  I -->|"はい"| J["末尾 N 文字"]
  I -->|"いいえ"| K["全体"]
  J --> L["シリアル"]
  K --> L
  E --> M["デバイス名 + 用途名 + シリアル を連結 (空は除外)"]
  G --> M
  L --> M
  M --> N["大文字にして A-Z と 0-9 以外を削除"]
  N --> O["ComputerName, HostName, LocalHostName を scutil --set<br/>(現在値と異なるものだけ)"]
```

**`/etc/hosts` のブロック**

`blockinfile` が次の形式のブロックを作成・更新します（`create: false` なので `/etc/hosts` が無ければ作りません）。

```text
# BEGIN ANSIBLE MANAGED: internal sk4869.info
<macos_internal_dns_vip>  <macos_internal_dns_entries の各 FQDN>
# END ANSIBLE MANAGED: internal sk4869.info
```

#### 変数

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `macos_show_hidden_files` | `true` | 隠しファイルを表示する |
| `macos_show_all_filename_extensions` | `true` | 拡張子を常に表示する |
| `macos_disable_auto_correct` | `true` | 自動修正を無効にする |
| `macos_key_repeat_rate` | `2` | キーリピート速度 |
| `macos_key_repeat_delay` | `15` | キーリピート開始までの遅延 |
| `macos_dock_autohide` | `true` | Dock を自動的に隠す |
| `macos_dock_icon_size` | `48` | Dock のアイコンサイズ。Dock が float で保存していても止まらないよう、`check_type: false` を指定している |
| `macos_screenshots_dir` | `~/Desktop/screenshots` | スクリーンショットの保存先 |
| `macos_hostname_manage` | `true` | ホスト名を管理するか |
| `macos_hostname_device_name` | `""` | デバイス名の上書き（空なら `hw.model` から判定） |
| `macos_hostname_purpose` | `""` | 用途名（`dev` は `DEV`、`personal` は `OA`） |
| `macos_hostname_serial_suffix_length` | `0` | シリアルの末尾 N 文字を使う（`0` なら全体） |
| `macos_internal_dns_vip` | `roles/macos/defaults/main.yml` を参照 | 内部 DNS の VIP |
| `macos_internal_dns_entries` | `nexus-cli.sk4869.info`, `nexus-docker.sk4869.info` | VIP に向ける FQDN |

### 4.7 `git`

**目的**: Git のグローバル設定を行う。

| タスク | `git_config` の設定 | 条件 |
| --- | --- | --- |
| Set git user.name | `user.name` | `git_user_name` が空でない |
| Set git user.email | `user.email` | `git_user_email` が空でない |
| Set git default branch | `init.defaultBranch` | 常に |
| Set git core.editor | `core.editor` | 常に |

スコープは `global` です。dotfiles の展開後は `~/.gitconfig` が dotfiles 側のファイルへのリンクに置き換わるため、
同じキーが二重に管理されます（ISS-017）。

### 4.8 `dotfiles`

**目的**: dotfiles リポジトリを取得し、設定ファイルを `$HOME` に展開する。

| 順 | タスク | モジュール | 要点 |
| --- | --- | --- | --- |
| 1 | Clone dotfiles repository | `git` | `dotfiles_repo` を `dotfiles_dest` へ。`version: dotfiles_version`、`update: dotfiles_update` |
| 2 | Run dotfiles install command | `command` | `dotfiles_install_command` が空でないとき、`dotfiles_dest` で実行。標準出力に `リンク作成:` または `バックアップ:` があれば changed |

**dotfiles リポジトリとの契約**（`install.sh` の仕様。リポジトリは別管理）

| 項目 | 内容 |
| --- | --- |
| 動作 | `home/`（macOS は加えて `home.darwin/`）配下のファイルを `$HOME` にシンボリックリンクする。既存ファイルは `~/.dotfiles-backup/<timestamp>/` に退避する |
| 出力 | 作成時に `リンク作成:`、退避時に `バックアップ:`、リンク済みなら `リンク済み:` を出す。`dotfiles` role の changed 判定はこの文字列に依存する |
| オプション | `--dry-run`、`--restore-secrets`（Vault から SSH / AWS / `~/.secrets.env` を復元）、`--force-secrets`、`--install-runtimes` |
| 失敗時 | `--restore-secrets` の復元が失敗しても `install.sh` は継続し、再実行の手順を表示する |

### 4.9 `mcp`

**目的**: Claude Code の MCP サーバを user スコープに一括登録する。

| 順 | タスク | モジュール | 条件・要点 |
| --- | --- | --- | --- |
| 1 | Check claude CLI is available | `command` | `which claude`。`failed_when: false` |
| 2 | Warn when claude CLI is missing | `debug` | `mcp_enabled` かつ 1 が失敗のとき。警告して以降をスキップ |
| 3 | Check existing MCP servers | `command` | 各サーバに `claude mcp get <name>`。`failed_when: false` |
| 4 | Register missing MCP servers | `command` | 3 が失敗（未登録）のサーバだけ `claude mcp add-json <name> '<json>' --scope <mcp_scope>` |

- 4 は `argv` で渡し、`expand_argument_vars: false` にします。`$HOME` や `$VAR` を Ansible に展開させず、
  起動時に内側の `sh` が `~/.secrets.env` を読み込む構成のまま保存するためです（値が `~/.claude.json` に残りません）
- 登録済みのサーバは更新しません。定義を変えたときは `claude mcp remove <name> --scope user` の後に再実行します
- `mcp_servers` の各要素は `name` と `config`（`claude mcp add-json` に渡す JSON）です。一覧は [catalog.md](catalog.md) を参照してください

### 4.10 `thunderbird`

**目的**: dotfiles に置いた Thunderbird の設定（`user.js`）と、ローカルだけのデータを、新しい Mac に配る。処理は `scripts/thunderbird.py` が行い、role は呼び出しと結果の判定だけを持つ。

| 順 | タスク | モジュール | 条件・要点 |
| --- | --- | --- | --- |
| 1 | Check Thunderbird settings file exists | `stat` | `<thunderbird_settings_dir>/user.js` |
| 2 | Warn when Thunderbird settings are missing | `debug` | 1 が無いとき。警告して以降をスキップ |
| 3 | Apply Thunderbird settings | `command` | `thunderbird.py apply`。出力に `changed=true` があれば changed。`--check` のときは `--check` を渡し、何も書かない |
| 4 | Check Thunderbird local data archive exists | `stat` | `thunderbird_local_data_archive` |
| 5 | Restore Thunderbird local data | `command` | `thunderbird.py restore-local`。パスワードだけを `~/.secrets.env` から取り出して渡す。終了コード 0 / 3 / 4 を許す |
| 6 | Report skipped Thunderbird local data restore | `debug` | 5 が 3（起動中）か 4（パスワードなし、または起動済みのプロファイル）のとき、理由を表示 |

5 の終了コードが 0・3・4 以外（5 の復号の失敗など）のときは、role が失敗する。

- **seed（既定）:** 起動したことがないプロファイルの `prefs.js` に書く。起動後は Thunderbird が `prefs.js` を管理するので、あとで足したアカウントは消えない。起動済みのプロファイルには何も書かない（`enforce` が残した管理下の `user.js` があれば削除する）。
- **enforce:** `user.js` に書き、起動のたびに書き出した値へ戻す。
- **起動済みの判定:** `times.json`、`compatibility.ini`、`key4.db`、`cert9.db`、`places.sqlite`、`xulstore.json`、`extensions.json` のどれかがあれば起動済み（`prefs.js` の有無では判定しない。seed が `prefs.js` を作るため）。
- プロファイルがなければ、`Profiles/<ランダム>.default-release` 、`profiles.ini`、`installs.ini` を作る。インストールごとの既定（`/Applications/Thunderbird.app` の値）も書く。無いと、Thunderbird は初回起動で別の空のプロファイルを作って使う（`-CreateProfile` は使わない。起動中でも動くため）。`profiles.ini` にプロファイルがあるのに既定が決まらないときは、`profiles.ini` を置き換えずに停止する。`thunderbird_profile`（`--profile`）でディレクトリ名を指定する。
- **起動中の動作:** `user.js` の配置は起動中でも行う（反映は次の起動）。ローカルデータの復元は、起動中は止める（終了コード 3）。`thunderbird_quit_running: true` なら、終了を依頼して待つ。
- **ローカルデータの復元:** 起動したことがないプロファイルにだけ行う。既存のファイルは上書きしない。終了を依頼したあとは、起動済みでないかを確認し直す。済みの印（`.ansible-local-data-restored`）を置く。
- **失敗の扱い:** パスワードが違う、アーカイブが壊れている（終了コード 5）ときは、role を失敗にする。パスワードがない、起動済み（4）、起動中（3）は、理由を表示して先へ進む。

## 5. スクリプト

### 5.1 `scripts/import-app-settings.sh`

現環境のアプリ設定を `$DOTFILES_DIR/home/...`（既定 `~/dotfiles/home`）にコピーします。

| 項目 | 内容 |
| --- | --- |
| 実行 | `make import-settings`（先に `make dotfiles` で dotfiles を用意する） |
| 環境変数 | `DOTFILES_DIR`（既定 `~/dotfiles`） |
| 関数 | `log`、`copy_file`（元がファイルのときだけコピー）、`copy_dir`（元がディレクトリのとき、**コピー先を削除してから**コピー） |
| 異常終了 | `DOTFILES_DIR` が無いとき、メッセージを出して終了コード 1 |
| 対象 | VS Code、FileZilla、Eclipse / Pleiades の軽量な設定（[catalog.md](catalog.md) の 7 を参照）。Thunderbird は `thunderbird.py`（5.5）が扱う |
| 書式 | `shfmt -d -i 2 -ci`・`shellcheck`（CI が検査）、`set -euo pipefail` |

コピー後は `~/dotfiles` で差分を確認し、秘密情報が無いことを見てからコミットします。

### 5.2 `scripts/sync_wiki.py`

`docs/` を、clone 済みの GitHub Wiki のディレクトリへ生成します。commit と push はしません（`sync-wiki.yml` が行います）。

| 項目 | 内容 |
| --- | --- |
| 実行 | `uv run scripts/sync_wiki.py <wiki-dir> [--check]` |
| 環境変数 | `GITHUB_REPOSITORY`（既定 `jqit-yukiono/ansible-mac`）、`DOCS_REF`（既定 `main`） |
| 定数 | `PAGE_ORDER`（サイドバーの順序）、`REGISTER_PAGES`（台帳とページの対応）、`MARKER_ID`（生成ページの目印） |
| `--check` | 何も書かず、生成結果と `<wiki-dir>` が違えば終了コード 1 |
| 異常終了 | `<wiki-dir>` がない、リンク先がない。後者では何も書かない |
| 書き換える範囲 | 生成対象のページだけ。生成対象でなくなったページは、目印があるものだけ削除する |

台帳のページは YAML から表を組み立てます。`visibility: private` の課題は、題名・重大度・状態だけを出します。

### 5.3 `scripts/check_docs.py`

`uv run scripts/check_docs.py` で実行します。次を検査し、違反があれば終了コード 1 です。

- ID の形式と重複、参照先の無い ID、`components` と `requirements` の相互参照
- 台帳の必須項目と値の範囲、非公開の課題に詳細が書かれていないこと
- `components.yaml` のパス、未対応の課題の根拠 `path:line`、要件のテスト ID
- `README.md` と `docs/` の相対リンクと見出し、文書中の ID
- `docs/design/` の文書の見出し表（文書 ID、対象、確認日、確認した版）

### 5.4 `scripts/update_changes.py`

`uv run scripts/update_changes.py [<ref>]`（既定 `origin/main`）で、`changes.yaml` にない commit を追記します。
日付・件名・PR 番号・変更ファイルだけを使います。既存の項目は書き換えないため、`resolved_issues` は手で追記します。

### 5.5 `scripts/thunderbird.py`

標準ライブラリだけの Python（3.9 以上。macOS 標準の `/usr/bin/python3` で動く）。

| サブコマンド | 内容 |
| --- | --- |
| `export --out DIR [--local-data]` | `prefs.js` から `DIR/user.js` を作る。`--local-data` では `DIR/local-data.tar.gz.enc` も作る |
| `apply --src DIR [--mode seed\|enforce] [--check]` | 設定を既定のプロファイルへ配る（seed は `prefs.js`、enforce は `user.js`）。プロファイルがなければ作る |
| `restore-local --src FILE [--check] [--quit-running]` | 暗号化アーカイブを、起動したことがないプロファイルへ復元する |

| 項目 | 内容 |
| --- | --- |
| 書き出さないもの | パスワード・トークンらしい名前の項目、実行時の状態（`app.update.*`、`datareporting.*`、`nimbus.*`、最終同期の時刻など）、絶対パス（ホームを含む値と、2 階層以上のパス） |
| ローカルデータの範囲 | `Mail/`（ローカルフォルダー、POP3。`*.msf` を除く）、`abook.sqlite`、`calendar-data/local.sqlite`、`msgFilterRules.dat`。`ImapMail/` は含めない（IMAP から再取得する） |
| 暗号化 | `openssl enc -aes-256-cbc -pbkdf2 -iter 600000`。パスワードは環境変数 `THUNDERBIRD_BACKUP_PASSWORD`（`-pass env:`）で渡し、引数に出さない |
| 起動中の書き出し | SQLite は `backup` で整合したコピーを取る。`Mail/` は起動中の書き込みと重なる可能性があるため、確実にするには終了してから書き出す。`prefs.js` に直近の変更が反映されていない可能性がある |
| 終了コード | 0 完了、2 入力の不足（プロファイルが決まらないなど）、3 起動中のため中止、4 パスワードがない・起動済みなどで中止、5 復号や展開の失敗 |
| 暗号化の出力 | 同じディレクトリの一時ファイルへ書き、成功してから置き換える（途中で失敗しても、前のアーカイブを壊さない） |
| `--profile NAME` | `Profiles/` の下のディレクトリ名か絶対パス。既定が決まらないときだけ必要 |
| テスト | `scripts/test_thunderbird.py`（CI で実行） |

## 6. GitHub Actions

### 6.1 `ci.yml`

[basic-design.md](basic-design.md) の 8.1 を参照してください。ステップは次のとおりです。

1. `actions/checkout@v4`
2. `actions/setup-python@v5`（`3.13`。`3.x` では 3.15 に解決され、ansible-core が起動時に落ちたため固定）、`actions/setup-go@v5`（`stable`）
3. `pip install ansible ansible-lint yamllint`、`go install mvdan.cc/sh/v3/cmd/shfmt@latest`
4. `ansible-galaxy collection install -r requirements.yml`
5. `yamllint .`
6. `shfmt -d -i 2 -ci $(git ls-files '*.sh')`（対象があるときだけ）
7. `git ls-files -z '*.sh' | xargs -0 -r shellcheck`（`shellcheck` は `ubuntu-latest` に入っているものを使う）
8. `npx --yes markdownlint-cli2@0.18.1 README.md "docs/**/*.md"`（設定は `.markdownlint-cli2.jsonc`）
9. `ansible-lint`
10. `ansible-playbook site.yml --syntax-check`
11. `pre-commit run --all-files`（`ruff-check` と `ruff-format`）
12. `python scripts/check_docs.py`
13. `mmdc` で `README.md` と `docs/` の Mermaid を描画する
14. `python -m unittest discover -s scripts -p 'test_*.py'`（`scripts/thunderbird.py` のテスト）

### 6.2 `ansible-mac-update-mac-app-version.yml`

| 項目 | 内容 |
| --- | --- |
| トリガー | `repository_dispatch`（`update-filezilla`、`update-pleiades`） |
| 権限 | `contents: write`、`pull-requests: write` |
| 並行制御 | `concurrency.group: update-mac-app-version-<event action>`、`cancel-in-progress: false` |
| タイムアウト | 10 分 |

| 順 | ステップ | 内容 |
| --- | --- | --- |
| 1 | Checkout main | `actions/checkout@v5`。`token: secrets.RELEASE_PAT`、`fetch-depth: 0` |
| 2 | ペイロードを表示 | イベント種別と `client_payload` を出力 |
| 3 | group_vars/all.yml を更新 | イベント種別で分岐し、`sed` で該当キーを書き換える。現在値と同じなら `changed=false` で終了。空のペイロードは異常終了 |
| 4 | PR を作成 | `changed == true` のとき `peter-evans/create-pull-request@v8`。`base: main`、`delete-branch: true`、ラベル `automated` と `mac-app-update` |
| 5 | 変更なしの場合のログ | `changed != true` のとき |

| イベント | 必須ペイロード | 書き換えるキー | ブランチ名 | PR タイトル |
| --- | --- | --- | --- | --- |
| `update-filezilla` | `version` | `filezilla_version` | `auto/filezilla-<version>` | `chore: filezilla_version を <version> に更新` |
| `update-pleiades` | `release`, `buildDate` | `pleiades_release`, `pleiades_version` | `auto/pleiades-<release>-<buildDate>` | `chore: pleiades を <release> (<buildDate>) に更新` |

PR 本文には、イベント種別・概要・発火元の Jenkins（`client_payload.jenkins`）を載せます。
コミットの作者は `github-actions[bot]` です。

### 6.3 `sync-wiki.yml`

設計は [basic-design.md](basic-design.md) の 8.4 を参照してください。

| 項目 | 内容 |
| --- | --- |
| トリガー | `pull_request` と `push`（`main`）。どちらも `docs/**`、`scripts/sync_wiki.py`、ワークフロー自身の変更に限る。加えて `workflow_dispatch` |
| 権限 | 既定は `contents: read`。`sync` ジョブだけ `contents: write` |
| `validate` ジョブ | `pull_request` のときだけ。空のディレクトリへ生成してから `--check` する。タイムアウト 5 分 |
| `sync` ジョブ | `push` と手動実行のとき。`concurrency.group: sync-wiki`、`cancel-in-progress: false`。タイムアウト 10 分 |

`sync` ジョブのステップは次のとおりです。

| 順 | ステップ | 内容 |
| --- | --- | --- |
| 1 | Checkout | `actions/checkout@v5` |
| 2 | Clone Wiki | `https://x-access-token:<token>@github.com/<repo>.wiki.git` を `${RUNNER_TEMP}/wiki` へ clone する。`<token>` は `GITHUB_TOKEN`。失敗したら `::error::` で原因の候補を出して終了する |
| 3 | Generate pages from docs/ | `python scripts/sync_wiki.py "${RUNNER_TEMP}/wiki"` |
| 4 | Commit and push | `git status --porcelain` が空なら何もしない。差分があれば `github-actions[bot]` で `docs: <sha7> の docs/ を反映` を commit し、`git push origin HEAD` |

### 6.4 `copilot-review-handler.yml`

流れは [basic-design.md](basic-design.md) の 8.5 を参照してください。

| ジョブ | 条件 | 内容 |
| --- | --- | --- |
| `triage` | PR へのコメントで、本文が所定の見出しで始まり、投稿者が `vars.JENKINS_BOT_USERNAME` | `VERDICT`、`codex-hold`、レビュー対象の commit を読み取る |
| `auto-merge` | 同じリポジトリの open な PR、APPROVE、commit が一致、hold なし | `gh pr merge --squash --delete-branch --auto` |
| `request-human` | REQUEST_CHANGES | ラベル `needs-human-review` とコメント。予約を外す |
| `codex-hold-notice` | APPROVE かつ hold | ラベルとコメント。予約を外す |
| `cancel-auto-merge` | PR への追加の push | 自動マージの予約を外す |

マージのトークンは `RELEASE_PAT` で、空なら `GITHUB_TOKEN` に切り替わります（ISS-002）。

## 7. lint 設定とコーディング規約

### 7.1 lint 設定

| ファイル | 内容 |
| --- | --- |
| `.yamllint` | `extends: default`。`document-start: enable`、行長 120 は `warning`、`braces` の内側スペースは最大 1、コメントは内容から 1 スペース以上離す、`comments-indentation` は無効、8 進数表記（暗黙・明示とも）を禁止、`truthy` は `.github/workflows/*` で無視 |
| `.ansible-lint` | `profile: basic`。`ignore-errors` と `risky-shell-pipe` を除外 |
| `pyproject.toml` | `ruff` の設定（`select = ["E", "F", "W", "I"]`） |
| `.pre-commit-config.yaml` | `ruff-check`（`--fix`）と `ruff-format` |

`yamllint` では行長が warning ですが、`ansible-lint` は同じ違反を `yaml[line-length]` のエラーとして扱います。そのため、120 文字を超える行は折り返します。

### 7.2 既存コードの流儀

新しいコードは、既存の書き方に合わせます。

- YAML は `---` で始め、2 スペースインデント
- モジュールは完全修飾名（`ansible.builtin.*`、`community.general.*`）
- `mode` は 8 進数の誤解釈を避けるため文字列で書く（`"0755"`）
- タスク名は英語の命令形（`Install Homebrew packages`）、コメントは日本語で「なぜ」を書く
- 変数名は role 名を接頭辞にする。共通セットは `*_common`、プロファイル差分は `*_<profile>_extra`
- パスワードやトークンを扱うタスクには `no_log: true`
- シェルスクリプトは `shfmt -i 2 -ci` の形式で `shellcheck` を通し、`set -euo pipefail` を付ける。`shellcheck` の抑止は、該当箇所の直前に理由つきの `# shellcheck disable=` で書く
- コミットメッセージは `<type>: <日本語の説明>`（`feat` / `fix` / `chore` / `docs` / `refactor` など）
