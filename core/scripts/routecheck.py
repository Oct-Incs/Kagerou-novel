#!/usr/bin/env python3
"""決定台帳の経路検査。ユーザーの決定が、正本に書かれ、推敲の経路に載っているかを機械で確かめる（WORKFLOW §0 原則1）。

使い方:
  python3 core/scripts/routecheck.py works/<slug>

決定台帳 materials/00_決定台帳.md の表（## 決定 の節）:
  | ID | 決定 | 日付・出典 | 所在 | 照合句 | 経路 |
  所在   : 記述のあるファイル（作品フォルダからの相対 materials/… bible/… WORK.md、またはリポジトリの core/… CLAUDE.md）
  照合句 : 所在のファイルに**そのまま**ある短い句（記述が本当にあることの証拠）。複数は「／」で区切る
  経路   : 常時          … pack.py が常に入れる（ALWAYS・ALWAYS_DIRS・ALWAYS_WORK）
           人物:名・物:名 … 名で引かれる実体カード（その名がカードに属していること）
           開始          … 毎セッションの最初に読む（SESSION_START）
           話:N          … その話を推敲するときに入る（materials/06_話別補正.md の、話の欄に N を含む行）
           計画:N        … master-plan §4〜§6 の表で第N話を指す行（その話で pack.py が入れる）
           設計          … 設計の工程（pack.py --for plan）で入る（master-plan の全体）
           設計書:N      … 第N話の設計書 plans/epNNN.md の §9（pack.py が第N話で設計書を全文入れる）
           完了          … 一回限りで済んだ手順（経路は要らない。所在は記録のため）
           工程:vocab     … 語彙の登録簿（vocab.py が lint・annotate のたびに照合する）
           工程:<名>      … 工程の道具そのものに組み込まれている（core/scripts・core/agents・core/templates）
ほかに：一行に複数の決定（①②…）を持つ行は項目の数だけ照合句を持つか、設計書:N の行（DP-）に ID が書かれていること。
生年の決定は照合句に年の数字を含むこと。ユーザーの回答を持つ設計書・監査記録は、設計書:N の行で登録されていること。
未決の「所在」は実在するパスであること。
検査に落ちた行が一つでもあれば終了コード1。
"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack import ALWAYS, ALWAYS_DIRS, ALWAYS_WORK, BY_EPISODE, PLAN_SECTIONS, SESSION_START, ep_rows, mentions_ep  # noqa: E402
from vocab import Registry, table_rows  # noqa: E402

work = Path(sys.argv[1])
led = (work / "materials/00_決定台帳.md").read_text(encoding="utf-8")
rows = table_rows(led, "決定")
reg = Registry(work)
errs, ok = [], 0
ids = set()


def resolve(loc):
    loc = loc.strip("` ")
    for base in (work, ROOT):
        p = base / loc
        if p.exists():
            return p
    return None


def section(text, key):
    """ALWAYS_WORK の「#節」を切り出す（未回収＝ledger の「## 未回収」〜「## 回収済み」、8＝master-plan の「## 8.」）"""
    if key == "未回収" and "## 未回収" in text:
        s = text[text.index("## 未回収"):]
        return s[:s.index("## 回収済み")] if "## 回収済み" in s else s
    h = f"## {key}."
    if h in text:
        return re.split(r"(?m)^## (?!" + re.escape(key) + r"\.)", text[text.index(h):])[0]
    return ""


def on_always(rel, text=None, phrases=()):
    if rel.startswith("materials/"):
        r = rel[len("materials/"):]
        if r in ALWAYS or any(r.startswith(d + "/") for d in ALWAYS_DIRS):
            return True
    for w in ALWAYS_WORK:
        f, _, key = w.partition("#")
        if rel == f:
            sec = re.sub(r"\s", "", section(text or "", key))
            return all(re.sub(r"\s", "", ph) in sec for ph in phrases)
    return False


def on_start(rel):
    return any(rel == s or (s.endswith("/") and rel.startswith(s)) for s in SESSION_START)


