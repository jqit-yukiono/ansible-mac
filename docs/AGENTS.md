# AI 向けの案内

`docs/` を読み書きする AI と人のための、読む順番、更新の約束、用語です。

## 読む順番

| 順 | 読むもの | 分かること |
| --- | --- | --- |
| 1 | [registers/components.yaml](registers/components.yaml) | 構成要素と、対応するコードのパス |
| 2 | [registers/issues.yaml](registers/issues.yaml) | 未対応の弱点と不具合。`status` が `open` / `fixing` のもの |
| 3 | [registers/requirements.yaml](registers/requirements.yaml) | 要件と、関係する構成要素 |
| 4 | [design/basic-design.md](design/basic-design.md) | 全体構成と理由 |
| 5 | 触る構成要素の節（[design/detailed-design.md](design/detailed-design.md)） | 処理の流れ、設定、失敗時の動き |
| 6 | [registers/changes.yaml](registers/changes.yaml) | 最近の変更 |

理由を知りたいときは [design/qa.md](design/qa.md) と [design/design-decisions.md](design/design-decisions.md) を読みます。

## 正本

| 情報 | 正本 |
| --- | --- |
| 値と挙動 | コードと YAML（`group_vars/`、`vars/`、`roles/`、`.github/workflows/`） |
| 要件、構成要素、課題、変更 | `docs/registers/*.yaml` |
| 設計の説明と理由 | `docs/design/*.md` |
| Wiki | 正本ではない。`docs/` から生成する。手で編集しない |

食い違うときはコードが正です。文書を直すか、`type: drift` の課題を追加します。

## 更新の約束

- ID（`REQ-` / `CMP-` / `ISS-` / `CHG-` / `DOC-` / `TC-` / `ADR-`）は変えず、再利用しません
- 一つの事実は一か所に書き、ほかは ID かリンクで参照します
- 確かめていないことは `confirmation: suspected` か「未確認」と書きます
- 数値の目標を作りません。現状の設定値は「現状」と書きます
- 秘密の値は書きません。パスと項目名までにします
- 未修正のセキュリティ課題は `visibility: private` にし、題名・重大度・状態だけを書きます。詳細は設計文書、Q&A、PR 本文、コミットメッセージにも書きません
- 文書を確認し直したら、見出し表の「確認日」と「確認した版」を更新します
- 見つけた不具合は、その場で直さずに台帳へ記録し、修正は別の PR にします
- 変更後は `uv run scripts/check_docs.py` を通します

### 何を変えたら、どの文書を直すか

| 変更 | 更新するもの |
| --- | --- |
| パッケージ・アプリの追加削除 | [catalog.md](design/catalog.md) の件数と一覧。プロファイルの差が変わるときは [README](../README.md) と [basic-design.md](design/basic-design.md) の 4.4 |
| role の追加・タスクの変更 | [detailed-design.md](design/detailed-design.md)、[basic-design.md](design/basic-design.md) の 3.2、[testing.md](design/testing.md)、`components.yaml` |
| 変数の追加・変更 | [detailed-design.md](design/detailed-design.md) の 3 章、[data-model.md](design/data-model.md) |
| 要件・範囲の変更 | `requirements.yaml`、[requirements.md](design/requirements.md)、対応する TC |
| 設計方針の変更 | [design-decisions.md](design/design-decisions.md) に新しい ADR、[basic-design.md](design/basic-design.md)、[qa.md](design/qa.md) |
| 手順の変更 | [operations.md](design/operations.md) |
| ワークフローの変更 | [detailed-design.md](design/detailed-design.md) の 6 章、[basic-design.md](design/basic-design.md) の 8 章 |
| ファイルの移動・改名 | `components.yaml` の `paths`、文書の見出し表の「対象」、課題の根拠 |
| 文書の追加・改名・削除 | [README.md](README.md) の一覧、`scripts/sync_wiki.py` の `PAGE_ORDER` |
| 課題の発見・解消 | `issues.yaml`（削除せず `status` を変え、`prs` を書く） |
| PR のマージ後 | `uv run scripts/update_changes.py` で `changes.yaml` に追記し、`resolved_issues` を書く |

## 用語

用語は [requirements.md](design/requirements.md) の「用語集」が正本です。台帳の項目の値は、各 YAML の先頭のコメントにあります。
