# -*- coding: utf-8 -*-
"""萬國星空｜中文字幕排版：排版稿 → 每個詞的位置、字級、顏色（預覽圖＋Canva ops＋放完核對）

做法照 Kim 在 A-14 手排的樣子：半透明黑框，一般字白色 56 px，關鍵詞放大、加粗、上色，
一句最重要的話獨佔一行放到 96 px。一頁只放一兩句；一鏡的字不夠放就複製那一頁。

排版稿：05_素材/{集}/_v4大畫布/{EP}_排版稿.md
    > 標籤：甲、乙                       ← 選填：逐頁標籤座標.csv 裡沒有、但也是星名標籤的字（腳本才不會當成手排的字）
    ## 05｜鏡頭04結束＝鏡頭05開始        ← 鏡號｜頁名（頁名＝Canva 備註第一行）
    版位：自動                           ← 選填：上／下／自動（預設自動：避開那一頁的星名標籤與星座連線）
    天空開始轉
    {北斗七星|星}叫
    {Tukturjuit|名}
    ---                                  ← 換頁（同一鏡的下一頁＝複製那一頁）
    {馴鹿|物}，是
    {時鐘的指針|句}
  {字|類}：名＝原文名、星＝天體、地＝地名、人＝人與族群、數＝數字與時間、物＝物件動物概念、句＝重點句（獨佔一行）
  一行就是畫面上的一行。大括號外面是一般字。

不用 Canva 的檢查（卡 13）：
  python3 gen_typeset.py A-14 --check            每一行放不放得下、字有沒有跟逐字稿對上
  python3 gen_typeset.py A-14 --preview          出預覽圖到 _v4大畫布/_排版預覽/（每頁一張＋總表）
  python3 gen_typeset.py A-14 --pages            每一鏡要幾頁（要複製幾頁）、那一鏡的秒數照字數分給每一頁

放進 Canva（卡 14）。「設計檔」＝read-design（open_transaction＝true、fields＝["design_content"]，整份）的結果：
要開 transaction 才讀得到每個元素的位置與 id。結果很大，工具會自動存成一個 .txt 檔，把那個路徑給腳本
（頁數多就分段讀：page_indices 1–30、31–60…，幾個檔照頁序都給；頁號＝在檔裡的順序，所以要從第 1 頁連續讀到最後一頁）：
  python3 gen_typeset.py A-14 --scan 設計檔…
      每一鏡找到哪幾頁、能不能排（頁數夠不夠、有沒有 Kim 手排的字）、總頁數夠不夠；
      印出下一步要送的東西：merge-designs 的 insert_pages（複製頁），或 edit-design 的 reorder_page（把複本排到原頁後面）
  python3 gen_typeset.py A-14 --fit 設計檔… --thumbs 15=/路徑/a.png 17=/路徑/b.png [--fix]
      複製頁之前做：用設計裡實際的標籤位置和縮圖裡的星座連線，看每一頁的黑框放不放得下；
      放不下的頁拆成兩頁（總頁數 99 頁的額度內，最嚴重的先拆）。--fix＝把換頁直接寫進排版稿
      --thumbs＝頁號=那一頁的縮圖檔（read-design fields＝["thumbnails"] 存下來的 png；每一鏡的那一頁）。
      縮圖會照 page id 存到 _卡14進度/thumbs/，之後 --build 不用再給
  python3 gen_typeset.py A-14 --build 設計檔…
      每一頁要送的 ops 寫到 _v4大畫布/_卡14進度/ops/{鏡號}.json（子代理照 開工指令/14a_Canva排版_子代理說明.md 送）。
      已經排對的頁不會再出 ops（重跑＝只補沒排好的）
  python3 gen_typeset.py A-14 --verify 設計檔…
      放完之後逐頁核對：每個詞的字、字級、顏色對不對，卡 12 的素字刪了沒，有沒有多出來的字（打錯字會在這裡抓到）
  python3 gen_typeset.py A-14 --ops 05:2 PBxxx [--busy 左:上:寬:高,…]     單頁手動用：印一頁的 add／format

顏色是純色（連接器設不了漸層）：每一類一個顏色，之後在 Canva 用「全部變更」一次換成漸層。
"""
import csv, json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canva_ops

