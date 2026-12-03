#!/usr/bin/env python3
"""承認された話の「状態の変化」を、実体カードの「現在」に反映する（OI の state_delta：AI が記録し、人間が承認し、コードが反映する）。

使い方:
  python3 core/scripts/state.py works/<slug> epNNN [--apply]
      設計書 plans/epNNN.md の「## 状態の変化」の表を読み、反映の計画を表示する。--apply で書き込む

表の形（設計書の末尾。推敲稿の承認後に、実際の推敲稿に合わせて直してから反映する）:
  ## 状態の変化
  | 実体 | 現在 | 知ったこと |
  |---|---|---|
  | 影久の船 | 須崎の船大工の小屋で修繕中 | |
  | 堂前影久 | 中村で小島に呼び止められる | 下田に豊後の大船。御所様は一度乗ったきり |
「現在」はカードの「- 現在（第N話まで）：…」の行を置き換え、古い行は「- 第N話まで：…」として一つ下に残す。
「知ったこと」はカードの「## 知っていること」の節に「- 第N話：…」として足す（誰が何を知っているか。校閲が、知らないはずのことを話していないかを照らす）。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vocab import table_rows  # noqa: E402
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from law import stop_if_halted, parse_ep, review_gate  # noqa: E402

work, ep = Path(sys.argv[1]), sys.argv[2]
apply = "--apply" in sys.argv
if apply:
    stop_if_halted(work, "state.py --apply（実体カードへの反映）")
n, _suf, _key = parse_ep(ep)
if apply:
    _g = review_gate(work, _key)
    if _g:
        sys.exit(f"[state] 監査の記録が足りない：{_g}")
plan = (work / f"plans/ep{_key}.md").read_text(encoding="utf-8")
rows = table_rows(plan, "状態の変化")
if not rows:
    sys.exit("設計書に「## 状態の変化」の表が無い")
ent = work / "materials/05_実体"
writes, errors = [], []
for r in rows:
    name, now = r[0], r[1]
    learned = r[2] if len(r) > 2 else ""
    f = next((p for p in (ent / "人物" / f"{name}.md", ent / "物" / f"{name}.md") if p.exists()), None)
    if not f:
        errors.append(f"カードが無い：{name}（先に 05_実体 に作る）")
        continue
    t = f.read_text(encoding="utf-8")
    new = f"- 現在（第{n}話まで）：{now}"
    if re.search(r"^- 現在[：:]", t, flags=re.M):
        errors.append(f"{f.relative_to(work)}：「- 現在：」の書式が違う。「- 現在（第N話まで）：」に直してから反映する")
        continue
    m = re.search(r"^- 現在（第(\d+)話まで）：(.*)$", t, flags=re.M)
    if m:
        old = f"- 第{m.group(1)}話まで：{m.group(2)}"
        t2 = t.replace(m.group(0), new + "\n" + old, 1)
    else:
        t2 = t.rstrip("\n") + "\n" + new + "\n"
    if learned:
        line = f"- 第{n}話：{learned}"
        if "## 知っていること" in t2:
            i = t2.index("## 知っていること")
            j = t2.find("\n## ", i + 1)
            j = len(t2) if j < 0 else j
            t2 = t2[:j].rstrip("\n") + "\n" + line + "\n" + ("\n" + t2[j:].lstrip("\n") if j < len(t2) else "")
        else:
            t2 = t2.rstrip("\n") + "\n\n## 知っていること（誰が何を知っているか。校閲の根拠）\n" + line + "\n"
        print(f"  知ったこと：{line}")
    print(f"{f.relative_to(work)}：{new}")
    writes.append((f, t2))
for e in errors:
    print(f"[ERROR] {e}")
if errors:
    sys.exit("誤りがあるので何も反映しない（全部直してからやり直す）")
if apply:
    for f, t2 in writes:
        f.write_text(t2, encoding="utf-8")
print("（--apply で反映）" if not apply else "反映した")
