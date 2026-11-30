# -*- coding: utf-8 -*-
"""萬國星空｜英文版字幕排版：排版稿 → 黑框＋粗體標題＋內文（關鍵詞上色）的位置與 Canva ops

照 Kim 在 EN01 手排的樣子：半透明黑框（圓角 51）；標題粗體白字；內文一般粗細、短行靠左，
關鍵詞用跟畫面上那個標籤一樣的顏色；一頁一個框，框貼著字寬，放在不壓標籤與星座連線的地方。
英文版不複製頁：卡 07 已經把每一頁的字放好了（72 px 粗體標題＋44 px 內文），這裡把那兩塊字換成排版過的。

排版稿：05_素材/{集}/_英文版/EN{nn}_排版稿.md
    ## 鏡頭02結束＝鏡頭03開始          ← 中文頁名（EN{nn}_Canva逐頁文字.csv 的「頁名」，一個字都不能差）
    版位：下｜靠左                     ← 選填：上／下／中／自動；靠左／靠右／置中（預設自動：照 csv 的位置欄，避開標籤）
    字級：自動                         ← 選填：大／中／小／特小／自動（自動＝放得下的最大那一級）
    # The Seven Sisters                ← 「# 」開頭＝標題（粗體）
    The West calls it                  ← 其他＝內文，一行就是畫面上的一行
    > {the Pleiades|amber}:            ← 「> 」開頭＝縮排一階（「>> 」兩階）
    the {Seven Sisters|amber*}.        ← {字|顏色}＝關鍵詞；顏色後面加 * ＝粗體
    （空行＝段落之間多空半行；「同上」＝跟上一頁排得一模一樣）
  顏色：white amber gold cream orange cyan sky blue green purple red pink grey（見 PALETTE）

不用 Canva 的檢查（卡 15）：
  python3 gen_typeset_en.py EN02 --check       字有沒有跟 csv 對上、每一行放不放得下、關鍵詞前面的字會不會太長
  python3 gen_typeset_en.py EN02 --preview     出預覽圖到 _英文版/_排版預覽/

放進 Canva（卡 16）。「設計檔」＝read-design（open_transaction＝true、fields＝["design_content"]）存下來的 .txt：
  python3 gen_typeset_en.py EN02 --scan 設計檔…
      每一頁找到沒有、能不能排（找得到卡 07 放的那兩塊字才排；已經有黑框＝手排過，跳過）
  python3 gen_typeset_en.py EN02 --build 設計檔… [--thumbs 頁號=縮圖.png …]
      每一頁要送的 ops 寫到 _英文版/_卡16進度/ops/b1.json、b2.json…（一批最多 6 頁，子代理照
      開工指令/14a_Canva排版_子代理說明.md 送）。有縮圖才看得到星座連線。已經排對的頁不再出 ops；
      加 --redo＝已經排好（還沒換字型）的頁也重排一次
  python3 gen_typeset_en.py EN02 --verify 設計檔…
      放完之後逐頁核對每個詞的字、粗細、顏色

字寬：連接器加的字是預設字型，字寬跟 Arial 一樣（量過，這裡用 Liberation Sans 算，不算 kerning）。
Kim 之後會按「全部變更」換成品牌字，品牌字窄約 9–11%（F、F_BOLD；數字反而寬一點）。
一行有好幾段（一般字＋關鍵詞）時：第一段放在靠右對齊的固定寬度框裡，字尾釘在它跟第二段的交界，
所以這個交界在兩種字型下都剛好；第二段以後照品牌字的寬度接。換字型之前，行首會比別行偏左一點、
第三段以後會稍微貼著前一段，換了就對。
"""
import csv, glob, json, math, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_typeset as G