ROOT = os.path.dirname(HERE)
# 類別 → 字級、粗細、顏色（顏色取 Kim 在 A-14 用的那幾組 Canva 漸層的第一個色）
STYLES = {
    "":   dict(size=56, bold=False, color="#ffffff", name="一般字"),
    "名": dict(size=75, bold=True, color="#cdffd8", name="原文名（薄荷→藍）"),
    "星": dict(size=75, bold=True, color="#ffde59", name="天體（黃→橘）"),
    "地": dict(size=75, bold=True, color="#8c52ff", name="地名（紫→青）"),
    "人": dict(size=75, bold=True, color="#0cc0df", name="人與族群（青→黃）"),
    "數": dict(size=75, bold=True, color="#fff7ad", name="數字與時間（米→粉）"),
    "物": dict(size=75, bold=True, color="#ff66c4", name="物件、動物、概念（粉→黃）"),
    "句": dict(size=96, bold=True, color="#ff5757", name="重點句（紅→紫）"),
}
PANEL = dict(left=99.5, width=881, radius=48, opacity=0.75, color="#000000")   # Kim 手排的黑框
PAD_X, PAD_Y, GAP = 55, 44, 22        # 框內左右留白、上下留白、行與行之間
TOP_Y, BOTTOM_Y = 255, 1645           # 框在上方時的上緣；框在下方時的下緣（安全區 Y 250–1670）
MAX_H = 540                           # 一頁的黑框最高這麼高（約 4 行）；再高就擠不進標籤與山之間，要拆頁
NARROW_MIN = 420                      # 避不開標籤時，黑框可以縮到貼著字、靠左或靠右；最窄這麼寬
LATIN = 0.95                          # 拉丁字的寬度校正（2026-11-29 試做：Canva 預設字是 Noto Serif 量到的 0.82–0.91；品牌字較寬）
PUNCT = "，。：；、！？"
BASE, BOX = 0.918, 1.2                # 基線在文字框上緣往下 0.918 個字級；文字框高 1.2 個字級（量自 Kim 的頁）
MARGIN = 12                           # 黑框跟星名標籤至少隔這麼遠
W_LABEL, W_FIG, W_MID, W_NARROW = 100, 0.4, 2, 6   # 選位置的代價：蓋住一整個標籤、蓋住連線一個縮圖點、不在上下固定位置、縮窄
FIG_OK = 25                           # 黑框蓋到的連線少於這麼多縮圖點＝不算壓到
FONT = "/usr/share/fonts/opentype/noto/NotoSerifCJK-{}.ttc"
SEG = re.compile(r"\{([^{}|]+)\|([^{}|]*)\}")
STRIP = re.compile(r"[，。；：、！？「」『』（）\s—]")
strip = lambda t: STRIP.sub("", t or "")


def measure(text, size, bold):
    """文字寬度（px）。有 PIL 就量 Noto Serif（拉丁字多留 6%），沒有就用估的"""
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(FONT.format("Bold" if bold else "Regular"), int(size), index=3)
        if not re.search(r"[A-Za-z]", text):
            return f.getlength(text)
        return sum(f.getlength(ch) * (LATIN if ch.isascii() else 1.0) for ch in text)
    except Exception:
        return sum(size * (1.0 if ord(ch) > 0x2E7F else 0.3 if ch == " " else 0.58) for ch in text)


def parse(ep):
    d = canva_ops.folder(ep)
    path = os.path.join(d, f"{ep}_排版稿.md")
    shots, cur, extra = [], None, set()
    for lineno, raw in enumerate(open(path, encoding="utf-8").read().split("\n")):
        ln = raw.strip()
        m = re.match(r"##\s*(\S+?)｜(.+)$", ln)
        if m:
            cur = dict(code=m.group(1), title=m.group(2).strip(), side="自動", pages=[[]], src=[[]])
            shots.append(cur)
            continue
        m = re.match(r">?\s*標籤：(.+)$", ln)
        if m and cur is None:
            extra |= {x.strip() for x in m.group(1).split("、") if x.strip()}
            continue
        if cur is None or not ln or ln.startswith(("#", ">")):
            continue
        if ln.startswith("版位："):
            cur["side"] = ln.split("：", 1)[1].strip()
        elif re.fullmatch(r"-{3,}", ln):
            cur["pages"].append([])
            cur["src"].append([])
        else:
            segs, pos = [], 0
            for m in SEG.finditer(ln):
                if m.start() > pos:
                    segs.append((ln[pos:m.start()], ""))
                segs.append((m.group(1), m.group(2)))
                pos = m.end()
            if pos < len(ln):
                segs.append((ln[pos:], ""))
            segs = [(t, k) for t, k in segs if t.strip()]
            for i in range(len(segs) - 1):          # 外文關鍵詞後面的標點跟著它（字寬估不準，分開放會留一大格）
                (t, k), (t2, k2) = segs[i], segs[i + 1]
                m2 = re.match(rf"\s*[{PUNCT}—]+", t2)
                if k and not k2 and re.search(r"[A-Za-z]", t) and m2:
                    segs[i], segs[i + 1] = (t + m2.group(0).strip(), k), (t2[m2.end():], k2)
            cur["pages"][-1].append([(t.strip(), k) for t, k in segs if t.strip()])
            cur["src"][-1].append(lineno)
    for s in shots:
        s["src"] = [x for x, p in zip(s["src"], s["pages"]) if p]
        s["pages"] = [p for p in s["pages"] if p]
    parse.extra_labels = extra
    return d, shots


parse.extra_labels = set()


# ───────── 位置：黑框放哪裡 ─────────

def tight(left, top, width, height, text, size, align="center"):
    """星名標籤實際有字的範圍（文字框通常比字寬很多）"""
    w = min(width, measure(text, size or 50, False) + 8)
    x = left + (width - w) / 2 if align == "center" else left + width - w if align in ("end", "right") else left
    return (x, top, w, height)


def labels_of(ep, d, title):
    """沒有設計檔時（--check、--preview）：用 逐頁標籤座標.csv 估那一頁的星名標籤在哪。舊設計的標籤被移過，只能參考"""
    path = os.path.join(d, f"{ep}_逐頁標籤座標.csv")
    if not os.path.exists(path):
        return []
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if r["頁名"] == title:
            x, y, fs = float(r["中心X px"]), float(r["中心Y px"]), float(r["字級px"])
            w = measure(r["文字"], fs, False)
            out.append((x - w / 2, y - fs * 0.6, w, fs * 1.2, 1.0, r["文字"]))
    return out


