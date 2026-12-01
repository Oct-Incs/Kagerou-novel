#!/usr/bin/env python3
"""その話の「読み込みパック」を作る。設計書の §0 読み込み一覧に挙げたものだけを一つにまとめる。

使い方:
  python3 core/scripts/pack.py works/<slug> epNNN [> 出力先]

設計書（plans/epNNN.md）の「## 0. 読み込み一覧」に、次の形で書く:
  - 人物：堂前影久、槇島玄蕃、津野定勝
  - 伏線：F-005、F-012、D-004
  - 時代考証：§1、§4
出力: 人物索引 → 人物カード → 台帳の該当行 → 時代考証の該当節。カードが40行を超えたら警告を出す（目安）。
"""
import re, sys
from pathlib import Path

work = Path(sys.argv[1]); ep = sys.argv[2]
plan = (work / f"plans/{ep}.md").read_text(encoding="utf-8")
m = re.search(r"^## 0\. 読み込み一覧[^\n]*\n(.*?)(?=^## )", plan, flags=re.S | re.M)
if not m:
    sys.exit(f"{ep}: 設計書に「## 0. 読み込み一覧」がない")
sec = m.group(1)
def items(label):
    mm = re.search(rf"^- {label}[：:](.*)$", sec, flags=re.M)
    return [x.strip() for x in re.split(r"[、,]", mm.group(1)) if x.strip()] if mm else []

out, warns = [], []
cast = work / "bible/cast"
out.append((cast / "INDEX.md").read_text(encoding="utf-8"))
for name in items("人物"):
    f = cast / f"{name}.md"
    if not f.exists():
        warns.append(f"人物カードなし: {name}（INDEX の一行だけで書く）"); continue
    t = f.read_text(encoding="utf-8"); out.append(t)
    if len(t.splitlines()) > 40:
        warns.append(f"カードが40行を超えた（目安）: {name}。経緯は canon.md へ移す")
ledger = (work / "bible/ledger.md").read_text(encoding="utf-8").splitlines()
ids = items("伏線")
if ids:
    out.append("# 台帳の該当行\n" + "\n".join(l for l in ledger if any(l.startswith(f"| {i} |") for i in ids)))
period = (work / "bible/period.md").read_text(encoding="utf-8")
for s in items("時代考証"):
    n = s.lstrip("§")
    mm = re.search(rf"^## {re.escape(n)}\..*?(?=^## |\Z)", period, flags=re.S | re.M)
    out.append(mm.group(0) if mm else f"（period.md に §{n} がない）")
print("\n\n---\n\n".join(out))
for w in warns:
    print(f"[WARN] {w}", file=sys.stderr)
