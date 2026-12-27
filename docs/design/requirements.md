# 要件定義書

| 項目 | 内容 |
| --- | --- |
| 文書 ID | DOC-001 |
| 対象 | `Makefile` `site.yml` `group_vars` `vars` `roles` |
| 確認日 | 2026-11-29 |
| 確認した版 | `3a9da4b` |
| 位置づけ | 既存の実装・PR 履歴・運用実態から**逆算して**整理した要件です。実装と食い違う場合は実装を正とし、本書を直してください |
| 下位文書 | [basic-design.md](basic-design.md) → [detailed-design.md](detailed-design.md) |
| 検証 | [testing.md](testing.md)（TC-xx との対応は 4 章の表） |

## 1. 背景と目的

### 1.1 背景

- Mac を新規に用意する、あるいは作り直すたびに、アプリの導入や設定を手作業で繰り返すと、時間がかかるうえ抜け漏れやばらつきが出る
- 用途の違う 2 種類の Mac（開発用・普段使い）がある。境界が曖昧だと意図しないツールが入る（PR #1 の背景）
- Pleiades と FileZilla は Homebrew cask で提供されず、取得手段が必要だった（PR #1、#2）
- 社内向けの `*.sk4869.info` を Cloudflare 経由でなく、内部 VIP に直接向けたい（PR #1）
- AI アシスタントと、Claude Code の MCP サーバ設定を全環境で揃えたい（PR #5）

### 1.2 目的

1. Mac のセットアップを**少ないコマンドで再現**できるようにする
2. 構成を**コードで管理**し、変更履歴とレビューを残す
3. 開発用と普段使いの**差を明示的に管理**する

## 2. スコープ

### 2.1 対象

| 領域 | 内容 |
| --- | --- |
| パッケージ | Homebrew の tap / formula / cask、OpenJDK と jenv、Xcode 依存 formula |
| App Store | 無料アプリの取得（`mas`） |
| 配布物の取得 | Pleiades All in One と FileZilla を社内 Nexus から `~/Downloads` へ |
| macOS 設定 | Finder・キー入力・Dock・スクリーンショットの設定、ホスト名、`/etc/hosts` の内部 DNS |
| 開発環境 | Git のグローバル設定、dotfiles の取得と展開、npm グローバルパッケージと uv ツール |
| AI ツール | AI アシスタントの GUI / CLI、Claude Code の MCP サーバ登録 |
| 設定の取り込み | 現環境のアプリ設定を dotfiles へ取り込む（秘密情報は除く） |
| Thunderbird | アカウント・カレンダー・連絡先・画面の設定（`user.js`）と、ローカルだけのデータ（暗号化）を書き出し、新しい Mac に配る |
| 品質・運用 | 静的検査（CI）、Pleiades / FileZilla の版数追従 PR の自動作成、`docs/` の GitHub Wiki への一方向ミラー |

### 2.2 対象外

| 項目 | 理由・扱い |
| --- | --- |
| macOS 以外（Windows / Linux） | `make init` が Darwin 以外を拒否する |
| Intel Mac の完全対応 | 部分的な分岐（`openjdk@8`）のみ。FileZilla / Pleiades の配布物は Apple Silicon 用 |
| 有料の App Store アプリ | `mas get` は無料アプリの取得 |
| Pleiades / FileZilla のインストール | 取得までを自動化。展開と配置は手作業 |
| Apple ID のサインイン、Vault のログイン | 利用者が事前に行う |
| Nexus、Jenkins、dotfiles リポジトリの構築・運用 | 別リポジトリ / 別システム。本書では連携の契約だけを扱う |
| アプリ個別の詳細設定 | dotfiles 側の責務 |
| MDM、ユーザーデータのバックアップ | 範囲外 |

## 3. 利用者と利用シナリオ

利用者は、リポジトリのオーナー本人が、自身の管理する Mac に対して実行する個人運用を想定しています。

