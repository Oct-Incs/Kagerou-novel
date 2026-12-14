#!/usr/bin/env python3
"""語彙の照合：本文・設計書の語を、作品の正本（materials/）の登録簿と照らす。

禁止語の列挙ではなく、**登録された語だけを通す**（ポジティブな登録簿）。
未知の誤り（竜骨・甲板のような、誰もまだ禁止語に足していない語）も「未登録」として止まる。

使い方:
  python3 core/scripts/vocab.py works/<slug> FILE... [--ep N]
      未登録・不可・秘匿の語があれば ERROR（終了コード1）。条件つきの語は CHECK（校閲が用法を確かめる）
  python3 core/scripts/vocab.py works/<slug> --candidates FILE... > 候補.tsv
      未登録の語を、出現数と文脈つきで書き出す（語彙審査エージェントへ渡す）
  python3 core/scripts/vocab.py works/<slug> --merge 審査結果.tsv
      審査済みの語のうち、確度「確」で分類が一般のものだけを materials/語彙/一般語.tsv に足す。
      確度「要」の語と、分野の語・固有名は足さずに「保留」として示す（推敲者が確かめ、03_世界・05_実体へ）

登録簿の出所（すべて materials/。ここ以外に語の正は無い）:
  - 03_世界/*.md の「## 語彙」の表   | 語 | 判定 | 用法・代替 | 確度 |
  - 語彙/一般語.tsv                  語<TAB>判定<TAB>用法・代替<TAB>確度<TAB>登録
  - 05_実体/人物/*.md・物/*.md        ファイル名、見出しの名、呼び名の表の呼び名（判定＝可）
  - 05_実体/INDEX.md                  表の1列目の名前（判定＝可）
  - 04_秘匿.md の「## 開示の語」     | 語 | 開示話 | 秘密 |（開示話より前は ERROR。開示話「未定」はどの話でも ERROR）
判定: 可／条件／不可
"""
import argparse
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RUN = re.compile(r"[一-龥々〆ヶ]+")
KATA = re.compile(r"[ァ-ヺ][ァ-ヺー]+")
# 名詞の後に続く助詞。連なりの直後がこれなら、末尾の一字を送り仮名つきの語幹として認めない
# （例：「日向灘の」の「灘」を語幹として通さない。2026-12-09 第11話の独立注記で見つかった穴）
PARTICLE = set("のをへとはもや")   # 「が」「に」は活用にも出る（研がせ・死に）ので含めない


def okurigana(nxt):
    """連なりの直後の一字が、動詞・形容詞の送り仮名でありうるか"""
    return bool(re.match(r"[ぁ-ゖ]", nxt or "")) and nxt not in PARTICLE
# 名詞に付く一字の接辞・助数の字。これだけは単独で登録しなくても分解に使える
AFFIX = set("殿様方衆達上下中前後内外際毎等共屋家者人日月年刻里町間尺石貫匁俵樽束枚艘挺本頭度回番目所側筋分半余")
NUM = set("一二三四五六七八九十百千万両幾何数")


def strip_ruby(t):
    return re.sub(r"[｜|]([^《\n]+)《[^》\n]+》", r"\1", t)


def body_of(text):
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    text = re.sub(r"^#.*$", "", text, flags=re.M)
    return strip_ruby(text)


def table_rows(text, heading):
    m = re.search(rf"^## (?:\d+\. )?{heading}.*?\n(.*?)(?=^## |\Z)", text, flags=re.S | re.M)
    if not m:
        return []
    rows = []
    for line in m.group(1).splitlines():
        if line.startswith("|") and not re.match(r"^\|\s*-", line):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows.append(cells)
    return rows[1:] if rows else []  # 見出し行を除く


