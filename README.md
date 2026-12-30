# AI 語音會議助理

將錄音、錄影或瀏覽器收音整理為可跳播的逐字稿、議題式會議紀錄和 Word 文件。教育訓練可分段錄製，休息後接續同一門課。

- 已有站台：從啟動視窗提供的網址開啟 `/history`。只要查會議，**不用再次啟動伺服器**。
- 新環境：從下方的「第一次啟動」開始。既有站台升級前先確認備份可還原。
- 查問題：[常見狀況](#常見狀況) · [維運與設定](docs/operations-reference.md) · [專案健檢](docs/project-audit.md)

## 第一次啟動

以下在含有 `start.py` 的專案根目錄操作。建議 Python 3.14；先確認 `ffmpeg -version` 與 `ffprobe -version` 都能執行。已有環境請沿用，不要覆蓋 `.env`。

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Windows 若要使用桌面錄音或本機語音功能，另以同一個 Python 執行 `-m pip install --require-hashes -r requirements-local.lock`。本機語音模型需管理員另行下載，先檢閱 [模型安裝程式](scripts/setup_local_models.py) 與適用授權；桌面錄音本身不需要下載模型。

1. 編輯 [.env.example](.env.example) 的本機副本 `.env`。雲端模式需填入 `GEMINI_API_KEY`，並將 `APP_API_KEY` 範例值換成獨立的隨機密鑰。機密錄音請先確認本機模型已就緒。
2. Windows 雙擊 `啟動會議助理.bat`，或執行 `.\.venv\Scripts\python.exe start.py`，二選一。macOS／Linux 可用 `python3.14 -m venv .venv` 建立環境，將上述 Python 路徑換成 `.venv/bin/python`，手動建立 `.env` 後執行 `.venv/bin/python start.py`。
3. 開啟 [本機會議首頁](http://127.0.0.1:8001/history)（預設連接埠 8001）。給其他裝置使用時，依[區網存取說明](docs/operations-reference.md#手機與區網)設定。不要轉傳 API 金鑰、工作階段或含登入憑證的網址。

`start.py` 會檢查連接埠並嘗試停止既有的本服務程序。啟動也可能觸發資料庫升級、備份維護與背景任務；開發測試請用隔離環境。

## 選擇工作流程

| 目的 | 入口與結果 |
| --- | --- |
| 一般會議 | `/history` → 上傳音訊／影片或即時錄製。前次 Word 選填，僅供背景參考；完成後由詳情檢視議題、決議、待辦與逐字稿。 |
| 線上會議 | 選螢幕錄影時確認分享音訊並查看音量。關閉自己的麥克風不等於已錄到遠端同仁；Windows 可用 `啟動桌面錄音.cmd`。 |
| 機密資料 | 上傳或錄製前明確選「機密：本地逐字稿」，摘要人工整理。若無法確認處理模式或模型狀態，先保留原檔。 |
| 教育訓練 | `/static/training.html` → 建立課程，分段錄製或加入既有逐字稿。「先看草稿」只採已確認內容；已結課不等於整合筆記完成。 |
| 查來源／修正術語 | `/static/knowledge.html` → 查詢來源、提出詞彙。核准後供新任務使用，不會自動改寫歷史紀錄。 |

會議產出後即可閱讀與下載「議題式 Word」或「原格式 Word」。決議和待辦只記錄會中內容，不追蹤執行結果。未提到的負責人或期限標為「未提及」，不建立待確認佇列。個別會議的「人工複核（選用）」與「錄音與逐字稿品質」可按需要展開。

一般會議中，可降級的轉錄缺漏會標示待確認，候選原文獨立列在附錄，不作決議與待辦依據。**任務完成不代表逐字稿已核准。** 英文保留原文，中譯另列。新錄影只有在適用、通過同圖核對且實際引用時，才會在議題及兩種 Word 匯出中顯示截圖；沒有合格畫面仍可產出文字版。

## 常見狀況

| 現象 | 第一個檢查點 |
| --- | --- |
| 網頁開不起來 | 先看啟動視窗及連接埠。`/livez` 看程序、`/readyz` 看資料庫與 worker、`/health` 看版本、容量與備份警示。 |
| 錄到一半中斷 | 回到同一裝置、瀏覽器設定檔及網站，查看「可恢復的中斷錄製」。先確認任務是否已排入，勿清除網站資料或反覆送出。 |
| 任務停很久、429 | 先看任務事件，分辨排隊、模型額度、分段補救或發言人分群。勿因等待就完整重跑，避免重複請求。 |
| 草稿有缺漏 | 點時間碼核對原音。「重新檢核」與「重跑」不同；後者可能再送模型。詳見[品質修訂](docs/operations-reference.md#web-品質修訂工具)。 |
| 備份警示 | 先核對異地路徑、剩餘容量、完整性與還原測試；能開啟站台不代表備份成功。 |

## 資料與復原

| 設定 | 用途 |
| --- | --- |
| `DB_PATH`、`MEETING_TEMP_DIR` | SQLite（預設 `meetings.db`）與工作暫存。 |
| `MEETING_OUTPUT_DIR`、`MEETING_SOURCE_AUDIO_DIR` | Markdown 與保留的原始影音，預設 `output/`、`output/source_audio/`。 |
| `MEETING_BACKUP_DIR`、`MEETING_OFFSITE_BACKUP_DIR` | 本機備份及選配的異地目的地；v3 快照的 ZIP 與同目錄 `media_objects/` 必須一起保留。 |
| `BACKUP_MIN_INTERVAL_HOURS`、`DB_BACKUP_KEEP`、`MEETING_LOCAL_SNAPSHOT_KEEP` | 啟動時檢查變更與最短間隔；長時間運行的 Windows 主機可另裝[備份排程](docs/operations-reference.md#例行檢查)。本機 ZIP 可另設保留份數。 |
| `SOURCE_MEDIA_ARCHIVE_RETENTION_DAYS`、`JOB_RETENTION_DAYS` | 分別控制手動移除後的影音保留期與已結束任務歷程，並非一般會議紀錄的到期日。 |

還原只對空目錄演練。勿將金鑰、資料庫、影音、輸出、備份或日誌提交 Git。詳見[備份與還原](docs/operations-reference.md#健康與備份)及[安全說明](SECURITY.md)。

## 開發與驗證

後端入口 `backend/main.py` → 持久化任務與處理流程 `backend/tasks.py` → `backend/database.py`。草稿規則見 `backend/partial_delivery.py`，網頁在 `static/`，桌面工具在 `gui/`，測試在 `tests/`。

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_ci_tests.py
.\.venv\Scripts\python.exe scripts/check_architecture.py
node tests/dashboard_requests_test.js
node tests/minutes_reader_test.js
git diff --check
```

第一個命令建立暫時 SQLite 並使用測試設定。JavaScript 測試需 Node.js。一般驗證不需要啟動正式站；整站冒煙測試、資料回填、快取隔離或 `--apply` 均須先核對目標和寫入範圍。

延伸閱讀：[架構](ARCHITECTURE.md) · [開發規範](CONTRIBUTING.md) · [品質紀錄](docs/meeting-quality-upgrades.md) · [離線品質基準](benchmarks/meeting_quality/README.md) · [維運指令索引](docs/operations-reference.md#測試與資料修復)
