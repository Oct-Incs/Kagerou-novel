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
           工程:vocab     … 語彙の登録簿（vocab.py が lint・annotate のたびに照合する）
           工程:<名>      … 工程の道具そのものに組み込まれている（core/scripts・core/agents・core/templates）
検査に落ちた行が一つでもあれば終了コード1。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pack import ALWAYS, ALWAYS_DIRS, ALWAYS_WORK, SESSION_START  # noqa: E402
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


def on_always(rel):
    if rel.startswith("materials/"):
        r = rel[len("materials/"):]
        if r in ALWAYS or any(r.startswith(d + "/") for d in ALWAYS_DIRS):
            return True
    return any(rel == w.split("#")[0] for w in ALWAYS_WORK)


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
    p = resolve(loc)
    if not p:
        errs.append(f"{i}：所在が無い：{loc}")
        continue
    text = p.read_text(encoding="utf-8")
    flat = re.sub(r"\s", "", text)
    for ph in [x.strip() for x in phrases.split("／") if x.strip()]:
        if re.sub(r"\s", "", ph) not in flat:
            errs.append(f"{i}：照合句が所在に無い：「{ph}」（{loc}）")
    rel = loc.strip("` ")
    if route == "常時":
        if not on_always(rel):
            errs.append(f"{i}：経路「常時」だが、{rel} は pack.py の常時の経路に無い")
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

print(f"決定 {len(rows)} 件：合格 {ok}／不合格 {len(rows) - ok}")
for e in errs:
    print(f"- [ERROR] {e}")
sys.exit(1 if errs else 0)
