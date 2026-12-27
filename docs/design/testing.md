# テスト・品質

| 項目 | 内容 |
| --- | --- |
| 文書 ID | DOC-006 |
| 対象 | `.github/workflows/ci.yml` `roles` `scripts` |
| 確認日 | 2026-11-29 |
| 確認した版 | `3a9da4b` |
| 対応する要件 | [requirements.md](requirements.md) の REQ-xxx / AC-xx |
| 関連 | CI の設計は [basic-design.md](basic-design.md) の 8 章、既知の不具合は [issues.yaml](../registers/issues.yaml) |

## 1. 方針

このリポジトリの処理の大半は macOS 固有です（Homebrew、App Store、`defaults`、`scutil`、`/etc/hosts`）。
CI は Ubuntu 上で動くため、**実機での適用は CI では検証されません**。そこで、検証を 3 層に分けます。

| 層 | 内容 | 実行 | 現状 |
| --- | --- | --- | --- |
| 1. 静的検査 | 書式・lint・構文 | CI（自動）とローカル | すべて通る（2026-11-03、PR #16） |
| 2. ドライラン | `--check` による事前確認 | 手動 | 完走する。dotfiles の状態に左右される（ISS-014、ISS-038） |
| 3. 実機検証 | 実際に適用して結果を確認 | 手動 | テストケースを 4 章に定義 |

自動化された実機テストはありません。実機の検証は、変更の影響範囲に応じて 4 章のケースを選んで行います。

## 2. 静的検査（層 1）

CI と同じ検査をローカルで再現できます。

| ID | 検査 | コマンド | 期待結果 | 現状 |
| --- | --- | --- | --- | --- |
| TC-01 | YAML の書式・インデント | `yamllint .` | 終了コード 0（行長の warning は許容） | 通る（警告なし） |
| TC-02 | シェルの書式 | `shfmt -d -i 2 -ci scripts/import-app-settings.sh` | 差分なし | 通る |
| TC-03 | Ansible の静的検査 | `ansible-lint` | 違反なし | 通る（PR #16 で `yaml[line-length]` 3 件を解消） |
| TC-04 | Playbook の構文 | `ansible-playbook site.yml --syntax-check -e @vars/dev.yml`（`personal` も） | エラーなし | 通る |
| TC-27 | シェルの静的検査 | `shellcheck scripts/*.sh` | 指摘なし | 通る |
| TC-28 | Markdown の静的検査 | `npx --yes markdownlint-cli2@0.18.1 README.md "docs/**/*.md"` | 違反なし | 通る |
| TC-29 | 台帳と文書の検査 | `uv run scripts/check_docs.py` | `ok` と件数 | 通る |
| TC-30 | Python の静的検査と書式 | `pre-commit run --all-files` | 違反なし | 通る |
| TC-31 | Mermaid の描画 | `ci.yml` の `Render Mermaid diagrams` | すべて描画できる | 通る |
| TC-32 | スクリプトのテスト | `python -m unittest discover -s scripts -p 'test_*.py'` | すべて成功 | 通る |

Jenkins の PR 自動レビュー（`ansible-mac-pr-review`）は、上の検査に加えて `yamllint --strict`、`actionlint`、gitleaks、opengrep を必須として実行します（詳細は README の「PR の自動レビュー」）。

CI は TC-04 をプロファイルなしで実行します。ローカルでは両プロファイルで確認してください。

## 3. ドライラン（層 2）

`make check-dev` / `make check-personal` は、パスワードを空にして実行します。

| ID | 検査 | コマンド | 期待結果 | 現状 |
| --- | --- | --- | --- | --- |
| TC-05 | ドライラン | `make check-dev` / `make check-personal` | 完走する | dotfiles を除いて完走（2026-12-27、新しい Mac） |

代わりに、role を絞って使います。`homebrew` モジュールの結果は常に changed になるため、差分の確認に向くのは
`git`、`dotfiles`、`macos`（`/etc/hosts` 以外）などです。

```bash
ansible-playbook site.yml --check --tags git -e @vars/dev.yml -e ansible_become_password=
ansible-playbook site.yml --list-tasks --tags git     # 実行されるタスクの確認
```