for r in rows:
    if len(r) < 6:
        errs.append(f"列が足りない：{r}")
        continue
    i, what, src, loc, phrases, route = r[:6]
    if i in ids:
        errs.append(f"{i}：ID が重複")
    ids.add(i)
    if loc.strip("` ").endswith("00_決定台帳.md"):
        errs.append(f"{i}：所在が決定台帳そのもの（自己参照）。決定の中身を書いた正本のファイルを所在にする")
        continue
    if loc.strip("` ").startswith(("core/", "CLAUDE.md")) and re.search(r"第[0-9０-９一二三四五六七八九十百]+話|ep\d{3}", re.sub(r"^(〔[^〕]*〕)+", "", what)):
        errs.append(f"{i}：所在が汎用部（core/・CLAUDE.md）だが、決定が特定の話にかかる（作品の決定は materials へ。第8監査 I-5）")
    if loc.strip("` ").startswith("core/") and not (route in ("開始",) or route.startswith("工程:")):
        errs.append(f"{i}：所在が汎用部 core/ だが、経路が「開始」「工程:…」でない（core/ には工程の決定だけを置く。作品の決定は materials へ）")
    if loc.strip("` ").startswith("core/standards/"):
        errs.append(f"{i}：所在が汎用部 core/standards（別の作品と共有する）。作品の決定は作品の正本 materials/ に書く")
        continue
    p = resolve(loc)
    if not p:
        errs.append(f"{i}：所在が無い：{loc}")
        continue
    text = p.read_text(encoding="utf-8")
    flat = re.sub(r"\s", "", text).replace("|", "｜")   # 表のセルの区切りは照合句の中で「｜」と書く
    for ph in [x.strip() for x in phrases.split("／") if x.strip()]:
        if len(re.sub(r"\s", "", ph)) < 6:
            errs.append(f"{i}：照合句が短すぎる（6字以上。偶然の一致を防ぐ）：「{ph}」")
        # 中身の無い句（日付・出典の断片、記号と数字だけ）は照合句にならない（I-1）
        _phn = re.sub(r"\s", "", ph)
        _phn = re.sub(r"20\d\d-\d\d(?:-\d\d)?", "", _phn)
        # 定型の語（ユーザー・作者・指示・決定・承認・回答・判断・相談・記録・日付）を除いた残りで中身を判定する（第8監査 I-5）
        _phn = re.sub(r"ユーザー|作者|推敲者|の?(?:指示|決定|承認|回答|判断|相談|記録|確認)|案[A-ZＡ-Ｚ]?", "", _phn)
        if not (re.search(r"[一-龥ぁ-んァ-ヶ々]{2}", _phn) or re.search(r"1[45]\d\d＝\d", _phn) or re.search(r"[A-Za-z_]{4}", _phn)):
            errs.append(f"{i}：照合句に中身が無い（日付・出典の断片や、記号と数字だけ）：「{ph}」")
        if re.sub(r"\s", "", ph) not in flat:
            errs.append(f"{i}：照合句が所在に無い：「{ph}」（{loc}）")
    rel = loc.strip("` ")
    if route == "常時":
        if not on_always(rel, text, [x.strip() for x in phrases.split("／") if x.strip()]):
            errs.append(f"{i}：経路「常時」だが、{rel}（の照合句のある節）は pack.py の常時の経路に無い")
    elif route.startswith(("人物:", "物:")):
        kind, name = route.split(":", 1)
        card = f"05_実体/{kind}/{name}.md"
        if rel != f"materials/{card}":
            errs.append(f"{i}：経路 {route} だが、所在が {card} でない")
        elif not any(card in v for v in reg.owners.values()):
            errs.append(f"{i}：{card} の名が登録簿に無い（pack.py が引けない）")
    elif route == "開始":
        if not on_start(rel):
            errs.append(f"{i}：経路「開始」だが、{rel} は毎セッションの最初に読むものに無い")
    elif route.startswith("話:"):
        nums = [int(x) for x in re.findall(r"\d+", route)]
        if rel != f"materials/{BY_EPISODE}":
            errs.append(f"{i}：経路 {route} だが、所在が materials/{BY_EPISODE} でない")
        else:
            for k in nums:
                rows_k = "".join(ep_rows(text, k))
                for ph in [x.strip() for x in phrases.split("／") if x.strip()]:
                    if re.sub(r"\s", "", ph) not in re.sub(r"\s", "", rows_k):
                        errs.append(f"{i}：第{k}話の行に照合句が無い：「{ph}」（pack.py が第{k}話で入れない）")
    elif route.startswith("計画:"):
        ks = [int(x) for x in re.findall(r"\d+", route)]
        if rel != "bible/master-plan.md":
            errs.append(f"{i}：経路 {route} だが、所在が bible/master-plan.md でない")
        else:
            for k in ks:
                rows_k = ""
                for h in PLAN_SECTIONS:
                    if h in text:
                        sec = re.split(r"(?m)^## ", text[text.index(h) + 3:])[0]
                        rows_k += "".join(l for l in sec.splitlines() if l.startswith("|") and mentions_ep(l, k))
                for ph in [x.strip() for x in phrases.split("／") if x.strip()]:
                    if re.sub(r"\s", "", ph) not in re.sub(r"\s", "", rows_k):
                        errs.append(f"{i}：master-plan §4〜§6 の第{k}話の行に照合句が無い：「{ph}」")
    elif route.startswith("設計書:"):
        mk = re.fullmatch(r"設計書:(\d+)([a-z]?)", route)
        want = f"plans/ep{int(mk.group(1)):03d}{mk.group(2)}.md" if mk else "?"
        if not mk or rel != want:
            errs.append(f"{i}：経路 {route} だが、所在が {want} でない（枝番の話は「設計書:18b」）")
        else:
            _m9 = re.search(r"(?m)^## 9\.", text)
            s9raw = re.split(r"(?m)^## (?!9\.)", text[_m9.start():])[0] if _m9 else ""
            s9 = re.sub(r"\s", "", s9raw).replace("|", "｜")
            # 設計書の指紋（全文）：承認を登録したあとで設計書が書き足され・書き換えられたら（§9 の外の回答・§1〜8 の推敲の指示を含む）、
            # 登録をやり直す（新しい回答の登録漏れ・承認の後の無断の設計変更を防ぐ。I-2）
            _fp = hashlib.sha1(re.sub(r"\s", "", text).encode("utf-8")).hexdigest()[:8]
            _have = re.search(r"設計書指紋:([0-9a-f]{8})", src)
            if not _have:
                errs.append(f"{i}：出典に「設計書指紋:{_fp}」が無い（承認を登録した時点の設計書全文の指紋。設計書が変われば登録をやり直す）")
            elif _have.group(1) != _fp:
                errs.append(f"{i}：設計書が承認の登録の後で変わった（指紋 {_have.group(1)}→{_fp}）。変わった中身にユーザーの承認を得て決定台帳に登録し、指紋を改める")
            for ph in [x.strip() for x in phrases.split("／") if x.strip()]:
                if re.sub(r"\s", "", ph) not in s9:
                    errs.append(f"{i}：設計書 §9 に照合句が無い：「{ph}」（設計書を書き直したときは、承認済みの項目を §9 に残す）")
    elif route == "設計":
        if not (rel == "bible/master-plan.md" or on_always(rel, text, [x.strip() for x in phrases.split("／") if x.strip()])):
            errs.append(f"{i}：経路「設計」だが、{rel} は設計の工程で入らない")
    elif route == "完了":
        # 経路「完了」は、内容の無い手順の決定だけ（I-3）。話にかかる決定は 06 の行（話:N）へ。手順なら決定の頭に「〔手順〕」
        if "〔手順〕" not in what:   # 「完了」は〔手順〕の印を持つ行だけ（漢数字・ep の書き方で話の決定がすり抜ける道を塞ぐ。第8監査 I-4）
            errs.append(f"{i}：経路「完了」だが、決定の頭に〔手順〕の印が無い（内容の決定は正本の行へ。話にかかるなら 06 の行・経路 話:N）")
    elif route == "工程:vocab":
        # 語彙の登録簿：lint.py（--plan を含む）・annotate.py が毎回照合する
        if not rel.startswith(("materials/語彙/", "materials/03_世界/", "materials/04_秘匿.md", "materials/05_実体/")):
            errs.append(f"{i}：経路「工程:vocab」だが、{rel} は vocab.py の登録簿でない")
    elif route.startswith("工程:"):
        if not rel.startswith(("core/scripts/", "core/agents/", "core/templates/", "core/WORKFLOW.md")):
            errs.append(f"{i}：経路「工程」だが、{rel} は工程の道具でない")
    else:
        errs.append(f"{i}：経路の書き方が不正：{route}")
        continue
    ok += 1 if not any(e.startswith(i + "：") for e in errs) else 0

