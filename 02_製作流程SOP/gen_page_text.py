# -*- coding: utf-8 -*-
"""萬國星空｜已經排好的 Canva 設計補字：產生逐頁文字表與 add_text ops（卡 12 用）

文字一律取自該集「最新版逐字稿」分鏡表的旁白，不是 Canva頁面參數.json 或設計備註裡的旁白
（2026/10/28 以前建的設計，備註是 v1 旁白，逐字稿後來改過字）。
放法照 Canva逐頁文字放置規格.md 版型 A：一鏡的旁白整段放在那一鏡「第一次出現」的頁，
斷成每行 ≤ 16 字，白字 44 px 置中；字卡 72 px 粗體放上方。開場句（在封面）與「下集見」（在端卡）不重放。

用法：
  python3 gen_page_text.py A-14
      寫 05_素材/{集}/_v4大畫布/A-14_逐頁文字.csv，印摘要
  python3 gen_page_text.py A-14 --ops 1-7
      印第 1–7 列（表的「列」欄）的 ops（JSON）。page id 讀 _v4大畫布/_卡12進度/page_ids.txt
      （每行：頁名<TAB>page_id<TAB>設計頁號），沒有這個檔就用 <頁名> 佔位
  輸出 {列: {"頁名", "page_id", "add": [add_text…], "format": [format_text 的 formatting，順序同 add],
            "notes_vo": 備註「旁白：」那一行要換成的字（沒變就是 null）}}
  add_text 送出後，用回傳的元素 id 依序送 format_text：{"type":"format_text","locator_id":"{page_id}-{元素id}","formatting":…}
"""
import csv, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canva_ops
from gen_subtitles import clean, disp_len, find_table, parse_secs

ROOT = os.path.dirname(HERE)
CODE = re.compile(r"鏡頭(\d+[a-z]?(?:\.\d+)?)")
LINE_H = 44 * 1.3            # 字幕一行的高度（px）
TOP, BOTTOM = 1330, 1650     # 字幕框上緣的預設值；行數多就往上長，下緣不超過 BOTTOM（安全區到 1670）
SKIP_CARD = ("同一片星空", "下集見")   # 這兩種字卡已經在封面、端卡，不放在內容頁


def latest_script(ep):
    fs = glob.glob(os.path.join(ROOT, "04_腳本庫", f"{ep}-*逐字稿-v*.md"))
    if not fs:
        raise SystemExit(f"找不到 {ep} 的逐字稿")
    return sorted(fs, key=lambda f: int(re.search(r"-v(\d+)\.md$", f)[1]))[-1]


def script_shots(path):
    head, body, vo, sec, shot = find_table(open(path, encoding="utf-8").read())
    out = {}
    for r in body:
        m = re.search(r"\d+[a-z]?", clean(r[shot]))
        text = clean(r[vo])
        if m and text:
            code = m.group(0)
            code = code.zfill(2) if code.isdigit() else code.zfill(3)
            out[code] = dict(vo=text, sec=parse_secs(r[sec]) if sec < len(r) else None)
    return out


def norm(s):
    return re.sub(r"\s", "", s or "")


WIDTH = 16                   # 一行最多幾個全形字（拉丁字母、數字算 0.55 個）
SOFT = "的是在了和與就都把被讓到也才還"   # 長句要切開時，優先切在這些字後面


