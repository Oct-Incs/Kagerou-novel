#!/usr/bin/env python3
"""新しい作品フォルダを作る。  python3 core/scripts/new_work.py <slug>

正本（materials/）を 00〜06 のカプセルで作る（2026-12-02 再設計。docs/2026-12-02_根本原因と再設計.md）。
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
slug = sys.argv[1]
w = ROOT / "works" / slug
if w.exists():
    sys.exit(f"{w} は既にあります")
for d in ("bible/経緯", "source/raw", "notes", "plans", "drafts", "reviews",
          "materials/02_作法", "materials/03_世界", "materials/05_実体/人物", "materials/05_実体/物",
          "materials/語彙", "annotated"):
    (w / d).mkdir(parents=True)
t = ROOT / "core" / "templates"
shutil.copy(t / "WORK.md", w / "WORK.md")
for name in ("ledger.md", "master-plan.md"):
    shutil.copy(t / name, w / "bible" / name)
shutil.copy(t / "canon.md", w / "bible/経緯/canon.md")
shutil.copy(t / "materials/README.md", w / "materials/README.md")
shutil.copy(t / "materials/01_根幹.md", w / "materials/01_根幹.md")
shutil.copy(t / "materials/04_秘匿.md", w / "materials/04_秘匿.md")
shutil.copy(t / "materials/00_決定台帳.md", w / "materials/00_決定台帳.md")
shutil.copy(t / "materials/06_話別補正.md", w / "materials/06_話別補正.md")
shutil.copy(t / "materials/world_card.md", w / "materials/03_世界/_雛形.md")
shutil.copy(t / "materials/entity_card.md", w / "materials/05_実体/_雛形.md")
(w / "materials/05_実体/INDEX.md").write_text("# 実体索引（毎回読む。一つ一行）\n\n状態（生死・所在）はカードの「現在」が正（この索引には書かない）。\n\n| 名前 | 一行 | 初出 | カード |\n|---|---|---|---|\n", encoding="utf-8")
(w / "materials/02_作法/style.md").write_text("# 文体（作品固有）\n\n## 口調の定義\n", encoding="utf-8")
(w / "materials/02_作法/drama.md").write_text("# 劇作（作品固有）\n", encoding="utf-8")
(w / "materials/語彙/一般語.tsv").write_text("# 語\t判定\t用法・代替\t確度\t登録\n", encoding="utf-8")
(w / "bible/経緯/consultations.md").write_text("# 相談記録\n\n書式は core/templates/consult.md\n", encoding="utf-8")
(w / "PROGRESS.md").write_text("# 進捗表\n", encoding="utf-8")
(w / "lint.json").write_text('{\n  "katakana_allow": [],\n  "limited_words": {}\n}\n', encoding="utf-8")
print(f"作成しました: {w}\n次: 原稿を {w}/source/raw/ に置き、split_log.py で分割。フェーズ0で正本（materials/）を作る。CLAUDE.md の active を切り替える。")
