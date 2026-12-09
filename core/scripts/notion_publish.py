#!/usr/bin/env python3
"""承認済みの drafts/epNNN.md を Notion の「本文・進行」に新しいページとして掲載する。

使い方:
  python3 core/scripts/notion_publish.py works/<slug> epNNN <公開番号> <題名>
  python3 core/scripts/notion_publish.py --check works/<slug> epNNN   # 関門だけ（Notion を別の手段で書く前にも必ず通す）
  python3 core/scripts/notion_publish.py --replace works/<slug> epNNN <NotionページID>   # 掲載済みのページの本文を今の推敲稿に差し替える（確定した修正。関門は修正の記録 reviews/epNNN.fix.md）
環境変数 NOTION_TOKEN が要る。本文は前付け・見出しを除き、空行区切りの段落ごとに paragraph ブロックにする（ルビ記法はそのまま）。
作成したページの URL を出力する。掲載後は notion_diff.py で一致を確かめる。
"""
import json, os, re, sys, urllib.request
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from law import stop_if_halted, parse_ep, review_gate  # noqa: E402

DB = None   # 作品の WORK.md の「- notion_db: <database id>」から読む（汎用部に作品固有の値を置かない）
def api(method, url, body=None):
    r = urllib.request.Request("https://api.notion.com/v1/" + url, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + os.environ["NOTION_TOKEN"], "Notion-Version": "2022-06-28",
                 "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=60))

_check = len(sys.argv) > 1 and sys.argv[1] == "--check"
if _check:
    sys.argv.pop(1)
_replace = len(sys.argv) > 1 and sys.argv[1] == "--replace"
if _replace:
    sys.argv.pop(1)
    if len(sys.argv) != 4 or not re.fullmatch(r"[0-9a-f]{32}", sys.argv[3].replace("-", "")):
        sys.exit("使い方：notion_publish.py --replace works/<slug> epNNN <NotionページID>")
if not _replace and len(sys.argv) < (3 if _check else 5):
    sys.exit("使い方：notion_publish.py works/<slug> epNNN <公開番号> <題名>／notion_publish.py --check works/<slug> epNNN")
work = sys.argv[1]
ep = "ep" + parse_ep(sys.argv[2])[2]   # 「10」「ep10」「ep010」を同じ話のファイル名 ep010 にそろえる（関門と本文で別の話を読まない。M-3）
stop_if_halted(work, "notion_publish.py（Notion への掲載）")
_g = review_gate(work, parse_ep(ep)[2])
if _g:
    sys.exit(f"[掲載] 監査の記録が足りない：{_g}")
if _check:
    # 関門だけを確かめる（Notion へは書かない）。Notion の本文を MCP のツールなど別の手段で書く前にも、必ずこれを通す（M-7）
    print("[掲載の関門] 通過（停止中でない・推敲稿の lint ERROR 0・監査の記録が揃っている）")
    sys.exit(0)
if _replace:
    _pid = sys.argv[3].replace("-", "")
    if not (__import__("pathlib").Path(work) / f"reviews/{ep}.fix.md").exists():
        sys.exit("[差し替え] 修正の記録 reviews/" + ep + ".fix.md が無い（掲載済みの話の差し替えは確定した修正の関門を通す）")
    if not re.search(rf"(?m)^\| {ep[2:]} \|.*notion\.com/p/{_pid}", open(f"{work}/PROGRESS.md", encoding="utf-8").read()):
        sys.exit("[差し替え] PROGRESS.md で、このページはこの話の掲載先として記録されていない")
num, title = (0, "") if _replace else (int(sys.argv[3]), sys.argv[4])
_m = re.search(r"^- notion_db:\s*([0-9a-f-]{32,36})", open(f"{work}/WORK.md", encoding="utf-8").read(), flags=re.M)
if not _m:
    sys.exit("WORK.md に「- notion_db: <database id>」が無い")
DB = _m.group(1)
t = open(f"{work}/drafts/{ep}.md", encoding="utf-8").read()
t = re.sub(r"\A---\n.*?\n---\n", "", t, flags=re.S); t = re.sub(r"^#.*$", "", t, flags=re.M)
paras = [p.strip() for p in re.split(r"\n\s*\n", t) if p.strip()]
def block(s):
    chunks = [s[i:i + 1900] for i in range(0, len(s), 1900)]
    return {"object": "block", "type": "paragraph",
            "paragraph": {"rich_text": [{"type": "text", "text": {"content": c}} for c in chunks]}}
blocks = [block(p) for p in paras]
if _replace:
    old, cur = [], None
    while True:
        d = api("GET", f"blocks/{_pid}/children?page_size=100" + (f"&start_cursor={cur}" if cur else ""))
        old += [b["id"] for b in d["results"]]
        if not d.get("has_more"):
            break
        cur = d["next_cursor"]
    for i in range(0, len(blocks), 100):
        api("PATCH", f"blocks/{_pid}/children", {"children": blocks[i:i + 100]})
    for b in old:
        api("DELETE", f"blocks/{b}")
    print(f"差し替え {_pid}：旧 {len(old)} ブロックを消し、新 {len(blocks)} ブロックを入れた。notion_diff で一致を確かめる")
    sys.exit(0)
page = api("POST", "pages", {
    "parent": {"database_id": DB},
    "properties": {
        "Title": {"title": [{"text": {"content": f"第{num}話　{title}"}}]},
        "Kind": {"select": {"name": "episode_final"}},
        "Episode": {"number": num},
        "DocKey": {"rich_text": [{"text": {"content": f"episodes/{num:03d}"}}]},
    },
    "children": blocks[:100]})
for i in range(100, len(blocks), 100):
    api("PATCH", f"blocks/{page['id']}/children", {"children": blocks[i:i + 100]})
print(page["url"], len(blocks))
