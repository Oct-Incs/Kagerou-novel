#!/usr/bin/env python3
"""推敲の法の、機械で守る部分の共通の道具（WORKFLOW §0）。

halted(work)：作品の WORK.md の `- halted:` の行を読む。**読めないときは止まっている扱い**（フェイルクローズ）。
  - `- halted: true  # 理由と解除の条件` … 停止中
  - `- halted: false # 解除 HL-NNN` … 稼働中。解除の ID は解除専用の HL- の番号で、決定台帳の「決定」の表の、「〔停止の解除〕」の印を持ち、
    出典の欄に「ユーザー」と今日以前の日付がある行に限る（ほかの決定の番号では解けない）。解除のコミットは WORK.md と決定台帳だけを
    含む単独のコミットに限る（pre-commit フック）。**機械が確かめられるのは形だけ**で、その行がユーザーの明言の記録であることは
    確かめられない。推敲者が自分で解除の行を書くことは WORKFLOW §0 原則7（命じられた作業だけ）・CLAUDE.md の停止の節で禁じる
  - halted の行が二つ以上あるときも止まっている扱い
stop_if_halted(work, what, audit=False)：停止中なら終了コード1で止める。audit=True（監査・検証の読み出し）だけは通す。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _git_head(path):
    """path のコミット済み（HEAD）の版の中身。git の外・未コミットなら None"""
    import subprocess
    path = Path(path).resolve()
    top = subprocess.run(["git", "-C", str(path.parent if not path.is_dir() else path), "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    if top.returncode != 0:
        return None
    rel = path.relative_to(Path(top.stdout.strip()).resolve()).as_posix()
    r = subprocess.run(["git", "-C", top.stdout.strip(), "show", f"HEAD:{rel}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def halted(work):
    """作業ツリーの版と、コミット済み（HEAD）の版の両方で判定し、どちらかが停止なら停止（K-2：解除はコミットして初めて効く）"""
    w = Path(work) / "WORK.md"
    if not w.exists():
        return "WORK.md が無い"
    h = _halted_from(w.read_text(encoding="utf-8"), (Path(work) / "materials/00_決定台帳.md"))
    if h is not None:
        return h
    hw = _git_head(w)
    if hw is not None:
        hl = _git_head(Path(work) / "materials/00_決定台帳.md")
        h2 = _halted_from(hw, None, hl or "")
        if h2 is not None:
            return "コミット済みの WORK.md・決定台帳では停止中（解除は単独のコミットで初めて効く）：" + h2
    return None


def _halted_from(t, led_path, led_text=None):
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
        r = re.search(r"解除\s*(HL-\d+)\b", rest)
        if not r:
            return "halted: false に解除専用の決定 ID（「# 解除 HL-001」の形）が無い（止まっている扱い）"
        lt = led_text if led_text is not None else (led_path.read_text(encoding="utf-8") if led_path and led_path.exists() else "")
        dec = lt[lt.index("## 決定"):lt.index("## 未決")] if "## 決定" in lt and "## 未決" in lt else ""
        row = next((l for l in dec.splitlines() if l.startswith(f"| {r.group(1)} |")), None)
        src = row.split(" | ")[2] if row and row.count(" | ") >= 3 else ""
        import datetime
        _ds = re.findall(r"20\d\d-\d\d-\d\d", src)
        _future = any(d > datetime.date.today().isoformat() for d in _ds)
        if not row or "〔停止の解除〕" not in row or not _ds or _future or "ユーザー" not in src or re.search(r"推敲者|ユーザーではない|代理|推測", src):
            return (f"解除の決定 ID {r.group(1)} が、決定台帳の「決定」の表に「〔停止の解除〕」の印と、出典の欄の「ユーザー」と日付つきで無い"
                    "（ユーザーの明言を登録した行だけが停止を解く。止まっている扱い）")
        return None
    return f"halted の値が読めない：{val}（止まっている扱い）"


def phase0(work):
    """フェーズ0（正本の構築）か：WORK.md に「- phase0: true」の行があり、推敲稿が一つも無い間だけ真。
    推敲を始めた作品で phase0 の一行を足しても通さない（vocab.py --merge・split_log.py が共通に使う）"""
    w = Path(work) / "WORK.md"
    pat = r"(?m)^-\s*phase0\s*:\s*true\b"
    if not w.exists() or not re.search(pat, w.read_text(encoding="utf-8")):
        return False
    if any((Path(work) / "drafts").glob("ep*.md")):
        return False
    # コミット済み（HEAD）の版でもフェーズ0であること：作業ツリーだけで phase0 の行を足し、推敲稿をよけても通さない（第8監査 I-1）
    hw = _git_head(w)
    if hw is not None:
        if not re.search(pat, hw):
            return False
        import subprocess
        d = (Path(work) / "drafts").resolve()
        top = subprocess.run(["git", "-C", str(Path(work).resolve()), "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
        rel = d.relative_to(Path(top).resolve()).as_posix()
        ls = subprocess.run(["git", "-C", top, "ls-tree", "--name-only", "HEAD", rel + "/"], capture_output=True, text=True).stdout
        if re.search(r"/ep[^/]*\.md$", ls, re.M):
            return False
    return True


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


def written_eps(work):
    """執筆として扱う話（原文の無い挿入話）。作品の正本 01_根幹 の一行「- 執筆として扱う挿入話：ep…」だけから読む"""
    p = Path(work) / "materials/01_根幹.md"
    t = p.read_text(encoding="utf-8") if p.exists() else ""
    m = re.search(r"(?m)^- 執筆として扱う挿入話：(.*)$", t)
    return set(re.findall(r"ep(\d{3}[a-z]?)", m.group(1))) if m else set()


def need_source(work, key):
    """原文が無い話は、加筆を伴う推敲の工程に乗らない。例外は 01_根幹 が「執筆として扱う挿入話」に挙げた話だけ
    （執筆の工程：注記つき原文を作らず、設計書の承認に加えて「執筆の承認」の段を通る。WORKFLOW「執筆の話」）"""
    if (Path(work) / f"source/ep{key}.md").exists():
        return
    if key in written_eps(work):
        return
    sys.exit(f"原文 source/ep{key}.md が無い。原文の無い話は、作品の 01_根幹 の「執筆として扱う挿入話」に"
             "ユーザーの決定で挙げられたものだけが、執筆の工程に乗る。挙げられていないので、この話に入らない")


def written_approved(work, key):
    """執筆の話の別の承認の段：設計書 §9 に「### 執筆の承認（日付…）」の見出しがあること"""
    pl = Path(work) / f"plans/ep{key}.md"
    return pl.exists() and re.search(r"(?m)^### 執筆の承認（20\d\d-\d\d-\d\d", pl.read_text(encoding="utf-8")) is not None


