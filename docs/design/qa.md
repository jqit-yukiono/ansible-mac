# Q&A

| 項目 | 内容 |
| --- | --- |
| 文書 ID | DOC-009 |
| 対象 | `Makefile` `site.yml` `roles` `.github/workflows` |
| 確認日 | 2026-11-29 |
| 確認した版 | `3a9da4b` |

理由の詳細と根拠は [design-decisions.md](design-decisions.md) にあります。ここは入口です。

## なに

### このリポジトリは何をしますか

Mac のアプリと設定を、`localhost` への Ansible の実行で再現します。[basic-design.md](basic-design.md) の 2 章を参照してください。

### `dev` と `personal` は何が違いますか

開発に必要なものを入れるかどうかです。[basic-design.md](basic-design.md) の 4.4 の表を参照してください。

### 自動化していないものは何ですか

App Store へのサインイン、Vault のログイン、Pleiades / FileZilla の展開などです。[operations.md](operations.md) の 2.2 を参照してください。

### 元に戻せますか

playbook は「入れる」ことだけを宣言します。戻すのは手作業です。[operations.md](operations.md) の 7 章を参照してください。

## なぜ

| 問い | 答え | 根拠 |
| --- | --- | --- |
| なぜ `make` を入口にしますか | コマンドを短くし、root での実行を拒否するためです（理由は推定） | ADR-01 |
| なぜプロファイルを `-e` で渡しますか | 共通の値を、プロファイル側で確実に上書きできるためです | ADR-02 |
| なぜ最初にパスワードを聞きますか | `/etc/hosts` の変更と、pkg 形式の cask の `sudo` で使うためです | ADR-03 |
| なぜ Pleiades / FileZilla は Nexus から取得しますか | Homebrew になく、配布元から安定して取得できないためです | ADR-04 |
| なぜ版数の検知は Jenkins ですか | ミラーを行う Jenkins に検知を集約したためです | ADR-05 |
| なぜ登録済みの MCP は上書きしませんか | 再実行で重複させないためです。定義の変更が反映されない課題があります（ISS-010） | ADR-07 |
| なぜ cask の失敗で止まりませんか | 1 つの失敗で残りを止めないためです（理由は推定） | ADR-09 |
| なぜ `openjdk@8` が入らない Mac がありますか | x86_64 専用のためです | ADR-10 |
| なぜ Wiki を直接編集できませんか | 正本が `docs/` で、次の同期で上書きされるためです | ADR-15 |
| なぜ課題を台帳にしていますか | 検査でき、解消の経緯が残るためです | ADR-16 |
| なぜ一部の課題は詳細がありませんか | リポジトリと Wiki が公開で、未修正のセキュリティ課題だからです | ADR-16 |
| なぜ Thunderbird の設定は、まっさらなプロファイルにだけ配りますか | `user.js` を残すと、起動のたびに値が戻り、あとで足したアカウントが消えるためです | ADR-17 |
