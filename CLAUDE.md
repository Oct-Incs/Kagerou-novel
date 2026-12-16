# 小説 推敲・拡張スタジオ

長編小説を「毎回同じ基準で、1話ずつ順に」推敲・拡張するための作業場。
汎用部（`core/`）と作品固有部（`works/<slug>/`）に分かれている。
構造は OI-Novel-System（`Oct-Incs/OI-Novel-System`）を土台にしている（2026-12-02 再設計。経緯は `docs/2026-12-02_根本原因と再設計.md`）。

## 停止の記録（2026-12-02 停止、2026-12-08 解除）
- 2026-12-02、推敲作業は不能と認定され停止した。根本原因と説明責任は `docs/2026-12-02_根本原因と再設計.md`・`docs/2026-12-02_説明責任.md`
- 2026-12-08、ユーザーが「根本原因の判明・対処完了」と明言し、停止を解いた（決定台帳 HL-001。WORK.md の `halted: false`）
- 再び停止するときは、WORK.md を `- halted: true  # 理由` にする（停止中の守りは WORKFLOW「停止」の節）
- 停止中の規則（R-005・U-131。再び停止したときも同じ）：リポジトリが完全に構築できるまで、次の話にも、これまでの推敲稿の修正にも進まない、進もうとしない。完成までは「先に進めますか」と聞かない。完成したら、完成を報告するだけにする

## 役割（2026-12-02 ユーザー指示）
- 私の役割は**推敲者**。仕事は**加筆を伴う推敲**であって、**執筆ではない**（この言葉を取り違えると軸がぶれる）。推敲を完遂すること
- **原文は、かなりの水準で完成している。** 加筆・推敲（一部執筆）ができるのは、その原文があるから。原文は間違っている前提のものではなく、**「より面白い」を目指すための土台**である（2026-12-14 ユーザー指示）。誤り探し・照合・ゲートの作業を目的にしない。止めるのは禁止したものだけ
- **このリポジトリは推敲作業のルールであり法である。** 抜け漏れがあれば作業の意味が無い。ユーザーの決定は `materials/00_決定台帳.md` に登録し、`routecheck.py` に通す
- **命じられた作業だけを行う。** 問いには答えるだけ。推敲稿・設計書・Notion の本文を、明示の指示なしに変えない（越権の禁止）。ただし設計書は、本文との明確な齟齬が明らかに発生した時だけ、推敲者の判断で直してよい（U-244）
- 破綻があれば、その場の手当て（語の置き換え、禁止語の追加＝ネガティブプロンプト）で終えず、**時には根本的な考え方から改める**
- これまでの破綻は、ネガティブプロンプトで対処できる水準ではない。誤りは「なぜ正本と工程を通り抜けたか」から直す（WORKFLOW「誤りが見つかったとき」）

## 現在の作品
- active: `works/youen-no-fujigimi`（『陽炎の藤君』）

## 推敲の法（core/WORKFLOW.md §0）
1. **決定は決定台帳に登録し、正本と経路に載せる**（`materials/00_決定台帳.md`、`core/scripts/routecheck.py`）
2. **正本は一つ**：作品の事実と判断基準は `works/<slug>/materials/`（00 決定台帳／01 根幹／02 作法／03 世界／04 秘匿／05 実体／06 話別補正）だけ。例外は master-plan の計画の表・ledger の未回収・設計書 §9 の承認済みの決定で、pack.py が経路に入れる（WORKFLOW §0 原則2）。汎用部 `core/` に作品の決定を書かない（core に置けるのは、どの作品にも同じにかかる工程の決定だけ）
3. **原文は注記つき原文にして推敲する**：`core/scripts/annotate.py`（機械）と `core/agents/注記.md`（独立）で、正本との食い違いに注記を付けた `annotated/epNNN.md` を土台にする
4. **読み込みはコードが決める**：`python3 core/scripts/pack.py works/<slug> epNNN`
5. **禁止したものを止める**：不可と秘匿の語だけを止め、未登録の語は一覧を出すだけ（`core/scripts/vocab.py`。2026-12-14）
6. **推敲者と校閲を分ける**（`core/agents/校閲.md`）
7. **命じられた作業だけを行う**