# 一行に複数の決定（①②…）：項目の数だけ照合句を持つか、設計書:N の行（DP-）に ID が書かれていること
dp_text = "".join(r[1] for r in rows if len(r) > 5 and r[5].startswith("設計書:"))
for r in rows:
    if len(r) < 6:
        continue
    n_items = len(set(re.findall(r"[①-⑳]", r[1])))
    n_ph = len([x for x in r[4].split("／") if x.strip()])
    if n_items > n_ph and not re.search(rf"(?<![A-Z\-]){re.escape(r[0])}(?!\d)", dp_text):
        errs.append(f"{r[0]}：決定が{n_items}項目あるのに照合句が{n_ph}つ（項目ごとの照合句を置くか、設計書:N の行に ID を書く）")
    # 生年の決定は、照合句に年の数字を含むこと（中身を証明する句にする）
    _era = r"(?:天文|永禄|弘治|享禄|大永|明応|永正|天正|元亀|文亀)(?:元|[一二三四五六七八九十]+)年"
    if re.search(r"生年は|[0-9]{4}年?[）〉]?\s*生|" + _era + r"[^。、]{0,8}生", r[1]) and not r[1].startswith("〔上書き"):
        ys = set(re.findall(r"(?<![0-9])(1[45][0-9]{2})(?=年?[）〉]?\s*生)", r[1])) | set(re.findall(r"[（〈＝](1[45][0-9]{2})年?[）〉]?\s*生", r[1]))
        es = set(re.findall(_era, r[1]))
        ph = r[4]
        if not (any(y in ph for y in ys) or any(e in ph for e in es)):
            errs.append(f"{r[0]}：生年の決定だが、照合句に決定の年（{'・'.join(sorted(ys | es)) or '年の数字'}）が無い（その年を含む句を置く）")
    # 年齢の決定（「1560＝18」の早見）は、照合句に早見の一組か生年を含むこと
    _pairs = set(re.findall(r"(1[45][0-9]{2})＝(?:数え)?([0-9]{1,2})", r[1]))
    if _pairs and not r[1].startswith("〔上書き"):
        _ph = re.sub(r"\s|数え", "", r[4])
        _ys = set(re.findall(r"(1[45][0-9]{2})（?年?）?生", r[1])) | set(re.findall(r"[（〈](1[45][0-9]{2})[）〉]", r[1])) | set(re.findall(_era + r"生", r[1]))
        if not (any(f"{a}＝{b}" in _ph for a, b in _pairs) or any(y in r[4] for y in _ys) or any(e in r[4] for e in re.findall(_era, r[1]))):
            errs.append(f"{r[0]}：年齢の決定だが、照合句に早見の一組（例 {sorted(_pairs)[0][0]}＝{sorted(_pairs)[0][1]}）も生年も無い")