実効の変数は、実行せずに確認できます。

```bash
ansible localhost -m ansible.builtin.debug -a 'var=homebrew_packages' -e @vars/dev.yml
ansible localhost -m ansible.builtin.debug -a 'msg={{ homebrew_casks | length }}' -e @vars/personal.yml
```

## 4. 実機検証（層 3）

テストケースの一覧です。「対応」は [requirements.md](requirements.md) の要件です。

| ID | 観点 | 対応する要件 |
| --- | --- | --- |
| TC-06 | 前提ツールの導入 | REQ-003 |
| TC-07 | formula / cask / tap と AI ツールの導入 | REQ-004、REQ-014、REQ-027 |
| TC-08 | OpenJDK と jenv | REQ-005、REQ-030 |
| TC-09 | ホスト名 | REQ-010 |
| TC-10 | macOS 設定 | REQ-009 |
| TC-11 | `/etc/hosts` | REQ-011 |
| TC-12 | Git 設定 | REQ-012 |
| TC-13 | dotfiles | REQ-013 |
| TC-14 | MCP サーバの登録 | REQ-015 |
| TC-15 | App Store アプリ | REQ-006 |
| TC-16 | Xcode 依存 formula | REQ-007 |
| TC-17 | 配布物の取得 | REQ-008 |
| TC-18 | npm / uv ツール | REQ-016 |
| TC-19 | アプリ設定の取り込み | REQ-017 |
| TC-20 | プロファイルの差分 | REQ-001、REQ-002 |
| TC-21 | 冪等性 | REQ-024 |
| TC-22 | 部分実行 | REQ-018 |
| TC-23 | pkg 系 cask の sudo（askpass） | REQ-020 |
| TC-24 | 版数の自動追従 | REQ-022 |
| TC-25 | 秘密情報の非残存 | REQ-025 |
| TC-26 | Wiki ミラー | REQ-023 |
| TC-33 | Thunderbird の設定の書き出しと配布 | REQ-034 |
| TC-34 | Thunderbird のローカルデータの復元 | REQ-034 |

### TC-06 前提ツールの導入

```bash
make init
brew --version && ansible --version
ansible-galaxy collection list community.general
```

期待: `==> init complete` が表示され、各コマンドが版数を返す。

### TC-07 formula / cask / tap と AI ツール

実効の一覧と突き合わせます（例: `dev`）。

```bash
brew tap                                   # hashicorp/tap を含む
brew list --formula                        # catalog.md の 1.2 / 1.3 の formula を含む
brew list --cask                           # catalog.md の 1.6 / 1.7 の cask を含む（claude, claude-code, chatgpt, codex, copilot-cli, github-copilot-for-xcode）
```

期待: プロファイルの実効リストがすべて含まれる。cask の失敗は `ignore_errors` で無視されるため、実行ログの `...ignoring` も確認する。

### TC-08 OpenJDK と jenv

```bash
jenv versions
brew list --formula | grep '^openjdk'
```

期待: `openjdk`、`openjdk@11`、`@17`、`@21` が jenv に登録されている。`openjdk@8` は Intel Mac のときだけ。

### TC-09 ホスト名

```bash
scutil --get ComputerName; scutil --get HostName; scutil --get LocalHostName
```

期待: 3 つとも同じ値で、`<デバイス名><用途名><シリアル>` の形式（大文字英数字のみ）。`dev` は `...DEV...`、`personal` は `...OA...` を含む。
`scutil --set` は `become: true` で実行するので、名前が違う Mac では実行時のパスワードが要る。

### TC-10 macOS 設定

```bash
defaults read com.apple.finder AppleShowAllFiles                     # 1
defaults read NSGlobalDomain AppleShowAllExtensions                  # 1
defaults read NSGlobalDomain NSAutomaticSpellingCorrectionEnabled    # 0
defaults read NSGlobalDomain KeyRepeat                               # 2
defaults read NSGlobalDomain InitialKeyRepeat                        # 15
defaults read com.apple.dock autohide                                # 1
defaults read com.apple.dock tilesize                                # 48
defaults read com.apple.screencapture location                       # ~/Desktop/screenshots の絶対パス
```

