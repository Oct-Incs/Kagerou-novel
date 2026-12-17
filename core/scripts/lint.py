#!/usr/bin/env python3
"""推敲稿の機械チェック。人間（とモデル）の監査の前に必ず通す。

使い方:
  python3 core/scripts/lint.py works/<slug>/drafts/ep001.md [--work works/<slug>] [--source]

  --work   作品の lint.json を既定設定（core/lint-default.json）に上書きマージする
  --source 原文ファイル（## 原文 以降のみ）を対象にする。診断用で、合否は出さない

設定キー（lint.json）:
  length: [最小, 最大]               空白・記号を除いた本文字数
  katakana_allow: [...]               許可するカタカナ語（部分一致）
  limited_words: {語: 1話あたり上限}
  narration_patterns: {正規表現: 上限} 総括ナレーションなどの癖
  info_words: [...]                    数だけ報告する語（口癖・語尾）
  repeat_ngram: {n: 長さ, min: 回数}   反復フレーズの検出
  glorify_words: [...]                 美化の常套句。地の文（「」の外）に出たら WARN
  past_run: {max: 文数}                地の文の過去形「〜た。」の連続の上限（core/standards/style.md S1）。超えたら WARN

物・語の時代考証、呼称、秘匿は lint.json では扱わない。--work を付けると、正本 materials/ の登録簿との
照合（core/scripts/vocab.py：不可・秘匿の語は ERROR、条件つきの語は CHECK、未登録の語は INFO の一覧）を続けて行う。

  --plan   設計書（plans/epNNN.md）に語彙の照合と、§3 の「加筆で生まれる事実と時系列の照合」の表の検査（作品の WORK.md の
           timeline_table_from 以降の話）をかける。§9（承認の記録）は照合しない。補正の記録の行の「→」の左（原文の引用）は除き、右（正）は照合する
"""
import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def merge(a, b):
    out = dict(a)
    for k, v in b.items():
        if k.startswith("_"):
            continue
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = {**out[k], **v}
        elif isinstance(v, list) and v and all(isinstance(x, (int, float)) for x in v):
            out[k] = v   # 数の組（length など）は連結せずに置き換える（M-1）
        elif isinstance(v, list) and isinstance(out.get(k), list):
            out[k] = list(dict.fromkeys(out[k] + v))
        else:
            out[k] = v
    return out