ROOT = os.path.dirname(HERE)
PALETTE = {
    "white": "#ffffff", "amber": "#ffc94a", "gold": "#ffde59", "cream": "#fff7ad", "orange": "#f2b134",
    "cyan": "#66f6ff", "sky": "#6fc7ff", "blue": "#6fa8ff", "green": "#7bd88f", "purple": "#b78aff",
    "red": "#ff6b6b", "pink": "#ff66c4", "grey": "#d2d2d2",
}
TIERS = [("大", 84, 66), ("中", 72, 58), ("小", 62, 50), ("特小", 54, 44)]     # 名稱、標題字級、內文字級（量自 EN01）
LH_HEAD, LH_BODY = 1.15, 1.3
F = 0.905                                # 品牌字的字寬 ÷ 預設字的字寬（量自 EN01 的縮圖）：一般字 0.90–0.914
F_BOLD, F_DIGIT = 0.892, 1.05            # 粗體 0.886–0.898；數字在品牌字裡比較寬（"About 15" 量到 0.956）
PANEL = dict(radius=51, opacity=0.75, color="#000000", min_w=420, max_w=995, left=34, right=1046)
PAD_X, PAD_Y, HEAD_GAP = 40, 46, 30      # 框內左右、上下留白；標題與內文之間
TOP_Y, BOTTOM_Y = 150, 1780              # 框在上方時的上緣；在下方時的下緣（EN01：140–167、1773–1812）
INDENT = 1.6                             # 縮排一階＝幾個內文字級
MID_MAX = 9.0                            # 同一行裡，第一段與某個詞之間夾的字最寬幾個字級（第一段的字尾是釘住的；
                                         # 後面每個交界都靠字寬估，夾得越長，換字型前後越對不準）
DEFAULT_FONT = "YACgEZ1cb1Q,0"           # 連接器加的字的 fontRef
LS = "/usr/share/fonts/truetype/liberation/LiberationSans-{}.ttf"
SEG = re.compile(r"\{([^{}|]+)\|([a-z]+)(\*?)\}")
norm = lambda t: re.sub(r"\s+", " ", t or "").strip()
_adv = {}


def measure(text, size, bold=False):
    """預設字型（Arial 字寬）的寬度：逐字加總，不算 kerning（跟 Canva 回報的寬度一樣）。
    字寬表在 arial_widths.json（取自 Liberation Sans，千分之一字級），不靠這台機器裝了什麼字型"""
    if not _adv:
        raw = json.load(open(os.path.join(HERE, "arial_widths.json"), encoding="utf-8"))
        for key, groups in raw.items():
            _adv[key] = {ch: int(w) / 1000 for w, chars in groups.items() for ch in chars}
    table = _adv["Bold" if bold else "Regular"]
    return sum(table.get(ch, 1.0 if ord(ch) > 0x2E7F else 0.556) for ch in text) * size


def brand(text, size, bold=False):
    """換成品牌字之後大概多寬（位置照這個寬度接）"""
    measure("", size, bold)
    table, f = _adv["Bold" if bold else "Regular"], (F_BOLD if bold else F)
    return sum(table.get(ch, 1.0 if ord(ch) > 0x2E7F else 0.556) * (F_DIGIT if ch.isdigit() else 1.0 if ord(ch) > 0x2E7F else f)
               for ch in text) * size


def folder(en):
    hit = glob.glob(os.path.join(ROOT, "05_素材", "*", "_英文版", f"{en}_Canva逐頁文字.csv"))
    if not hit:
        raise SystemExit(f"找不到 {en}_Canva逐頁文字.csv（先跑 gen_en_pages.py）")
    return os.path.dirname(hit[0])


def csv_rows(en, d):
    return {r["頁名"].strip(): r for r in csv.DictReader(open(os.path.join(d, f"{en}_Canva逐頁文字.csv"), encoding="utf-8-sig"))}


