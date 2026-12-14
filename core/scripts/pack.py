#!/usr/bin/env python3
"""その話の「読み込みパック」を、コードが決めて作る（プッシュ型。OI-Novel-System docs/10 §2.5）。

使い方:
  python3 core/scripts/pack.py works/<slug> epNNN [--for plan|draft|review] [> 出力先]

何を入れるかは推敲者が選ばない。次の規則で機械的に決まる（WORKFLOW §0 原則4。経路の正はこの規則と下の定数）:
  常に      : 00 決定台帳の「未決」、core/standards の全ファイル、正本の 05_実体/INDEX・05_実体/README、
              01 根幹、02 作法（style・drama）、03 世界の全カード、04 秘匿、
              master-plan §8 の当該話の行、台帳（ledger）の未回収の全行
  話ごと    : 06 話別補正の、話の欄に当該話を含む行（「全話」の行を含む）
              master-plan §4〜§6 の表で当該話を指す行
              設計書 plans/epNNN.md の全文（§9 の承認済みの決定を含む。決定台帳の経路「設計書:N」）
  自動で    : 注記つき原文（annotated/epNNN.md）・設計書・（校閲では）推敲稿に出る
              人物・物の名を拾い、その名を持つ 05_実体 のカードを全文で入れる
  呼称表    : 入れた人物カードの「呼び名」の表を一つにまとめる（表に無い呼び方は「登録なし」）
  前の話    : recap.md の直前2話の節、直前1話の推敲稿の結び（末尾40行）
  土台      : 注記つき原文（annotated/epNNN.md）。注記の無い原文 source/ は入れない
  --for plan では master-plan の全体も入れる。設計書が未作成でもよい。
関門      : 停止中（WORK.md の halted）・routecheck の不合格・Step0 の未了（注記つき原文が無い、
              原文に今の登録簿で未登録の語がある、独立注記が未記入、独立注記に［未登録］がある）のときは出さない。
--for annotate は Step0 の独立の段（注記エージェント）専用：独立注記の関門だけを外す
              （停止・routecheck・注記つき原文の有無・未登録の関門は残る。未登録は Step0 の登録の段で 0 にしてから）。
--audit は停止中の監査・検証のための読み出し（関門を警告に変える）。稼働中は使えない。推敲の工程には使わない
              （停止中の推敲稿・設計書の変更は pre-commit フックがコミットさせない）。
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vocab import Registry, table_rows  # noqa: E402


# 経路の正（routecheck.py もこれを読む）。ここに無いものは、名で引かれる人物・物のカードを除き、推敲の経路に載らない
ALWAYS = ("05_実体/INDEX.md", "05_実体/README.md", "01_根幹.md", "04_秘匿.md", "02_作法/style.md", "02_作法/drama.md")
ALWAYS_DIRS = ("03_世界",)                      # このフォルダのカードは全部、常に入る
ALWAYS_WORK = ("bible/ledger.md#未回収", "bible/master-plan.md#8")   # 作品フォルダの記録で常に入る節
BY_EPISODE = "06_話別補正.md"                  # この表の「話」の欄に当該話を含む行が、自動で入る
PLAN_SECTIONS = ("## 4.", "## 5.", "## 6.")      # master-plan のこれらの節の表で、当該話を指す行が自動で入る


def mentions_ep(line, n):
    """行に「第N話」「第A〜B話」（範囲に N を含む）があるか"""
    for a, b in re.findall(r"第\s*(\d+)\s*(?:[〜~～\-]\s*第?\s*(\d+))?\s*話", line):
        lo, hi = int(a), int(b or a)
        if lo <= n <= hi:
            return True
    return False


def ep_rows(text, n):
    """06_話別補正.md の表から、話の欄に n を含む行を返す"""
    out = []
    for line in text.splitlines():
        if not line.startswith("| ") or line.startswith("| 話") or line.startswith("|---"):
            continue
        cell = line.split("|")[1]
        if "全話" in cell:
            out.append(line)
            continue
        nums = set()
        for a, b in re.findall(r"(\d+)\s*[〜~～\-]\s*(\d+)", cell):
            nums |= set(range(int(a), int(b) + 1))
        nums |= {int(x) for x in re.findall(r"\d+", re.sub(r"\d+\s*[〜~～\-]\s*\d+", "", cell))}
        if n in nums:
            out.append(line)
    return out
SESSION_START = ("CLAUDE.md", "core/WORKFLOW.md", "core/standards/", "WORK.md", "PROGRESS.md",
                 "materials/README.md", "materials/00_決定台帳.md", "materials/05_実体/INDEX.md")


def read(p):
    p = Path(p)
    return p.read_text(encoding="utf-8") if p.exists() else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("ep")
    ap.add_argument("--for", dest="purpose", default="draft", choices=["annotate", "plan", "draft", "review"])
    ap.add_argument("--audit", action="store_true",
                    help="監査・検証のための読み出し（停止中・Step0 未了でも出す）。推敲の工程では使わない")
    a = ap.parse_args()
    work = Path(a.work)
    m = work / "materials"
    from law import stop_if_halted, halted
    stop_if_halted(work, "pack.py（読み込みパック）", audit=a.audit)
    if a.audit and halted(work) is None:
        # --audit は停止中の監査・検証の読み出しだけ。稼働中に Step0 の関門を飛ばす道にしない
        sys.exit("[pack] --audit は停止中の監査にだけ使う。稼働中は関門（Step0）を通してから読み込む")
    # 推敲の法：決定台帳の経路検査に落ちている間は、どの工程にも進ませない（WORKFLOW §0 原則1）
    import subprocess
    rc = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "routecheck.py"), str(work)],
                        capture_output=True, text=True)
    if rc.returncode != 0:
        sys.exit("[pack] 決定台帳の経路検査（routecheck.py）に落ちている。直してから読み込む：\n" + rc.stdout)
    from law import parse_ep, need_source, written_eps, written_approved
    n, _suf, _key = parse_ep(a.ep)
    ep = f"ep{_key}"
    if not a.audit:
        need_source(work, _key)
    _written = not (work / f"source/{ep}.md").exists() and _key in written_eps(work)

    annotated = read(work / f"annotated/{ep}.md")
    plan = read(work / f"plans/{ep}.md")
    warns = []
    gate = []
    if _written:
        # 執筆の話：Step0（注記つき原文）は無い。代わりに、本文に入る前に別の承認の段（設計書 §9「### 執筆の承認」）
        if a.purpose in ("draft", "review") and not written_approved(work, _key):
            gate.append("執筆の話：設計書 §9 に「### 執筆の承認（日付）」が無い（設計書の承認とは別に、執筆に入ることのユーザーの承認が要る）")
    elif not annotated:
        gate.append(f"注記つき原文 annotated/{ep}.md が無い（Step0 の機械の段：annotate.py）")
    else:
        # 未登録は、注記を作った時の数ではなく、今の登録簿で原文をその場で照らし直して数える（登録簿の変化に追随する）
        src = read(work / f"source/{ep}.md")
        from vocab import Registry as _R
        unreg_now = len(_R(work).check(src)[0]) if src else 0
        if unreg_now > 0:
            gate.append(f"原文に、今の登録簿で未登録の語が {unreg_now} 種ある（語彙審査を経て正本へ登録し、annotate.py をやり直す）")
        from law import fingerprint
        fp = re.search(r"照合の指紋：([0-9a-f]+)", annotated)
        if not fp or fp.group(1) != fingerprint(work, n, _key):
            gate.append("注記つき原文が古い（原文・語彙の登録簿・06 の当該話の行が、注記を作った後に変わった。annotate.py をやり直す。独立注記の節は残る。独立注記も今の正本で見直す）")
        ind = annotated[annotated.index("## 独立注記"):] if "## 独立注記" in annotated else ""
        if a.purpose != "annotate":
            if not ind or re.search(r"## 独立注記[^\n]*\n+\s*（未記入）", annotated):
                gate.append("注記つき原文の「独立注記」が未記入（Step0 の独立の段：pack.py --for annotate を注記エージェントに渡す）")
            n_unreg_ind = len(re.findall(r"^- \[未登録\]", ind, flags=re.M))
            if n_unreg_ind:
                gate.append(f"独立注記に［未登録］が {n_unreg_ind} 件ある（正本へ登録して、独立注記のその行を「登録済み」に直す）")
    if gate:
        msg = "[pack] Step0 が済んでいない。推敲の工程に進まない：\n- " + "\n- ".join(gate)
        if not a.audit:
            sys.exit(msg)
        warns.append(msg)
    if a.purpose in ("draft", "review") and not plan:
        msg = f"[pack] 設計書 plans/{ep}.md が無い。設計（Step2）と承認を経ずに推敲・校閲へ進まない（M-2）"
        if not a.audit:
            sys.exit(msg)
        warns.append(msg)
    elif a.purpose != "plan" and not plan:
        warns.append(f"設計書 plans/{ep}.md が無い")
    if a.purpose in ("draft", "review") and plan:
        # 設計書の推敲の指示（§9 の承認の記録を除く）に、登録簿で不可・未登録の語が残っていれば推敲に進ませない
        lr = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "lint.py"), "--plan", "--work", str(work),
                             str(work / f"plans/{ep}.md")], capture_output=True, text=True)
        if lr.returncode != 0:
            msg = "[pack] 設計書に lint --plan の ERROR がある（古い語・不可の語を、設計書の段で直してから）：\n" + "\n".join(
                l for l in lr.stdout.splitlines() if "[ERROR]" in l)
            if not a.audit:
                sys.exit(msg)
            warns.append(msg)
    scan = annotated + ("\n" + plan if a.purpose != "annotate" else "")
    if a.purpose == "review":
        # 校閲は推敲稿に出るものすべてを照らす。推敲稿に出た人物・物のカードを漏らさない
        scan += "\n" + read(work / f"drafts/{ep}.md")

    reg = Registry(work)
    # 語 → それが属するカード
    cards = []
    for w, srcs in sorted(reg.owners.items(), key=lambda x: -len(x[0])):
        if w in scan:
            for src in srcs:
                if src.startswith("05_実体/") and src not in cards:
                    cards.append(src)
    for d in ALWAYS_DIRS:
        cards += [f"{d}/{p.name}" for p in sorted((m / d).glob("*.md")) if not p.name.startswith("_")]
    out = []
    out.append("# 読み込みパック " + ep + f"（{a.purpose}）\n\n> pack.py が機械的に組み立てた。注記の無い原文（source/）は含まない。" + ("\n> **監査用の読み出し（--audit）。推敲の工程に使わない**" if a.audit else ""))
    led = read(m / "00_決定台帳.md")
    if "## 未決" in led:
        out.append("<!-- materials/00_決定台帳.md「未決」 -->\n# 未決（ユーザーの判断待ち。決まるまで推敲で新しく使わない。かかる話では設計書で諮る）\n" + led[led.index("## 未決"):].split("\n", 1)[1])
    for sp in sorted((Path(__file__).resolve().parents[2] / "core/standards").glob("*.md")):
        out.append(f"<!-- core/standards/{sp.name} -->\n" + sp.read_text(encoding="utf-8"))
    for fixed in ALWAYS:
        t = read(m / fixed)
        if t:
            out.append(f"<!-- materials/{fixed} -->\n" + t)
    rows_ep = ep_rows(read(m / BY_EPISODE), n)
    out.append(f"<!-- materials/{BY_EPISODE}（第{n}話にかかる行） -->\n# 第{n}話にかかる話別の補正\n| 話 | 補正（原文 → 正） | 根拠 |\n|---|---|---|\n" + ("\n".join(rows_ep) if rows_ep else "（無し）"))
    people = [c for c in cards if c.startswith("05_実体/人物/")]
    things = [c for c in cards if c.startswith("05_実体/物/")]
    worlds = [c for c in cards if c.startswith("03_世界/")]
    for c in worlds + things + people:
        t = read(m / c)
        out.append(f"<!-- materials/{c} -->\n" + t)
        if c in people:
            lim = 80 if re.search(rf"(?m)^\| {re.escape(Path(c).stem)} \| 主人公", read(m / "05_実体/INDEX.md")) else 40
            # 「## 決定」の節は数えない（決定を経路の外へ出してカードを短くすることはしない）
            body_only = re.sub(r"(?ms)^## 決定.*?(?=^## |\Z)", "", t)
            if len(body_only.splitlines()) > lim:
                warns.append(f"カードが長い（目安{lim}行。05_実体/README）：{c}。経緯は bible/経緯/canon.md へ")

    # 呼称表
    rows = ["# 呼称表（呼ばれる人物のカードの「呼び名」の表から生成。表に無い呼び方は登録なし＝使う前に登録）",
            "| 呼ばれる人 | 呼ぶ人 | 場面 | 呼び名 | 確度 |", "|---|---|---|---|---|"]
    for c in people:
        for r in table_rows(read(m / c), "呼び名"):
            if len(r) >= 4:
                rows.append(f"| {Path(c).stem} | {r[0]} | {r[1]} | {r[2]} | {r[3]} |")
    out.append("\n".join(rows))

    mpt = read(work / "bible/master-plan.md")
    if a.purpose == "plan":
        out.append("<!-- bible/master-plan.md（全体。設計で編の流れを見るため） -->\n" + mpt)
    sec8 = mpt[mpt.index("## 8."):] if "## 8." in mpt else ""
    sec8 = re.split(r"(?m)^## (?!8\.)", sec8)[0]
    mp = [l for l in sec8.splitlines() if l.startswith(f"| {n} |")]
    out.append("# master-plan §8 の当該話の行\n" + ("\n".join(mp) if mp else "（行が無い）"))
    plan_rows = []
    for h in PLAN_SECTIONS:
        if h in mpt:
            sec = re.split(r"(?m)^## ", mpt[mpt.index(h) + 3:])[0]
            plan_rows += [l for l in sec.splitlines() if l.startswith("|") and mentions_ep(l, n)]
    out.append(f"# master-plan §4〜§6 で第{n}話を指す行（承認済みの追加展開・伏線・重点要素の配置）\n" + ("\n".join(plan_rows) if plan_rows else "（無し）"))
    led = read(work / "bible/ledger.md")
    if "## 未回収" in led:
        sec = led[led.index("## 未回収"):]
        sec = sec[:sec.index("## 回収済み")] if "## 回収済み" in sec else sec
        out.append("# 台帳の未回収の全行（bible/ledger.md）\n" + sec)

    recap = read(work / "bible/recap.md")
    secs = re.split(r"(?m)^(?=## 第)", recap)
    # 話の並び（枝番を含む）：原文と推敲稿のファイルから作る。ep018 → ep018b → ep019 の順
    def _k(s):
        mm = re.fullmatch(r"ep0*(\d+)([a-z]?)", s)
        return (int(mm.group(1)), mm.group(2)) if mm else None
    order = sorted({_k(q.stem) for d in ("source", "drafts") for q in (work / d).glob("ep*.md") if _k(q.stem)} | {(n, _suf)})
    pos = order.index((n, _suf))
    before = order[max(0, pos - 2):pos]
    labels = [f"{x}{s}" for x, s in before]
    prev = [s for s in secs if any(re.match(rf"## 第{re.escape(lb)}話", s) for lb in labels)]
    if prev:
        out.append("# 直前2話のダイジェスト（bible/recap.md）\n" + "".join(prev))
    pk = f"{before[-1][0]:03d}{before[-1][1]}" if before else ""
    last = read(work / f"drafts/ep{pk}.md").splitlines() if pk else []
    if last:
        out.append(f"# 直前の話（ep{pk}）の推敲稿の結び\n" + "\n".join(last[-40:]))
    if plan and a.purpose != "annotate":   # 注記の段（Step0）は設計の前。設計書を見せない
        lint_note = ("§9 以外（§1〜§8・§10）が推敲の指示で、lint --plan の ERROR 0 を通っている"
                     if a.purpose in ("draft", "review") and not any("lint --plan の ERROR" in w for w in warns)
                     else "**この設計書は lint --plan を通っていない**（設計の段で書き直す途中、または監査の読み出し）。不可の語・古い語を推敲稿へ持ち込まない")
        out.append(f"<!-- plans/{ep}.md（設計書の全文。§9 の承認済みの決定は決定台帳の経路「設計書:{n}」） -->\n"
                   "> **§9 は承認の記録（履歴）**。中身は承認されたとおり守るが、**語は後の決定と正本の登録簿が優先**する"
                   "（例：後の決定で上書きされた古い語）。後の回答で撤回・変更された項目は、後の回答に従う。"
                   + lint_note + "\n\n" + plan)
    if annotated:
        out.append(f"<!-- annotated/{ep}.md（注記つき原文） -->\n" + annotated)
    # 次の話の原文（時系列の照合用。U-211）：加筆で作った過去の出来事・状態（「一度乗った」「既に会った」など）が、
    # 後の話の原文の時系列（「真新しい船」「初めて乗る」など）と食い違わないかを、設計・推敲・校閲で照らす
    if a.purpose in ("plan", "draft", "review"):
        after = order[pos + 1:pos + 2]
        for x, sfx in after:
            nk = f"{x:03d}{sfx}"
            nt = read(work / f"annotated/ep{nk}.md") or read(work / f"source/ep{nk}.md")
            if nt:
                out.append(f"<!-- 次の話 ep{nk} の原文（時系列の照合用。U-211） -->\n"
                           "> **推敲の土台にしない。** 誰が・いつ・何を初めてしたか、物がいつ届き誰が使ったか、の時系列の照合にだけ使う。"
                           "この話の加筆で作る過去の出来事・状態が、ここに書かれた後の話の出来事と食い違うなら、加筆の方を直す"
                           "（原文の誤りで注記が直すもの〈語・呼称・年齢など〉は正としない）\n\n" + nt)

    print("\n\n---\n\n".join(out))
    print(f"[pack] 入れたカード：{', '.join(cards) or 'なし'}", file=sys.stderr)
    for w in warns:
        print(f"[WARN] {w}", file=sys.stderr)


if __name__ == "__main__":
    main()