def structure_map(path, masks=()):
    """縮圖裡的星座連線、圓圈、虛線（細而亮、連成一段的東西）。回傳 (積分圖, 縮圖一格＝畫面幾 px)；讀不到就 None。
    大塊的東西（山、魚叉桿、概念圖）和零星的小星點不算。masks＝已知的文字框（標籤另外算，這裡先遮掉）"""
    try:
        import numpy as np
        from PIL import Image, ImageFilter, ImageChops
        r, g, _ = Image.open(path).convert("RGB").split()
        im = ImageChops.lighter(r, g)                       # 天空是藍的；連線（黃白紅綠）在紅、綠兩個色版上最亮
        s = 1920 / im.height
        fg = np.asarray(ImageChops.subtract(im, im.filter(ImageFilter.MedianFilter(11))), dtype=np.int16) > 50
        for l, t, w, h in masks:
            fg[max(0, int(t / s) - 1):int((t + h) / s) + 2, max(0, int(l / s) - 1):int((l + w) / s) + 2] = False
        H, W = fg.shape
        keep, seen = np.zeros(fg.shape, dtype=np.int32), np.zeros_like(fg)
        ys, xs = np.nonzero(fg)
        for y0, x0 in zip(ys.tolist(), xs.tolist()):
            if seen[y0, x0]:
                continue
            stack, comp = [(y0, x0)], []
            seen[y0, x0] = True
            while stack:
                y, x = stack.pop()
                comp.append((y, x))
                for yy in (y - 1, y, y + 1):
                    for xx in (x - 1, x, x + 1):
                        if 0 <= yy < H and 0 <= xx < W and fg[yy, xx] and not seen[yy, xx]:
                            seen[yy, xx] = True
                            stack.append((yy, xx))
            cy, cx = [c[0] for c in comp], [c[1] for c in comp]
            if max(max(cy) - min(cy), max(cx) - min(cx)) + 1 >= 10:      # 連成 10 格（約 32 px）以上才算
                for y, x in comp:
                    keep[y, x] = 1
        integ = np.zeros((H + 1, W + 1), dtype=np.int64)
        integ[1:, 1:] = keep.cumsum(0).cumsum(1)
        return integ, s
    except Exception as e:
        print(f"（縮圖讀不到，只避開標籤：{path}｜{e}）", file=sys.stderr)
        return None


def _fig(smap, rect):
    if not smap:
        return 0
    integ, s = smap
    H, W = integ.shape[0] - 1, integ.shape[1] - 1
    x0, y0 = min(W, max(0, int(rect[0] / s))), min(H, max(0, int(rect[1] / s)))
    x1, y1 = min(W, max(0, int(math.ceil((rect[0] + rect[2]) / s)))), min(H, max(0, int(math.ceil((rect[1] + rect[3]) / s))))
    return int(integ[y1, x1] - integ[y0, x1] - integ[y1, x0] + integ[y0, x0])


def _cover(rect, busy):
    """黑框蓋住每個標籤多少（0–1，乘上標籤的不透明度），和被蓋到的標籤名"""
    L, T, W, H = rect
    tot, names = 0.0, []
    for b in busy:
        l, t, w, h = b[:4]
        ix = min(L + W, l + w + MARGIN) - max(L, l - MARGIN)
        iy = min(T + H, t + h + MARGIN) - max(T, t - MARGIN)
        if ix > 0 and iy > 0:
            f = (ix * iy) / ((w + 2 * MARGIN) * (h + 2 * MARGIN)) * (b[4] if len(b) > 4 else 1.0)
            tot += f
            if f >= 0.04 and len(b) > 5:
                names.append(b[5])
    return tot, names


def layout(lines, side, busy=(), smap=None, fixed=None):
    """回傳 (side, panel dict, [dict(text, kind, left, top, size, bold, color)], 警告)
    busy＝[(左, 上, 寬, 高, 權重, 名字)] 那一頁的星名標籤；smap＝structure_map() 的結果；fixed＝(左, 上, 寬) 直接指定黑框"""
    inner = PANEL["width"] - 2 * PAD_X
    rows, warn, h = [], [], PAD_Y
    for segs in lines:
        size = max(STYLES[k]["size"] for _, k in segs)
        widths = [measure(t, STYLES[k]["size"], STYLES[k]["bold"]) for t, k in segs]
        gaps = [0] + [(18 if re.search(r"[A-Za-z]", a[0]) and a[1] else 10) if (a[1] or b[1]) else 0
                      for a, b in zip(segs, segs[1:])]                       # 關鍵詞跟旁邊的字留一點空；外文後面多留一點
        total = sum(widths) + sum(gaps)
        if total > inner:
            warn.append(f"這一行太長（{total:.0f} > {inner} px）：{''.join(t for t, _ in segs)}")
        rows.append(dict(segs=segs, size=size, widths=widths, gaps=gaps, total=total, y=h))
        h += size * BOX + GAP
    h = h - GAP + PAD_Y
    full_l, full_w = PANEL["left"], PANEL["width"]
    if fixed:
        left, top, width = fixed
    else:
        ys = {"上": [TOP_Y], "下": [BOTTOM_Y - h]}.get(side) or \
            [TOP_Y, BOTTOM_Y - h] + list(range(TOP_Y, int(BOTTOM_Y - h) + 1, 10))   # 自動：先試上、下兩個固定位置，再每 10 px 找
        shapes = [(full_l, full_w, 0)]
        nw = math.ceil(max([r["total"] for r in rows] + [NARROW_MIN - 2 * PAD_X]) + 2 * PAD_X)
        if nw <= full_w - 120:                                                        # 縮窄的框：靠左、靠右
            shapes += [(full_l, nw, W_NARROW), (full_l + full_w - nw, nw, W_NARROW)]
        best = None
        for l, w, pen in shapes:
            for i, y in enumerate(ys):
                cost = W_LABEL * _cover((l, y, w, h), busy)[0] + W_FIG * _fig(smap, (l, y, w, h)) + pen + (W_MID if i > 1 else 0)
                if best is None or cost < best[0] - 1e-9:
                    best = (cost, l, y, w)
        _, left, top, width = best
    rect = (left, top, width, h)
    cov, names = _cover(rect, busy)
    fig = _fig(smap, rect)
    side = ("上" if top <= TOP_Y + 5 else "下" if top >= BOTTOM_Y - h - 5 else "中") + \
        ("" if width >= full_w - 1 else "・靠左" if left <= full_l + 1 else "・靠右")
    if cov >= 0.04:
        warn.append("黑框會壓到星名標籤" + (f"（{'、'.join(names)}）" if names else "") + "：這一頁行數太多或標籤在中間；少一行或拆頁")
    if fig >= FIG_OK:
        warn.append(f"黑框會壓到星座連線（約 {fig} 點）")
    if h > MAX_H:
        warn.append(f"這一頁的框高 {h:.0f} px（上限 {MAX_H}），拆成兩頁")
    panel = dict(left=round(left, 1), top=round(top, 1), width=round(width, 1), height=round(h, 1),
                 overlap=round(cov * 100), covered=names, fig=fig)
    items = []
    for r in rows:
        base = top + r["y"] + BASE * r["size"]
        centred = len(r["segs"]) == 1 and r["segs"][0][1] == "句"
        x = left + ((width - r["total"]) / 2 if centred else PAD_X)
        for (t, k), w, g in zip(r["segs"], r["widths"], r["gaps"]):
            st = STYLES[k]
            x += g
            items.append(dict(text=t, kind=k, left=round(x, 1), top=round(base - BASE * st["size"], 1),
                              size=st["size"], bold=st["bold"], color=st["color"], width=round(w, 1)))
            x += w
    return side, panel, items, warn