def parse(en, d):
    path = os.path.join(d, f"{en}_排版稿.md")
    secs, cur = [], None
    for raw in open(path, encoding="utf-8").read().split("\n"):
        ln = raw.rstrip()
        m = re.match(r"##\s*(?:p\d+｜)?(.+)$", ln.strip())
        if m:
            cur = dict(title=m.group(1).strip(), side="自動", align="自動", tier="自動", lines=[])
            secs.append(cur)
            continue
        s = ln.strip()
        if cur is None:                                                      # 第一個「## 」之前的說明文字
            continue
        if s.startswith("版位："):
            for x in re.split(r"[｜|、\s]+", s.split("：", 1)[1]):
                if x in ("上", "下", "中", "自動"):
                    cur["side"] = x
                elif x in ("靠左", "靠右", "置中"):
                    cur["align"] = x
        elif s.startswith("字級："):
            cur["tier"] = s.split("：", 1)[1].strip()
        elif s == "同上":
            cur["lines"] = [dict(x) if x else None for x in secs[-2]["lines"]] if len(secs) > 1 else []
            cur["same"] = True                                                # 跟上一頁同一個字級、同一個位置
            for k in ("side", "align", "tier"):
                cur[k] = secs[-2][k] if len(secs) > 1 else cur[k]
        elif not s:
            if cur["lines"] and cur["lines"][-1] is not None:
                cur["lines"].append(None)                                    # 空行＝段落間距
        else:
            kind = "body"
            if s.startswith("# "):
                kind, s = "head", s[2:].strip()
            indent = 0
            while s.startswith(">"):
                indent, s = indent + 1, s[1:].lstrip()
            segs, pos, gap = [], 0, False
            pieces = []
            for m in SEG.finditer(s):
                pieces.append((s[pos:m.start()], None))
                pieces.append((m.group(1), (m.group(2), bool(m.group(3)))))
                pos = m.end()
            pieces.append((s[pos:], None))
            for text, kw in pieces:
                if kw is None:
                    lead, trail, text = text[:1].isspace(), text[-1:].isspace(), text.strip()
                    if not text:
                        gap = gap or lead or trail
                        continue
                    segs.append(dict(text=text, color="white", bold=False, kw=False, space=gap or lead))
                    gap = trail
                else:
                    segs.append(dict(text=text.strip(), color=kw[0], bold=kw[1], kw=True, space=gap))
                    gap = False
            cur["lines"].append(dict(kind=kind, indent=indent, segs=segs))
    for sec in secs:
        while sec["lines"] and sec["lines"][-1] is None:
            sec["lines"].pop()
    return secs


def text_of(sec, kind):
    out = []
    for ln in sec["lines"]:
        if ln and ln["kind"] == kind:
            out.append("".join((" " if s["space"] and i else "") + s["text"] for i, s in enumerate(ln["segs"])))
    return norm(" ".join(out))


# ───────── 位置 ─────────

def compose(sec, hs, bs):
    """→ (items, 預設字型下最右邊到哪, 總高)。x、y 都從框內左上角算起；x 照品牌字的寬度（× F）接"""
    items, y, right, prev = [], 0.0, 0.0, None
    for ln in sec["lines"]:
        if ln is None:
            y += bs * LH_BODY * 0.45
            continue
        size, lh = (hs, LH_HEAD) if ln["kind"] == "head" else (bs, LH_BODY)
        if prev == "head" and ln["kind"] == "body":
            y += HEAD_GAP
        x = ln["indent"] * INDENT * bs
        for i, s in enumerate(ln["segs"]):
            bold = s["bold"] or ln["kind"] == "head"
            if s["space"] and i:
                x += brand(" ", size, bold)
            w = measure(s["text"], size, bold)
            it = dict(text=s["text"], color=PALETTE[s["color"]], bold=bold, size=size, lh=lh, x=x, y=y, w=w,
                      wb=brand(s["text"], size, bold), kind=ln["kind"], box=None)
            if i == 0 and len(ln["segs"]) > 1:
                # 一行有好幾段：第一段放進一個「靠右對齊」的固定寬度文字框，右緣釘在它跟第二段的交界。
                # 這樣不管是預設字還是品牌字，第一段的字尾都剛好接著第二段；只有行首會跟著字寬略為左右移
                it["box"] = math.ceil(w * 1.12 + 20)
                right = max(right, x + it["wb"])
            else:
                right = max(right, x + w)
            items.append(it)
            x += it["wb"]
        y += size * lh
        prev = ln["kind"]
    return items, right, y


