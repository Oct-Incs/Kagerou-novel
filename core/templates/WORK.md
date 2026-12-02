# 作品の運用設定：『作品名』

事実と判断基準の正本は `materials/`。このファイルは運用の設定と既知の注意点だけを持つ。

## 基本情報
- slug:
- 原稿の形式:
- 話数:
- 想定媒体:

## 運用設定
- halted: false   # true の間は annotate.py・pack.py・state.py --apply・notion_publish.py が動かない（理由と解除の条件をこの行に書く）
- target_chars: [10000, 15000]
- review_mode: plan    # plan＝毎話、設計書の段階で停止して確認 / auto＝相談事項がなければ推敲稿まで進める（切り替えはユーザーの指示があったときだけ）

## 既知の注意点
