# -*- coding: utf-8 -*-
"""萬國星空｜中文字幕排版：排版稿 → 每個詞的位置、字級、顏色（預覽圖＋Canva ops）

做法照 Kim 在 A-14 手排的樣子：半透明黑框，一般字白色 56 px，關鍵詞放大、加粗、上色，
一句最重要的話獨佔一行放到 96 px。一頁只放一兩句；一鏡的字不夠放就複製那一頁。

排版稿：05_素材/{集}/_v4大畫布/{EP}_排版稿.md
    ## 05｜鏡頭04結束＝鏡頭05開始        ← 鏡號｜頁名（頁名＝Canva 備註第一行）
    版位：自動                           ← 選填：上／下／自動（預設自動：避開那一頁的星名標籤）
    天空開始轉
    {北斗七星|星}叫
    {Tukturjuit|名}
    ---                                  ← 換頁（同一鏡的下一頁＝複製那一頁）
    {馴鹿|物}，是
    {時鐘的指針|句}
  {字|類}：名＝原文名、星＝天體、地＝地名、人＝人與族群、數＝數字與時間、物＝物件動物概念、句＝重點句（獨佔一行）
  一行就是畫面上的一行。大括號外面是一般字。

用法：
  python3 gen_typeset.py A-14 --check            檢查每一行放不放得下、字有沒有跟逐字稿對上
  python3 gen_typeset.py A-14 --preview          出預覽圖到 _v4大畫布/_排版預覽/（每頁一張＋總表）
  python3 gen_typeset.py A-14 --ops 05:2 PBxxx [--busy 720-790,955-1020]
        印第 05 鏡第 2 頁的 ops（page id＝PBxxx）。--busy＝那一頁現有的星名標籤佔的 Y 範圍（從設計讀到的實際位置），
        黑框會避開；不給就用 逐頁標籤座標.csv 估（舊設計的標籤被移過，估的不準）
        {"add": [insert_shape, add_text…], "format": [format_text 的 formatting，順序同 add 裡的 add_text],
         "top": 黑框上緣, "overlap": 壓到標籤幾 px（0＝沒壓到）, "warn": […]}
  python3 gen_typeset.py A-14 --pages            列出每一鏡要幾頁（要複製幾頁）
顏色是純色（連接器設不了漸層）：每一類一個顏色，之後在 Canva 用「全部變更」一次換成漸層。
"""
import csv, glob, json, os, re, sys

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
LATIN = 0.95                          # 拉丁字的寬度校正（2026-11-29 試做：Canva 預設字是 Noto Serif 量到的 0.82–0.91；品牌字較寬）
PUNCT = "，。：；、！？"
BASE, BOX = 0.918, 1.2                # 基線在文字框上緣往下 0.918 個字級；文字框高 1.2 個字級（量自 Kim 的頁）
FONT = "/usr/share/fonts/opentype/noto/NotoSerifCJK-{}.ttc"
SEG = re.compile(r"\{([^{}|]+)\|([^{}|]*)\}")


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
    shots, cur = [], None
    for raw in open(path, encoding="utf-8").read().split("\n"):
        ln = raw.strip()
        m = re.match(r"##\s*(\S+?)｜(.+)$", ln)
        if m:
            cur = dict(code=m.group(1), title=m.group(2).strip(), side="自動", pages=[[]])
            shots.append(cur)
            continue
        if cur is None or not ln or ln.startswith(("#", ">")):
            continue
        if ln.startswith("版位："):
            cur["side"] = ln.split("：", 1)[1].strip()
        elif re.fullmatch(r"-{3,}", ln):
            cur["pages"].append([])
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
            cur["pages"][-1].append([(t, k) for t, k in segs if t.strip()])
    for s in shots:
        s["pages"] = [p for p in s["pages"] if p]
    return d, shots


def labels_of(ep, d, title):
    """那一頁星名標籤佔的 Y 範圍（用來決定黑框放上面還是下面）"""
    path = os.path.join(d, f"{ep}_逐頁標籤座標.csv")
    if not os.path.exists(path):
        return []
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8-sig")):
        if r["頁名"] == title:
            y, fs = float(r["中心Y px"]), float(r["字級px"])
            out.append((y - fs, y + fs))
    return out


