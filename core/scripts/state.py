#!/usr/bin/env python3
"""承認された話の「状態の変化」を、実体カードの「現在」に反映する（OI の state_delta：AI が記録し、人間が承認し、コードが反映する）。

使い方:
  python3 core/scripts/state.py works/<slug> epNNN [--apply]
      設計書 plans/epNNN.md の「## 状態の変化」の表を読み、反映の計画を表示する。--apply で書き込む

表の形（設計書の末尾。本文の承認後に、実際に書いた内容に合わせて直してから反映する）:
  ## 状態の変化
  | 実体 | 現在 |
  |---|---|
  | 影久の船 | 須崎の船大工の小屋で修繕中 |
カードの「- 現在（第N話まで）：…」の行を置き換え、古い行は「- 第N話まで：…」として一つ下に残す。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vocab import table_rows  # noqa: E402

work, ep = Path(sys.argv[1]), sys.argv[2]
apply = "--apply" in sys.argv
n = int(re.sub(r"\D", "", ep))
plan = (work / f"plans/ep{n:03d}.md").read_text(encoding="utf-8")
rows = table_rows(plan, "状態の変化")
if not rows:
    sys.exit("設計書に「## 状態の変化」の表が無い")
ent = work / "materials/05_実体"
for r in rows:
    name, now = r[0], r[1]
    f = next((p for p in (ent / "人物" / f"{name}.md", ent / "物" / f"{name}.md") if p.exists()), None)
    if not f:
        print(f"[ERROR] カードが無い：{name}（先に 05_実体 に作る）")
        continue
    t = f.read_text(encoding="utf-8")
    new = f"- 現在（第{n}話まで）：{now}"
    m = re.search(r"^- 現在（第(\d+)話まで）：(.*)$", t, flags=re.M)
    if m:
        old = f"- 第{m.group(1)}話まで：{m.group(2)}"
        t2 = t.replace(m.group(0), new + "\n" + old, 1)
    else:
        t2 = t.rstrip("\n") + "\n" + new + "\n"
    print(f"{f.relative_to(work)}：{new}")
    if apply:
        f.write_text(t2, encoding="utf-8")
print("（--apply で反映）" if not apply else "反映した")