def retention_rule(work):
    """原文の言葉の残存率の目安（作品の WORK.md）：- retention_min: 0.5 ／ - retention_exempt: 001-010（例外の話）"""
    p = Path(work) / "WORK.md"
    t = p.read_text(encoding="utf-8") if p.exists() else ""
    m = re.search(r"(?m)^-\s*retention_min:\s*([0-9.]+)", t)
    mn = float(m.group(1)) if m else None
    ex = set()
    e = re.search(r"(?m)^-\s*retention_exempt:\s*([^#\n]*)", t)
    if e:
        for a, b in re.findall(r"(\d{3})(?:\s*-\s*(\d{3}))?", e.group(1)):
            ex |= {f"{i:03d}" for i in range(int(a), int(b or a) + 1)}
    return mn, ex


def retention(work, key):
    """原文の言葉の残存率（原文の8字の連なりのうち、推敲稿にそのまま残るものの割合）。原文か推敲稿が無ければ None"""
    sp, dp = Path(work) / f"source/ep{key}.md", Path(work) / f"drafts/ep{key}.md"
    if not sp.exists() or not dp.exists():
        return None
    def _flat(x):
        x = re.sub(r"\A---\n.*?\n---\n", "", x, flags=re.S)
        x = re.sub(r"[｜|]([^《|｜]+)《[^》]*》", r"\1", x)
        return re.sub(r"[\s#]", "", x)
    st = sp.read_text(encoding="utf-8")
    st = st.split("## 原文", 1)[1] if "## 原文" in st else st
    s, d = _flat(st), _flat(dp.read_text(encoding="utf-8"))
    grams = [s[i:i + 8] for i in range(len(s) - 7)]
    if not grams:
        return None
    dset = {d[i:i + 8] for i in range(len(d) - 7)}
    return sum(1 for g in grams if g in dset) / len(grams)


