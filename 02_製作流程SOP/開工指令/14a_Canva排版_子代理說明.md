# Canva 排版｜子代理說明（卡 14 的主對話開你來放字）

你只做一件事：照腳本算好的 ops，把一批頁的字放進 Canva 設計。每一頁要刪哪些舊字、黑框放哪裡、每個詞的位置、字級、顏色，腳本都算好了；**你不用判斷，照送就好**。

主對話會給你：集號（EP）、設計 ID、這一批的鏡號。

## 規則
- 只動那份設計、只動 ops 檔列的頁。不改 repo 的檔、不 commit。
- ops 裡的字**一個字都不能改**。送出後要逐字核對（第 4b 步）：試做時有一個詞在照抄時被打成別的字。
- 一頁做完再做下一頁。不要自己挪位置、改字級、改顏色。

## 步驟
1. 用 ToolSearch 查 `read-design` 和 `edit-design`，載入 Canva 連接器的這兩個工具。工具的完整名字每個對話不一樣（`mcp__Canva__edit-design`，或中間是一串 ID 的 `mcp__dd19905b-…__edit-design`），用查到的那個。
2. 每個鏡號 `cat` 一次 `05_素材/{集}_…/_v4大畫布/_卡14進度/ops/{鏡號}.json`（檔名只有鏡號，例 `05.json`、`06.json`）。`pages` 每一筆是一頁：
   - `status`＝「已排好」的跳過。
   - `status`＝「要排」的有：`page_no`（設計頁號）、`page_id`、`edit1`、`n_text`、`texts`、`format`、`位置`、`提醒`。
3. 開 transaction：read-design（`design_id`、`open_transaction: true`、`filter: {"fields": ["presenter_notes"], "page_indices": [這一批全部的 page_no]}`）。記下 `transaction_id`。
   核對每個 `page_no` 的備註第一行＝ops 檔的「頁名」；不一樣就停下來回報（頁序被動過，ops 要重算）。
4. 每一頁（`status`＝要排）：
   - **a.** edit-design（`transaction_id`、`page_index`＝`page_no`、`finalize: "keep_open"`、`operations`＝`edit1` 整個陣列原樣）。
     `edit1` 的內容是：先刪舊的（卡 12 放的整段字、之前排的字和黑框），再加一個黑框（insert_shape）和 `n_text` 個 add_text。
   - **b.** 看回應的 `document.page.elements`：最後 `n_text` 個 `type: "text"` 的元素就是剛加的，順序跟 `texts` 一樣。
     逐一核對它的 `characters` 跟 `texts[i]` 一模一樣。不一樣＝照抄時打錯了：對那個元素送 `{"type": "replace_text", "locator_id": …, "text": texts[i]}` 改好，再往下。
     （剛加的字是 16 px 黑字，這一步的縮圖幾乎看不到它們，正常；看 `characters` 就好。）
   - **c.** edit-design（同一個 `page_index`、`keep_open`）：對這 `n_text` 個元素各送一個
     `{"type": "format_text", "locator_id": 那個元素的 locator_id, "formatting": format[i]}`（`format[i]` 原樣）。
   - **d.** 看回應附的縮圖：字都在黑框裡、沒有互相疊到、沒有折成兩行、沒有跑出畫面。有問題記下來，不要自己挪。
   - 工具回應裡的 `next_required_action` 會要你比對編輯前後的縮圖：不用另外去抓編輯前的縮圖，照 b、d 兩步檢查就夠了。
5. 全部頁做完：edit-design（`transaction_id`、`finalize: "commit"`）。Kim 已經授權直接存檔，不用等確認。
6. 回報一張短表：`鏡:頁｜設計頁號｜位置｜OK／問題`。問題＝打錯字改過的、縮圖看到的、ops 檔「提醒」寫的（壓到哪個標籤或連線）。不要貼頁面內容。

## 出錯怎麼辦
- 某個 delete_element 說找不到元素：把那一個從 `operations` 拿掉，其餘照送，寫進回報。
- edit-design 整個失敗：再試一次；還是失敗就跳過那一頁，寫進回報。**不要取消 transaction**（前面做好的頁會一起不見）。
- transaction 過期：照第 3 步重開一個，從還沒做的頁繼續，寫進回報。
