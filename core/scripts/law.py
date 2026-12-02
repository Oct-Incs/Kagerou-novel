#!/usr/bin/env python3
"""推敲の法の、機械で守る部分の共通の道具（WORKFLOW §0）。

halted(work)：作品の WORK.md の `- halted:` の行を読む。**読めないときは止まっている扱い**（フェイルクローズ）。
  - `- halted: true  # 理由と解除の条件` … 停止中
  - `- halted: false # 解除 <決定台帳のID>` … 稼働中。解除の ID が決定台帳に無ければ止まっている扱い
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
    m = re.search(r"^-\s*halted\s*:\s*(\S+)(.*)$", t, flags=re.M | re.I)
    if not m:
        return "WORK.md に halted の行が無い（止まっている扱い）"
    val, rest = m.group(1).lower(), m.group(2)
    if val in ("true", "yes"):
        return rest.strip(" #") or "（理由なし）"
    if val in ("false", "no"):
        r = re.search(r"解除\s*([A-Z]+-\d+)", rest)
        if not r:
            return "halted: false に解除の決定 ID（「# 解除 U-123」の形）が無い（止まっている扱い）"
        led = Path(work) / "materials/00_決定台帳.md"
        if not led.exists() or f"| {r.group(1)} |" not in led.read_text(encoding="utf-8"):
            return f"解除の決定 ID {r.group(1)} が決定台帳に無い（止まっている扱い）"
        return None
    return f"halted の値が読めない：{val}（止まっている扱い）"


def stop_if_halted(work, what, audit=False):
    h = halted(work)
    if h is not None and not audit:
        sys.exit(f"[停止中] {what} は動かさない。理由：{h}\n"
                 f"解除は、ユーザーの明言を決定台帳に登録し、WORK.md を「- halted: false  # 解除 <ID>」にする（WORKFLOW §0）")
