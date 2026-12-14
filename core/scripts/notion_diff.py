#!/usr/bin/env python3
"""Notion に掲載した本文と drafts/ の差分（ユーザーの手直し）を出す。

使い方:
  python3 core/scripts/notion_diff.py works/<slug> <epNNN> <NotionページID> [<epNNN> <ID> ...]
  python3 core/scripts/notion_diff.py works/<slug> --all   （PROGRESS.md の掲載済み全話）
環境変数 NOTION_TOKEN が必要。差分は「- drafts / + Notion」の段落単位で出る。
出た差分のうち、ユーザーの手直しは drafts に取り込み、06 話別補正に「ユーザーの手直し・保持」として記録する（WORK.md）。
推敲者が見つけた誤りの修正は、ユーザーの指示があるまで報告と修正案にとどめる（WORKFLOW 原則7。作品の WORK.md が確定した修正を直してよいと定めていれば、確定した修正だけは直してよい）。
"""
import difflib, json, os, re, sys, urllib.request

def fetch(pid):
    tok = os.environ["NOTION_TOKEN"]; paras = []; cur = None
    while True:
        u = f"https://api.notion.com/v1/blocks/{pid}/children?page_size=100" + (f"&start_cursor={cur}" if cur else "")
        r = urllib.request.Request(u, headers={"Authorization": "Bearer " + tok, "Notion-Version": "2022-06-28"})
        d = json.load(urllib.request.urlopen(r, timeout=60))
        for b in d["results"]:
            rt = b.get(b["type"], {}).get("rich_text")
            paras.append("".join(x["plain_text"] for x in rt) if rt is not None else f"[{b['type']}]")
        if not d.get("has_more"): break
        cur = d["next_cursor"]
    return [norm(p) for p in paras if p.strip()]

def norm(s):
    return re.sub(r"｜([^《\n]+)《[^》\n]+》", r"\1", s).strip()

def draft(path):
    t = open(path, encoding="utf-8").read()
    t = re.sub(r"\A---\n.*?\n---\n", "", t, flags=re.S); t = re.sub(r"^#.*$", "", t, flags=re.M)
    t = re.sub(r"｜([^《\n]+)《[^》\n]+》", r"\1", t)
    return [p.strip() for p in t.split("\n") if p.strip()]

work = sys.argv[1]; args = sys.argv[2:]
if args == ["--all"]:  # PROGRESS.md に記録した掲載済みの全話
    args = []
    for line in open(f"{work}/PROGRESS.md", encoding="utf-8"):
        m = re.match(r"\| (\d{3}) \|.*notion\.com/p/([0-9a-f]{32})", line)
        if m: args += [f"ep{m.group(1)}", m.group(2)]
for ep, pid in zip(args[::2], args[1::2]):
    a = draft(f"{work}/drafts/{ep}.md"); b = fetch(pid)
    print(f"===== {ep}  drafts={len(a)} notion={len(b)}")
    for l in difflib.unified_diff(a, b, lineterm="", n=0):
        if not l.startswith(("---", "+++")): print(l)