# 年齢・生年の決定の主語と所在のカードが同じ人物であること（短い早見の句が別人のカードに偶然一致して合格するのを防ぐ）
_alias = {q.stem: q.stem for q in (work / "materials/05_実体/人物").glob("*.md")}
for _w, _srcs in reg.owners.items():
    _ps = [s for s in _srcs if s.startswith("05_実体/人物/")]
    if len(_w) >= 2 and len(_ps) == 1 and _w not in _alias:
        _alias[_w] = Path(_ps[0]).stem
_names = sorted(_alias, key=len, reverse=True)
for r in rows:
    if len(r) < 6 or r[1].startswith("〔上書き"):
        continue
    d = re.sub(r"^(〔[^〕]*〕)+", "", r[1])
    d = re.sub(r"^C-\d+(?:-\d+)?：", "", d)
    if not re.search(r"生年|早見|[0-9]{4}）?\s*生|年生", d):
        continue
    subj = next((_alias[x] for x in _names if d.startswith(x)), None)
    if subj is None:   # 文頭が人名でないとき（「年齢の早見：○○」など）は、文中で最初に出る人名を主語とする（I-1）
        _hits = [(d.find(x), -len(x), x) for x in _names if x in d]
        subj = _alias[min(_hits)[2]] if _hits else None
    if subj and r[3].startswith("materials/05_実体/人物/") and Path(r[3]).stem != subj:
        errs.append(f"{r[0]}：決定の主語は{subj}だが、所在は{Path(r[3]).stem}のカード（年齢の句が別人に一致していないか。本人のカードを所在にする）")