def page_ops(panel, items, pid):
    h, w = panel["height"], panel["width"]
    add = [{"type": "insert_shape", "page_id": pid, "left": panel["left"], "top": panel["top"], "width": w,
            "height": h, "path": f"M0 0H{w:g}V{h:g}H0Z", "view_box_width": w, "view_box_height": h,
            "color": PANEL["color"], "opacity": PANEL["opacity"], "corner_rounding": PANEL["radius"], "stroke_weight": 0}]
    fmt = []
    for it in items:                         # 不給 width：文字框貼著字，不會自己折行
        add.append({"type": "add_text", "page_id": pid, "text": it["text"], "left": it["left"], "top": it["top"]})
        fmt.append({"font_size": it["size"], "color": it["color"], "font_weight": "bold" if it["bold"] else "normal",
                    "text_align": "start", "line_height": BOX})
    return add, fmt


def script_text(ep):
    from gen_page_text import latest_script, script_shots
    return {c: v["vo"] for c, v in script_shots(latest_script(ep)).items()}


# ───────── 設計檔：分辨頁面上的東西 ─────────

def load_design(paths):
    """read-design（design_content）存下來的檔 → [dict(no, id, title, els)]。幾個檔就照順序接起來；頁號＝在檔裡的順序"""
    pages = []
    for path in paths:
        d = json.load(open(path, encoding="utf-8"))
        if isinstance(d, list):                                  # 有些情況存的是 [{"type":"text","text":"{…}"}]
            d = json.loads(next(b["text"] for b in d if b.get("type") == "text"))
        for p in d.get("design_content", d)["pages"]:
            els = []
            for e in p.get("elements", []):
                it = dict(id=e.get("locator_id") or f"{p['id']}-{e['id']}", type=e.get("type"), left=e.get("left", 0), top=e.get("top", 0),
                          width=e.get("width", 0), height=e.get("height", 0), opacity=e.get("opacity", 1))
                if it["type"] == "text":
                    regs = e.get("textRegions") or []
                    f = (regs[0].get("formatting") if regs else None) or {}
                    it.update(text="".join(r.get("characters", "") for r in regs).strip(), size=f.get("fontSize"),
                              color=(f.get("color") or "").lower(), weight=f.get("fontWeight") or "", align=f.get("textAlign") or "start",
                              font=f.get("fontRef") or "", regs=len(regs))
                elif it["type"] == "shape":
                    fill = ((e.get("paths") or [{}])[0].get("fill") or {}).get("color") or {}
                    it["fill"] = (fill.get("color") or "").lower()
                elif it["type"] == "rect" and ((e.get("fill") or {}).get("media")):
                    it["type"] = "image"
                els.append(it)
            pages.append(dict(no=len(pages) + 1, id=p["id"], title=(p.get("notes") or "").split("\n")[0].strip(), els=els))
    return pages


def context(ep, d):
    labels = set(parse.extra_labels)
    for name, col in ((f"{ep}_逐頁標籤座標.csv", "文字"), (f"{ep}_逐頁文字.csv", "字卡")):
        path = os.path.join(d, name)
        if os.path.exists(path):
            labels |= {r[col].strip() for r in csv.DictReader(open(path, encoding="utf-8-sig")) if (r.get(col) or "").strip()}
    try:
        vo = script_text(ep)
    except Exception:
        vo = {}
    return dict(labels=labels, vo=vo)


OURS = {(st["size"], "bold" if st["bold"] else "normal", st["color"]) for st in STYLES.values()} | {(16, "normal", "#000000")}