class Registry:
    def __init__(self, work: Path):
        self.work = Path(work)
        self.m = self.work / "materials"
        self.terms = {}          # 語 -> (判定, 用法, 確度, 出所)
        self.owners = {}         # 語 -> その語を定義しているカード（05_実体・03_世界）の一覧
        self.secret = {}         # 語 -> (開示話, 秘密)
        self._load()

    def add(self, w, verdict, use, conf, src):
        w = w.strip()
        k = re.sub(r"[ぁ-ゖ]", "", w)  # 送り仮名を除いた形（本文の漢字の連なりと突き合わせる）
        if k != w and len(k) >= 2 and RUN.fullmatch(k):
            self.add(k, verdict, use, conf, src)
        if not w or w.startswith("（"):
            return
        if len(w) == 1 and not RUN.fullmatch(w):
            return
        if src.startswith(("05_実体/人物/", "05_実体/物/", "03_世界/")):
            self.owners.setdefault(w, [])
            if src not in self.owners[w]:
                self.owners[w].append(src)
        prev = self.terms.get(w)
        if prev and prev[0] != verdict:
            # 同じ語の判定が二か所で食い違う＝正本の枝分かれ。黙って上書きしない
            self.conflicts.append(f"「{w}」：{prev[3]}（{prev[0]}）と {src}（{verdict}）")
        if not prev or verdict == "不可":
            self.terms[w] = (verdict, use, conf, src)

    def _load(self):
        self.conflicts = []
        for f in sorted((self.m / "03_世界").glob("*.md")):
            prev_use = ""
            for c in table_rows(f.read_text(encoding="utf-8"), "語彙"):
                if len(c) >= 4:
                    use = prev_use if c[2] in ("同上", "〃") else c[2]
                    prev_use = use
                    self.add(c[0], c[1], use, c[3], f"03_世界/{f.name}")
        g = self.m / "語彙/一般語.tsv"
        if g.exists():
            for line in g.read_text(encoding="utf-8").splitlines():
                if not line.strip() or line.startswith("#"):
                    continue
                c = (line.split("\t") + [""] * 5)[:5]
                self.add(c[0], c[1] or "可", c[2], c[3], "語彙/一般語.tsv")
        for kind in ("人物", "物"):
            for f in sorted((self.m / "05_実体" / kind).glob("*.md")):
                t = f.read_text(encoding="utf-8")
                src = f"05_実体/{kind}/{f.name}"
                names = {f.stem}
                h = re.match(r"#\s*(.+)", t)
                if h:
                    # 見出しの別名（「# 甲 → 乙 → 丙」の乙・丙）。カード名の一部（「甲の母」の「甲」）は取らない
                    head = re.split(r"[※。]", h.group(1))[0]          # 見出しの注記（※…）は名として読まない
                    for n in re.findall(r"[一-龥々ヶ]{2,}", re.sub(r"（.*?）", "", head)):
                        if n == f.stem or n not in f.stem:
                            names.add(n)
                for c in table_rows(t, "呼び名"):
                    if len(c) >= 3 and not re.search(r"要確認|要決定|未決", (c[3] if len(c) > 3 else "") + c[2]):
                        for item in re.split(r"[、,／/]|→", re.sub(r"（.*?）", "", c[2])):
                            item = item.strip().strip("「」『』")
                            if not item or len(item) > 8:      # 句（台詞の一部など）は名として扱わない
                                continue
                            runs = re.findall(r"[一-龥々ヶ]+", item)
                            if RUN.fullmatch(item) and len(item) == 1:
                                if kind == "物":               # 物の一字の別名（船など）は pack の引き当てにだけ使う
                                    self.owners.setdefault(item, [])
                                    if src not in self.owners[item]:
                                        self.owners[item].append(src)
                                continue                       # 人物の一字の呼び名（殿・若）は引き当てにも語にも使わない
                            for r in runs:                      # 仮名まじりの呼び名（「甲屋の旦那」「乙の御所」の形）の漢字の連なりは
                                if len(r) < 2:                  # カードの引き当てにだけ使い、語としては登録しない
                                    continue                    # （語の判定は 03_世界/称号と呼称 で行う。N-30）
                                if r == item:
                                    names.add(r)
                                else:
                                    self.owners.setdefault(r, [])
                                    if src not in self.owners[r]:
                                        self.owners[r].append(src)
                for n in names:
                    if n in self.terms and not self.terms[n][3].startswith("05_実体"):
                        # 語彙の判定（03_世界・一般語）を実体の名で上書きしない。地名・一般語はカードの引き当てにも使わない
                        # （「日向」で明智光秀〈日向守〉を引かない）。ただしカード名そのものは引き当てに使う
                        if n == f.stem:
                            self.owners.setdefault(n, [])
                            if src not in self.owners[n]:
                                self.owners[n].append(src)
                        continue
                    self.add(n, "可", f"{kind}の名・呼び名", "本作", src)
        idx = self.m / "05_実体/INDEX.md"
        if idx.exists():
            for line in idx.read_text(encoding="utf-8").splitlines():
                if line.startswith("| ") and not line.startswith("| 名前") and not line.startswith("|---"):
                    for n in re.findall(r"[一-龥々ヶ]{2,}", re.sub(r"（.*?）", "", line.split("|")[1])):
                        self.add(n, "可", "索引の名", "本作", "05_実体/INDEX.md")
        s = self.m / "04_秘匿.md"
        if s.exists():
            for c in table_rows(s.read_text(encoding="utf-8"), "開示の語"):
                if len(c) >= 2 and (c[1].isdigit() or c[1] == "未定"):
                    # 開示話が「未定」の語は、どの話でも止める（開示話が決まるまで）
                    self.secret[c[0]] = (int(c[1]) if c[1].isdigit() else 10 ** 6, c[2] if len(c) > 2 else "")

    def segment(self, run, kana_after=False):
        """run を登録語（2字以上）・接辞・数字で分解する。分解できなければ None。
        kana_after: 連なりの直後が平仮名（送り仮名）なら、末尾の一字は動詞・形容詞の語幹として認める"""
        n = len(run)
        best = [None] * (n + 1)
        best[0] = []
        for i in range(n):
            if best[i] is None:
                continue
            for j in range(n, i, -1):
                piece = run[i:j]
                ok = (piece in self.terms) or \
                     (len(piece) == 1 and (piece in AFFIX or piece in NUM)) or \
                     (len(piece) == 1 and kana_after and j == n and i > 0) or \
                     (all(ch in NUM for ch in piece))
                if ok and (best[j] is None or len(best[j]) > len(best[i]) + 1):
                    best[j] = best[i] + [piece]
        return best[n]

    def check(self, text, ep=None):
        body = body_of(text)
        unreg, bad, cond, secret = Counter(), Counter(), Counter(), Counter()
        ctx = defaultdict(list)
        for m in RUN.finditer(body):
            run = m.group(0)
            if len(run) < 2:
                # 一字の語も、登録簿で不可・条件なら数える（例：条件の「港」）
                v = self.terms.get(run)
                if v and v[0] == "不可":
                    bad[run] += 1
                elif v and v[0] == "条件":
                    cond[run] += 1
                continue
            nxt = body[m.end(): m.end() + 1]
            seg = self.segment(run, kana_after=okurigana(nxt))
            if seg is None:
                unreg[run] += 1
                if len(ctx[run]) < 2:
                    ctx[run].append(body[max(0, m.start() - 12): m.end() + 12].replace("\n", " "))
                continue
            for p in seg:
                v = self.terms.get(p)
                if v and v[0] == "不可":
                    bad[p] += 1
                elif v and v[0] == "条件":
                    cond[p] += 1
        # 片仮名の語（2字以上）も登録された語だけを通す（時代に合わない外来語を防ぐ。I-4）
        for m in KATA.finditer(body):
            w = m.group(0)
            if w not in self.terms:
                unreg[w] += 1
                if len(ctx[w]) < 2:
                    ctx[w].append(body[max(0, m.start() - 12): m.end() + 12].replace("\n", " "))
            elif self.terms[w][0] == "不可":
                bad[w] += 1
            elif self.terms[w][0] == "条件":
                cond[w] += 1
        # 不可・秘匿の語は、連なりの途中に埋もれていても拾う
        flat = re.sub(r"\s", "", body)
        for w, v in self.terms.items():
            if v[0] == "不可" and w not in bad and flat.count(w):
                # 不可の語を含む、より長い登録語（不可でないもの。例：条件の「陣羽織」の中の「羽織」）の中の出現は数えない
                masked = flat
                for lw, lv in self.terms.items():
                    if len(lw) > len(w) and w in lw and lv[0] != "不可":
                        masked = masked.replace(lw, "＿" * len(lw))
                if masked.count(w):
                    bad[w] += masked.count(w)
        if ep is not None:
            for w, (open_ep, why) in self.secret.items():
                if ep < open_ep and flat.count(w):
                    secret[w] += flat.count(w)
        return unreg, bad, cond, secret, ctx


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--ep", type=int, help="話数（秘匿の開示の判定に使う。省略時はファイル名から）")
    ap.add_argument("--candidates", action="store_true")
    ap.add_argument("--merge")
    ap.add_argument("--plan", action="store_true",
                    help="設計書の照合：不可は全文で ERROR。未登録は「」の中（本文になる台詞・語）だけ ERROR、地の説明は INFO。秘匿は INFO（設計書は読者に出ない）")
    a = ap.parse_args()
    reg = Registry(a.work)

    if a.merge:
        from law import stop_if_halted
        # フェーズ0（正本の構築）の間だけは、停止中でも登録簿への書き込みを通す（WORK.md の「- phase0: true」）。
        # 推敲の工程（Step0 の登録など）では、停止中は止まる
        from law import phase0
        _p0 = phase0(a.work)   # 推敲稿が一つも無い間だけ（law.phase0）
        if not _p0:
            stop_if_halted(a.work, "vocab.py --merge（正本の登録簿への書き込み）")
        g = reg.m / "語彙/一般語.tsv"
        g.parent.mkdir(parents=True, exist_ok=True)
        have = set(reg.terms)
        add, held = [], []
        for line in Path(a.merge).read_text(encoding="utf-8").splitlines():
            c = line.split("\t")
            if len(c) >= 2 and c[0] and not line.startswith("#") and c[0] != "語" and c[0] not in have:
                if c[1] not in ("可", "条件", "不可"):
                    sys.exit(f"判定が不正：{line}")
                c = (c + [""] * 5)[:5]
                if c[3] != "確":
                    held.append(f"{c[0]}（確度 {c[3] or '空'}）：一般語に入れない。推敲者が確かめ、必要ならユーザーに諮る")
                    continue
                if any(k in c[4] for k in ("船", "制度", "物", "地名", "人名", "家名", "寺社城")):
                    held.append(f"{c[0]}（分類 {c[4]}）：分野の語・固有名は 03_世界 のカードか 05_実体 に登録する（一般語に入れない）")
                    continue
                add.append("\t".join(c))
                have.add(c[0])
        with g.open("a", encoding="utf-8") as fh:
            if g.stat().st_size == 0:
                fh.write("# 語\t判定\t用法・代替\t確度\t登録\n")
            fh.write("".join(x + "\n" for x in add))
        print(f"{len(add)}語を {g} に足した")
        for h in held:
            print(f"[保留] {h}")
        return

    if a.candidates:
        tot, ctxs, first = Counter(), {}, {}
        for f in a.files:
            u, _, _, _, ctx = reg.check(Path(f).read_text(encoding="utf-8"))
            for w, c in u.items():
                tot[w] += c
                first.setdefault(w, Path(f).stem)
                ctxs.setdefault(w, ctx[w])
        print("語\t出現\t初出\t文脈")
        for w, c in sorted(tot.items(), key=lambda x: (first[x[0]], -x[1])):
            print(f"{w}\t{c}\t{first[w]}\t{' ／ '.join(ctxs[w])}")
        return

    failed = False
    if reg.conflicts:
        failed = True
        print("## 正本の食い違い（同じ語の判定が二か所で違う）")
        for c in reg.conflicts:
            print(f"- [ERROR] {c}")
    for f in a.files:
        ep = a.ep
        if ep is None:
            m = re.search(r"ep(\d+)", Path(f).stem)
            ep = int(m.group(1)) if m else None
        _txt = Path(f).read_text(encoding="utf-8")
        u, bad, cond, sec, ctx = reg.check(_txt, ep)
        print(f"## {f}（語彙の照合{'・設計書' if a.plan else ''}）")
        if a.plan:
            # 「」『』の中は本文に入る台詞・語・書名：未登録と秘匿は ERROR。その外（設計の説明）は INFO
            quoted = "\n".join(re.findall(r"「([^」\n]*)」|『([^』\n]*)』", _txt) and [x or y for x, y in re.findall(r"「([^」\n]*)」|『([^』\n]*)』", _txt)])
            _q = reg.check(quoted, ep) if quoted else (Counter(), Counter(), Counter(), Counter(), {})
            uq, secq = _q[0], _q[3]
            meta = [w for w in u if w not in uq]
            if meta:
                print(f"- [INFO] 設計の説明の未登録の語 {len(meta)}種（本文に入れる前に登録する）：" + "、".join(meta[:30]))
            sec_meta = [w for w in sec if w not in secq]
            if sec_meta:
                print(f"- [INFO] 「」の外の秘匿の語（設計の指示では可。本文に出さない）：" + "、".join(sec_meta))
            u, sec = uq, secq
        for w, c in bad.most_common():
            v = reg.terms[w]
            print(f"- [ERROR] 不可「{w}」{c}回：{v[1]}（{v[3]}）")
        for w, c in sec.most_common():
            print(f"- [ERROR] 秘匿「{w}」{c}回：開示は" + (f"第{reg.secret[w][0]}話" if reg.secret[w][0] < 10 ** 6 else "未定") + "（04_秘匿.md）")
        if u:
            print(f"- [ERROR] 未登録の語 {len(u)}種：" + "、".join(f"{w}×{c}" for w, c in u.most_common()))
            print("  → 正本（03_世界の語彙／語彙/一般語.tsv／実体カード）に登録してから使う。審査は --candidates で")
        for w, c in cond.most_common():
            v = reg.terms[w]
            print(f"- [CHECK] 条件「{w}」{c}回：{v[1]}")
        if not (bad or sec or u):
            print("- [INFO] 未登録・不可・秘匿の語なし")
        failed = failed or bool(bad or sec or u)
        print()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