def body_of(text: str, source: bool) -> str:
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    if source and "## 原文" in text:
        text = text.split("## 原文", 1)[1]
    # 見出し・ルビ記法・区切り記号を除く
    text = re.sub(r"^#.*$", "", text, flags=re.M)
    text = re.sub(r"[｜|]([^《\n]+)《[^》\n]+》", r"\1", text)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--work")
    ap.add_argument("--source", action="store_true")
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args()

    cfg = json.loads((ROOT / "core/lint-default.json").read_text(encoding="utf-8"))
    if a.work:
        wl = Path(a.work) / "lint.json"
        if wl.exists():
            cfg = merge(cfg, json.loads(wl.read_text(encoding="utf-8")))
        # 作品の WORK.md の target_chars（運用設定）を、本文字数の範囲として使う（M-1）
        wk = Path(a.work) / "WORK.md"
        mt = re.search(r"(?m)^-\s*target_chars:\s*\[\s*(\d+)\s*,\s*(\d+)\s*\]", wk.read_text(encoding="utf-8")) if wk.exists() else None
        if mt:
            cfg["length"] = [int(mt.group(1)), int(mt.group(2))]

    failed = False
    if a.plan:
        if not a.work:
            sys.exit("--plan には --work が要る")
        import tempfile
        for f in a.files:
            # §9 のうち、承認の記録（「### ユーザーの回答」「### あわせて受けた指示」など、ユーザーの言葉の記録の小見出しの塊）だけは
            # 照合しない（履歴。語は後の決定と登録簿が優先し、pack.py がそう明記して渡す）。§9 のほかの小見出し（加筆の指示など）と、
            # §9 の頭の相談事項の本文は照合する（除外を広く取ると、そこに推敲の指示を書いて通せる。I-4）
            src_t = Path(f).read_text(encoding="utf-8")
            # 加筆で生まれる事実の時系列の照合表：作品の WORK.md の timeline_table_from（話の番号）以降の設計書は、
            # §3 に表が無ければ ERROR（設定が無ければ全話）。行ごとに「照らした原文」（この話・次の話の原文の段）を書く。
            # 空の表・空の欄は通さない
            _mid = re.search(r'(?m)^id:\s*"?0*(\d+)', src_t)
            _wk = Path(a.work) / "WORK.md"
            _tf = re.search(r"(?m)^-\s*timeline_table_from:\s*(\d+)", _wk.read_text(encoding="utf-8")) if _wk.exists() else None
            if _mid and int(_mid.group(1)) >= (int(_tf.group(1)) if _tf else 0):
                _tl = re.search(r"(?ms)^### 加筆で生まれる事実と時系列の照合.*?\n(\|.*?)(?=^#{2,3} |\Z)", src_t)
                _rows = [r for r in (_tl.group(1).splitlines() if _tl else []) if r.startswith("|") and not re.match(r"\|[-| ]+\|$", r)][1:]
                if not _tl or not _rows:
                    print(f"- [ERROR] {f}：§3 に「### 加筆で生まれる事実と時系列の照合」の表が無い、または行が無い（加筆で作る過去の出来事・物の状態・初めての出来事を一行ずつ、この話と次の話の原文の段と照らす。無ければ「（なし）」の一行）")
                    failed = True
                else:
                    for r in _rows:
                        c = [x.strip() for x in r.strip("|").split("|")]
                        if "（なし）" in c[0]:
                            continue
                        if len(c) < 4 or not all(c[:4]):
                            print(f"- [ERROR] {f}：時系列の照合の行に空の欄がある：{r[:60]}")
                            failed = True
            _m9 = re.search(r"(?m)^## 9\.", src_t)
            if _m9:
                _e9 = re.search(r"(?m)^## (?!9\.)", src_t[_m9.end():])
                s9 = src_t[_m9.start(): _m9.end() + _e9.start()] if _e9 else src_t[_m9.start():]
                # 除外する小見出しは、決まった形（「### ユーザーの回答（日付…）」「### あわせて受けた指示（日付）」）だけ（第8監査 I-3）
                kept = re.sub(r"(?ms)^### (?:ユーザーの回答|あわせて受けた指示)（20\d\d-\d\d-\d\d[^）\n]*）[ \t]*\n.*?(?=^#{2,3} |\Z)", "", s9)
                src_t = src_t.replace(s9, kept, 1)
            # 補正の記録の行（「原文の語」→「正の語」）は、「→」の右にも「」がある置き換えのときだけ、左の「」（直す前の語）を除く。
            # 右に「」の無い「→」（「甲板に出ろ」→ 台詞として入れる、のような指示）では左も照合する（I-4）
            def _cut(l):
                if "→" not in l:
                    return l
                left, right = l.split("→", 1)
                if not re.search(r"[「『]", right.split("→", 1)[0]):
                    return left + " " + _cut(right)
                return re.sub(r"[「『][^」』]*[」』]", " ", left) + " " + _cut(right)
            lines = [_cut(l) for l in src_t.splitlines()]
            tmp = Path(tempfile.mkstemp(suffix=".md")[1]); tmp.write_text("\n".join(lines), encoding="utf-8")
            r = vocab_check(a.work, tmp, f, plan=True)
            failed = failed or r
        sys.exit(1 if failed else 0)
    for f in a.files:
        body = body_of(Path(f).read_text(encoding="utf-8"), a.source)
        flat = re.sub(r"\s", "", body)
        errs, warns, infos = [], [], []

        n = len(re.sub(r"[◇◆＊*―\-]", "", flat))
        lo, hi = cfg["length"]
        (errs if not (lo <= n <= hi) else infos).append(f"本文字数 {n}（基準 {lo}〜{hi}）")

        kata = Counter(re.findall(r"[ァ-ヴー]{2,}", body))
        allow = cfg.get("katakana_allow", [])
        bad = Counter({k: v for k, v in kata.items() if not any(w in k for w in allow)})
        onoma = re.compile(r"[ァィゥェォッ]|(.)\1|ー.*ー|[リン]$")  # 擬音・擬態語らしさ
        words = Counter({k: v for k, v in bad.items() if not onoma.search(k)})
        sfx = Counter({k: v for k, v in bad.items() if onoma.search(k)})
        if words:
            errs.append("許可外のカタカナ語: " + "、".join(f"{k}×{v}" for k, v in words.most_common()))
        mx_sfx = cfg.get("katakana_sfx_max", 2)
        if sum(sfx.values()) > mx_sfx:
            warns.append(f"カタカナ擬音 {sum(sfx.values())}回（目安 {mx_sfx}以下）: " + "、".join(sfx))
        elif sfx:
            infos.append("カタカナ擬音: " + "、".join(sfx))

        for w, mx in cfg.get("limited_words", {}).items():
            c = flat.count(w)
            if c > mx:
                errs.append(f"「{w}」{c}回（上限 {mx}）")

        narr = re.sub(r"「[^」]*」", "", flat)
        for w in cfg.get("glorify_words", []):
            c = narr.count(w)
            if c:
                warns.append(f"美化の常套句（地の文）「{w}」{c}回：drama §戦の実相 4-1")

        for pat, mx in cfg.get("narration_patterns", {}).items():
            c = len(re.findall(pat, body, flags=re.M))
            if c > mx:
                warns.append(f"/{pat}/ {c}回（目安 {mx}以下）")

        for w in cfg.get("info_words", []):
            c = flat.count(w)
            if c:
                infos.append(f"「{w}」{c}回")

        rn = cfg.get("repeat_ngram", {"n": 7, "min": 4})
        sents = re.sub(r"「[^」]*」", "", flat)  # 台詞は除外して地の文の癖を見る
        grams = Counter(sents[i:i + rn["n"]] for i in range(len(sents) - rn["n"]))
        rep = [(g, c) for g, c in grams.most_common(40) if c >= rn["min"] and not re.search(r"[、。]", g[1:-1])]
        if rep:
            warns.append("反復フレーズ: " + "、".join(f"「{g}」×{c}" for g, c in rep[:10]))

        # 原文の言葉の残存率（原文の8字の連なりのうち推敲稿に残るもの。推敲の主な役割は誤りを直すことと加筆で、執筆ではない）
        if a.work and not a.source:
            mm = re.search(r"ep(\d{3}[a-z]?)", Path(f).stem)
            if mm and Path(f).resolve() == (Path(a.work) / f"drafts/ep{mm.group(1)}.md").resolve():
                sys.path.insert(0, str(Path(__file__).resolve().parent))
                from law import retention, retention_rule, written_eps
                r = retention(a.work, mm.group(1))
                mn, ex = retention_rule(a.work)
                if r is None and mm.group(1) in written_eps(a.work):
                    infos.append("執筆の話（原文の無い挿入話）：残存率は見ない。別の承認の段を通る")
                elif r is not None:
                    infos.append(f"原文の言葉の残存率 {r:.0%}（原文の8字の連なりのうち推敲稿に残るもの）")
                    if mn is not None and r < mn:
                        if mm.group(1) in ex:
                            infos.append(f"残存率は目安 {mn:.0%} を下回るが、WORK.md の retention_exempt の話")
                        else:
                            warns.append(f"原文の言葉の残存率 {r:.0%} が目安 {mn:.0%}（WORK.md の retention_min）を下回る。"
                                         "原文を残して直す。例外はユーザーの承認を設計書 §9 に記録する")

        # 地の文の文末の律動（過去形「〜た。」の連続。core/standards/style.md S1：文末は体言止め・現在形・動作で散らす）
        pr = cfg.get("past_run", {"max": 8})
        _runs, _cur, _start = [], 0, None
        for _ln, _l in enumerate(body.split("\n"), 1):
            _l = _l.strip()
            if not _l or _l.startswith(("「", "『", "（", "#", "◇", "|", ">")):
                continue
            for _s in re.findall(r"[^。]*。", _l):
                if re.search(r"(た|[んい]だ)。$", _s) and not re.search(r"のだ。$", _s):
                    _cur += 1
                    _start = _start or _s.strip()[:14]
                else:
                    if _cur > pr["max"]:
                        _runs.append((_start, _cur))
                    _cur, _start = 0, None
        if _cur > pr["max"]:
            _runs.append((_start, _cur))
        if _runs:
            warns.append(f"地の文の過去形「〜た。」の連続が {pr['max']} 文を超える（{len(_runs)}か所）："
                         + "、".join(f"「{st}…」から{n}文" for st, n in _runs[:12])
                         + "。原文から残す文は原文の文末を保ち、加筆は現在形・体言止め・動作で散らす（style S1）")
        dialogue = re.findall(r"「[^」]*」", body)
        ratio = sum(len(d) for d in dialogue) / max(1, len(flat))
        infos.append(f"台詞比率 {ratio:.0%}")

        # 台詞の感情の記号（止めない。CHECK の一覧。校閲が一つずつ確かめる）
        # 記号は「声」を書く：問いの形で終わるのに「？」の無い台詞と、叫びの形で終わるのに「！」の無い台詞を拾う。
        # 「？」を付けないのは、反語・独り言/自問・余韻を残す問い・突き放す問いの四つに限る（作品の 02_作法/style.md §2-2）
        checks = []
        q_end = re.compile(r"(か|かな|のか|ものか|とは|は|どうだ|なんだ|何だ|どこだ|誰だ|なぜだ|どうした|どうする|いかに|いかが|如何)$")
        q_word = re.compile(r"(何|なに|なん|どう|どこ|誰|なぜ|何故|いつ|いくつ|いかが|どれ|どちら|いずこ)")
        no_q, no_ex = [], []
        for _ln, _l in enumerate(Path(f).read_text(encoding="utf-8").split("\n"), 1):
            for _d in re.findall(r"「([^」]*)」", _l):
                _d = re.sub(r"『[^』]*』", "", _d).strip()
                if not _d or re.search(r"[？！?!]$", _d):
                    continue
                _last = re.split(r"[。？！?!]", _d.rstrip("。"))[-1].strip()
                _core = _last.rstrip("…").strip()
                if not _core:
                    continue
                if q_end.search(_core) or q_word.search(_core):
                    no_q.append(f"{_ln}行「{_core[-20:]}」")
                elif re.search(r"(っ|ぅ|ぁ|ぉ)$", _core):
                    no_ex.append(f"{_ln}行「{_core[-20:]}」")
        if no_q:
            checks.append(f"台詞の記号：問いの形で終わるのに「？」の無い台詞 {len(no_q)}件（答えを求めて声が上がる問いなら「？」。付けないのは反語・独り言/自問・余韻を残す問い・突き放す問いだけで、どれかを一つ言えること）："
                          + "、".join(no_q))
        if no_ex:
            checks.append(f"台詞の記号：叫びの形で終わるのに「！」の無い台詞 {len(no_ex)}件（声が強く大きくなるなら「！」）："
                          + "、".join(no_ex))

        print(f"## {f}")
        for tag, lst in (("ERROR", errs), ("WARN", warns), ("CHECK", checks), ("INFO", infos)):
            for x in lst:
                print(f"- [{tag}] {x}")
        print()
        if errs and not a.source:
            failed = True
        if a.work and not a.source:
            failed = vocab_check(a.work, Path(f), f) or failed
    sys.exit(1 if failed else 0)


def vocab_check(work, path, label, plan=False):
    """正本の登録簿との照合（vocab.py）。ERROR があれば True"""
    import subprocess
    m = re.search(r"ep(\d+)", str(label))
    cmd = [sys.executable, str(ROOT / "core/scripts/vocab.py"), str(work), str(path)]
    if m:
        cmd += ["--ep", m.group(1)]
    if plan:
        cmd += ["--plan"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout.replace(str(path), str(label)), end="")
    return r.returncode != 0


if __name__ == "__main__":
    main()