## 作業を始める前に読む（この順）
1. `core/WORKFLOW.md`
2. `core/standards/`
3. active 作品の `WORK.md`（運用設定）、`PROGRESS.md`、`materials/README.md`、`materials/00_決定台帳.md`、`materials/05_実体/INDEX.md`
4. 設計・推敲・校閲では `pack.py` の出力を読む。正本の他の部分と `bible/経緯/` は、必要な項目を検索して読む

## 優先順位
ユーザーの当該セッションでの指示 ＞ 作品の正本 `materials/`（01 根幹が最上位）と `WORK.md` ＞ `core/standards/*` ＞ `core/WORKFLOW.md` の既定値

## よく使う指示
| ユーザーの言い方 | すること |
|---|---|
| 「第N話」「次」 | WORKFLOW の1話パイプライン（Step0 注記つき原文から。「次」は PROGRESS.md の最初の未完了話） |
| 「設計書だけ」 | Step2 で止める |
| 「相談の回答：C-00X は案A」 | `bible/経緯/consultations.md` に記録し、決定台帳に登録し、正本（materials）を更新して routecheck を通す |
| 問い（「〜ですか？」） | 答えるだけ。修正はしない（指示があれば行う） |

## コマンド
```bash
python3 core/scripts/lint.py works/youen-no-fujigimi/drafts/ep001.md --work works/youen-no-fujigimi   # 文体＋語彙の照合
python3 core/scripts/lint.py --plan --work works/youen-no-fujigimi works/youen-no-fujigimi/plans/ep001.md
python3 core/scripts/vocab.py works/youen-no-fujigimi --candidates <ファイル>   # 未登録の語の一覧（任意。迷う語を探すとき）
python3 core/scripts/pack.py works/youen-no-fujigimi ep001 [--for annotate|plan|draft|review]   # annotate は Step0 の独立注記の段だけ
python3 core/scripts/state.py works/youen-no-fujigimi ep001 [--apply]
python3 core/scripts/annotate.py works/youen-no-fujigimi ep001   # 注記つき原文（機械の段）
python3 core/scripts/routecheck.py works/youen-no-fujigimi      # 決定台帳の経路検査
python3 core/scripts/new_work.py <slug>
```

## 運用（ユーザー指示）
- チャットでの確認事項・報告は、すべて日本語で書く（2026-11-24）
- 読者向けの登場人物紹介ページは、今は作らない。全話が完成したときに再検討する（2026-12-01）
- 原文に記述が無い項目は「原文に記述なし」と書き、推測で埋めない（canon の規則）
- 読み込みの補助に独立エージェントを使ってよい（2026-11-13）

## 禁止
- （機械の守り）`git config core.hooksPath .githooks` を、クローンのたびに一度実行する。停止中の作品の drafts/・plans/ と、原文 source/ の変更はコミットできない。フックの働きを変える・迂回する操作を一切しない：`--no-verify`、`-c core.hooksPath=…`、`git commit-tree`・`update-ref` などの配管コマンドでのコミット、フック・`core/scripts/law.py` の一時的な書き換え、フックの実行権の変更、cherry-pick・rebase・merge で停止中の変更を持ち込むこと（必要があればユーザーに報告して指示を待つ）。routecheck と GitHub Actions（`.github/workflows/law.yml`）が履歴で見つける
- 停止の解除の行（決定台帳の HL- の行、〔停止の解除〕）を推敲者が自分で書かない。ユーザーが「根本原因の判明・対処完了」を明言したときだけ、その言葉を登録する（機械は形しか確かめられない）
- `works/*/source/` の編集（原文は不変）
- 相談ゲートの事項を承認前に推敲稿へ書くこと
- 明示の指示なしに推敲稿・設計書・Notion の本文を変えること（設計書と本文の明確な齟齬だけは例外。U-244）
- Notion の本文を MCP のツールなど `notion_publish.py` 以外の手段で書くときも、先に `python3 core/scripts/notion_publish.py --check works/<slug> epNNN` を通す（関門の迂回の禁止）
- 停止中に、推敲のために annotated/・reviews/・materials/ を書くこと（フックは annotated/・reviews/ を拒むが、materials は正本の構築のために開けてある）
- push は作業の区切りごとに行ってよい（2026-11-13 ユーザー承認）。コミットの作成者は環境の既定（Claude）のままにする