### TC-11 `/etc/hosts`

```bash
sed -n '/BEGIN ANSIBLE MANAGED/,/END ANSIBLE MANAGED/p' /etc/hosts
dscacheutil -q host -a name nexus-cli.sk4869.info
```

期待: 管理ブロックに VIP と 2 つの FQDN があり、名前解決の結果が VIP になる。再実行してもブロックが重複しない。

### TC-12 Git 設定

```bash
git config --global --get user.name
git config --global --get user.email
git config --global --get init.defaultBranch    # main
git config --global --get core.editor           # vim
```

注意: dotfiles 展開後は `~/.gitconfig` が dotfiles 側のファイルになるため、値は dotfiles の内容で決まる（ISS-017）。

### TC-13 dotfiles

```bash
git -C ~/dotfiles status -sb
ls -l ~/.zshrc                  # ~/dotfiles/home/.zshrc へのシンボリックリンク
ls -l ~/.secrets.env            # personal: 存在する。dev: 手動の復元後に存在する（ISS-018）
```

期待: 取得したブランチが `dotfiles_version` と一致し、設定ファイルがリンクされている。既存ファイルは `~/.dotfiles-backup/<timestamp>/` に退避されている。

### TC-14 MCP サーバの登録

```bash
claude mcp list                                                       # 11 サーバが表示される
ansible-playbook site.yml --tags mcp                                   # 2 回目は changed=0
grep -n '\.secrets\.env' ~/.claude.json                                # $HOME/.secrets.env が展開されずに残っている
```

期待: 11 サーバが登録され、再実行しても追加されない。`github` は Docker、`backlog` / `qiita` / `n8n-mcp` は `~/.secrets.env` が必要（ISS-018、ISS-019）。

### TC-15 App Store アプリ

```bash
mas list
```

期待: [catalog.md](catalog.md) の 2 章のうち、プロファイルに該当するアプリが含まれる（Xcode は容量が大きく、時間がかかる）。

### TC-16 Xcode 依存 formula

```bash
test -d /Applications/Xcode.app && brew list --formula swiftlint
```

期待: `dev` で Xcode があるとき、`swiftlint` が入っている。

### TC-17 配布物の取得

```bash
ls -l ~/Downloads/pleiades-*.dmg ~/Downloads/FileZilla_*_macos-arm64.app.tar.bz2
hdiutil imageinfo ~/Downloads/pleiades-*.dmg > /dev/null && echo "dmg ok"
tar -tjf ~/Downloads/FileZilla_*_macos-arm64.app.tar.bz2 | head -1
```

期待: `dev` は両方、`personal` は FileZilla だけが取得され、壊れていない。

### TC-18 npm / uv ツール

```bash
npm list -g --depth=0
uv tool list
```

期待: `dev` で [catalog.md](catalog.md) の 4 章のツールがすべて入っている。`personal` では入らない。

### TC-19 アプリ設定の取り込み

```bash
make dotfiles && make import-settings
git -C ~/dotfiles status -sb
```

期待: [catalog.md](catalog.md) の 7 章の対象だけが `~/dotfiles/home/` に入る。証明書 DB、VS Code の `globalStorage`、FileZilla の `layout.xml` 以外（`sitemanager.xml`、`recentservers.xml` など）が含まれない（`~/dotfiles/home/.config/filezilla/` には `layout.xml` だけができる）。Thunderbird のファイルは、`~/dotfiles/home/Library/Thunderbird/` に作られない。

### TC-20 プロファイルの差分

`personal` の Mac で、`dev` 専用のものが入っていないことを確認します（逆も同様）。

```bash
brew list --formula gh                  # personal: 見つからない
brew list --cask docker-desktop         # personal: 見つからない
mas list | grep -i xcode                # personal: 出力なし
```

期待: [basic-design.md](basic-design.md) の 4.4 の表のとおり。ホスト名の用途名も確認する（TC-09）。

### TC-21 冪等性

同じプロファイルで 2 回続けて実行し、2 回目の changed を確認します。