def layout(sec, hint, busy=(), smap=None):
    """選字級與位置。回傳 (說明, panel dict, items（絕對座標）, 警告)。
    busy、smap 給 list 的話＝連續幾頁放同一段字（「同上」）：選一個每一頁都不壓東西的位置，回傳每頁一份"""
    if isinstance(busy, list) and busy and isinstance(busy[0], list):
        group = list(zip(busy, smap))
    else:
        group = [(busy, smap)]
    tiers = [t for t in TIERS if sec["tier"] in ("自動", "", t[0])] or TIERS
    best = None
    for rank, (name, hs, bs) in enumerate(tiers):
        items, right, h = compose(sec, hs, bs)
        W = max(PANEL["min_w"], math.ceil(right + 2 * PAD_X))
        if W > PANEL["max_w"]:
            continue                                                         # 這一級太寬，試小一級
        H = h + 2 * PAD_Y
        xs = {"靠左": [PANEL["left"]], "靠右": [PANEL["right"] - W], "置中": [(1080 - W) / 2]}.get(sec["align"]) or \
            [PANEL["left"], PANEL["right"] - W] + ([(1080 - W) / 2] if W < 900 else [])
        ys = {"上": [TOP_Y], "下": [BOTTOM_Y - H]}.get(sec["side"]) or \
            ([] if sec["side"] == "中" else [TOP_Y, BOTTOM_Y - H]) + list(range(TOP_Y, int(BOTTOM_Y - H) + 1, 10))
        want = sec["side"] if sec["side"] in ("上", "下") else hint
        for xi, x in enumerate(xs):
            for yi, y in enumerate(ys):
                dmg = 0.0
                for b, sm in group:
                    cov = G._cover((x, y, W, H), b)[0]
                    fig = G._fig(sm, (x, y, W, H))
                    dmg += 0.0 if cov < 0.04 and fig < G.FIG_OK else G.W_LABEL * cov + G.W_FIG * fig
                half = "上" if y + H / 2 < 960 else "下"
                pref = xi + (0 if sec["side"] == "中" or yi < 2 else 2) + (3 if want in ("上", "下") and half != want else 0)
                key = (dmg > 0, round(dmg + (rank * 6 if dmg else 0), 3), rank, pref)
                if best is None or key < best[0]:
                    best = (key, name, x, y, W, H, items)
        if best and not best[0][0] and best[1] == name:
            break                                                            # 這一級放得下、沒壓到東西，就用它
    if best is None:
        raise SystemExit(f"✗ 「{sec['title']}」最小的字級也放不下（有一行太長）")
    _, name, x, y, W, H, items = best
    where = ("上" if y <= TOP_Y + 5 else "下" if y >= BOTTOM_Y - H - 5 else "中") + \
        ("・靠左" if x <= PANEL["left"] + 1 else "・靠右" if x >= PANEL["right"] - W - 1 else "・置中")
    panel = dict(left=round(x, 1), top=round(y, 1), width=round(W, 1), height=round(H, 1))
    out = [dict(it, vleft=round(x + PAD_X + it["x"], 1), top=round(y + PAD_Y + it["y"], 1),
                left=round(x + PAD_X + it["x"] + (it["wb"] - it["box"] if it["box"] else 0), 1)) for it in items]
    warns = []
    for b, sm in group:
        cov, names = G._cover((x, y, W, H), b)
        fig = G._fig(sm, (x, y, W, H))
        warn = []
        if cov >= 0.04:
            warn.append("黑框會壓到標籤" + (f"（{'、'.join(names)}）" if names else "的邊緣"))
        if fig >= G.FIG_OK:
            warn.append(f"黑框會壓到星座連線（約 {fig} 點）")
        warns.append(warn)
    if len(group) > 1:
        return f"{where}・字級{name}", panel, out, warns
    return f"{where}・字級{name}", panel, out, warns[0]


def page_ops(panel, items, pid):
    w, h = panel["width"], panel["height"]
    add = [{"type": "insert_shape", "page_id": pid, "left": panel["left"], "top": panel["top"], "width": w, "height": h,
            "path": f"M0 0H{w:g}V{h:g}H0Z", "view_box_width": w, "view_box_height": h, "color": PANEL["color"],
            "opacity": PANEL["opacity"], "corner_rounding": PANEL["radius"], "stroke_weight": 0}]
    fmt = []
    for it in items:
        op = {"type": "add_text", "page_id": pid, "text": it["text"], "left": it["left"], "top": it["top"]}
        if it["box"]:
            op["width"] = it["box"]                           # 固定寬度的框，字靠右：右緣＝跟下一段的交界
        add.append(op)
        fmt.append({"font_size": it["size"], "color": it["color"], "font_weight": "bold" if it["bold"] else "normal",
                    "text_align": "end" if it["box"] else "start", "line_height": it["lh"]})
    return add, fmt


# ───────── 設計檔 ─────────

def page_key(title):
    m = re.match(r"EN\d+\s+p\d+\s+(.+?)\s+—", title or "")
    return (m.group(1) if m else (title or "")).strip()