def fingerprint(work, n, key):
    """注記つき原文の鮮度の指紋：機械の注記の材料（原文・語彙の登録簿の全ファイル・06 の当該話の行）から作る。
    annotate.py が見出しに書き、pack.py が今の材料で作り直して比べる（登録簿・06・原文が変われば、注記は古い）"""
    import hashlib
    work = Path(work)
    m = work / "materials"
    # 00 決定台帳を除く正本の全部（01 根幹・02 作法も独立注記の材料）と、照合の道具 vocab.py・annotate.py
    files = [work / f"source/ep{key}.md"] + sorted(p for p in m.rglob("*") if p.name != "00_決定台帳.md")
    files += [Path(__file__).resolve().parent / "vocab.py", Path(__file__).resolve().parent / "annotate.py",
              Path(__file__).resolve().parents[1] / "agents/注記.md"]
    h = hashlib.sha1()
    for f in files:
        if f.is_file():
            h.update(f.name.encode() + b"\0" + f.read_bytes())
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from pack import ep_rows
    t06 = (m / "06_話別補正.md").read_text(encoding="utf-8") if (m / "06_話別補正.md").exists() else ""
    h.update("\n".join(ep_rows(t06, n)).encode())
    return h.hexdigest()[:16]


def source_paras(text):
    """原文の「## 原文」の節の段落（空でない行）の一覧。annotate.py が〔段N〕の番号を振り、review_gate が覆いを確かめる"""
    if "## 原文" in text:
        text = text.split("## 原文", 1)[1].split("\n", 1)[1] if "\n" in text.split("## 原文", 1)[1] else ""
    return [l for l in text.splitlines() if l.strip()]




def _basis_ok(b, refs):
    """根拠が実在のものを指すか：設計書の節 §N（設計書に「## N.」がある）、ID（決定台帳・06・相談記録にある）、
    注記〔…〕（その言葉が注記つき原文の注記にある）。段の番号や語だけは根拠にならない（第8監査 I-2）"""
    for s in re.findall(r"§\s*(\d+)", b):
        if s in refs["secs"]:
            return True
    for x in re.findall(r"(?<![A-Za-z])([A-Z]{1,3}-\d+)", b):
        if x in refs["ids"]:
            return True
    for q in re.findall(r"注記\s*[〔「]([^〕」]{4,})[〕」]", b):
        if re.sub(r"\s", "", q) in refs["ann"]:
            return True
    return False


def file_sha(f):
    import hashlib
    f = Path(f)
    return hashlib.sha1(f.read_bytes()).hexdigest()[:12] if f.exists() else "none"