def sort_page(page, shot, ctx):
    """一頁的元素分成：labels 星名標籤與字卡｜ours 這支程式放的字（字級、粗細、顏色跟 STYLES 完全一樣；或剛加、還沒設樣式的）
    ｜panels 黑框｜block 卡 12 放的整段素字｜other 其他（Kim 手排的字、別的形狀）→ 有 other 的頁不動"""
    vo = strip(ctx["vo"].get(shot["code"], ""))
    r = dict(labels=[], ours=[], panels=[], block=[], other=[])
    for e in page["els"]:
        if e["type"] == "image":
            continue
        if e["type"] == "text":
            if (e["size"], e["weight"], e["color"]) in OURS:
                r["ours"].append(e)
            elif e["text"] in ctx["labels"]:
                r["labels"].append(e)
            elif vo and len(strip(e["text"])) >= 12 and strip(e["text"])[:6] == vo[:6]:
                r["block"].append(e)
            else:
                r["other"].append(e)
        elif e["type"] == "shape" and e.get("fill") == "#000000" and e["opacity"] >= 0.99 and e["width"] >= 1500 and e["top"] >= 1500:
            continue    # 北盤頁山下面那塊不透明黑色地面（模板的一部分），不是手排的東西
        elif e["type"] == "shape" and e.get("fill") == "#000000" and 0.5 <= e["opacity"] <= 0.9 and e["width"] >= 300:
            r["panels"].append(e)
        else:
            r["other"].append(e)
    if r["panels"] and r["other"] and not r["ours"]:      # 有黑框、有別人的字、沒有我們的字＝Kim 手排的頁
        r["other"] += r["panels"]
        r["panels"] = []
    return r


def expected(lines):
    return [(t, STYLES[k]["size"], "bold" if STYLES[k]["bold"] else "normal", STYLES[k]["color"]) for ln in lines for t, k in ln]


def page_state(sorted_, lines):
    """這一頁排好了沒：回傳 (對不對, [問題])"""
    want = expected(lines)
    have = [(e["text"], e["size"], e["weight"], e["color"]) for e in sorted_["ours"]]
    miss, extra = list(want), []
    for hv in have:
        if hv in miss:
            miss.remove(hv)
        else:
            extra.append(hv)
    bad = []
    if miss:
        bad.append("少了：" + "、".join(m[0] for m in miss))
    if extra:
        bad.append("多了或不對：" + "、".join(f"{x[0]}（{x[1]:g} px {x[3]}）" for x in extra))
    if sorted_["block"]:
        bad.append("卡 12 的素字還在")
    if len(sorted_["panels"]) != 1:
        bad.append(f"黑框 {len(sorted_['panels'])} 個")
    return not bad, bad


def survey(shots, pages, ctx):
    by = {}
    for p in pages:
        by.setdefault(p["title"], []).append(p)
    out = []
    for s in shots:
        ps, need = by.get(s["title"], []), len(s["pages"])
        st = dict(shot=s, pages=ps, need=need, sorted=[sort_page(p, s, ctx) for p in ps], todo=None)
        others = [e for x in st["sorted"] for e in x["other"]]
        run = bool(ps) and ([p["no"] for p in ps] == list(range(ps[0]["no"], ps[0]["no"] + len(ps)))
                            or os.environ.get("TYPESET_LOOSE") == "1")      # 試做用：複本不在原頁後面也照排
        if not ps:
            st["status"] = "找不到頁名，跳過"
        elif others:
            names = "、".join(dict.fromkeys((e.get("text") or e["type"])[:10] for e in others))
            st["status"] = f"跳過：有不認得的字或形狀（{names}）＝Kim 手排的；是星名標籤的話加到排版稿開頭「> 標籤：」那一行"
        elif len(ps) == need and run:
            st["status"], st["todo"] = "可以排", "排"
        elif len(ps) == need:
            st["status"], st["todo"] = "複本還沒排到原頁後面", "移"
        elif len(ps) == 1:
            st["status"], st["todo"] = f"要複製 {need - 1} 頁", "複製"
        else:
            st["status"] = f"跳過：設計裡這個頁名有 {len(ps)} 頁、排版稿要 {need} 頁（Kim 手動複製過？）"
        out.append(st)
    return out


def cmd_scan(ep, shots, pages, ctx):
    sv = survey(shots, pages, ctx)
    for st in sv:
        print(f"鏡 {st['shot']['code']}｜{st['shot']['title']}｜設計第 {'、'.join(str(p['no']) for p in st['pages']) or '—'} 頁｜{st['status']}")
    dup = [st for st in sv if st["todo"] == "複製"]
    mov = [st for st in sv if st["todo"] == "移"]
    n_dup = sum(st["need"] - 1 for st in dup)
    print(f"設計現在 {len(pages)} 頁（頁號照設計檔的順序算；要是整份讀取才對）")
    if dup:
        if len(pages) + n_dup > 99:
            print(f"✗ 要複製 {n_dup} 頁，複製完 {len(pages) + n_dup} 頁，超過 99 頁（連接器改不了 100 頁以上的設計）。請 Kim 先刪 {len(pages) + n_dup - 99} 頁以上用不到的舊頁，再重跑")
            return 1
        nums = [st["pages"][0]["no"] for st in dup for _ in range(st["need"] - 1)]
        after = max(p["no"] for st in sv for p in st["pages"])
        print(f"→ merge-designs 一個 insert_pages（來源＝同一份設計）：page_numbers={json.dumps(nums)}　after_page_number={after}")
        print("   （還沒跑 --fit 的話先跑：它可能會再拆頁，要複製的頁數會變）做完重新讀整份設計，再跑 --scan")
    elif mov:
        ops = [{"type": "reorder_page", "page_id": b["id"], "anchor_page_id": a["id"], "position": "after"}
               for st in mov for a, b in zip(st["pages"], st["pages"][1:])]
        print(f"→ 把 {len(ops)} 頁複本排到原頁後面：在讀設計時開的那個 transaction 裡送 edit-design（page_index＝1、finalize＝keep_open），"
              "operations 用下面每一行（一行一次呼叫，原樣貼），全部送完再 finalize＝commit：")
        for i in range(0, len(ops), 20):
            print(json.dumps(ops[i:i + 20], ensure_ascii=False, separators=(",", ":")))
        print("   做完重新讀整份設計，再跑 --scan")
    else:
        ready = [st for st in sv if st["todo"] == "排"]
        print(f"→ 可以排的 {len(ready)} 鏡，下一步 --build")
    one = [st["pages"][0]["no"] for st in sv if st["todo"] in ("複製", "排") and len(st["pages"]) == 1]
    if one:
        print(f"（--fit 要的縮圖：thumbnail_pages={json.dumps(one)}）")
    return 0