HEAD_SIZES, BODY_SIZES = {t[1] for t in TIERS}, {t[2] for t in TIERS}
COLORS = set(PALETTE.values())


def sort_page(page, sec, row):
    """ours＝這支程式放的字（字在排版稿裡、字級是那幾級之一、顏色在色表裡；或剛加還沒設樣式的）｜panels 黑框
    ｜old＝卡 07 放的標題與內文那兩塊（字跟 csv 一樣）｜busy＝其他的字與形狀（標籤、標籤底框），黑框要避開"""
    segs = {s["text"] for ln in sec["lines"] if ln for s in ln["segs"]}
    olds = {norm(row.get("英文字卡")), norm(row.get("英文字幕"))} - {""}
    r = dict(ours=[], panels=[], old=[], busy=[])
    for e in page["els"]:
        if e["type"] == "image":
            continue
        if e["type"] == "text":
            raw = (e["size"], e["weight"], e["color"]) == (16, "normal", "#000000")
            styled = e["color"] in COLORS and e["size"] in (HEAD_SIZES | BODY_SIZES) and e["weight"] in ("normal", "bold")
            if e["text"] in segs and e.get("regs", 1) <= 1 and (raw or styled) and norm(e["text"]) not in olds:
                r["ours"].append(e)
            elif norm(e["text"]) in olds:
                r["old"].append(e)
            else:
                r["busy"].append(e)
        elif e["type"] == "shape" and e.get("fill") == "#000000" and 0.6 <= e["opacity"] <= 0.9 and e["width"] >= 300:
            r["panels"].append(e)
        elif e["type"] == "shape" and e["top"] + e["height"] > 250 and e["top"] < 1700 and e["width"] < 1081:
            r["busy"].append(e)                                              # 標籤底框之類
    # 排版稿的某一行剛好跟卡 07 那一塊字一模一樣（例：只有一行的標題）：字一樣、樣式也可能一樣，
    # 靠位置分——在黑框裡的是這張卡放的，在外面的是卡 07 的
    if r["panels"] and r["ours"]:
        for e in r["old"][:]:
            cx, cy = e["left"] + e["width"] / 2, e["top"] + e["height"] / 2
            if e["text"] in segs and any(p["left"] <= cx <= p["left"] + p["width"] and p["top"] <= cy <= p["top"] + p["height"]
                                         for p in r["panels"]):
                r["old"].remove(e)
                r["ours"].append(e)
    return r


def expected(sec):
    return [(s["text"], "bold" if (s["bold"] or ln["kind"] == "head") else "normal", PALETTE[s["color"]], ln["kind"])
            for ln in sec["lines"] if ln for s in ln["segs"]]


def page_state(so, sec):
    miss, extra = expected(sec), []
    for e in so["ours"]:
        hit = next((m for m in miss if m[0] == e["text"] and m[1] == e["weight"] and m[2] == e["color"]
                    and e["size"] in (HEAD_SIZES if m[3] == "head" else BODY_SIZES)), None)
        if hit:
            miss.remove(hit)
        else:
            extra.append(e)
    bad = []
    if miss:
        bad.append("少了：" + "、".join(m[0] for m in miss))
    if extra:
        bad.append("多了或不對：" + "、".join(f"{e['text']}（{e['size']:g} px {e['weight']} {e['color']}）" for e in extra))
    if so["old"]:
        bad.append("卡 07 的字還在")
    if len(so["panels"]) != 1:
        bad.append(f"黑框 {len(so['panels'])} 個")
    return not bad, bad


def survey(en, d, secs, pages):
    rows = csv_rows(en, d)
    by = {}
    for p in pages:
        by.setdefault(page_key(p["title"]), []).append(p)
    out = []
    for sec in secs:
        ps, row = by.get(sec["title"], []), rows.get(sec["title"], {})
        st = dict(sec=sec, row=row, page=ps[0] if ps else None, so=None, todo=None)
        if not ps:
            st["status"] = "找不到這個頁名，跳過"
        else:
            so = st["so"] = sort_page(ps[0], sec, row)
            need = sum(1 for k in ("英文字卡", "英文字幕") if norm(row.get(k)))
            brand = any(e.get("font") and e["font"] != DEFAULT_FONT for e in so["ours"])
            if so["ours"]:
                ok, bad = page_state(so, sec)
                st["status"], st["todo"] = ("已排好" + ("（已換字型）" if brand else ""), None) if ok else \
                    (("跳過：換過字型之後字不齊（手動改過？）" + "；".join(bad), None) if brand else ("要重排：" + "；".join(bad), "排"))
            elif so["panels"]:
                st["status"] = "跳過：這一頁已經有黑框＝手排過"
            elif len(so["old"]) >= need and need:
                st["status"], st["todo"] = "可以排", "排"
            else:
                st["status"] = "跳過：找不到卡 07 放的字（已經手排過，或 csv 的字跟設計裡不一樣）"
        out.append(st)
    return out


