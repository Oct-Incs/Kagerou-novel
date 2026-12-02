#!/usr/bin/env python3
"""推敲の法の、機械で守る部分の共通の道具（WORKFLOW §0）。

halted(work)：作品の WORK.md の `- halted: true` を読む。停止中は推敲の工程のスクリプトを止める。
  停止の理由と解除の条件は WORK.md の同じ行に書く。解除は、ユーザーの明言を決定台帳に登録してから行う。
stop_if_halted(work, what, audit=False)：停止中なら終了コード1で止める。audit=True（監査・検証のための読み出し）だけは通す。
"""
import re
import sys
from pathlib import Path


def halted(work):
    w = Path(work) / "WORK.md"
    if not w.exists():
        return None
    m = re.search(r"^- halted:\s*(true|yes)\b(.*)$", w.read_text(encoding="utf-8"), flags=re.M | re.I)
    return m.group(2).strip(" #") if m else None


def stop_if_halted(work, what, audit=False):
    h = halted(work)
    if h is not None and not audit:
        sys.exit(f"[停止中] {what} は動かさない。WORK.md の halted：{h or '（理由なし）'}\n"
                 f"解除はユーザーの明言を決定台帳に登録してから WORK.md の halted を false にする（WORKFLOW §0）")