def review_gate(work, key):
    """承認の後の工程（state.py --apply・notion_publish.py）に入る前の関門。
    1. 推敲稿が lint で ERROR 0（不可・未登録・開示前の秘匿の語が無い）
    2. 監査の記録 reviews/epNNN.md が result: pass で、「## 1-3. 原文との対応」の表が、原文の全段落（〔段N〕）を
       一つ残らず覆う（推敲が執筆になっていないことの記録。表の各行の扱いと、削った・加筆したの根拠）"""
    import subprocess
    work = Path(work)
    d = work / f"drafts/ep{key}.md"
    if not d.exists():
        return f"推敲稿 drafts/ep{key}.md が無い"
    # 掲載済みの話の確定した修正は、修正の記録（reviews/epNNN.fix.md）が今の推敲稿に結びついていれば、その関門で見る
    _fx = work / f"reviews/ep{key}.fix.md"
    if _fx.exists() and re.search(rf"(?m)^draft_sha1:\s*{file_sha(d)}\b", _fx.read_text(encoding="utf-8")):
        return fix_gate(work, key)
    lr = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "lint.py"), str(d), "--work", str(work)],
                        capture_output=True, text=True)
    if lr.returncode != 0:
        return f"推敲稿の lint に ERROR がある（不可・未登録・秘匿の語。直してから）"
    p = work / f"reviews/ep{key}.md"
    if not p.exists():
        return f"監査の記録 reviews/ep{key}.md が無い"
    t = p.read_text(encoding="utf-8")
    fm = re.match(r"\A---\n(.*?)\n---\n", t, flags=re.S)
    if not fm or not re.search(r"(?m)^result:\s*pass\b", fm.group(1)):
        return f"reviews/ep{key}.md の前付けの result が pass でない"
    # review_mode が plan の作品では、設計書がユーザーの承認を経ていること（設計書に「ユーザーの回答」の見出し）
    wk = (work / "WORK.md").read_text(encoding="utf-8") if (work / "WORK.md").exists() else ""
    if re.search(r"(?m)^-\s*review_mode:\s*plan\b", wk):
        pl = work / f"plans/ep{key}.md"
        if not pl.exists() or not re.search(r"(?m)^#+[^\n]*ユーザーの回答", pl.read_text(encoding="utf-8")):
            return f"設計書 plans/ep{key}.md にユーザーの承認（「ユーザーの回答」の見出し）が無い（review_mode: plan）"
    # 監査の記録は、監査した推敲稿・設計書の版に結びつく（監査の後に書き換えたら監査をやり直す）
    for k, f in (("draft_sha1", d), ("plan_sha1", work / f"plans/ep{key}.md")):
        want = file_sha(f)
        got = re.search(rf"(?m)^{k}:\s*([0-9a-f]+)", fm.group(1))
        if not got or got.group(1) != want:
            return (f"reviews/ep{key}.md の前付けの {k} が、今の {f.name} と一致しない（{got.group(1) if got else '無し'}→{want}）。"
                    "監査した版の後に書き換えたなら、校閲と監査をやり直す（`python3 core/scripts/law.py sha <作品> epNNN` で値を出す）")
    # §1（lint の出力）と §1-2（独立校閲の出力）が空でないこと
    s1 = re.search(r"(?ms)^## 1\. .*?```\n(.*?)```", t)
    if not s1 or len(s1.group(1).strip()) < 20 or "そのまま貼る" in s1.group(1):
        return f"reviews/ep{key}.md の「## 1.」に lint の出力が貼られていない"
    s12 = re.search(r"(?ms)^## 1-2\. [^\n]*\n(.*?)(?=^## )", t)
    if not s12 or len(re.sub(r"\s", "", s12.group(1))) < 200 or "出力をそのまま貼る" in s12.group(1):
        return f"reviews/ep{key}.md の「## 1-2.」に独立校閲の出力が無い（core/agents/校閲.md の出力を貼る）"
    # §1 は、今の推敲稿で lint を実行した出力の判定の行（「- [」で始まる行）を、すべて含むこと（第8監査 I-2）
    _fresh = [x.strip() for x in lr.stdout.splitlines() if x.strip().startswith("- [")]
    _miss = [x for x in _fresh if x not in s1.group(1)]
    if _miss:
        return f"reviews/ep{key}.md の「## 1.」が、今の推敲稿の lint の出力と一致しない（無い行：{_miss[0][:50]}）"
    # 根拠の照合に使う実在の参照：設計書の節・決定台帳と 06 と相談記録の ID・注記つき原文の注記
    _plan_t = (work / f"plans/ep{key}.md").read_text(encoding="utf-8") if (work / f"plans/ep{key}.md").exists() else ""
    _ids_t = "".join((work / q).read_text(encoding="utf-8") for q in ("materials/00_決定台帳.md", "materials/06_話別補正.md", "bible/経緯/consultations.md") if (work / q).exists())
    _ann_t = (work / f"annotated/ep{key}.md").read_text(encoding="utf-8") if (work / f"annotated/ep{key}.md").exists() else ""
    refs = {"secs": set(re.findall(r"(?m)^##\s*(\d+)\.", _plan_t)), "ids": set(re.findall(r"(?<![A-Za-z])([A-Z]{1,3}-\d+)", _ids_t)),
            "ann": re.sub(r"\s", "", _ann_t.split("## 原文", 1)[0] + "".join(re.findall(r"〔[^〕]*〕", _ann_t)))}
    mh = re.search(r"(?m)^## 1-3\. 原文との対応.*$", t)
    if not mh:
        return f"reviews/ep{key}.md に見出し「## 1-3. 原文との対応」が無い（core/templates/review.md）"
    sec = re.split(r"(?m)^## ", t[mh.end():])[0]
    _tl = [l for l in sec.splitlines() if l.startswith("|")]
    # 表の見出しの行（区切りの行 |---| の直前の行）だけを除く（「原文の場面」の語を含む本当の行を飛ばさない。M-4）
    _hdr = {_tl[k - 1] for k in range(1, len(_tl)) if _tl[k].startswith("|---")}
    rows = [l for l in _tl if not l.startswith("|---") and l not in _hdr]
    src = work / f"source/ep{key}.md"
    if not src.exists():
        # 執筆の話（原文の無い挿入話）：原文との対応の代わりに、別の承認の段を経ていること（P-012 の決定の型）
        if key not in written_eps(work):
            return f"原文 source/ep{key}.md が無く、01_根幹 の「執筆として扱う挿入話」にも無い"
        if not written_approved(work, key):
            return f"執筆の話 ep{key}：設計書 §9 に「### 執筆の承認（日付）」が無い（執筆の話は別の承認の段を通る）"
        return None
    # 原文の言葉の残存率の目安（WORK.md の retention_min）。下回るなら、ユーザーが承認した例外の記録が要る
    _mn, _ex = retention_rule(work)
    _r = retention(work, key)
    if _mn is not None and _r is not None and _r < _mn and key not in _ex:
        if not re.search(r"(?m)^### 残存率の例外の承認（20\d\d-\d\d-\d\d", _plan_t):
            return (f"原文の言葉の残存率 {_r:.0%} が目安 {_mn:.0%} を下回る。推敲の主な役割は誤りを直すことと加筆（執筆ではない）。"
                    "原文を残して直すか、例外ならユーザーの承認を設計書 §9 の「### 残存率の例外の承認（日付）」に記録する")
    paras = source_paras(src.read_text(encoding="utf-8")) if src.exists() else []
    n_para = len(paras)
    draft_flat = re.sub(r"\s", "", re.sub(r"\A---\n.*?\n---\n", "", d.read_text(encoding="utf-8"), flags=re.S))
    covered = set()
    for l in rows:
        c = [x.strip() for x in l.strip("|").split("|")]
        if len(c) < 4 or c[2] not in ("残した", "直した", "削った", "加筆した"):
            return f"「原文との対応」の行の扱いが読めない：{l[:60]}"
        if c[2] in ("直した", "削った", "加筆した") and not _basis_ok(c[3], refs):
            return (f"「原文との対応」で、{c[2]}の根拠が、実在するものを指していない：{l[:60]}"
                    "（設計書に実在する節 §N、決定台帳・06・相談記録に実在する ID〔U-123・K-14・C-001 など〕、"
                    "注記つき原文に実在する注記の言葉〔注記〔…〕〕のどれかを書く。段の番号や「注記」の語だけは根拠にならない）")
        if c[2] == "加筆した" and not re.search(r"段\d", c[0]):
            continue   # 原文に無い加筆の場面は、段の番号なしでよい（根拠は必須）
        segs = re.findall(r"段\s*(\d+)(?:\s*[〜~～\-]\s*(?:段)?\s*(\d+))?", c[0])
        if not segs:
            return f"「原文との対応」の原文の場面に〔段N〕の番号が無い：{l[:60]}（注記つき原文の段の番号で書く）"
        rng = set()
        for a, b in segs:
            if int(a) < 1 or int(b or a) < int(a):
                return f"「原文との対応」の段の番号が不正（段0・逆向きの範囲）：{l[:60]}"
            rng |= set(range(int(a), int(b or a) + 1))
        if rng and max(rng) > n_para:
            return f"「原文との対応」の段の番号が原文の段の数（{n_para}）を超える：{l[:60]}"
        if c[2] == "残した":
            # 「残した」と書いた段は、推敲稿にその段の言葉（8字の連なり）が一つ以上ある（定義の確かめ。目安の数字は作品の決定台帳）
            for k in sorted(rng):
                pf = re.sub(r"\s", "", re.sub(r"[〔（(][^〕）)]*[〕）)]", "", paras[k - 1]))
                if len(pf) >= 8 and not any(pf[j:j + 8] in draft_flat for j in range(len(pf) - 7)):
                    return f"「原文との対応」で段{k}を「残した」とするが、推敲稿にその段の言葉が無い"
                if 0 < len(pf) < 8 and pf not in draft_flat:
                    return f"「原文との対応」で段{k}（短い段）を「残した」とするが、推敲稿にその段がそのまま無い"
        covered |= rng
    if n_para and not any(re.search(r"\|\s*残した\s*\|", l) for l in rows):
        return "「原文との対応」に「残した」段が一つも無い（原文を残さない稿は推敲でなく執筆。どれだけ残すかの目安は未決の決定）"
    missing = sorted(set(range(1, n_para + 1)) - covered)
    if missing:
        shown = "・".join(str(x) for x in missing[:15]) + ("…" if len(missing) > 15 else "")
        return f"「原文との対応」が原文の段落を覆っていない（原文 {n_para} 段のうち、段 {shown} が無い）"
    return None