def _busy(so):
    out = []
    for e in so["busy"]:
        if e["type"] == "text":
            w = min(e["width"], measure(e["text"], e["size"] or 40) + 8)
            x = e["left"] + (e["width"] - w) / 2 if e["align"] == "center" else e["left"] + e["width"] - w if e["align"] == "end" else e["left"]
            out.append((x, e["top"], w, e["height"], e["opacity"], e["text"]))
        else:
            out.append((e["left"], e["top"], e["width"], e["height"], 1.0, "標籤底框"))
    return out


def _smap(so, path):
    return G.structure_map(path, [(e["left"], e["top"], e["width"], e["height"])
                                  for k in ("ours", "panels", "old", "busy") for e in so[k]]) if path else None


def load_thumbs(d, pages, given):
    box = os.path.join(d, "_卡16進度", "thumbs")
    by_no = {p["no"]: p["id"] for p in pages}
    for no, path in given.items():
        if no not in by_no:
            raise SystemExit(f"--thumbs：設計檔裡沒有第 {no} 頁")
        os.makedirs(box, exist_ok=True)
        shutil.copyfile(path, os.path.join(box, by_no[no] + ".png"))
    return {f[:-4]: os.path.join(box, f) for f in os.listdir(box) if f.endswith(".png")} if os.path.isdir(box) else {}


def hint_of(row):
    pos = (row.get("位置") or "").lower()
    return "上" if "top" in pos else "下" if "bottom" in pos else ""


def cmd_scan(en, d, secs, pages):
    sv = survey(en, d, secs, pages)
    for st in sv:
        print(f"{st['sec']['title']}｜設計第 {st['page']['no'] if st['page'] else '—'} 頁｜{st['status']}")
    todo = [st["page"]["no"] for st in sv if st["todo"]]
    print(f"設計檔 {len(pages)} 頁；要排 {len(todo)} 頁" + (f"；取縮圖用的頁號 thumbnail_pages={json.dumps(todo)}" if todo else ""))
    return 0


