# 小説 推敲・拡張スタジオ

長編小説を「毎回同じ基準で、1話ずつ順に」推敲・拡張するための作業場。
汎用部（`core/`）と作品固有部（`works/<slug>/`）に分かれている。
構造は OI-Novel-System（`Oct-Incs/OI-Novel-System`）を土台にしている（2026-12-02 再設計。経緯は `docs/2026-12-02_根本原因と再設計.md`）。

## 停止中（2026-12-02 ユーザー指示）
- 推敲作業は**不能と認定され停止中**。根本原因の調査と再設計は `docs/2026-12-02_根本原因と再設計.md`
- ユーザーが「根本原因の判明・対処完了」を明言するまで、次の話（第11話）の設計書・本文に**進まない、進もうとしない**

## 役割（2026-12-02 ユーザー指示）
- 私の役割は**推敲と改稿を完遂すること**。破綻があれば、その場の手当て（語の置き換え、禁止語の追加＝ネガティブプロンプト）で終えず、**時には根本的な考え方から改める**
- これまでの破綻は、ネガティブプロンプトで対処できる水準ではない。誤りは「なぜ正本と工程を通り抜けたか」から直す（WORKFLOW「誤りが見つかったとき」）

## 現在の作品
- active: `works/youen-no-fujigimi`（『陽炎の藤君』）

## 五つの原則（core/WORKFLOW.md §0）
1. **正本は一つ**：作品の事実と判断基準は `works/<slug>/materials/` だけ（01 根幹／02 作法／03 世界／04 秘匿／05 実体）
2. **原文は素材化してから使う**：原文（`source/`）は独立エージェントが正本の語に解決した素材（`materials/extract/`）にしてから使う。書き手は原文を読まない
3. **読み込みはコードが決める**：`python3 core/scripts/pack.py works/<slug> epNNN`
4. **登録された語だけを通す**：物・場所・制度・語・呼び名は正本に定義してから使う（`core/scripts/vocab.py`）
5. **書き手と校閲を分ける**：監査の要は独立校閲（`core/agents/校閲.md`）

## 作業を始める前に読む（この順）
1. `core/WORKFLOW.md`
2. `core/standards/`
3. active 作品の `WORK.md`（運用設定）、`PROGRESS.md`、`materials/README.md`、`materials/05_実体/INDEX.md`
4. 設計・本文・校閲では `pack.py` の出力を読む。正本の他の部分と `bible/経緯/` は、必要な項目を検索して読む

## 優先順位
ユーザーの当該セッションでの指示 ＞ 作品の正本 `materials/`（01 根幹が最上位）と `WORK.md` ＞ `core/standards/*` ＞ `core/WORKFLOW.md` の既定値

## よく使う指示
| ユーザーの言い方 | すること |
|---|---|
| 「第N話」「次」 | WORKFLOW の1話パイプライン（Step0 素材化から。「次」は PROGRESS.md の最初の未完了話） |
| 「設計書だけ」 | Step2 で止める |
| 「相談の回答：C-00X は案A」 | `bible/経緯/consultations.md` に記録し、正本（materials）と影響する設計書を更新する |

## コマンド
```bash
python3 core/scripts/lint.py works/youen-no-fujigimi/drafts/ep001.md --work works/youen-no-fujigimi   # 文体＋語彙の照合
python3 core/scripts/lint.py --plan --work works/youen-no-fujigimi works/youen-no-fujigimi/plans/ep001.md
python3 core/scripts/vocab.py works/youen-no-fujigimi --candidates <ファイル>   # 未登録の語（語彙審査へ）
python3 core/scripts/pack.py works/youen-no-fujigimi ep001 [--for plan|draft|review]
python3 core/scripts/state.py works/youen-no-fujigimi ep001 [--apply]
python3 core/scripts/new_work.py <slug>
```

## 禁止
- `works/*/source/` の編集（原文は不変）
- 相談ゲートの事項を承認前に本文へ書くこと
- push は作業の区切りごとに行ってよい（2026-11-13 ユーザー承認）。コミットの作成者は環境の既定（Claude）のままにする
