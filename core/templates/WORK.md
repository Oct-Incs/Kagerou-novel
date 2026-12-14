# 作品の運用設定：『作品名』

事実と判断基準の正本は `materials/`。このファイルは運用の設定と既知の注意点だけを持つ。

## 基本情報
- slug:
- 原稿の形式:
- 話数:
- 想定媒体:

## 運用設定
- halted: true   # フェーズ0の承認まで推敲の工程に入らない。解除はユーザーの承認を決定台帳の解除専用の行（HL-NNN、決定の欄に〔停止の解除〕、出典にユーザーの言葉と日付）に登録し、WORK.md と台帳だけの単独のコミットで「- halted: false  # 解除 HL-NNN」にする（core/scripts/law.py・.githooks/pre-commit）
- phase0: true   # フェーズ0（正本の構築）の間だけ、停止中でも vocab.py --merge で語彙を登録できる。フェーズ0の承認で false にする
- target_chars: [10000, 15000]
- retention_min: 0.25   # 原文の言葉の残存率の目安（lint・review_gate が見る）。ユーザーが決める
- retention_exempt:     # 残存率を問わない話（例：001-010）。ユーザーが決めたときだけ書く
- timeline_table_from: 1   # 設計書 §3 に「加筆で生まれる事実と時系列の照合」の表を求める最初の話
- notion_db:            # 掲載先（Notion に掲載する作品だけ）
- review_mode: plan    # plan＝毎話、設計書の段階で停止して確認 / auto＝相談事項がなければ推敲稿まで進める（切り替えはユーザーの指示があったときだけ）

## 既知の注意点