# 設計書・監査記録で受けた決定（N-23）：ユーザーの回答・指示を記録した見出しは、一つずつ決定台帳に結びつくこと
#   設計書：「設計書:N」の行があること（§9 の項目ごとの照合句は、その行の検査が見る）
#   監査記録：見出しの日付と、そのファイル名を出典に持つ行があること（出典に「（記録：reviews/epNNN.md）」と日付）
_UH = r"(ユーザーの(?:回答|指示|判断|承認|指摘|決定|要望)|ユーザー(?:指示|判断|承認|指摘|決定)|ユーザーが(?:指示|承認|決め|判断)|受けた指示|修正指示)"
dp_routes = {r[5] for r in rows if len(r) > 5}
for d in ("plans", "reviews"):
    for f in sorted((work / d).glob("ep*.md")):
        ft = f.read_text(encoding="utf-8")
        heads = [x.group(0) for x in re.finditer(r"(?m)^#+[^\n]*" + _UH + r"[^\n]*$", ft)] + re.findall(r"\*\*ユーザーの回答[^\n]*", ft)
        heads += [x.group(0) for x in re.finditer(r"(?m)^#+[^\n]*(?:ユーザー|作者)[^\n]*$", ft) if x.group(0) not in heads]
        if not heads:
            continue
        if d == "plans":
            _lab = re.sub(r"^ep0*", "", f.stem)
            if f"設計書:{_lab}" not in dp_routes:
                errs.append(f"{d}/{f.name}：ユーザーの回答があるが、決定台帳に「設計書:{_lab}」の行が無い（受けた決定の登録漏れ）")
            continue
        for h in heads:
            dt = re.search(r"20\d\d-\d\d-\d\d", h)
            if not dt:
                errs.append(f"{d}/{f.name}：見出し「{h.strip('# ')[:40]}」に日付（2026-12-01 の形）が無い（どの決定の記録か結べない）")
                continue
            _n_h = sum(1 for hh in heads if dt.group(0) in hh)
            _n_r = sum(1 for r in rows if len(r) > 3 and f"{d}/{f.name}" in r[2] and dt.group(0) in r[2])
            ok_h = _n_r >= _n_h   # 同じ日付の見出しが二つあれば、その日付の行も二つ以上（同じ日の新しい指示の登録漏れを防ぐ）
            if not ok_h:
                errs.append(f"{d}/{f.name}：見出し「{h.strip('# ')[:40]}」のユーザーの指示が、決定台帳のどの行の出典（記録：{d}/{f.name} と日付）にも無い（受けた決定の登録漏れ）")
# 正本（materials）の中の「（日付 ユーザー指示／決定／承認）」の印は、決定台帳の行に結びつくこと（I-2）：
#   その日付を出典に持ち、所在がそのファイルか、決定の文・照合句がその行と4字の連なりを共有する行があること
_UW = r"(?:ユーザー|作者)(?:の|から|より)?(?:指示|決定|承認|回答|判断|要望|依頼|指摘)"
_mk = re.compile(r"(20\d\d-\d\d-\d\d)[^|\n]{0,2}" + _UW + "|" + _UW + r"[^|\n]{0,2}(20\d\d-\d\d-\d\d)")
# 走査の範囲：正本（materials）・監査の記録（reviews/ 配下のすべて）・メモ（notes/）。見出しでない行も対象（第8監査 I-6）
for _f in sorted([*(work / "materials").rglob("*.md"), *(work / "reviews").rglob("*.md"), *(work / "notes").rglob("*.md")]):
    if _f.name == "00_決定台帳.md":
        continue
    _rel = _f.relative_to(work).as_posix()
    for _ln in _f.read_text(encoding="utf-8").splitlines():
        for _m in _mk.finditer(_ln):
            _d = _m.group(1) or _m.group(2)
            _body = re.sub(r"\s", "", re.sub(r"[（(][^）)]*20\d\d-\d\d-\d\d[^）)]*[）)]", "", _ln))
            _grams = {_body[j:j + 4] for j in range(len(_body) - 3) if re.search(r"[一-龥ぁ-んァ-ヶ]{3}|1[45]\d\d", _body[j:j + 4])}
            if not any(len(r) > 4 and _d in r[2] and (r[3].split()[0] == _rel or _rel in r[2] or any(g in re.sub(r"\s", "", r[1] + r[4]) for g in _grams)) for r in rows):
                errs.append(f"{_rel}：「{_ln.strip()[:50]}」のユーザーの{_d}の決定が、決定台帳のどの行にも結ばれていない（日付を出典に持ち、所在かことばが一致する行を足す）")