| role | 2 回目の changed の期待値 |
| --- | --- |
| `homebrew` | `brew update` で更新があったときだけ changed。導入済みの formula / cask は ok |
| `mas` | 取得済みでも changed と表示される（ISS-016） |
| `xcode` | `brew update` 由来の changed のみ |
| `pleiades` / `filezilla` | ok（取得済み） |
| `macos` | ok（設定が一致していれば） |
| `git` | ok |
| `dotfiles` | ok（リンク済み） |
| `mcp` | ok（登録済み） |

期待値は設計から導いたもので、通し実行での実測ではありません。

### TC-22 部分実行

```bash
ansible-playbook site.yml --list-tasks --tags git       # git role の 4 タスクだけ
ansible-playbook site.yml --list-tasks --tags homebrew  # homebrew と xcode の role
```

期待: 指定したタグのタスクだけが対象になる。`make <target>` ではプロファイルが引き継がれないことも確認する（ISS-006）。

### TC-23 pkg 系 cask の sudo（askpass）

パスワードを入力して、pkg ベースの cask（例: `microsoft-word`、`docker-desktop`）を導入します。

```bash
ansible-playbook site.yml --tags homebrew -e @vars/dev.yml
ls -d "${TMPDIR%/}"/ansible.*askpass       # 実行後は存在しない
```

期待: `sudo: a terminal is required to read the password` が出ない。実行後に askpass の作業ディレクトリが残らない。

### TC-24 版数の自動追従

`RELEASE_PAT` が登録されていること（`gh secret list --repo jqit-yukiono/ansible-mac`）を確認して、[operations.md](operations.md) の 4.3 のテスト用 dispatch を送ります。

期待: `auto/filezilla-<version>` のブランチと PR が作られ、変更が `group_vars/all.yml` の 1 行だけである。PR の CI が起動する。確認後は PR を閉じる。
実施の記録は、6 章を参照してください。

### TC-25 秘密情報の非残存

```bash
grep -n '\.secrets\.env' ~/.claude.json       # リテラルの $HOME/.secrets.env のみ。トークンの値がない
ls -d "${TMPDIR%/}"/ansible.*askpass          # 存在しない
```

期待: 実行ログにパスワードが出ない（`no_log`）。`~/.claude.json` にトークンの値が焼き込まれていない。

### TC-26 Wiki ミラー

生成とリンクの検査は、Wiki に書かずにローカルで確認できます。

```bash
mkdir -p /tmp/wiki-check && uv run scripts/sync_wiki.py /tmp/wiki-check
uv run scripts/sync_wiki.py /tmp/wiki-check --check
```

期待: ページの数だけ `write: ...` が出力され、続く `--check` は `no differences` で終了コード 0 になる。
`docs/` にリンク切れを入れると、`error: ...` を出して終了コード 1 になり、出力先には何も書かれない。
同じ検査は、PR の `Validate Wiki pages` が Linux 上で行う。

反映後（`main` へのマージ、または手動実行の後）は、次を確認します。

- Actions の `Sync docs to Wiki` が成功している。初回は、`GITHUB_TOKEN` で push できることの確認も兼ねる
- Wiki の `Home` が `docs/README.md` の内容で、サイドバーのリンクがすべて開く
- Mermaid の図が描画される
- `docs/` を変更せずに再実行しても、Wiki に新しい commit が増えない（ログに `Wiki に差分なし` と出る）
- 手で作った Wiki ページ（マーカーなし）が残り、`docs/` から消した文書のページは Wiki からも消える

### TC-33 Thunderbird の設定の書き出しと配布

今の Mac で書き出し、別のディレクトリで配ります（実際のプロファイルには書きません）。

```bash
make export-thunderbird THUNDERBIRD_EXPORT_DIR=/tmp/tb-check
grep -c '^user_pref' /tmp/tb-check/user.js
grep -ciE 'pass|token|secret|/Users/' /tmp/tb-check/user.js     # 0
ansible-playbook site.yml --tags thunderbird -e thunderbird_settings_dir=/tmp/tb-check \
  -e thunderbird_profile_root=/tmp/tb-root -e ansible_become_password=
```