def _busy(so):
    return [tight(e["left"], e["top"], e["width"], e["height"], e["text"], e["size"], e["align"]) + (e["opacity"], e["text"])
            for e in so["labels"]]


def _smap(so, path):
    return structure_map(path, [(e["left"], e["top"], e["width"], e["height"])
                                for k in ("labels", "ours", "panels", "block") for e in so[k]]) if path else None


def _damage(lines, side, busy, smap):
    """這一頁的黑框最少會蓋到多少東西：(代價, 說明)。0＝放得下"""
    _, panel, _, warn = layout(lines, side, busy, smap)
    cov, fig = panel["overlap"] / 100, panel["fig"]
    if cov < 0.04 and fig < FIG_OK:
        return 0.0, ""
    return W_LABEL * cov + W_FIG * fig, "、".join(([f"標籤 {'、'.join(panel['covered']) or '的邊緣'}"] if cov >= 0.04 else [])
                                              + ([f"連線約 {fig} 點"] if fig >= FIG_OK else []))


def cmd_fit(ep, d, shots, pages, ctx, thumbs, fix):
    """複製頁之前：用設計裡實際的標籤與縮圖，看每一頁的黑框放不放得下；放不下的頁拆成兩頁（頁數額度內，最嚴重的先拆）"""
    sv = [st for st in survey(shots, pages, ctx) if st["todo"] in ("複製", "排") and len(st["pages"]) == 1]
    if not sv:
        print("沒有可以檢查的鏡（每一鏡要還沒複製、只有一頁；已經複製過就不能再拆頁）")
        return 0
    env = {}
    for st in sv:
        so, pg = st["sorted"][0], st["pages"][0]
        env[st["shot"]["code"]] = (_busy(so), _smap(so, thumbs.get(pg["id"])))
        if pg["id"] not in thumbs:
            print(f"（鏡 {st['shot']['code']} 沒給第 {pg['no']} 頁的縮圖：只看得到標籤，看不到星座連線）")
    n_dup = sum(st["need"] - 1 for st in sv)                 # 跳過的鏡不會複製，不算
    budget = 99 - len(pages) - n_dup
    print(f"設計現在 {len(pages)} 頁，要複製 {n_dup} 頁，還能多拆 {max(budget, 0)} 頁"
          + ("" if budget >= 0 else f"（已經超過 {-budget} 頁：請 Kim 先刪用不到的舊頁）"))
    inserts = []
    while True:
        best = None
        for st in sv:
            s = st["shot"]
            busy, smap = env[s["code"]]
            for i, lines in enumerate(s["pages"]):
                dmg, why = _damage(lines, s["side"], busy, smap)
                if not dmg or len(lines) < 2:
                    continue
                for k in range(1, len(lines)):
                    da, db = _damage(lines[:k], s["side"], busy, smap)[0], _damage(lines[k:], s["side"], busy, smap)[0]
                    gain = dmg - da - db
                    key = (gain, -abs(k - len(lines) / 2))
                    if gain >= 10 and (best is None or key > best[0]):
                        best = (key, s, i, k, why, da + db)
        if not best or budget <= 0:
            break
        _, s, i, k, why, left = best
        print(f"拆頁：鏡 {s['code']} 第 {i + 1} 頁（{len(s['pages'][i])} 行，會壓到{why}）→ 前 {k} 行｜後 {len(s['pages'][i]) - k} 行"
              + ("" if not left else "（拆了還是會壓到一點）"))
        inserts.append(s["src"][i][k])
        s["pages"][i:i + 1] = [s["pages"][i][:k], s["pages"][i][k:]]
        s["src"][i:i + 1] = [s["src"][i][:k], s["src"][i][k:]]
        budget -= 1
    rest = 0
    for st in sv:
        s = st["shot"]
        busy, smap = env[s["code"]]
        for i, lines in enumerate(s["pages"]):
            dmg, why = _damage(lines, s["side"], busy, smap)
            if dmg:
                rest += 1
                print(f"△ 鏡 {s['code']} 第 {i + 1} 頁：還是會壓到{why}" + ("（只有一行，不能再拆）" if len(lines) < 2 else "（頁數額度用完了）" if budget <= 0 else ""))
    if inserts and fix:
        path = os.path.join(d, f"{ep}_排版稿.md")
        src = open(path, encoding="utf-8").read().split("\n")
        for ln in sorted(inserts, reverse=True):
            src.insert(ln, "---")
        open(path, "w", encoding="utf-8").write("\n".join(src))
        print(f"已經在排版稿加了 {len(inserts)} 個換頁（{os.path.relpath(path, ROOT)}）；重跑 --check 與 --scan")
    elif inserts:
        print(f"要拆 {len(inserts)} 頁；加 --fix 就直接寫進排版稿")
    print(f"{ep}：拆 {len(inserts)} 頁，還有 {rest} 頁會壓到東西（放的時候會選壓到最少的位置，回報給 Kim 手調）")
    return 0


