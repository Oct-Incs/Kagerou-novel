#!/usr/bin/env python3
"""決定台帳の行を、照合句が実在する所在から組み立て直す（監査の結果を台帳に入れるときの道具）。

使い方:
  python3 core/scripts/ledger_compile.py works/<slug> 入力.md 出力.md 落ちた行.md
入力：| ID | 決定 | 出典 | 所在 | 照合句 | 経路 | … の表（監査エージェントの出力）
各行の照合句（「／」区切り）を、まず所在に挙げられたファイルで、無ければ経路に載るすべてのファイルで探し、
見つかったファイルから経路を pack.py と同じ規則で決める。経路に載るファイルで見つからない行は「落ちた行」に出す。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack import PLAN_SECTIONS, ep_rows, mentions_ep  # noqa: E402

work = Path(sys.argv[1])
rows_in = Path(sys.argv[2]).read_text(encoding="utf-8").splitlines()


def flat(s):
    return re.sub(r"\s|\*|`", "", s)


cands = {}
for p in list((work / "materials").rglob("*.md")) + list((work / "materials").rglob("*.tsv")):
    cands[str(p.relative_to(work))] = p
for rel in ("WORK.md", "PROGRESS.md", "bible/ledger.md", "bible/master-plan.md"):
    cands[rel] = work / rel
for p in [ROOT / "CLAUDE.md", ROOT / "core/WORKFLOW.md"] + list((ROOT / "core/standards").glob("*.md")) + \
        list((ROOT / "core/scripts").glob("*.py")) + list((ROOT / "core/agents").glob("*.md")) + list((ROOT / "core/templates").glob("*.md")):
    cands[str(p.relative_to(ROOT))] = p
cands.pop("materials/00_決定台帳.md", None)   # 台帳そのものは所在にしない（自己参照になる）
texts = {k: v.read_text(encoding="utf-8") for k, v in cands.items() if v.exists()}
flats = {k: flat(v) for k, v in texts.items()}


def route_of(rel, ph):
    if rel.startswith("materials/05_実体/人物/"):
        return "人物:" + Path(rel).stem
    if rel.startswith("materials/05_実体/物/"):
        return "物:" + Path(rel).stem
    if rel == "materials/06_話別補正.md":
        for line in texts[rel].splitlines():
            if flat(ph) in flat(line) and line.startswith("| "):
                m = re.findall(r"\d+", line.split("|")[1])
                if "全話" in line.split("|")[1]:
                    return "話:1"
                return f"話:{m[0]}" if m else None
        return None
    if rel.startswith("materials/語彙/"):
        return "工程:vocab"
    if rel in ("materials/README.md", "materials/00_決定台帳.md", "materials/05_実体/INDEX.md", "materials/05_実体/README.md"):
        return "開始" if rel != "materials/05_実体/README.md" else "常時"
    if rel.startswith("materials/"):
        return "常時"
    if rel in ("CLAUDE.md", "core/WORKFLOW.md", "WORK.md", "PROGRESS.md") or rel.startswith("core/standards/"):
        return "開始"
    if rel.startswith(("core/scripts/", "core/agents/", "core/templates/")):
        return "工程:" + Path(rel).stem
    if rel == "bible/ledger.md":
        t = texts[rel]
        un = t[t.index("## 未回収"):t.index("## 回収済み")] if "## 回収済み" in t else t
        return "常時" if flat(ph) in flat(un) else None
    if rel == "bible/master-plan.md":
        t = texts[rel]
        for h in PLAN_SECTIONS:
            if h in t:
                sec = re.split(r"(?m)^## ", t[t.index(h) + 3:])[0]
                for line in sec.splitlines():
                    if line.startswith("|") and flat(ph) in flat(line):
                        m = re.findall(r"第\s*(\d+)", line)
                        if m:
                            return f"計画:{m[0]}"
        if "## 8." in t and flat(ph) in flat(re.split(r"(?m)^## (?!8\.)", t[t.index("## 8."):])[0]):
            return "常時"
        return "設計"
    return None


def clean(ph):
    ph = ph.strip().strip("「」『』`").strip()
    return ph


ok, bad = [], []
for line in rows_in:
    if not re.match(r"^\| [A-Z]+-\d", line):
        continue
    c = [x.strip() for x in line.replace("\\|", "／").strip().strip("|").split("|")]
    if len(c) < 6:
        continue
    i, what, src, loc, phs = c[0], c[1], c[2], c[3], c[4]
    locs = [x.strip().strip("`").split("（")[0].split(" ")[0] for x in re.split(r"[／・]", loc) if x.strip()]
    found = []
    for raw in [x for x in phs.split("／") if x.strip()]:
        tries = [clean(raw)] + [clean(x) for x in re.split(r"[：（]", raw) if len(clean(x)) >= 6]
        hit = None
        for ph in tries:
            if len(flat(ph)) < 4:
                continue
            order = [l for l in locs if l in flats] + [k for k in flats if k not in locs]
            for rel in order:
                if flat(ph) in flats[rel]:
                    r = route_of(rel, ph)
                    if r:
                        hit = (rel, ph, r)
                        break
            if hit:
                break
        if hit:
            found.append(hit)
    if not found:
        bad.append(line)
        continue
    rel = max({f[0] for f in found}, key=lambda r: sum(1 for f in found if f[0] == r))
    sel = [f for f in found if f[0] == rel]
    route = sel[0][2]
    if route.startswith("話:"):
        sel = [f for f in sel if f[2] == route]
    ok.append(f"| {i} | {what} | {src} | {rel} | {'／'.join(f[1].replace('|', '／') for f in sel)} | {route} |")
Path(sys.argv[3]).write_text("\n".join(ok) + "\n", encoding="utf-8")
Path(sys.argv[4]).write_text("\n".join(bad) + "\n", encoding="utf-8")
print(f"組み立てた行 {len(ok)}／経路に載る所在で照合句が見つからない行 {len(bad)}")
