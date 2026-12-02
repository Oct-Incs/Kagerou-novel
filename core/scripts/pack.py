#!/usr/bin/env python3
"""その話の「読み込みパック」を、コードが決めて作る（プッシュ型。OI-Novel-System docs/10 §2.5）。

使い方:
  python3 core/scripts/pack.py works/<slug> epNNN [--for plan|draft|review] [> 出力先]

何を入れるかは書き手が選ばない。次の規則で機械的に決まる:
  常に      : 正本の索引（05_実体/INDEX）、01 根幹、02 作法（style・drama）、04 秘匿
  自動で    : 素材（materials/extract/epNNN.md）と設計書（plans/epNNN.md）の本文に出る
              正本の語・名を拾い、その語が属する 05_実体 のカード（人物・物）と 03_世界 のカードを全文で入れる
  呼称表    : 入れた人物カードの「呼び名」の表を一つにまとめる（表に無い呼び方は「登録なし」）
  台帳      : 設計書・素材に出る F-xxx / D-xxx の行
  前の話    : recap.md の直前2話の節、直前1話の本文の結び（末尾40行）
  素材      : materials/extract/epNNN.md（設計・本文で読むのはこれ。原文 source/ は入れない）
--for plan では設計書が未作成でもよい（素材だけから拾う）。
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vocab import Registry, table_rows  # noqa: E402


def read(p):
    p = Path(p)
    return p.read_text(encoding="utf-8") if p.exists() else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("ep")
    ap.add_argument("--for", dest="purpose", default="draft", choices=["plan", "draft", "review"])
    a = ap.parse_args()
    work = Path(a.work)
    m = work / "materials"
    n = int(re.sub(r"\D", "", a.ep))
    ep = f"ep{n:03d}"

    extract = read(m / f"extract/{ep}.md")
    plan = read(work / f"plans/{ep}.md")
    warns = []
    if not extract:
        warns.append(f"素材 materials/extract/{ep}.md が無い（Step0 素材化を先に行う）")
    if a.purpose != "plan" and not plan:
        warns.append(f"設計書 plans/{ep}.md が無い")
    scan = extract + "\n" + plan
    if a.purpose == "review":
        # 校閲は本文に出るものすべてを照らす。本文に出た実体・世界のカードを漏らさない
        scan += "\n" + read(work / f"drafts/{ep}.md")

    reg = Registry(work)
    # 語 → それが属するカード
    cards = []
    for w, srcs in sorted(reg.owners.items(), key=lambda x: -len(x[0])):
        if w in scan:
            for src in srcs:
                if src not in cards:
                    cards.append(src)
    # 船・海が出る話には、世界の船と海のカードを必ず入れる（物のカードが船なら）
    if any(c.startswith("05_実体/物/") for c in cards):
        for c in ("03_世界/船.md",):
            if c not in cards:
                cards.append(c)

    out = []
    out.append("# 読み込みパック " + ep + f"（{a.purpose}）\n\n> pack.py が機械的に組み立てた。原文（source/）は含まない。")
    for fixed in ("05_実体/INDEX.md", "01_根幹.md", "04_秘匿.md", "02_作法/style.md", "02_作法/drama.md"):
        t = read(m / fixed)
        if t:
            out.append(f"<!-- materials/{fixed} -->\n" + t)
    people = [c for c in cards if c.startswith("05_実体/人物/")]
    things = [c for c in cards if c.startswith("05_実体/物/")]
    worlds = [c for c in cards if c.startswith("03_世界/")]
    for c in worlds + things + people:
        t = read(m / c)
        out.append(f"<!-- materials/{c} -->\n" + t)
        if c in people and len(t.splitlines()) > 45:
            warns.append(f"カードが長い（目安40行）：{c}。経緯は bible/経緯/canon.md へ")

    # 呼称表
    rows = ["# 呼称表（呼ばれる人物のカードの「呼び名」の表から生成。表に無い呼び方は登録なし＝使う前に登録）",
            "| 呼ばれる人 | 呼ぶ人 | 場面 | 呼び名 | 確度 |", "|---|---|---|---|---|"]
    for c in people:
        for r in table_rows(read(m / c), "呼び名"):
            if len(r) >= 4:
                rows.append(f"| {Path(c).stem} | {r[0]} | {r[1]} | {r[2]} | {r[3]} |")
    out.append("\n".join(rows))

    ids = sorted(set(re.findall(r"\b[FD]-\d{3}\b", scan)))
    ledger = read(work / "bible/ledger.md").splitlines()
    if ids:
        out.append("# 台帳の該当行\n" + "\n".join(l for l in ledger if any(l.startswith(f"| {i} |") for i in ids)))

    recap = read(work / "bible/recap.md")
    secs = re.split(r"(?m)^(?=## 第)", recap)
    prev = [s for s in secs if re.match(rf"## 第({n-1}|{n-2})話", s)]
    if prev:
        out.append("# 直前2話のダイジェスト（bible/recap.md）\n" + "".join(prev))
    last = read(work / f"drafts/ep{n-1:03d}.md").splitlines()
    if last:
        out.append(f"# 直前の話（ep{n-1:03d}）の結び\n" + "\n".join(last[-40:]))
    if extract:
        out.append(f"<!-- materials/extract/{ep}.md -->\n" + extract)

    print("\n\n---\n\n".join(out))
    print(f"[pack] 入れたカード：{', '.join(cards) or 'なし'}", file=sys.stderr)
    for w in warns:
        print(f"[WARN] {w}", file=sys.stderr)


if __name__ == "__main__":
    main()