def cmd_build(en, d, secs, pages, thumbs, redo=False):
    out_dir = os.path.join(d, "_卡16進度", "ops")
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)
    recs, done = [], 0
    sv = survey(en, d, secs, pages)
    if redo:
        for st in sv:
            if st["status"] == "已排好":
                st["status"], st["todo"] = "重排（--redo）", "排"
    groups = []                                               # 連續幾頁同一段字（同上）且都要排 → 一起選位置
    for st in sv:
        if st["todo"] and st["sec"].get("same") and groups and groups[-1][-1] is prev and prev["todo"]:
            groups[-1].append(st)
        elif st["todo"]:
            groups.append([st])
        prev = st
    plan = {}
    for grp in groups:
        busys = [_busy(st["so"]) for st in grp]
        smaps = [_smap(st["so"], thumbs.get(st["page"]["id"])) for st in grp]
        if len(grp) == 1:
            plan[id(grp[0])] = layout(grp[0]["sec"], hint_of(grp[0]["row"]), busys[0], smaps[0])
        else:
            where, panel, items, warns = layout(grp[0]["sec"], hint_of(grp[0]["row"]), busys, smaps)
            for st, w in zip(grp, warns):
                plan[id(st)] = (where, panel, items, w)
    for st in sv:
        sec, page, so = st["sec"], st["page"], st["so"]
        if not st["todo"]:
            done += st["status"].startswith("已排好")
            print(f"{sec['title']}｜{st['status']}")
            continue
        where, panel, items, warn = plan[id(st)]
        add, fmt = page_ops(panel, items, page["id"])
        dele = [{"type": "delete_element", "locator_id": e["id"]} for k in ("old", "ours", "panels") for e in so[k]]
        recs.append(dict(page_no=page["no"], page_id=page["id"], 頁名=sec["title"], status="要排", 位置=where, panel=panel, 提醒=warn,
                         edit1=dele + add, n_text=len(fmt), texts=[it["text"] for it in items], format=fmt))
        print(f"{sec['title']}｜第 {page['no']} 頁｜{where}｜" + ("；".join(warn) if warn else "沒壓到東西")
              + ("" if thumbs.get(page["id"]) else "（沒給縮圖，只避開標籤）"))
    for k in range(0, len(recs), 6):
        batch = recs[k:k + 6]
        name = f"b{k // 6 + 1}.json"
        json.dump({"批": name[:-5], "pages": batch}, open(os.path.join(out_dir, name), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"→ {os.path.relpath(os.path.join(out_dir, name), ROOT)}：設計第 {'、'.join(str(r['page_no']) for r in batch)} 頁")
    print(f"{en}：要排 {len(recs)} 頁、已排好 {done} 頁")
    return 0


def cmd_verify(en, d, secs, pages):
    good = bad_n = skip = 0
    for st in survey(en, d, secs, pages):
        if st["status"].startswith("已排好"):
            good += 1
        elif st["so"] and st["so"]["ours"]:
            bad_n += 1
            print(f"✗ {st['sec']['title']}（設計第 {st['page']['no']} 頁）：{st['status']}")
        else:
            skip += 1
            print(f"－ {st['sec']['title']}：{st['status']}")
    print(f"{en}：{good} 頁對、{bad_n} 頁有問題、{skip} 頁沒排")
    return 1 if bad_n else 0


# ───────── 檢查、預覽 ─────────

def cmd_check(en, d, secs):
    rows, bad = csv_rows(en, d), 0
    for sec in secs:
        row = rows.get(sec["title"])
        if row is None:
            print(f"✗ 「{sec['title']}」不在 {en}_Canva逐頁文字.csv 的頁名裡")
            bad += 1
            continue
        for kind, col in (("head", "英文字卡"), ("body", "英文字幕")):
            mine, want = text_of(sec, kind), norm(row.get(col))
            if mine != want:
                print(f"✗ 「{sec['title']}」{'標題' if kind == 'head' else '內文'}跟 csv 不一樣\n    排版稿：{mine}\n    csv　：{want}")
                bad += 1
        for ln in sec["lines"]:
            if not ln:
                continue
            for s in ln["segs"]:
                if s["color"] not in PALETTE:
                    print(f"✗ 「{sec['title']}」沒有 {s['color']} 這個顏色（{s['text']}）")
                    bad += 1
        if any(s["color"] not in PALETTE for ln in sec["lines"] if ln for s in ln["segs"]):
            continue
        hs, bs = TIERS[-1][1], TIERS[-1][2]
        items, right, _ = compose(sec, hs, bs)
        if right + 2 * PAD_X > PANEL["max_w"]:
            wide = max(items, key=lambda it: it["x"] + it["w"])
            print(f"✗ 「{sec['title']}」有一行最小字級也放不下（{right:.0f} > {PANEL['max_w'] - 2 * PAD_X}）：…{wide['text']}")
            bad += 1
        for ln in sec["lines"]:
            if not ln:
                continue
            size = bs if ln["kind"] == "body" else hs
            mid = 0.0
            for i, s in enumerate(ln["segs"]):
                if i >= 2 and mid > MID_MAX * size:
                    print(f"✗ 「{sec['title']}」這一行太多段了：「{s['text']}」前面夾了 {mid / size:.1f} 個字級的字（上限 {MID_MAX:g}）。從這裡換行（可用「> 」縮排）")
                    bad += 1
                    break
                if i >= 1:
                    mid += measure(s["text"], size, s["bold"] or ln["kind"] == "head") + measure(" ", size)
        fit = next((t[0] for t in TIERS if compose(sec, t[1], t[2])[1] + 2 * PAD_X <= PANEL["max_w"]), "—")
        n = sum(1 for ln in sec["lines"] if ln)
        if n > 8:
            print(f"△ 「{sec['title']}」{n} 行，偏多（EN01 一頁最多 7 行）")
        sec["_fit"] = fit
    todo = [t for t, r in rows.items() if (norm(r.get("英文字幕")) or norm(r.get("英文字卡")))
            and (r.get("位置") or "").strip().lower() in ("top", "bottom") and t not in {s["title"] for s in secs}]
    if todo:
        print("△ csv 裡有字、排版稿沒寫的頁：" + "、".join(todo))
    print(f"{en}：{len(secs)} 頁；" + (f"{bad} 個要改的問題" if bad else "沒有要改的問題"))
    return bad


def _font(size, bold=False, cjk=False):
    from PIL import ImageFont
    cands = ([G.FONT.format("Bold" if bold else "Regular"), "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"] if cjk else []) + \
        [LS.format("Bold" if bold else "Regular"), "/usr/share/fonts/truetype/dejavu/DejaVuSans" + ("-Bold" if bold else "") + ".ttf"]
    for path in cands:
        try:
            return ImageFont.truetype(path, int(size)), path.endswith(".ttc")
        except Exception:
            pass
    raise SystemExit("這台機器沒有可以畫預覽的字型（Liberation Sans 或 DejaVu Sans）；--check 不受影響")


def preview(en, d, secs):
    from PIL import Image, ImageDraw
    out = os.path.join(d, "_排版預覽")
    os.makedirs(out, exist_ok=True)
    rows, thumbs = csv_rows(en, d), []
    for sec in secs:
        where, panel, items, _ = layout(sec, hint_of(rows.get(sec["title"], {})))
        im = Image.new("RGB", (1080, 1920), "#141a3c")
        dr = ImageDraw.Draw(im, "RGBA")
        dr.rounded_rectangle([panel["left"], panel["top"], panel["left"] + panel["width"], panel["top"] + panel["height"]],
                             PANEL["radius"], fill=(0, 0, 0, 190))
        for it in items:                                       # 字畫成品牌字的寬度（預設字壓窄 F 倍），看換字型之後的樣子
            f = _font(it["size"], it["bold"])[0]
            w, h = max(1, int(it["w"] + 4)), int(it["size"] * 1.4)
            tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(tile).text((0, it["size"] * (it["lh"] - 1) / 2), it["text"], font=f, fill=it["color"])
            tile = tile.resize((max(1, int(w * it["wb"] / max(it["w"], 1))), h))
            im.paste(tile, (int(it["vleft"]), int(it["top"])), tile)
        foot, has_cjk = _font(30, cjk=True)
        dr.text((30, 1860), f"{en}｜{sec['title']}｜{where}" if has_cjk else f"{en} #{len(thumbs) + 1}", font=foot, fill="#9aa3c7")
        thumbs.append(im.resize((270, 480)))
    cols = 6
    sheet = Image.new("RGB", (cols * 280 + 10, ((len(thumbs) + cols - 1) // cols) * 490 + 10), "#000000")
    for i, t in enumerate(thumbs):
        sheet.paste(t, (10 + (i % cols) * 280, 10 + (i // cols) * 490))
    path = os.path.join(out, f"{en}_排版總表.png")
    sheet.save(path)
    return path, len(thumbs)


def _files(a, flag):
    out = []
    for x in a[a.index(flag) + 1:]:
        if x.startswith("--"):
            break
        out.append(x)
    if not out:
        raise SystemExit(f"{flag} 後面要給設計檔的路徑（read-design 的結果存成的 .txt）")
    return out


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    en = a[0]
    d = folder(en)
    secs = parse(en, d)
    for flag in ("--scan", "--build", "--verify"):
        if flag in a:
            pages = G.load_design(_files(a, flag))
            if flag == "--scan":
                return cmd_scan(en, d, secs, pages)
            if flag == "--verify":
                return cmd_verify(en, d, secs, pages)
            given = {}
            if "--thumbs" in a:
                for x in _files(a, "--thumbs"):
                    no, _, p = x.partition("=")
                    if not os.path.exists(p):
                        raise SystemExit(f"找不到縮圖檔：{p}")
                    given[int(no)] = p
            return cmd_build(en, d, secs, pages, load_thumbs(d, pages, given), "--redo" in a)
    bad = cmd_check(en, d, secs)
    if "--preview" in a and not bad:
        path, n = preview(en, d, secs)
        print(f"預覽 {n} 頁 → {os.path.relpath(path, ROOT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
