# Kagerou-Novel（小説 推敲・拡張スタジオ）

長編小説の推敲・拡張を、同じ基準で1話ずつ順に進めるための枠組み。Claude Code での運用を前提とする。

構造は OI-Novel-System を土台にしている（2026-12-02 再設計。`docs/2026-12-02_根本原因と再設計.md`）。

```
core/                    汎用部（どの作品にも使う）
  WORKFLOW.md            ベースプロンプト：五つの原則、フェーズ0、1話パイプライン（Step0 素材化〜Step6）、相談ゲート
  standards/             劇作・文体・人物整合性・Web書式の基準
  agents/                独立エージェントの指示書（素材化・校閲・語彙審査）
  templates/             設計書・監査・相談・台帳・作品設定・正本（materials）のひな形
  scripts/
    split_log.py         対話ログを話ごとに分割
    vocab.py             語彙の照合：正本の登録簿に無い語・不可の語・開示前の秘匿の語を止める
    pack.py              読み込みパック（何を読むかをコードが決める。呼称表を生成）
    state.py             承認された話の状態の変化を実体カードへ反映
    lint.py              文体の機械チェック＋語彙の照合
    notion_publish.py / notion_diff.py  Notion への掲載と差分の取り込み
    new_work.py          新しい作品フォルダを作る
  lint-default.json      lint の既定値
docs/                    設計判断・事故の記録
works/<slug>/            作品固有部
  WORK.md                運用設定（字数・確認の段階・Notion）
  materials/             正本（01 根幹／02 作法／03 世界／04 秘匿／05 実体／語彙／extract＝素材）
  lint.json              文体の lint 設定
  bible/                 工程の記録：master-plan / ledger（伏線・負債）/ recap（改稿版ダイジェスト）/ digest（原文の要約）/ 経緯（canon・consultations）
  source/                原文（不変）。書き手は読まず、素材化を通す
  notes/                 原ログ内の考証・分析ターン
  plans/ drafts/ reviews/  設計書・改稿本文・監査
  PROGRESS.md            進捗表
```

## 新しい作品を始める
1. `python3 core/scripts/new_work.py <slug>`
2. 原稿を `works/<slug>/source/raw/` に置き、`split_log.py` で分割（ログ形式でない場合は手で `source/epNNN.md` を作る）
3. フェーズ0で正本 `materials/` を作り、`CLAUDE.md` の active を切り替える
4. フェーズ0から始める