期待: 件数が表示され、秘密らしい項目と絶対パスが 0 件。配布は 1 回目が changed、2 回目が ok、`--check` では何も書かれない。
Thunderbird の起動中でも書き出しと配布が完了し、起動中の実プロファイルの `prefs.js` は変わらない。

### TC-34 Thunderbird のローカルデータの復元

```bash
THUNDERBIRD_BACKUP_PASSWORD='...' make export-thunderbird THUNDERBIRD_EXPORT_DIR=/tmp/tb-check THUNDERBIRD_EXPORT_FLAGS=--local-data
```

別の `thunderbird_profile_root` に配って復元し、ローカルフォルダーのメールが戻ることを確認する。期待: 起動したことがあるプロファイルには復元しない（`skipped`）。パスワードが違うと復号に失敗し、何も書かない。起動中は止まる。
自動テスト（TC-32）は、合成したデータでこの動作を確認する。実際の新しい Mac での確認は 6 章を参照。

## 5. 変更の種類ごとの確認

| 変更 | 最低限の確認 |
| --- | --- |
| パッケージ・アプリの追加削除 | TC-01、TC-04、該当の TC-07 / TC-15、`catalog.md` の更新 |
| role のタスク変更 | TC-01、TC-03、TC-04、該当 role の TC、TC-21 |
| プロファイルの変更 | TC-04（両プロファイル）、TC-20 |
| MCP サーバの追加・変更 | TC-03（行長）、TC-14、TC-25 |
| `scripts/thunderbird.py` または `thunderbird` role の変更 | TC-32、TC-33、TC-34 |
| `Makefile` の変更 | TC-22、`make -n <target>` |
| ワークフローの変更 | TC-01、TC-03、TC-24（版数追従）、TC-26（Wiki ミラー） |
| `docs/` の追加・改名・リンクの変更 | TC-26（PR の `Validate Wiki pages`） |
| ドキュメントのみ | TC-28、TC-29、TC-31 |

## 6. 検証の記録

2026-10-24 以降に確認した事項です。2026-11-29 の分は表の末尾にあります。