def _paras(text):
    """修正の照合の段落：前付けと見出しを除いた空でない行（notion_diff と同じ単位）"""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    return [x.strip() for x in text.split("\n") if x.strip() and not x.lstrip().startswith("#")]


def fix_changes(work, key, base):
    """掲載した版（base のコミット）から今の推敲稿までに変わった段落：[(段の番号, 前, 後)]。段の数が変われば None"""
    import subprocess, difflib
    rel = (Path(work) / f"drafts/ep{key}.md").resolve().relative_to(ROOT)
    old = subprocess.run(["git", "-C", str(ROOT), "show", f"{base}:{rel}"], capture_output=True, text=True)
    if old.returncode != 0:
        return None
    a, b = _paras(old.stdout), _paras((Path(work) / f"drafts/ep{key}.md").read_text(encoding="utf-8"))
    if len(a) != len(b):
        return None
    return [(i + 1, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]


def fix_gate(work, key):
    """承認・掲載済みの話の「確定した修正」の軽い関門（2026-12-09 ユーザー決定。WORKFLOW「掲載済みの話の確定した修正」）。
    記録は reviews/epNNN.fix.md。語・呼称の置き換えに限り、変わった段落の全部に決定台帳の根拠と独立校閲がつくこと。
    段落の増減・大きな書き換え（場面の書き直し）は通さない（通常の再推敲と監査の記録へ）"""
    import subprocess, difflib
    work = Path(work)
    d = work / f"drafts/ep{key}.md"
    p = work / f"reviews/ep{key}.fix.md"
    t = p.read_text(encoding="utf-8")
    fm = re.match(r"\A---\n(.*?)\n---\n", t, flags=re.S)
    if not fm or not re.search(r"(?m)^result:\s*pass\b", fm.group(1)):
        return f"reviews/ep{key}.fix.md の前付けの result が pass でない"
    prog = (work / "PROGRESS.md").read_text(encoding="utf-8") if (work / "PROGRESS.md").exists() else ""
    if not re.search(rf"(?m)^\| {key} \|.*notion\.com/p/[0-9a-f]{{32}}", prog):
        return f"ep{key} は掲載済みでない（PROGRESS.md に Notion の URL が無い）。修正の関門は掲載済みの話だけ"
    got = re.search(r"(?m)^draft_sha1:\s*([0-9a-f]+)", fm.group(1))
    if not got or got.group(1) != file_sha(d):
        return f"reviews/ep{key}.fix.md の draft_sha1 が今の推敲稿と一致しない（校閲の後に書き換えたなら、やり直す）"
    base = re.search(r"(?m)^base_commit:\s*([0-9a-f]{7,40})", fm.group(1))
    if not base:
        return f"reviews/ep{key}.fix.md に base_commit（Notion に載っている版の推敲稿のコミット）が無い"
    anc = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", base.group(1), "HEAD"])
    if anc.returncode != 0:
        return f"base_commit {base.group(1)} が今の履歴の祖先でない"
    ch = fix_changes(work, key, base.group(1))
    if ch is None:
        return "掲載した版と段落の数が違う（段落の追加・削除は語の修正ではない。通常の再推敲と監査の記録へ）"
    if not ch:
        return "掲載した版から変わった段落が無い"
    for n, x, y in ch:
        _sm = difflib.SequenceMatcher(None, x, y)
        _moved = sum(max(i2 - i1, j2 - j1) for op, i1, i2, j1, j2 in _sm.get_opcodes() if op != "equal")
        # 割合が7割を下回っても、変わった字数が15字以下なら語の置き換えとして通す（短い段落の一語の置き換え。
        # 2026-12-09 ユーザー決定。作品の決定台帳に登録）
        if _sm.ratio() < 0.7 and _moved > 15:
            return f"段{n} の変化が大きい（場面の書き直しは、案を示してユーザーの承認を得てから通常の再推敲へ）：{y[:40]}"
    lr = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "lint.py"), str(d), "--work", str(work)],
                        capture_output=True, text=True)
    if lr.returncode != 0:
        return "推敲稿の lint に ERROR がある"
    s1 = re.search(r"(?ms)^## 1\. .*?```\n(.*?)```", t)
    fresh = [x.strip() for x in lr.stdout.splitlines() if x.strip().startswith("- [")]
    if not s1 or any(x not in s1.group(1) for x in fresh):
        return f"reviews/ep{key}.fix.md の「## 1.」が今の lint の出力と一致しない"
    ids_t = "".join((work / q).read_text(encoding="utf-8") for q in ("materials/00_決定台帳.md", "materials/06_話別補正.md") if (work / q).exists())
    ids = set(re.findall(r"(?<![A-Za-z])([A-Z]{1,3}-\d+)", ids_t))
    s2 = re.search(r"(?ms)^## 2\. [^\n]*\n(.*?)(?=^## )", t)
    listed = {}
    for l in (s2.group(1).splitlines() if s2 else []):
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        m = re.match(r"段(\d+)$", c[0]) if c and l.startswith("|") else None
        if m:
            listed[int(m.group(1))] = c[-1]
    for n, x, y in ch:
        if n not in listed:
            return f"reviews/ep{key}.fix.md の「## 2.」に、変わった段{n} の行が無い：{y[:40]}"
        if not (set(re.findall(r"(?<![A-Za-z])([A-Z]{1,3}-\d+)", listed[n])) & ids):
            return f"段{n} の根拠に、決定台帳・06 に実在する ID が無い"
    extra = set(listed) - {n for n, _, _ in ch}
    if extra:
        return f"「## 2.」に、変わっていない段がある（段{min(extra)}）"
    s3 = re.search(r"(?ms)^## 3\. [^\n]*\n(.*)", t)
    if not s3 or len(re.sub(r"\s", "", s3.group(1))) < 200 or not re.search(r"判定：PASS", s3.group(1)):
        return f"reviews/ep{key}.fix.md の「## 3.」に独立校閲の出力（判定：PASS、200字以上）が無い"
    return None