# 設計書・監査記録の「受けた決定」の欄に書いた ID は、決定台帳の「決定」の表にあること
_all_ids = {r[0] for r in rows}
for d in ("plans", "reviews"):
    for f in sorted((work / d).glob("ep*.md")):
        for line in re.findall(r"受けた決定[^\n：]*：((?:[^\n]*\n?)(?:[ \t]*[-・*][^\n]*\n?)*)", f.read_text(encoding="utf-8")):
            for x in re.findall(r"(?<![A-Za-z])([A-Z]{1,3}-\d+)\b", line):
                if x not in _all_ids:
                    errs.append(f"{d}/{f.name}：「受けた決定」の {x} が決定台帳に無い")
# 相談の承認の漏れ：consultations の「状態: 承認」の C-番号は、台帳のどこかの行の出典に現れること
cons = work / "bible/経緯/consultations.md"
if cons.exists():
    ct = cons.read_text(encoding="utf-8")
    src_all = "".join(r[2] + r[1] for r in rows if len(r) > 2)
    for blk in re.split(r"(?m)^(?=## C-\d+)", ct):
        mh = re.match(r"## (C-\d+)", blk)
        if not mh:
            continue
        ms = re.search(r"^-\s*状態\s*[:：]\s*\**\s*(承認|解決|相談中|却下|保留)", blk, flags=re.M)
        if not ms:
            errs.append(f"{mh.group(1)}：相談の「状態」の行が読めない（検査の外に出さない）")
        elif ms.group(1) in ("承認", "解決") and mh.group(1) not in src_all:
            errs.append(f"{mh.group(1)}：相談で承認されたが、決定台帳のどの行の出典にも無い（登録漏れ）")
und = table_rows(led, "未決")
# 未決を立てる前に、既存の決定を照らしたこと：未決の事項に〔照合語：A・B〕を置き、その語をすべて含む決定の行が
# 台帳に無いこと（既に決まっていることを未決に入れない。2026-12-08 の P-001 で PL-103 を見落とした誤りの対処）
for r in und:
    mg = re.search(r"〔照合語：([^〕]+)〕", r[1] if len(r) > 1 else "")
    if not mg:
        errs.append(f"{r[0]}：未決の事項に〔照合語：…〕が無い（既存の決定を語で照らしてから未決を立てる）")
        continue
    terms = [x.strip() for x in re.split(r"[・、]", mg.group(1)) if x.strip()]
    if len(terms) < 2 or any(len(x) < 2 for x in terms):
        errs.append(f"{r[0]}：〔照合語〕は2字以上の語を二つ以上置く")
        continue
    hit = [x[0] for x in rows if len(x) > 1 and all(w in x[1] for w in terms)]
    if hit:
        errs.append(f"{r[0]}：〔照合語：{mg.group(1)}〕をすべて含む決定が台帳にある（{'・'.join(hit[:3])}）。既に決まっていないか確かめ、決まっていれば未決から外す")
# 未決の行は「かかる話」の列を持つこと
for r in und:
    if len(r) < 4 or not r[3].strip():
        errs.append(f"{r[0]}：未決に「かかる話」の列が無い")
    elif r[2].strip() and r[2].strip() != "（未定）":
        for loc in re.split(r"[・、]", re.sub(r"（.*?）", "", r[2])):
            lp = loc.strip("` ")
            if lp and not resolve(lp):
                errs.append(f"{r[0]}：未決の所在が実在するパスでない：{loc}")
