#!/usr/bin/env python3
"""推敲の法の、機械で守る部分の共通の道具（WORKFLOW §0）。

halted(work)：作品の WORK.md の `- halted:` の行を読む。**読めないときは止まっている扱い**（フェイルクローズ）。
  - `- halted: true  # 理由と解除の条件` … 停止中
  - `- halted: false # 解除 <決定台帳のID>` … 稼働中。解除の ID は、決定台帳の「決定」の表の、「〔停止の解除〕」の印とユーザーの日付を持つ行に限る
  - halted の行が二つ以上あるときも止まっている扱い
stop_if_halted(work, what, audit=False)：停止中なら終了コード1で止める。audit=True（監査・検証の読み出し）だけは通す。
"""
import re
import sys
from pathlib import Path


def halted(work):
    w = Path(work) / "WORK.md"
    if not w.exists():
        return "WORK.md が無い"
    t = w.read_text(encoding="utf-8")
    ms = list(re.finditer(r"^-\s*halted\s*:\s*(\S+)(.*)$", t, flags=re.M | re.I))
    if not ms:
        return "WORK.md に halted の行が無い（止まっている扱い）"
    if len(ms) > 1:
        return "WORK.md に halted の行が二つ以上ある（止まっている扱い）"
    m = ms[0]
    val, rest = m.group(1).lower(), m.group(2)
    if val in ("true", "yes"):
        return rest.strip(" #") or "（理由なし）"
    if val in ("false", "no"):
        r = re.search(r"解除\s*([A-Z]+-\d+)", rest)
        if not r:
            return "halted: false に解除の決定 ID（「# 解除 U-123」の形）が無い（止まっている扱い）"
        led = Path(work) / "materials/00_決定台帳.md"
        lt = led.read_text(encoding="utf-8") if led.exists() else ""
        dec = lt[lt.index("## 決定"):lt.index("## 未決")] if "## 決定" in lt and "## 未決" in lt else ""
        row = next((l for l in dec.splitlines() if l.startswith(f"| {r.group(1)} |")), None)
        if not row or "〔停止の解除〕" not in row or not re.search(r"20\d\d-\d\d-\d\d", row):
            return (f"解除の決定 ID {r.group(1)} が、決定台帳の「決定」の表に「〔停止の解除〕」の印と日付つきで無い"
                    "（ユーザーの明言を登録した行だけが停止を解く。止まっている扱い）")
        return None
    return f"halted の値が読めない：{val}（止まっている扱い）"


def stop_if_halted(work, what, audit=False):
    h = halted(work)
    if h is not None and not audit:
        sys.exit(f"[停止中] {what} は動かさない。理由：{h}\n"
                 f"解除は、ユーザーの明言を決定台帳に登録し、WORK.md を「- halted: false  # 解除 <ID>」にする（WORKFLOW §0）")


def parse_ep(s):
    """話の ID を読む：「ep018b」「018b」「18b」「ep010」→ (番号, 枝, ファイル名の鍵 "018b")。
    枝番（十八話の重複本 ep018b、挿入話 ep071a など）を整数に丸めて別の話に化けさせない"""
    m = re.fullmatch(r"(?:ep)?0*(\d+)([a-z]?)", str(s).strip())
    if not m:
        sys.exit(f"話の ID が読めない：{s}（例：ep010、ep018b、ep071a）")
    n, suf = int(m.group(1)), m.group(2)
    return n, suf, f"{n:03d}{suf}"


def need_source(work, key):
    """原文が無い話（挿入話など）は、加筆を伴う推敲の工程に乗らない（決定台帳 P-012 が決まるまで）"""
    if not (Path(work) / f"source/ep{key}.md").exists():
        sys.exit(f"原文 source/ep{key}.md が無い。原文の無い話（挿入話など）の工程は未決（決定台帳 P-012）。"
                 "ユーザーの決定を登録するまで、この話の推敲に入らない")


def fingerprint(work, n, key):
    """注記つき原文の鮮度の指紋：機械の注記の材料（原文・語彙の登録簿の全ファイル・06 の当該話の行）から作る。
    annotate.py が見出しに書き、pack.py が今の材料で作り直して比べる（登録簿・06・原文が変われば、注記は古い）"""
    import hashlib
    work = Path(work)
    m = work / "materials"
    files = [work / f"source/ep{key}.md", m / "04_秘匿.md"]
    files += sorted((m / "語彙").glob("*")) + sorted((m / "03_世界").glob("*.md")) + sorted((m / "05_実体").rglob("*.md"))
    h = hashlib.sha1()
    for f in files:
        if f.is_file():
            h.update(str(f.relative_to(work)).encode() + b"\0" + f.read_bytes())
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from pack import ep_rows
    t06 = (m / "06_話別補正.md").read_text(encoding="utf-8") if (m / "06_話別補正.md").exists() else ""
    h.update("\n".join(ep_rows(t06, n)).encode())
    return h.hexdigest()[:16]