if __name__ == "__main__":
    # python3 core/scripts/law.py sha <作品> epNNN：監査の記録の前付けに書く draft_sha1・plan_sha1 を出す
    if len(sys.argv) == 4 and sys.argv[1] == "sha":
        _n, _s, _k = parse_ep(sys.argv[3])
        print(f"draft_sha1: {file_sha(Path(sys.argv[2]) / f'drafts/ep{_k}.md')}")
        print(f"plan_sha1: {file_sha(Path(sys.argv[2]) / f'plans/ep{_k}.md')}")
    elif len(sys.argv) == 5 and sys.argv[1] == "fixdiff":
        # python3 core/scripts/law.py fixdiff <作品> epNNN <base_commit>：修正の記録の「## 2.」に書く、変わった段落
        _n, _s, _k = parse_ep(sys.argv[3])
        _ch = fix_changes(Path(sys.argv[2]), _k, sys.argv[4])
        if _ch is None:
            sys.exit("段落の数が違うか、base_commit に推敲稿が無い")
        for _i, _x, _y in _ch:
            print(f"段{_i}\t{_x}\t{_y}")
    else:
        sys.exit("使い方：python3 core/scripts/law.py sha works/<slug> epNNN ／ fixdiff works/<slug> epNNN <base_commit>")