# 未決：かかる話のある未決は、その話の 06 の行に ID が載っていること
und = table_rows(led, "未決")
t06 = (work / "materials" / BY_EPISODE).read_text(encoding="utf-8") if (work / "materials" / BY_EPISODE).exists() else ""
for r in und:
    if len(r) >= 4 and r[3].strip():
        if "全話" in r[3]:
            if not any("全話" in l.split("|")[1] and r[0] in l for l in t06.split("\n") if l.startswith("| ")):
                errs.append(f"{r[0]}：未決のかかる話は全話だが、06 に「全話」の行が無い")
            continue
        if r[3].startswith("06 の〔要決定〕"):
            if "〔要決定〕" not in t06:
                errs.append(f"{r[0]}：06 に〔要決定〕の行が無い")
            continue
        if not re.fullmatch(r"[\d・〜 ]+", r[3].strip()):
            errs.append(f"{r[0]}：未決の「かかる話」が読めない：{r[3]}（数字・「全話」・「06 の〔要決定〕各行」のどれか）")
            continue
        for k in [int(x) for x in re.findall(r"\d+", r[3])]:
            if r[0] not in "".join(ep_rows(t06, k)):
                errs.append(f"{r[0]}：未決のかかる話 第{k}話の 06 の行に「{r[0]}」が無い（その話の推敲で目に入らない）")
# 06 の〔要決定 P-xxx〕は、決定台帳の未決にある ID を指すこと（決まった未決の印が 06 に残らない）
_und_ids = {r[0] for r in und}
for pid in set(re.findall(r"〔要決定 (P-\d+)〕", t06)) | set(re.findall(r"残りは (P-\d+)", t06)):
    if pid not in _und_ids:
        errs.append(f"06 の〔要決定 {pid}〕が、決定台帳の未決に無い（決まったなら 06 の行を決定の中身に直す）")
# 06 の行が根拠に書く「決定台帳 XX-NNN」は、決定台帳に実在すること
_led_ids = {r[0] for r in rows} | {r[0] for r in und}
for line in t06.split("\n"):
    if line.startswith("| "):
        for x in re.findall(r"決定台帳\s*((?:[A-Z]+-\d+)(?:[・、]\s*[A-Z]+-\d+)*)", line):
            for y in re.findall(r"[A-Z]+-\d+", x):
                if y not in _led_ids:
                    errs.append(f"06 の行が書く「決定台帳 {y}」が決定台帳に無い：{line[:50]}")
# 06 の〔要決定〕のまま、決定台帳に決定がある K-番号（決まったのに未決の印が残っている）
for line in t06.split("\n"):
    mk = re.search(r"canon (K-\d+[a-z]?) \|\s*$", line)
    if mk and "〔要決定〕" in line:
        hit = [r[0] for r in rows if len(r) > 2 and re.search(rf"\b{mk.group(1)}\b", r[2])]
        if hit:
            errs.append(f"06 の {mk.group(1)} が〔要決定〕のままだが、決定台帳に決定がある（{'・'.join(hit[:3])}）")
# ID の衝突：決定台帳の ID は、伏線・負債台帳（bible/ledger.md）の ID と重ならない
lg = (work / "bible/ledger.md").read_text(encoding="utf-8") if (work / "bible/ledger.md").exists() else ""
lids = set(re.findall(r"^\| ([A-Z]+-\d+) \|", lg, flags=re.M))
for r in rows + und:
    if r and r[0] in lids:
        errs.append(f"{r[0]}：決定台帳の ID が伏線・負債台帳（bible/ledger.md）の ID と重なる")
# 機械の守り：pre-commit フックが有効か（git config core.hooksPath = .githooks）
import subprocess as _sp
_hp = _sp.run(["git", "-C", str(ROOT), "config", "core.hooksPath"], capture_output=True, text=True).stdout.strip()
if _hp != ".githooks":
    errs.append("git の pre-commit フックが有効でない：`git config core.hooksPath .githooks` を実行する（CLAUDE.md の禁止）")
import os as _os
for _hk in ("pre-commit", "pre-merge-commit"):
    _f = ROOT / ".githooks" / _hk
    if not _f.exists() or not _os.access(_f, _os.X_OK):
        errs.append(f"フック .githooks/{_hk} が無いか、実行権が無い（実行権の無いフックは git が黙って無視する。chmod +x で戻す）")
