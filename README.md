# Kagerou-Novel（小説 推敲・拡張スタジオ）

長編小説の**推敲（加筆を伴う推敲。執筆ではない）**を、同じ基準で1話ずつ順に進めるための枠組み。Claude Code での運用を前提とする。
構造は OI-Novel-System を土台にしている（2026-12-02 再設計。`docs/2026-12-02_根本原因と再設計.md`・`docs/2026-12-02_説明責任.md`）。

このリポジトリは**推敲作業のルールであり法**である。法の要は `core/WORKFLOW.md` §0（七つの原則）。

```
core/                    汎用部（どの作品にも使う）
  WORKFLOW.md            ベースプロンプト：役割と用語、推敲の法（§0）、フェーズ0、1話パイプライン（Step0 注記つき原文〜Step6）、相談ゲート
  standards/             劇作・文体・人物整合性・Web書式の基準
  agents/                独立エージェントの指示書（注記・校閲・語彙審査）
  templates/             設計書・監査・相談・台帳・作品設定・正本（materials：00〜06 とカード）のひな形
  scripts/
    law.py               停止（WORK.md の halted）の機械的な守り
    routecheck.py        決定台帳の経路検査（ユーザーの決定が正本に書かれ、推敲の経路に載っているか）
    pack.py              読み込みパック（何を読むかをコードが決める。routecheck・Step0 が通らなければ動かない）
    annotate.py          注記つき原文（原文の語を正本の登録簿と照合して注記する。Step0 の機械の段）
    vocab.py             語彙の照合（登録された語だけを通す）
    state.py             承認された話の状態の変化・知ったことを実体カードへ反映
    lint.py              文体の機械チェック＋語彙の照合
    ledger_compile.py    監査の結果から決定台帳の行を組み立てる道具
    notion_publish.py / notion_diff.py  Notion への掲載と差分の取り込み
    split_log.py         対話ログを話ごとに分割
    new_work.py          新しい作品フォルダを作る
  lint-default.json      lint の既定値
docs/                    設計判断・事故・説明責任の記録（経緯。正本ではない）
works/<slug>/            作品固有部
  WORK.md                運用設定（halted・字数・確認の段階・Notion）
  materials/             正本：00 決定台帳／01 根幹／02 作法／03 世界／04 秘匿／05 実体（人物・物のカード）／06 話別補正／語彙
  annotated/             注記つき原文（推敲の土台。Step0 の成果物）
  lint.json              文体の lint 設定
  bible/                 工程の記録：master-plan / ledger（伏線・負債）/ recap（推敲版ダイジェスト）/ digest（原文の要約）/ 経緯（canon・consultations・notion-cast）
  source/                原文（不変）。推敲は注記つき原文の上で行う
  notes/                 原ログ内の考証・分析、ユーザーの手直しの記録
  plans/ drafts/ reviews/  設計書・推敲稿・監査
  PROGRESS.md            進捗表
```

## 新しい作品を始める
1. `python3 core/scripts/new_work.py <slug>`
2. 原稿を `works/<slug>/source/raw/` に置き、`split_log.py` で分割（ログ形式でない場合は手で `source/epNNN.md` を作る）
3. フェーズ0で正本 `materials/` を作り、ユーザーの決定を決定台帳に登録して routecheck を通し、`CLAUDE.md` の active を切り替える
4. フェーズ0から始める