def cmd_build(ep, d, shots, pages, ctx, thumbs):
    out_dir = os.path.join(d, "_卡14進度", "ops")
    os.makedirs(out_dir, exist_ok=True)
    todo = done = 0
    for st in survey(shots, pages, ctx):
        s = st["shot"]
        path = os.path.join(out_dir, f"{s['code']}.json")
        if st["todo"] != "排":
            print(f"鏡 {s['code']}：{st['status']}")
            if os.path.exists(path):
                os.remove(path)
            continue
        old = {}
        if os.path.exists(path):
            old = {p["n"]: p for p in json.load(open(path, encoding="utf-8"))["pages"]}
        rec = dict(鏡=s["code"], 頁名=s["title"], pages=[])
        for n, (page, so, lines) in enumerate(zip(st["pages"], st["sorted"], s["pages"]), 1):
            ok, bad = page_state(so, lines)
            if ok:
                done += 1
                rec["pages"].append(dict(n=n, page_no=page["no"], page_id=page["id"], status="已排好"))
                print(f"  {s['code']}:{n}｜第 {page['no']} 頁｜已排好")
                continue
            busy = _busy(so)
            tp = thumbs.get(page["id"]) or next((thumbs[q["id"]] for q in st["pages"] if q["id"] in thumbs), None)
            smap = _smap(so, tp)
            keep = old.get(n, {}).get("panel") if not tp else None          # 沒給縮圖的重跑：沿用上次選的位置
            side, panel, items, warn = layout(lines, s["side"], busy, smap,
                                              (keep["left"], keep["top"], keep["width"]) if keep else None)
            add, fmt = page_ops(panel, items, page["id"])
            dele = [{"type": "delete_element", "locator_id": e["id"]} for k in ("block", "ours", "panels") for e in so[k]]
            rec["pages"].append(dict(n=n, page_no=page["no"], page_id=page["id"], status="要排", 位置=side,
                                     panel={k: panel[k] for k in ("left", "top", "width", "height")},
                                     提醒=warn, edit1=dele + add, n_text=len(fmt), texts=[it["text"] for it in items], format=fmt))
            todo += 1
            print(f"  {s['code']}:{n}｜第 {page['no']} 頁｜框在{side}｜" + ("；".join(warn) if warn else "沒壓到東西")
                  + (f"｜重排（{'；'.join(bad)}）" if so["ours"] else ""))
        json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{ep}：要排 {todo} 頁、已排好 {done} 頁 → {os.path.relpath(out_dir, ROOT)}/")
    return 0


def cmd_verify(ep, shots, pages, ctx):
    good = bad_n = skipped = 0
    for st in survey(shots, pages, ctx):
        s = st["shot"]
        if not any(x["ours"] for x in st["sorted"]):
            skipped += 1
            print(f"－ 鏡 {s['code']}：沒排（{st['status']}）")
            continue
        if len(st["pages"]) != st["need"]:
            bad_n += 1
            print(f"✗ 鏡 {s['code']}：設計裡 {len(st['pages'])} 頁、排版稿要 {st['need']} 頁")
            continue
        for n, (page, so, lines) in enumerate(zip(st["pages"], st["sorted"], s["pages"]), 1):
            ok, bad = page_state(so, lines)
            if so["other"]:
                bad.append("有不認得的字：" + "、".join((e.get("text") or e["type"])[:10] for e in so["other"]))
            if ok and not so["other"]:
                good += 1
            else:
                bad_n += 1
                print(f"✗ 鏡 {s['code']} 第 {n} 頁（設計第 {page['no']} 頁）：{'；'.join(bad)}")
    print(f"{ep}：{good} 頁對、{bad_n} 頁有問題、{skipped} 鏡沒排")
    return 1 if bad_n else 0


# ───────── 預覽、檢查 ─────────