# 履歴の検査（K-1・第8監査 F-1）：推敲稿・設計書・注記つき原文・監査の記録・原文に触れた**すべての**コミットについて、
# その親の版の WORK.md・決定台帳で停止かを law の判定（読めない値・halted の行の無い版は停止＝フェイルクローズ）で確かめる。
# halted の仕組みが入る前（WORK.md に halted の行が一度も無かった頃）のコミットだけは対象外。
# フックを通らない操作（commit-tree・cherry-pick・--no-verify）で作ったコミットも、値を一時的に変えたコミットも、ここで見つかる
sys.path.insert(0, str(Path(__file__).resolve().parent))
from law import _halted_from
def _gshow(rev, rel):
    r = _sp.run(["git", "-C", str(ROOT), "show", f"{rev}:{rel}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None
try:
    _wrel = (work / "WORK.md").resolve().relative_to(ROOT.resolve()).as_posix()
except ValueError:
    _wrel = None
    errs.append(f"作品 {work} がリポジトリ {ROOT} の中に無い（履歴を確かめられない）")
if _wrel:
    _wdir = _wrel.rsplit("/", 1)[0]
    _lrel = f"{_wdir}/materials/00_決定台帳.md"
    _intro = _sp.run(["git", "-C", str(ROOT), "log", "--reverse", "--format=%H", "-G", r"^-\s*halted\s*:", "--", _wrel],
                     capture_output=True, text=True).stdout.split()
    _intro = _intro[0] if _intro else None
    _guard = [f"{_wdir}/{x}" for x in ("drafts", "plans", "annotated", "reviews", "source")]
    _bad = []
    if _intro:
        for _ln in _sp.run(["git", "-C", str(ROOT), "log", "--format=%H %P", f"{_intro}^..HEAD" if _sp.run(["git", "-C", str(ROOT), "rev-parse", "-q", "--verify", f"{_intro}^"], capture_output=True).returncode == 0 else "HEAD", "--", *_guard],
                           capture_output=True, text=True).stdout.splitlines():
            _c, *_ps = _ln.split()
            for _pa in _ps or []:
                _wv = _gshow(_pa, _wrel)
                if _wv is None or not re.search(r"(?m)^-\s*halted\s*:", _wv):
                    # halted の行の無い親：仕組みが入る前の版なら対象外、入った後なら停止扱い
                    if _sp.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", _intro, _pa], capture_output=True).returncode != 0:
                        continue
                    _h = "halted の行が無い版（停止扱い）"
                else:
                    _h = _halted_from(_wv, None, _gshow(_pa, _lrel) or "")
                if _h is not None:
                    _bad.append(_sp.run(["git", "-C", str(ROOT), "log", "-1", "--format=%h %s", _c], capture_output=True, text=True).stdout.strip())
                    break
    if _bad:
        errs.append("停止中（親の版の WORK.md で判定）に推敲稿・設計書・注記・監査の記録・原文を変えたコミットがある：" + "／".join(_bad)[:300])
    # 原文の追加は、フェーズ0（推敲稿が一つも無い間）だけ：最初の推敲稿のコミットの後に source/ を追加したコミットがあれば落とす
    _d1 = _sp.run(["git", "-C", str(ROOT), "log", "--reverse", "--format=%H", "--diff-filter=A", "--", f"{_wdir}/drafts"],
                  capture_output=True, text=True).stdout.split()
    if _d1:
        _sa = _sp.run(["git", "-C", str(ROOT), "log", "--format=%h %s", "--diff-filter=A", f"{_d1[0]}..HEAD", "--", f"{_wdir}/source"],
                      capture_output=True, text=True).stdout.strip()
        if _sa:
            errs.append("推敲稿ができた後に原文 source/ を追加したコミットがある（原文の追加はフェーズ0だけ）：" + _sa.replace("\n", "／")[:300])
    _wdir_src = f"{_wdir}/source"
_src_bad = _sp.run(["git", "-C", str(ROOT), "log", "--format=%h %s", "--diff-filter=MDR", "--", _wdir_src],
                   capture_output=True, text=True).stdout.strip() if _wrel else ""
if _src_bad:
    errs.append("原文 source/ を変更・削除・改名したコミットがある（原文は不変）：" + _src_bad.replace("\n", "／")[:300])
# 語彙の正本の食い違い
if reg.conflicts:
    for c in reg.conflicts:
        errs.append(f"語彙の正本の食い違い：{c}")
print(f"決定 {len(rows)} 件：合格 {ok}／不合格 {len(rows) - ok}")
for e in errs:
    print(f"- [ERROR] {e}")
sys.exit(1 if errs else 0)