def layout(lines, side, busy=()):
    """回傳 (side, panel dict, [dict(text, kind, left, top, size, bold, color)], 警告)"""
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
    hit = lambda y: sum(max(0, min(y + h, y1 + 12) - max(y, y0 - 12)) for y0, y1 in busy)   # 跟標籤至少隔 12 px
    if side == "上":
        top = TOP_Y
    elif side == "下":
        top = BOTTOM_Y - h
    else:                                   # 自動：先試上、下兩個固定位置；都會壓到標籤，就在中間找一個不壓的空檔
        cands = [TOP_Y, BOTTOM_Y - h] + list(range(TOP_Y, int(BOTTOM_Y - h) + 1, 10))
        top = min(cands, key=lambda y: (hit(y), cands.index(y)))
    over = hit(top)
    side = "上" if top <= TOP_Y + 5 else "下" if top >= BOTTOM_Y - h - 5 else "中"
    if over > 0:
        warn.append(f"黑框會壓到星名標籤約 {over:.0f} px（這一頁行數太多或標籤在中間；少一行或拆頁）")
    if h > MAX_H:
        warn.append(f"這一頁的框高 {h:.0f} px（上限 {MAX_H}），拆成兩頁")
    panel = dict(left=PANEL["left"], top=round(top, 1), width=PANEL["width"], height=round(h, 1), overlap=round(over))
    items = []
    for r in rows:
        base = top + r["y"] + BASE * r["size"]
        centred = len(r["segs"]) == 1 and r["segs"][0][1] == "句"
        x = PANEL["left"] + ((PANEL["width"] - r["total"]) / 2 if centred else PAD_X)
        for (t, k), w, g in zip(r["segs"], r["widths"], r["gaps"]):
            st = STYLES[k]
            x += g
            items.append(dict(text=t, kind=k, left=round(x, 1), top=round(base - BASE * st["size"], 1),
                              size=st["size"], bold=st["bold"], color=st["color"], width=round(w, 1)))
            x += w
    return side, panel, items, warn


def page_ops(panel, items, pid):
    h = panel["height"]
    add = [{"type": "insert_shape", "page_id": pid, "left": panel["left"], "top": panel["top"], "width": panel["width"],
            "height": h, "path": f"M0 0H{panel['width']}V{h}H0Z", "view_box_width": panel["width"], "view_box_height": h,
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
            for y0, y1 in busy:
                dr.rectangle([340, y0, 740, y1], fill=(255, 201, 74, 60))            # 星名標籤大概的位置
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


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    ep = a[0]
    d, shots = parse(ep)
    if "--ops" in a:
        code, _, n = a[a.index("--ops") + 1].partition(":")
        pid = a[a.index("--ops") + 2]
        s = next(x for x in shots if x["code"] == code)
        if "--busy" in a:
            busy = [tuple(float(v) for v in r.split("-")) for r in a[a.index("--busy") + 1].split(",") if r]
        else:
            busy = labels_of(ep, d, s["title"])
        side, panel, items, warn = layout(s["pages"][int(n or 1) - 1], s["side"], busy)
        add, fmt = page_ops(panel, items, pid)
        print(json.dumps({"add": add, "format": fmt, "side": side, "top": panel["top"], "overlap": panel["overlap"], "warn": warn},
                         ensure_ascii=False, separators=(",", ":")))
        return
    if "--pages" in a:
        for s in shots:
            print(f"{s['code']}\t{s['title']}\t{len(s['pages'])} 頁（複製 {len(s['pages']) - 1} 頁）")
        print(f"共 {sum(len(s['pages']) for s in shots)} 頁，要複製 {sum(len(s['pages']) - 1 for s in shots)} 頁")
        return
    bad = 0
    try:
        vo = script_text(ep)
    except Exception:
        vo = {}
    strip = lambda t: re.sub(r"[，。；：、！？「」『』（）\s—]", "", t)
    for s in shots:
        busy = labels_of(ep, d, s["title"])
        for n, lines in enumerate(s["pages"], 1):
            side, panel, items, warn = layout(lines, s["side"], busy)
            for w in warn:
                soft = w.startswith("黑框會壓到")          # 標籤位置是用 csv 估的，放進 Canva 時會用實際位置再算一次
                print(f"{'△' if soft else '✗'} 鏡 {s['code']} 第 {n} 頁：{w}")
                bad += not soft
            for _, k in [x for ln in lines for x in ln]:
                if k not in STYLES:
                    print(f"✗ 鏡 {s['code']} 第 {n} 頁：沒有「{k}」這一類")
                    bad += 1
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