| ID | シナリオ | 流れ |
| --- | --- | --- |
| S-1 | 新しい Mac を開発機として構築 | App Store にサインイン → `make init` → `make dev` → Pleiades / FileZilla を展開 |
| S-2 | 新しい Mac を普段使い機として構築 | App Store にサインイン → `make init` → `make personal` → FileZilla を展開 |
| S-3 | 定義の変更を既存の Mac に反映 | YAML を編集 → 同じコマンドを再実行 |
| S-4 | 一部だけ再適用 | タグ指定の部分実行（`ansible-playbook --tags` / `make <target>`） |
| S-5 | 現環境のアプリ設定を保存 | `make dotfiles` → `make import-settings` → 差分を確認して dotfiles にコミット |
| S-6 | Pleiades / FileZilla の新版に追従 | Jenkins がミラー → 追従 PR が自動作成 → レビューしてマージ → 各 Mac で再実行 |
| S-7 | MCP サーバを増やす | `mcp_servers` に追加 → `ansible-playbook site.yml --tags mcp` |
| S-8 | 文書を更新して Wiki にも反映 | `docs/` を編集 → PR → マージ → ワークフローが Wiki を自動で更新 |
| S-9 | Thunderbird の設定を新しい Mac に移す | `make export-thunderbird`（起動中でも可）→ dotfiles にコミット → 新しい Mac で `make thunderbird` → Thunderbird を起動して OAuth を再認証 |

## 4. 機能要件

機能要件は [requirements.yaml](../registers/requirements.yaml) が正本です（`type: functional`）。
内容、優先度、関係する構成要素、確認するテストケースは台帳を見てください。Wiki では「要件の一覧」のページになります。
`basis: current` は、既存の実装から逆算した現状を表します。合意した目標値は、まだありません。

## 5. 非機能要件

非機能要件も [requirements.yaml](../registers/requirements.yaml) が正本です（`type: non-functional`）。処理時間に要件は定めていません。

## 6. 制約・前提条件

| ID | 区分 | 内容 |
| --- | --- | --- |
| C-01 | OS | macOS のみ |
| C-02 | CPU | Apple Silicon 前提。FileZilla の URL とファイル名は arm64 用。Homebrew の存在判定は `/opt/homebrew/bin/brew` 固定（ISS-025） |
| C-03 | 権限 | 管理者権限を持つ通常ユーザーで実行し、macOS ログインパスワードを入力する |
| C-04 | ネットワーク | GitHub、Homebrew、Mac App Store、社内 Nexus（`nexus.sk4869.info`）、`npx` / `uvx` が取得するパッケージの配布元に到達できること |
| C-05 | App Store | Apple ID でサインイン済みで、規約・支払い情報の確認が残っていないこと |
| C-06 | PATH | `brew` / `mas` / `jenv` / `claude` が PATH にあること（新規 Mac は `make init` の後に `brew shellenv` を通す） |
| C-07 | 外部リポジトリ | dotfiles の `install.sh` の出力文言（`リンク作成:` / `バックアップ:`）に、changed の判定が依存する |
| C-08 | 秘密情報 | `~/.secrets.env` はリポジトリ外にあり、Vault から復元される（`personal` は自動、`dev` は手動。ISS-018） |
| C-09 | 公開 | リポジトリは公開 |
| C-10 | 手作業 | App Store のサインイン、Vault のログイン、Pleiades / FileZilla の展開は手作業 |
| C-11 | Wiki | 反映先の Wiki は、最初のページが作成済みであること。Wiki 上の編集は次の同期で上書きされる |

## 7. 外部インタフェース要件

詳細は [basic-design.md](basic-design.md) の 7 章にあります。

| 相手 | 要件 |
| --- | --- |
| 社内 Nexus | `raw-tools/eclipse/<release>/` と `raw-tools/filezilla/<version>/` に配布物があること |
| Jenkins Mirror Pipeline | 新版を Nexus に置いたあと、`repository_dispatch`（`update-filezilla` / `update-pleiades`）を送ること |
| dotfiles リポジトリ | `install.sh` が `--restore-secrets` を受け付け、リンク作成・退避時に所定の文言を出力すること |
| Claude Code CLI | `claude mcp get` / `claude mcp add-json --scope user` が使えること |

