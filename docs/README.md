# ドキュメント

ansible-mac の要件・設計・運用と、課題・変更の台帳です。リポジトリの入口は [README](../README.md) です。
AI が読むときは、[AGENTS.md](AGENTS.md) から始めてください。

## 全体像

`make` から Ansible を実行し、手元の Mac（`localhost`）にアプリと設定を適用します。
プロファイルは `dev` と `personal` の 2 つで、共通セットに差分を足します。

```mermaid
flowchart LR
  owner(["オーナー"]) --> make["make dev / personal"]
  make --> play["ansible-playbook site.yml"]
  play --> roles["roles"]
  roles --> mac["この Mac"]
  roles --> ext["Homebrew / App Store<br/>Nexus / dotfiles / Claude Code"]
  jenkins["Jenkins"] -->|"版数の通知、PR のレビュー"| gh["GitHub"]
  gh -->|"docs/ を生成"| wiki["Wiki"]
```

## いまの状態を知る

| 知りたいこと | 見るもの |
| --- | --- |
| 未対応の弱点と不具合 | [課題の台帳](registers/issues.yaml)（Wiki では重大度ごとの一覧） |
| 最近の変更 | [変更の台帳](registers/changes.yaml) |
| 要件と構成要素 | [要件の台帳](registers/requirements.yaml)、[構成要素の台帳](registers/components.yaml) |

## 設計文書

| ID | 文書 | 内容 |
| --- | --- | --- |
| DOC-001 | [requirements.md](design/requirements.md) | 要件定義（目的、範囲、利用者、制約、受け入れの確認） |
| DOC-002 | [basic-design.md](design/basic-design.md) | 基本設計（構成、理由、見送った案、単一障害点） |
| DOC-003 | [detailed-design.md](design/detailed-design.md) | 詳細設計（構造、処理の流れ、設定、失敗時の動き） |
| DOC-008 | [data-model.md](design/data-model.md) | データモデルと、情報ごとの正本 |
| DOC-009 | [qa.md](design/qa.md) | なぜ・なに |
| DOC-004 | [catalog.md](design/catalog.md) | 導入対象の一覧 |
| DOC-005 | [operations.md](design/operations.md) | 運用手順、トラブルシューティング、戻し方 |
| DOC-006 | [testing.md](design/testing.md) | テストと検証の記録 |
| DOC-007 | [design-decisions.md](design/design-decisions.md) | 設計判断の記録（ADR） |

## 目的別の読み方

| やりたいこと | 読む文書 |
| --- | --- |
| 初めて使う | [README](../README.md) → [operations.md](design/operations.md) の 1・2 章 |
| 仕組みを理解する | [basic-design.md](design/basic-design.md) → [detailed-design.md](design/detailed-design.md) |
| パッケージや role を変更する | [operations.md](design/operations.md) の 3・5 章 → [AGENTS.md](AGENTS.md) の対応表 → [testing.md](design/testing.md) |
| 困ったとき | [operations.md](design/operations.md) の 6 章 → [課題の台帳](registers/issues.yaml) |
| なぜこうなっているかを知る | [qa.md](design/qa.md) → [design-decisions.md](design/design-decisions.md) |

## ID の体系

| 接頭辞 | 意味 | 定義場所 |
| --- | --- | --- |
| `REQ-xxx` | 要件（旧 `FR-` / `NFR-` は `legacy_id`） | `registers/requirements.yaml` |
| `CMP-xxx` | 構成要素 | `registers/components.yaml` |
| `ISS-xxx` | 弱点と不具合（旧 `KI-` は `legacy_id`） | `registers/issues.yaml` |
| `CHG-xxx` | 機能追加と修正の履歴 | `registers/changes.yaml` |
| `DOC-xxx` | 設計文書 | 各文書の見出し表 |
| `AC-xx` / `S-x` / `C-xx` / `R-xx` | 受入基準 / 利用シナリオ / 制約 / リスク | [requirements.md](design/requirements.md) |
| `TC-xx` | テストケース | [testing.md](design/testing.md) |
| `ADR-xx` | 設計判断 | [design-decisions.md](design/design-decisions.md) |

## GitHub Wiki

[GitHub Wiki](https://github.com/jqit-yukiono/ansible-mac/wiki) は人が確認するための生成物です。**正本は `docs/` で、反映は一方向**です。
仕組みは [basic-design.md](design/basic-design.md) の 8.4、手順は [operations.md](design/operations.md) の 3.7 を参照してください。

各設計文書の見出し表には、対象のコードのパス、確認日、確認した版（commit）を書いています。
版数（FileZilla / Pleiades）のように日々変わる値は、文書に現状値として書き続けません。