| 実施内容 | 結果 |
| --- | --- |
| `ansible-playbook site.yml --syntax-check -e @vars/dev.yml`（`personal` も） | 成功 |
| `yamllint .` | warning 3 件（`roles/mcp/defaults/main.yml` の 25・102 行目、更新ワークフローの 107 行目） |
| 変数展開の件数 | formula は共通 21 / `dev` 38 / `personal` 21、cask は 24 / 28 / 27、MAS は 4 / 8 / 6 |
| `make -n xcode`、`make -n mcp` | `Nothing to be done` / `No rule to make target` |
| `ansible-playbook site.yml --check -e @vars/dev.yml`（検証に使った Mac） | `macos : Set Dock icon size` で失敗（ISS-005） |
| `--check --tags git` / `dotfiles` / `mcp` | 完走 |
| `--check` で非空パスワードを渡して `homebrew` | askpass の書き込みで失敗（ISS-007） |
| `--check` で空パスワードを渡して `macos`（`/etc/hosts`） | `sudo: a password is required` で失敗（ISS-007） |
| 更新ワークフローの実行履歴（`RELEASE_PAT` の登録前） | 4 件（2026-07-15、2026-08-19、2026-08-26、2026-10-16）すべて失敗。後の 2 件はログで `Input required and not supplied: token` を確認。`RELEASE_PAT` が未登録だった |
| `main` のブランチ保護（2026-10-24） | なし（ruleset もなし）。2026-11-03 に設定した（`basic-design.md` の 8.3） |
| `main` のブランチ保護の設定内容（API の応答） | 必須チェックは `Format, Indent, Static Check`、承認数 0、管理者には強制しない、force push と削除は禁止 |
| `scripts/sync-wiki.sh` を、Wiki の複製に実行（macOS） | 11 ページを生成。元の `docs/` との差分は、リンクの宛先の変換とマーカー行だけ。2 回目は差分なし。マーカー付きの孤立ページは削除され、手書きのページは残る。リンク切れを混ぜると、何も書かずに終了コード 1 |
| `sync-wiki.yml` の `run:` を、ローカルの bare リポジトリに実行 | clone・commit・push、差分なし時のスキップ、clone 失敗時のエラー表示を確認 |
| `yamllint` / `actionlint`（`sync-wiki.yml`）、`shfmt`（`sync-wiki.sh`） | 指摘なし |
| PR の `Validate Wiki pages`（Linux） | 成功。11 ページを生成 |
| `Sync docs to Wiki`（`main` への push、初回） | 成功。**`GITHUB_TOKEN` だけで Wiki に push できた**。bot の commit が 1 つ入り、内容は `docs/` から生成し直した結果と完全に一致 |
| 公開された Wiki の表示（ブラウザ） | サイドバーの全リンクが 200 で開く。フッター、表、Mermaid 図が表示される。マーカーの HTML コメントは見えない |
| `Sync docs to Wiki`（手動実行、`WIKI_TOKEN` の登録後） | 成功。`WIKI_TOKEN` でも clone できる。差分がなかったため push はしていない |
| `Sync docs to Wiki`（`docs/` の変更を `main` へマージした後、`WIKI_TOKEN` を優先する構成） | **失敗**。push が `Permission to ...wiki.git denied`（403）で拒否された。登録された PAT は、clone はできても Wiki に書き込めない。PAT を使わない構成（`GITHUB_TOKEN` のみ）に変更した |
| Nexus の格納物と `group_vars/all.yml` の比較（`RELEASE_PAT` の登録前） | `group_vars/all.yml` の版より新しい FileZilla（2 版）と Pleiades（2 リリース）が、Nexus に格納済みだった。失敗した 4 回の実行は、格納時刻と一致する |
| `gh secret list`（登録前） | `WIKI_TOKEN` のみ。`RELEASE_PAT` は未登録 |
| `gh secret list`（オーナーが `RELEASE_PAT` を登録し、`WIKI_TOKEN` を削除した後） | `RELEASE_PAT` のみ |
| テスト用 dispatch `update-filezilla`（取り残されていた更新の反映を兼ねる。Nexus に該当ファイルがあることを `curl -sfI` で確認してから実行） | 成功（8 秒）。`auto/filezilla-<version>` の PR #12 が作られ、差分は `group_vars/all.yml` の 1 行だけ。PR の CI が起動した |
| テスト用 dispatch `update-pleiades`（同上） | 成功（10 秒）。`auto/pleiades-<release>-<buildDate>` の PR #13 が作られ、差分は `group_vars/all.yml` の 2 行だけ。PR の CI が起動した |
| PR #12・#13 の `ansible-lint` | 解消前の既知の 3 件で失敗。違反箇所は変わらず、新しい違反はない |
| PR #16 の CI（1 回目） | **失敗**。`Install Ansible collections` で `AttributeError: module 'dataclasses' has no attribute '_is_type'`。`setup-python` の `3.x` が Python 3.15.1 に解決され、ansible-core が起動できない。`main` でも同じ |
| PR #16 の CI（`python-version` を `3.13` に固定） | 成功。`yamllint`、`shfmt`、`ansible-lint`、構文チェックがすべて通った |
| `shellcheck`・`markdownlint-cli2` の導入前の試行（`scripts/*.sh`、`README.md`、`docs/*.md`） | `shellcheck` は `sync-wiki.sh` の `rewrite_links` の SC2016 が 1 件（sed の式を単一引用符で組み立てる意図的な書き方）。理由つきのコメントで抑止した。`markdownlint-cli2` は、行長（`MD013`）を無効にすると、表の中の `<br>`（`MD033`）と、太字を見出しの代わりに使った 2 箇所（`MD036`）。前者は `<br>` だけ許可し、後者は見出しに直した |
| `hadolint`・`bandit` | 対象のファイル（Dockerfile、Python）がないため導入していない |
| 2026-11-29: 更新ワークフローの実行履歴 | 2026-11-14 と 11-16 の実行が `Input required and not supplied: token` で失敗（ISS-001） |
| 2026-11-29: PR #23 のマージ後の実行と公開 Wiki | `main` の CI と Wiki 同期の実行がなく、Wiki は古い（ISS-002） |
| 2026-11-29: 検証に使った Mac の読み取り確認 | `tilesize` は float（ISS-005）。MCP の `qiita` の登録内容が定義と異なる（ISS-010）。`/etc/hosts` の管理ブロックとホスト名の一致は期待どおり。`brew`・`mas` に定義との差がある（ISS-011、ISS-035） |
| 2026-11-29: `brew info` による導入対象の確認 | `qview` は disabled（ISS-009）、`openjdk@8` / `@11` は deprecated（ISS-029）、`packer` は未信頼の tap で読み込めない（ISS-004） |
| 2026-11-29: 確認していないこと | 新規の Mac での通し実行、ほかの Mac の状態、`scutil --set` の権限（ISS-013）、取り込み後の dotfiles 更新（ISS-014） |
| 2026-11-29: `RELEASE_PAT` を登録し直した後の dispatch `update-filezilla` | 成功。PR #25 が作られ、差分は `group_vars/all.yml` の 1 行（ISS-001 を解消） |
| 2026-11-29: PR #24 への `REQUEST_CHANGES` の処理 | `request-human` ジョブが `Can't disable auto-merge for this pull request` で失敗（ISS-036） |
| 2026-11-30: `ansible-mac-pr-review` #20 のログ | opengrep の FAIL は、検査用スクリプト自身への指摘だった（ISS-037） |
| 2026-11-30: PR #24 を手動でマージした後 | `main` の CI と `Sync docs to Wiki` が成功し、Wiki は `docs/` と差分なし（`--check`） |
| 2026-11-30: PR #26 の自動レビューと自動マージ | opengrep は PASS（ISS-037 を解消）。マージ後の `main` の CI と Wiki 同期が成功し、Wiki は `docs/` と差分なし（ISS-002 を解消） |
| 2026-12-03: `thunderbird.py` の自動テスト（macOS 標準の Python 3.9 と新しい Python） | 18 件が成功（書き出しの除外、配布の冪等性、`seed` と `enforce`、起動済みの判定、起動中の動作、プロファイルが決まらないときの停止、暗号化と復元、誤ったパスワード、終了後の再確認、暗号化の失敗時に前のアーカイブが残ること） |
| 2026-12-03: 検証に使った Mac の実プロファイルを、別のディレクトリへ書き出し | 368 項目を書き出し、パスワード・トークンらしい項目と絶対パスは 0 件。実プロファイルは変更されていない（`find -newer` で確認） |
| 2026-12-03: `thunderbird` role を、合成したプロファイルと偽の `HOME` で実行 | 1 回目は changed 2、2 回目は changed 0、`--check` は何も書かない。ローカルフォルダーのメールが復元された |
| 2026-12-03: 確認していないこと | 新しい Mac での実際の配布と Thunderbird の起動（アカウントが認識されるか、OAuth の再認証）、起動中の `Mail/` の書き出しの整合、`-CreateProfile` を使わない新規プロファイルの作成が Thunderbird に受け入れられること |
| 2026-12-27: 新しい Mac（初期化直後）で `make check-personal` と `make personal` | ドライランは askpass と `/etc/hosts` で失敗（ISS-007）、本番は `vault` の未信頼の tap で停止（ISS-004） |
| 2026-12-27: 上の 2 件と Dock の型を直し、新しい Mac で `--check --skip-tags dotfiles`、この Mac で `dev` の `--check -e dotfiles_update=false` | どちらも完走。`brew trust` の実行そのものは `--check` では確認していない |
| 2026-12-27: 新しい Mac で `make personal`（ホスト名が未設定の状態） | `Set Mac host names` が `Permission denied` で停止（ISS-013）。`become: true` を付けた |
| 2026-12-27: 新しい Mac で Thunderbird の配布と復元 | 14 ファイルを復元した。初回起動で別の空のプロファイルが使われた（ISS-039）。インストールごとの既定を手で直すと、アカウントが表示された。修正後のスクリプトでの実機確認は未実施 |

新規の Mac での通し実行は、2026-12-27 の時点で完了していません。