def _cut(s):
    """一個沒有標點可切、又超過一行的句子：平均切成幾行，不切在外文單字或數字中間，也不把數字和後面的量詞拆開"""
    k = -(-disp_len(s) // WIDTH)
    target, out = disp_len(s) / k, []
    while disp_len(s) > WIDTH:
        acc, best = 0.0, None
        for i, ch in enumerate(s[:-1]):
            acc += disp_len(ch)
            if acc > WIDTH:
                break
            a, b = s[i], s[i + 1]
            if (a.isascii() and a.isalnum() and b.isascii() and b.isalnum()) or b in "」』）》〉" or a in "「『（《〈":
                continue                                   # 單字、數字中間；引號括號旁邊
            if re.search(r"\d\s?$", s[:i + 1]) and not b.isascii():
                continue                                   # 「1823 年」「41 度」不拆
            score = abs(acc - target) - (1.5 if a in SOFT else 0) - (1.0 if a == " " or b == " " else 0) \
                + (3.0 if s[i + 1:].lstrip()[:1] in "的了嗎呢吧著過" else 0)   # 行首不要是助詞
            if best is None or score < best[0]:
                best = (score, i + 1)
        cut = best[1] if best else max(1, int(WIDTH))
        out.append(s[:cut].strip())
        s = s[cut:].strip()
    if s:
        out.append(s)
    return out


def wrap_lines(text):
    """字幕斷行：先依標點切成小句；同一句裡相鄰的小句合起來不超過一行就併在同一行（標點留在行中），
    句號、問號、驚嘆號之後一定換行；超過一行的句子再切。行尾不留逗號、句號、頓號、分號、冒號；
    下引號跟著前面的句子，不放在行首。"""
    parts = [x.strip() for x in re.split(r"(?<=[，。；：！？、])(?![」』）》])|(?<=[，。！？][」』])|(?<=——)", text)
             if x and x.strip()]
    lines, cur = [], ""
    for part in parts:
        ended = bool(re.search(r"[。！？][」』]?$", cur))      # 上一段已經是句尾 → 換行
        if cur and not ended and disp_len(cur + part) <= WIDTH + 0.5:      # 行尾那個標點最後會拿掉，多給半格
            cur += part
            continue
        if cur:
            lines.append(cur)
        cur = part
        if disp_len(cur.rstrip("，。；：、")) > WIDTH:
            pieces = _cut(cur)
            lines += pieces[:-1]
            cur = pieces[-1]
    if cur:
        lines.append(cur)
    return "\n".join(l.rstrip("，。；：、").strip() for l in lines if l.strip("，。；：、—— "))


def plan(ep):
    d = canva_ops.folder(ep)
    pages = json.load(open(os.path.join(d, f"{ep}_Canva頁面參數.json"), encoding="utf-8"))
    cards = {s["code"]: s.get("card") for s in json.load(open(os.path.join(d, f"{ep}_鏡頭清單.json"), encoding="utf-8"))}
    src = latest_script(ep)
    shots = script_shots(src)
    rows, seen = [], set()
    for p in pages:
        for c in CODE.findall(p["title"]):
            if c in seen or c not in shots:
                continue
            seen.add(c)
            card = cards.get(c) or ""
            if card.startswith(SKIP_CARD):
                card = ""
            sub = wrap_lines(shots[c]["vo"])
            n = sub.count("\n") + 1
            top = int(min(TOP, BOTTOM - n * LINE_H))
            warn = []
            if p.get("overlay"):
                warn.append("概念圖頁：字幕可能壓到圖，縮圖要看")
            if n > 6:
                warn.append(f"{n} 行，建議人工拆頁")
            if p.get("mountain_top") and p["mountain_top"] < 1500:
                warn.append("地平線升高的頁：字幕落在山與地面上（深色底），確認看得清楚")
            rows.append(dict(列=len(rows) + 1, 內容頁=p["page"], 頁名=p["title"], 鏡頭=c, 秒=shots[c]["sec"], 字卡=card,
                             字幕=sub, 行數=n, 字數=len(norm(shots[c]["vo"])), 上緣Y=top, 旁白=shots[c]["vo"],
                             備註要改="" if norm(p.get("notes")) == norm(shots[c]["vo"]) else "要",
                             提醒="；".join(warn)))
    lost = [c for c in shots if c not in seen]
    return d, src, rows, lost


def write_csv(ep, d, rows):
    path = os.path.join(d, f"{ep}_逐頁文字.csv")
    cols = ["列", "內容頁", "頁名", "鏡頭", "秒", "字卡", "字幕（／＝換行）", "行數", "字數", "字幕框上緣Y", "備註旁白要改", "旁白（逐字稿最新版）", "提醒"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for r in rows:
            w.writerow([r["列"], r["內容頁"], r["頁名"], r["鏡頭"], "" if r["秒"] is None else f"{r['秒']:g}", r["字卡"],
                        r["字幕"].replace("\n", "／"), r["行數"], r["字數"], r["上緣Y"], r["備註要改"], r["旁白"], r["提醒"]])
    return path


def page_ids(d):
    ids, path = {}, os.path.join(d, "_卡12進度", "page_ids.txt")
    if os.path.exists(path):
        for ln in open(path, encoding="utf-8"):
            t = ln.rstrip("\n").split("\t")
            if len(t) >= 2 and t[1].startswith("PB"):
                ids[t[0]] = t[1]
    return ids


def ops(rows, ids, sel):
    out = {}
    for r in rows:
        if r["列"] not in sel:
            continue
        pid = ids.get(r["頁名"], f"<{r['頁名']}>")
        add, fmt = [], []
        if r["字卡"]:
            add.append({"type": "add_text", "page_id": pid, "text": r["字卡"], "left": 60, "top": 300, "width": 960})
            fmt.append({"font_size": 72, "color": "#ffffff", "text_align": "center", "line_height": 1.2, "font_weight": "bold"})
        add.append({"type": "add_text", "page_id": pid, "text": r["字幕"], "left": 60, "top": r["上緣Y"], "width": 960})
        fmt.append({"font_size": 44, "color": "#ffffff", "text_align": "center", "line_height": 1.3})
        out[r["列"]] = {"頁名": r["頁名"], "page_id": pid, "add": add, "format": fmt,
                       "notes_vo": r["旁白"] if r["備註要改"] else None, "提醒": r["提醒"]}
    return out


def main():
    args = sys.argv[1:]
    if not args:
        raise SystemExit(__doc__)
    ep = args[0]
    d, src, rows, lost = plan(ep)
    if "--ops" in args:
        spec = args[args.index("--ops") + 1]
        a, _, b = spec.partition("-")
        sel = set(range(int(a), int(b or a) + 1))
        print(json.dumps(ops(rows, page_ids(d), sel), ensure_ascii=False, separators=(",", ":")))
        return
    path = write_csv(ep, d, rows)
    print(f"{ep}：{len(rows)} 頁要放字（來源 {os.path.relpath(src, ROOT)}）→ {os.path.relpath(path, ROOT)}")
    for r in rows:
        print(f"  {r['列']:>2} 內容頁 {r['內容頁']:>2} {r['頁名']}｜鏡 {r['鏡頭']}｜{r['字數']} 字 {r['行數']} 行｜上緣 Y {r['上緣Y']}"
              + ("｜備註要改" if r["備註要改"] else "") + (f"｜{r['提醒']}" if r["提醒"] else ""))
    if lost:
        print("✗ 逐字稿有、頁面參數裡找不到頁名的鏡頭：" + "、".join(lost))


if __name__ == "__main__":
    main()