def preview(ep, d, shots):
    from PIL import Image, ImageDraw, ImageFont
    out = os.path.join(d, "_排版預覽")
    os.makedirs(out, exist_ok=True)
    thumbs = []
    for s in shots:
        busy = labels_of(ep, d, s["title"])
        for n, lines in enumerate(s["pages"], 1):
            side, panel, items, _ = layout(lines, s["side"], busy)
            im = Image.new("RGB", (1080, 1920), "#141a3c")
            dr = ImageDraw.Draw(im, "RGBA")
            for b in busy:
                dr.rectangle([b[0], b[1], b[0] + b[2], b[1] + b[3]], fill=(255, 201, 74, 60))            # 星名標籤大概的位置
            dr.rounded_rectangle([panel["left"], panel["top"], panel["left"] + panel["width"], panel["top"] + panel["height"]],
                                 PANEL["radius"], fill=(0, 0, 0, 190))
            for it in items:
                f = ImageFont.truetype(FONT.format("Bold" if it["bold"] else "Regular"), it["size"], index=3)
                dr.text((it["left"], it["top"] + (BASE * it["size"])), it["text"], font=f, fill=it["color"], anchor="ls")
            dr.text((40, 1840), f"{ep} 鏡 {s['code']} 第 {n}/{len(s['pages'])} 頁｜{s['title']}｜框在{side}",
                    font=ImageFont.truetype(FONT.format("Regular"), 30, index=3), fill="#9aa3c7")
            name = f"{ep}_{s['code']}_{n}.png"
            im.save(os.path.join(out, name))
            thumbs.append(im.resize((270, 480)))
    cols = 6
    sheet = Image.new("RGB", (cols * 280 + 10, ((len(thumbs) + cols - 1) // cols) * 490 + 10), "#000000")
    for i, t in enumerate(thumbs):
        sheet.paste(t, (10 + (i % cols) * 280, 10 + (i // cols) * 490))
    sheet.save(os.path.join(out, f"{ep}_排版總表.png"))
    return out, len(thumbs)


def load_thumbs(d, pages, given):
    """given＝{頁號: 縮圖檔}。複製到 _卡14進度/thumbs/{page_id}.png（頁號會變，page id 不會），回傳 {page_id: 路徑}"""
    import shutil
    box = os.path.join(d, "_卡14進度", "thumbs")
    by_no = {p["no"]: p["id"] for p in pages}
    for no, path in given.items():
        if no not in by_no:
            raise SystemExit(f"--thumbs：設計檔裡沒有第 {no} 頁")
        os.makedirs(box, exist_ok=True)
        shutil.copyfile(path, os.path.join(box, by_no[no] + ".png"))
    if not os.path.isdir(box):
        return {}
    return {f[:-4]: os.path.join(box, f) for f in os.listdir(box) if f.endswith(".png")}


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
    ep = a[0]
    d, shots = parse(ep)
    for flag, fn in (("--scan", cmd_scan), ("--verify", cmd_verify)):
        if flag in a:
            return fn(ep, shots, load_design(_files(a, flag)), context(ep, d))
    thumbs = {}
    if "--thumbs" in a:
        for x in _files(a, "--thumbs"):
            no, _, p = x.partition("=")
            if not os.path.exists(p):
                raise SystemExit(f"找不到縮圖檔：{p}")
            thumbs[int(no)] = p
    for flag in ("--fit", "--build"):
        if flag in a:
            pages = load_design(_files(a, flag))
            th = load_thumbs(d, pages, thumbs)
            if flag == "--fit":
                return cmd_fit(ep, d, shots, pages, context(ep, d), th, "--fix" in a)
            return cmd_build(ep, d, shots, pages, context(ep, d), th)
    if "--ops" in a:
        code, _, n = a[a.index("--ops") + 1].partition(":")
        pid = a[a.index("--ops") + 2]
        s = next(x for x in shots if x["code"] == code)
        if "--busy" in a:
            busy = [tuple(float(v) for v in r.split(":")) + (1.0, f"標籤{i + 1}")
                    for i, r in enumerate(a[a.index("--busy") + 1].split(",")) if r]
        else:
            busy = labels_of(ep, d, s["title"])
        side, panel, items, warn = layout(s["pages"][int(n or 1) - 1], s["side"], busy)
        add, fmt = page_ops(panel, items, pid)
        print(json.dumps({"add": add, "format": fmt, "side": side, "top": panel["top"], "overlap": panel["overlap"], "warn": warn},
                         ensure_ascii=False, separators=(",", ":")))
        return 0
    if "--pages" in a:
        try:
            from gen_page_text import latest_script, script_shots
            secs = {c: v["sec"] for c, v in script_shots(latest_script(ep)).items()}
        except Exception:
            secs = {}
        for s in shots:
            n = [len(strip("".join(t for ln in p for t, _ in ln))) for p in s["pages"]]
            sec = secs.get(s["code"])
            share = "" if not sec else f"｜這一鏡 {sec:g} 秒，照字數分：" + "／".join(f"{max(1.0, round(sec * x / sum(n) * 2) / 2):g}" for x in n)
            print(f"{s['code']}\t{s['title']}\t{len(s['pages'])} 頁（複製 {len(s['pages']) - 1} 頁）{share}")
        print(f"共 {sum(len(s['pages']) for s in shots)} 頁，要複製 {sum(len(s['pages']) - 1 for s in shots)} 頁")
        return 0
    bad = 0
    try:
        vo = script_text(ep)
    except Exception:
        vo = {}
    for s in shots:
        busy = labels_of(ep, d, s["title"])
        for n, lines in enumerate(s["pages"], 1):
            for _, k in [x for ln in lines for x in ln]:
                if k not in STYLES:
                    print(f"✗ 鏡 {s['code']} 第 {n} 頁：沒有「{k}」這一類")
                    bad += 1
            if any(k not in STYLES for ln in lines for _, k in ln):
                continue
            side, panel, items, warn = layout(lines, s["side"], busy)
            for w in warn:
                soft = w.startswith("黑框會壓到")          # 標籤位置是用 csv 估的，放進 Canva 時會用實際位置再算一次
                print(f"{'△' if soft else '✗'} 鏡 {s['code']} 第 {n} 頁：{w}")
                bad += not soft
        mine = strip("".join(t for p in s["pages"] for ln in p for t, _ in ln))
        if s["code"] in vo and mine != strip(vo[s["code"]]):
            print(f"△ 鏡 {s['code']}：排版稿的字跟逐字稿不完全一樣（刪字、改字要是故意的）\n    排版稿：{mine}\n    逐字稿：{strip(vo[s['code']])}")
    print(f"{ep}：{len(shots)} 鏡、{sum(len(s['pages']) for s in shots)} 頁；" + (f"{bad} 個要改的問題" if bad else "沒有要改的問題"))
    if "--preview" in a:
        out, n = preview(ep, d, shots)
        print(f"預覽 {n} 張 → {os.path.relpath(out, ROOT)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