## 8. 受入基準

「現状」は、日付がなければ 2026-10-24 に確認できた範囲です。「未検証」は、新規の Mac での通し実行を行っていないことを示します。

| ID | 基準 | 現状 |
| --- | --- | --- |
| AC-01 | 初期状態の Mac で `make init` と `make dev` が完了し、`dev` の導入物が揃う | 未検証 |
| AC-02 | 同様に `make init` と `make personal` が完了し、`personal` の導入物が揃う | 未検証 |
| AC-03 | 同じコマンドを再実行しても、破壊的な変更がなく、changed が想定の範囲に収まる | 未検証 |
| AC-04 | `make check-dev` / `make check-personal` が完走する | 条件付きで達成（2026-12-27）。dotfiles を clone できないとき（ISS-038）や、未コミットの変更があるとき（ISS-014）は止まる |
| AC-05 | CI の静的検査がすべて通る | 達成。PR #16（2026-11-03）で `ansible-lint` の 3 件を解消し、CI がすべて通った |
| AC-06 | 秘密情報がログ・リポジトリ・設定ファイルに残らない | 未解消の課題がある（ISS-020） |
| AC-07 | 新版の通知から追従 PR の作成までが自動で行われる | 達成（2026-11-29、手動の dispatch で確認）。ISS-001 を直した後に Jenkins が送った実例は、まだない |
| AC-08 | `docs/` の変更が、`main` へのマージ後に Wiki へ自動で反映される | 達成（2026-11-30、手動と自動のマージで確認）。`RELEASE_PAT` が使えないと、自動マージでは反映されない（ISS-002） |

## 9. リスク

| ID | リスク | 影響 | 対応 |
| --- | --- | --- | --- |
| R-01 | 配布元サイトの改修でスクレイピングが壊れる（Pleiades は API なし、FileZilla は暗号化された HTML） | 版数の検知が止まる | Jenkins 側で検出ロジックを差し替える |
| R-02 | Homebrew の formula / cask の改名・廃止・tap 移動（例: `vault` は core から外れ tap 経由） | 導入の失敗 | YAML を直す。cask の失敗は無視されるため出力を確認する |
| R-03 | `@latest` 指定の MCP パッケージが変わる | 起動の失敗や挙動の変化 | 必要なら版を固定する |
| R-04 | Nexus や Jenkins の停止 | Pleiades / FileZilla を取得できない、追従が止まる | 復旧を待つか、`*_url` を一時的に差し替える |
| R-05 | dotfiles の `install.sh` の出力文言の変更 | `dotfiles` role の changed 判定が外れる | 文言を揃える |
| R-06 | App Store の状態（サインイン・規約・支払い情報） | `mas` が空のエラーで失敗する | [operations.md](operations.md) のトラブルシューティング |

## 10. 用語集

| 用語 | 意味 |
| --- | --- |
| プロファイル | `dev`（開発用）と `personal`（普段使い）。`vars/<profile>.yml` で定義する |
| 共通セット | 両プロファイルに入れるもの。`group_vars/all.yml` の `*_common` |
| formula / cask / tap | Homebrew の CLI パッケージ / GUI アプリ / 追加のリポジトリ |
| MAS | Mac App Store。`mas` はその CLI |
| askpass | `sudo -A` がパスワードを得るためのヘルパプログラム。`SUDO_ASKPASS` で指定する |
| dotfiles | 設定ファイルを管理する別リポジトリ（`jqit-yukiono/dotfiles`） |
| Vault | HashiCorp Vault。SSH / AWS の認証情報と `~/.secrets.env` の保管先 |
| Nexus | 社内のアーティファクトリポジトリ。`raw-tools` に Pleiades / FileZilla を置く |
| Mirror Pipeline | Jenkins のジョブ（別リポジトリ `jenkins-cli`）。配布元の新版を Nexus に複製し、通知を送る |
| MCP | Model Context Protocol。Claude Code が外部ツールを使うための仕組み |
| jenv | Java のバージョン管理ツール |
| 冪等 | 何度実行しても同じ結果になること |
