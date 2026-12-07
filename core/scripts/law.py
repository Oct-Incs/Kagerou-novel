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
    if not w.exists() or not re.search(r"(?m)^-\s*phase0\s*:\s*true\b", w.read_text(encoding="utf-8")):
        return False
    return not any((Path(work) / "drafts").glob("ep*.md"))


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
    """原文が無い話（挿入話など）は、加筆を伴う推敲の工程に乗らない（作品の決定台帳の未決で扱いが決まるまで）"""
    if not (Path(work) / f"source/ep{key}.md").exists():
        sys.exit(f"原文 source/ep{key}.md が無い。原文の無い話（挿入話など）の工程は未決（作品の決定台帳の未決）。"
                 "ユーザーの決定を登録するまで、この話の推敲に入らない")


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


_BASIS = r"設計書\s*§\s*\d|(?<![0-9])§\s*\d|06\s*の?行|注記\s*[〔「（(:：]|〔注|段\s*\d|(?<![A-Za-z])[A-Z]{1,3}-\d+|C-\d+"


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
    mh = re.search(r"(?m)^## 1-3\. 原文との対応.*$", t)
    if not mh:
        return f"reviews/ep{key}.md に見出し「## 1-3. 原文との対応」が無い（core/templates/review.md）"
    sec = re.split(r"(?m)^## ", t[mh.end():])[0]
    rows = [l for l in sec.splitlines() if l.startswith("|") and not l.startswith("|---") and "原文の場面" not in l]
    src = work / f"source/ep{key}.md"
    paras = source_paras(src.read_text(encoding="utf-8")) if src.exists() else []
    n_para = len(paras)
    draft_flat = re.sub(r"\s", "", re.sub(r"\A---\n.*?\n---\n", "", d.read_text(encoding="utf-8"), flags=re.S))
    covered = set()
    for l in rows:
        c = [x.strip() for x in l.strip("|").split("|")]
        if len(c) < 4 or c[2] not in ("残した", "直した", "削った", "加筆した"):
            return f"「原文との対応」の行の扱いが読めない：{l[:60]}"
        if c[2] in ("直した", "削った", "加筆した") and not re.search(_BASIS, c[3]):
            return (f"「原文との対応」で、{c[2]}の根拠が具体的でない：{l[:60]}"
                    "（設計書 §N・06 の行・注記〔…〕・決定の ID〔U-123 など〕のどれかを書く。「注記」「設計書」の語だけは不可）")
        if c[2] == "加筆した" and not re.search(r"段\d", c[0]):
            continue   # 原文に無い加筆の場面は、段の番号なしでよい（根拠は必須）
        segs = re.findall(r"段\s*(\d+)(?:\s*[〜~～\-]\s*(?:段)?\s*(\d+))?", c[0])
        if not segs:
            return f"「原文との対応」の原文の場面に〔段N〕の番号が無い：{l[:60]}（注記つき原文の段の番号で書く）"
        rng = set()
        for a, b in segs:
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


if __name__ == "__main__":
    # python3 core/scripts/law.py sha <作品> epNNN：監査の記録の前付けに書く draft_sha1・plan_sha1 を出す
    if len(sys.argv) == 4 and sys.argv[1] == "sha":
        _n, _s, _k = parse_ep(sys.argv[3])
        print(f"draft_sha1: {file_sha(Path(sys.argv[2]) / f'drafts/ep{_k}.md')}")
        print(f"plan_sha1: {file_sha(Path(sys.argv[2]) / f'plans/ep{_k}.md')}")
    else:
        sys.exit("使い方：python3 core/scripts/law.py sha works/<slug> epNNN")
