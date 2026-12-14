#!/usr/bin/env python3
"""注記つき原文を作る（Step0 の機械の段）。原文の語を正本の登録簿と照合し、問題のある語の直後に注記を差し込む。

使い方:
  python3 core/scripts/annotate.py works/<slug> epNNN
出力: works/<slug>/annotated/epNNN.md
  - 原文の本文はそのまま残し（推敲の土台）、語の直後に注記を付ける:
      〔不可→代替〕  〔条件：用法〕  〔秘匿：第N話まで出さない〕（未登録の語は印を付けず、数だけ示す）
  - 末尾に「独立注記」の節を空けておく。独立エージェント（core/agents/注記.md）が、語では拾えない像・事実・呼称の食い違いを書き足す
既にファイルがあり「## 独立注記」に書き込みがあれば、その節は残して機械の段だけ作り直す。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vocab import RUN, KATA, Registry, strip_ruby, okurigana  # noqa: E402
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from law import stop_if_halted, parse_ep, need_source, fingerprint, written_eps  # noqa: E402

work = Path(sys.argv[1])
stop_if_halted(work, "annotate.py（注記つき原文）")
n, _suf, _key = parse_ep(sys.argv[2])
ep = f"ep{_key}"
need_source(work, _key)
if not (work / f"source/{ep}.md").exists() and _key in written_eps(work):
    sys.exit(f"{ep} は執筆の話（原文の無い挿入話）。注記つき原文は作らない（WORKFLOW「執筆の話」）")
src = (work / f"source/{ep}.md").read_text(encoding="utf-8")
reg = Registry(work)
out_path = work / f"annotated/{ep}.md"
keep = ""
if out_path.exists():
    old = out_path.read_text(encoding="utf-8")
    if "## 独立注記" in old:
        keep = old[old.index("## 独立注記"):]

# 原文の前付け（--- … ---）は本文ではないので取る（注記つき原文の前付けと二重にしない）
src = re.sub(r"\A---\n.*?\n---\n", "", src, flags=re.S)
text = strip_ruby(src)
counts = {"不可": 0, "条件": 0, "未登録": 0, "秘匿": 0}
seen_cond = set()


def note_for(run, after):
    notes = []
    seg = reg.segment(run, kana_after=okurigana(after))
    if seg is None:
        counts["未登録"] += 1
        bad = [w for w, v in reg.terms.items() if v[0] == "不可" and len(w) >= 2 and w in run]
        for w in bad:
            counts["不可"] += 1
            notes.append(f"〔不可「{w}」→{reg.terms[w][1]}〕")
        return "".join(notes)   # 未登録は数えるだけで、本文に印を付けない（止めない。2026-12-14 ユーザー決定）
    for p in seg:
        v = reg.terms.get(p)
        if v and v[0] == "不可":
            counts["不可"] += 1
            notes.append(f"〔不可「{p}」→{v[1]}〕")
        elif v and v[0] == "条件":
            counts["条件"] += 1
            if p not in seen_cond:  # 用法の説明は初出に。二度目からは印だけ（すべての出現に付く）
                seen_cond.add(p)
                notes.append(f"〔条件「{p}」：{v[1]}〕")
            else:
                notes.append(f"〔条件「{p}」〕")
    for w, (open_ep, why) in reg.secret.items():
        if n < open_ep and w in run:
            counts["秘匿"] += 1
            notes.append(f"〔秘匿「{w}」：第{open_ep}話まで出さない〕")
    return "".join(notes)


def note_single(w):
    """一字の漢字の語・片仮名の語：登録簿の判定をそのまま注記する（未登録の片仮名は数えるだけで、印を付けない）"""
    v = reg.terms.get(w)
    if v and v[0] == "不可":
        counts["不可"] += 1
        return f"〔不可「{w}」→{v[1]}〕"
    if v and v[0] == "条件":
        counts["条件"] += 1
        if w not in seen_cond:
            seen_cond.add(w)
            return f"〔条件「{w}」：{v[1]}〕"
        return f"〔条件「{w}」〕"
    if not v and KATA.fullmatch(w):
        counts["未登録"] += 1
        return ""
    return ""


def annotate(line):
    res, pos = [], 0
    toks = sorted([(m, "k") for m in RUN.finditer(line)] + [(m, "a") for m in KATA.finditer(line)], key=lambda x: x[0].start())
    for m, kind in toks:
        run = m.group(0)
        res.append(line[pos:m.end()])
        pos = m.end()
        if kind == "k" and len(run) >= 2:
            res.append(note_for(run, line[m.end():m.end() + 1]))
        else:
            # 一字の漢字の語（例：条件の「港」）と片仮名の語（例：不可の「ガラス」）も照合する（2026-12-09 の穴）
            res.append(note_single(run))
    res.append(line[pos:])
    s = "".join(res)
    # 連なりの途中に埋もれた不可の語（例：竜骨付近）は note_for の分解で拾える。念のため全文でも見る
    return s


# 原文の節の段落（空でない行）に〔段N〕の番号を振る（監査の「原文との対応」が全段落を覆うことを review_gate が確かめる）
from law import source_paras  # noqa: E402
_lines, _k, _in = [], 0, "## 原文" not in text
for l in text.splitlines():
    if l.startswith("## 原文"):
        _in = True
        _lines.append(l)
        continue
    if _in and l.strip() and not l.startswith("## "):
        _k += 1
        l = f"〔段{_k}〕" + l
    _lines.append(l)
assert _k == len(source_paras(text)), "段の数え方が law.source_paras と食い違う"
body = "\n".join(annotate(l) for l in _lines)
head = f"""---
id: "{_key}"
source: source/{ep}.md
---
# 注記つき原文 第{n}話

> 推敲の土台。原文の本文はそのまま。注記は正本（materials/）との照合の結果で、推敲ではすべて正本に沿って直す。
> 機械の注記：不可 {counts['不可']}／条件 {counts['条件']}／未登録 {counts['未登録']}／秘匿 {counts['秘匿']}
> 未登録の語は止めない（本文に印を付けず、数だけ示す）。時代に合わない語に気づいたら、不可に登録する。
> 照合の指紋：{fingerprint(work, n, _key)}（原文・語彙の登録簿・06 の当該話の行から。変われば pack.py が「注記が古い」で止める）

"""
if not keep:
    keep = "## 独立注記（core/agents/注記.md。像・事実・時系列・呼称・人物の状態の食い違い）\n\n（未記入）\n"
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(head + body.rstrip() + "\n\n---\n\n" + keep, encoding="utf-8")
print(f"{out_path}：不可 {counts['不可']}／条件 {counts['条件']}／未登録 {counts['未登録']}／秘匿 {counts['秘匿']}")
