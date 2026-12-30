# 專案健檢｜2026-12-27

## 健檢後續：六項介面修正與音訊快取已部署

2026-12-30 核對：正式站已包含這批修正及後續的首頁簡化。下列重現步驟與效能數據為 12 月 27 日健檢時的紀錄，並非目前仍未處理的問題清單。

下方保留修正前的重現步驟和時間基準。本次只處理六項介面問題與音訊快取；沒有改動發言人分群、補救等待策略或正式資料。

| 範圍 | 修正後驗收條件 |
| --- | --- |
| 教育訓練 | 只填空白不送出；422 指出欄位、保留輸入。補送 503 後，同段可重選同一檔；輪詢或更新不會清掉該段提示，成功後解除。 |
| 上傳／錄製 | 推斷不出政策時，先按「重新確認處理方式」。未確認前不能上傳、開始錄製或重送本機副本；恢復後必須手動送出。機密課程不能改用雲端。 |
| 知識庫 | 非 JSON 的 502 回應顯示可理解的服務錯誤，可原地重試；成功後清除舊警示。 |
| 桌面兩個入口 | 舊 GUI 依平台開檔。桌面錄音依 `MEETING_SERVER_URL` 或本次輸入的首頁開啟瀏覽器，資料夾／開檔／瀏覽器失敗提供人工處理方式。既有已下載的執行檔不會自行更新。 |
| 音訊快取 | 同一輪、同一來源的三次品質檢查只解碼一次；不同檔案或另一次檢查不共用。 |

重現測試：`scripts/run_ci_tests.py` 包含 [快取測試](../tests/test_audio_cache_reuse.py) 和 [桌面開啟測試](../tests/test_desktop_open_targets.py)。有 Playwright 和 Chrome 的環境另跑 `python tests/ui_recovery_browser.py`，以合成資料和攔截請求測試三種尺寸，截圖及事件記錄存入 `tmp/ui-recovery-*/`。桌面測試使用作業系統呼叫替身，不會實際送出錄音或啟動外部應用程式。

瀏覽器複驗：Chrome，1440×900、1024×768、390×844，各測教育訓練、知識庫、一般上傳／錄製、機密課程錄製。12 組情境均通過，30 個畫面狀態未出現非預期的整頁水平溢出或 JavaScript 例外。僅出現測試刻意注入的 422、502、503。手機版已核對補送說明、處理方式重試按鈕和恢復後的查詢畫面。未實際啟用硬體或測試正式站。

隔離回歸複驗：889 項全數通過，含原先超時的儀表板測試，未放寬門檻。另跑 21 項重點複測、兩套 Node 測試、架構檢查、安全掃描及 Git 差異格式檢查，均通過。這些重點複測與全套測試有重疊，不另加總。

## 原始健檢基準

範圍：`2287afc` 加上當時工作樹的既有變更。這是檢查記錄，不是上線公告。未刪除候選檔、改動執行邏輯或設定、重跑會議、呼叫雲端模型或部署。行號供定位，版本變動時請用函式名稱搜尋。

先處理兩件事：**教育訓練補送失敗後無法再選檔**，以及**錄製／上傳不能確認處理政策時沒有提示**。效能方面，分段轉錄累積時間最長；最明確的固定等待則是發言人分群逾時。

## 介面：失效操作與錯誤訊息

[逐項控制項清單](ui-control-inventory.md)列出 175 處宣告。這是程式碼位置，不是 175 個獨立按鈕，也不是 175 次端到端測試。

| 優先度與證據 | 如何重現及影響 | 建議修正與驗收條件 |
| --- | --- | --- |
| 高・瀏覽器重現 | `static/training.js:235,315–333,356`。對「等待送出檔案」段落補送原始檔，模擬 `/upload-media` 回 503，明細不變。選檔欄位仍停用；桌面再等一輪 8 秒輪詢，警示消失、欄位仍上鎖。 | `finally` 恢復原欄位並清空檔案值，避免同檔無法再觸發 change。只在成功或使用者關閉時清除此筆錯誤。用同一檔重選，確認恰好送出一次。 |
| 高・瀏覽器重現 | `static/recording-quality.js:18–31`。能力查詢 `/knowledge/capabilities` 回 503，兩個選單仍以雲端為預設，雲端、本地均可選，沒有提示。這是前端狀態不明，不能推論已外送。 | 顯示「無法確認處理方式，請重試」，保留本機錄音；查明政策前不提交，重新取得後依授權開放選項。 |
| 中・瀏覽器重現 | `static/training.js:131–141,286–289`。課程名稱輸入三個空格，瀏覽器允許送出，實際送出空字串。模擬 FastAPI 422 驗證陣列後顯示 `[object Object]`。`backend/training_api.py:27` 要求至少一個字元。 | 先 trim 再檢查，顯示「請輸入課程名稱」並聚焦。將陣列型 detail 轉成欄位及可理解的原因，保留輸入。 |
| 中・瀏覽器重現 | `static/knowledge.js:7–12,38–45`。查詢遇到代理回傳 502 HTML，顯示 `Unexpected token '<'`，另有一般重試文字，未說明服務狀態。 | 依回應類型解析；非 JSON 顯示「查詢服務暫時無法使用（502），請稍後重試」，不要顯示原始錯誤頁。 |
| 中・程式確認 | `gui/app.py:288–293`。舊版桌面「開啟會議記錄」一律呼叫 macOS 的 `open`；此 Windows 環境未找到該命令，檔案存在時仍可能無法開啟。 | Windows 用 `os.startfile`，其他平台選對應開檔方式，處理失敗並提供可複製路徑。 |
| 中・程式確認 | `gui/desktop_recorder.py:50–51,119–121`。上傳頁有固定區網網址作為後備，沒有判斷 `webbrowser.open` 回傳 False；資料夾移除後 `os.startfile` 沒有例外提示。 | 使用明確設定的 `MEETING_SERVER_URL`；啟動失敗顯示可複製網址或路徑和下一步。未連線驗證該區網網址。 |

### 覆蓋與限制

- 3 個網頁：123 個 button 標記、6 處動態按鈕、9 處按鈕角色、21 個 a 標記、4 處動態連結、6 個 form；另有兩個桌面程式的 5 個按鈕和 1 個核取方塊。檢查了 inline handler、事件委派、模板與固定資源；「使用中」封存鈕是刻意停用。
- 以暫時 Chrome 設定檔、合成會議與課程測試 1440×900、1024×768、390×844，攔截所有網站請求。知識庫查詢、詞彙提案、核准對話框（取消及確認）、建立課程、加入課程影音、加入既有紀錄等 6 個表單均操作過。另測補送、錄製模式切換、上傳入口、會議詳情及兩個編輯器。前述 403／422／502／503 是測試注入，不是正式站錯誤統計。
- 正常的防呆：空白必填欄位、未選課程影音、未選既有紀錄均有提示。摘要／逐字稿太短會被擋下；模擬儲存被拒後會提示失敗，按鈕可重試。詳情提供 `layout=topics` 和 `layout=original` 兩種 Word 連結。
- 固定資源與站內連結未發現缺檔或缺路由。`/history`、桌面錄音下載、課程筆記、原始媒體、關鍵畫面及 Word 匯出有後端對應；桌面 ZIP 目前存在，未建置的環境則可能回 409。知識庫的 `#recording` 會由 JavaScript 切頁。只驗證連結與路由存在不代表每筆資料都有可用檔案。
- 未逐一實際執行所有角色及動態狀態。刪除、重跑、批次檢核、封存、還原、正式下載、裝置權限、實際收音及桌面 OS 開檔不在本次實機驗證範圍。沒有使用正式帳號或影音做介面測試。

## 效能：處理時間花在哪裡

以唯讀 SQLite 查詢 `jobs`、`job_events` 與同一 job 的品質報告，不讀逐字稿或原始影音。取已完成的 audio_processing 任務，由最後一次 claimed 計至其後第一次 status_done，要求有音訊預檢、末段轉錄完成／沿用及摘要開始事件。排除排隊、先前嘗試和缺少可比較事件的任務。數字是事件間隔，不是函式的 CPU 執行時間，也不是雲端服務的純延遲。

2026-07-31 至 12-24 可比 110 筆，總耗時中位數 743 秒、P90 2,268 秒；分段處理占累計耗時 57.6%。以下採較接近當前版本的 12-03 至 12-24 共 12 筆，合計 13,820 秒，單筆中位數約 15 分 46 秒、P90 25 分 39 秒。樣本不按音檔長度校正，不能直接作版本快慢比較。

| 事件區間（近期 12 筆） | 累計秒 | 占比 | 單筆中位秒 | P90 秒 |
| --- | ---: | ---: | ---: | ---: |
| 接手至音訊預檢後第一個事件 | 1,671 | 12.1% | 85 | 191 |
| 該事件至末段完成／沿用（含檢核與補救） | 7,497 | 54.2% | 433.5 | 970 |
| 末段至開始摘要（含發言人分群） | 3,584 | 25.9% | 300 | 301 |
| 開始摘要至完成（含翻譯與寫檔） | 1,068 | 7.7% | 56 | 200 |

各列中位數不可相加；占比按累計秒數計算，P90 取排序後第 ⌈0.9n⌉ 筆。近期 11 筆的 `diarization.status` 為 `timed_out`，間隔為 300–301 秒；唯一完成者等了 282 秒。僅憑事件間隔無法將整段時間都算給單一函式。

### 三個可分開驗證的改法（第 1 項已部署）

1. **先讓同一次音訊檢查共用解碼結果。** `backend/tasks.py:3261` 用 `or {}` 取代呼叫端傳入的空字典，使 `:8311–8343` 預備的共用快取始終空白。改成只在值為 None 時建立字典。合成測試對同來源呼叫三次、替代解碼器計數：傳空字典讀取 3 次，傳預先非空的共用字典讀取 1 次。這是呼叫次數，不是整體加速三倍。驗收：首輪為空也只解碼一次，品質結果一致；限本輪、同一來源使用，避免跨任務保留影音。
2. **先在測試環境縮短發言人分群上限。** `backend/speech_process.py:22` 的 `MEETING_DIARIZATION_TIMEOUT_SECONDS` 預設 300，可試 90。對同樣逾時的任務，單筆等待上限差 210 秒。唯一成功者也超過 90 秒，縮短必有品質取捨；依 `backend/local_speech.py:102–128` 保留「發言人待確認」警示。比較完成率、標籤可用率及總耗時，不宜直接改全站。
3. **對一般草稿的補救設較短的時間上限。** 依「補救轉錄／轉錄不完整，改切」事件到下一個分段開始、完成或沿用估計，近期 6 筆有這類間隔，共約 1,555 秒（占總時間 11.3%，已含在分段內）。目前 `backend/transcription_budget.py:11–12` 以每段 32 次、每任務 160 次為上限，次數不代表時間。可在追加請求前檢查本段累計補救等待，例如 120 秒後停止追加，沿用 `backend/partial_delivery.py` 的待確認附錄。不要中止已驗收段或自動重送。以每小時音訊所需時間、未確認比例及請求數共同驗收，避免只是增加缺漏。

## 未使用檔案與程式碼

盤點起點為 Git 追蹤及未忽略的新檔，共 222 個路徑（含 158 個 Python、17 個 JS、3 個 HTML、6 個 CSS）。Python 解析頂層定義與 import，交叉查詢應用、測試、啟動腳本、模板、CSS 選擇器與檔名。第三方壓縮碼不做內部死碼判定。未把執行資料、備份、模型、金鑰、建置產物或虛擬環境當成原始碼。動態載入、外部排程、反射及相容匯出皆可能造成誤判。

### 檔案

- 以檔名和模組名搜尋，沒有找到可直接判定廢棄的後端／GUI 模組或靜態資源。`scripts/backfill_structured_minutes.py`、`scripts/cleanup_test_artifacts.py`、`scripts/preview_knowledge.py` 在盤點時未見其他檔直接呼叫，屬手動維運或預覽入口；不能據此刪除。
- 工作區另有 `.venv.broken-20260810-183310`、`.venv.broken-20260811-084036`。目前啟動與測試用 `.venv`；兩個舊資料夾只列待核對，未掃描其中的第三方套件或確認外部工具是否仍使用。
- 根目錄 `test_regex.py` 與 `test_gemini.py` 屬測試探索範圍。`backend/auth.py` 的 `permission_for_request` 由其他模組匯入，非多餘 import。

### 程式碼候選

| 檔案（原始行號） | 查無其他直接同名引用的私有函式／常數 |
| --- | --- |
| `backend/database.py` | 91 `_has_repeated_transcript_turn_loop`、1160 `_legacy_markdown_quality_warning_count` |
| `backend/exporter.py` | 150 `_content_with_quality_review_note`（包裝函式） |
| `backend/main.py` | 2600 `_add_detail_segment_issue`、2933 `_detail_section`、2944 `_detail_ids`；223 `API_BOOTSTRAP_TTL_SECONDS` |
| `backend/tasks.py` | 862 `_transcript_quality_notice`、5614 `_is_initial_dense_audio`、6935 `_coalesce_audio_gap_ranges` |
| `backend/transcript_diagnostics.py` | 198 `_detail_repetition_location` |
| `meeting_assistant.py` | 113 `DOMAIN_TERMINOLOGY_POLICY`、123 `MEDICAL_DEVICE_RND_ANALYSIS_POLICY` |

另有使用範圍有限的項目，**不要與無引用混算**：

- `static/index.html` 的 `restoreMediaPlayerSeconds`、`qualityTypeMatchesRecord`、`isNeedsReviewRecord`、`qualityWarningSegmentIndices`、`showNeedsReviewMeetings` 未找到前端直接呼叫，但 `tests/test_regressions.py` 會檢查其存在或執行函式。
- `_detail_transcript_repeated_turn_warning`、`review_segment_indices_from_text`、`_summary_response_to_markdown`、`transcript_repeated_turn_warning`、`cut_pcm`、`run_gap_plan` 僅見測試或文件層引用。
- `backend/tasks.py:67–80` 的 `TRANSCRIPT_SECTION_HEADING`、`TRANSCRIPT_SECTION_PATTERN`、`NEXT_TOP_LEVEL_SECTION_PATTERN`、`SEGMENT_RECOVERY_SPLIT_SECONDS`、`TRANSCRIPT_SPEECH_DENSITY_EXCESS_MIN_CHARACTERS`、`TRANSCRIPT_SPEECH_DENSITY_MAX_CHARS_PER_ACTIVE_SECOND` 未見本模組直接讀取。`_extract_post_transcript_sections` 同樣未在本模組讀取，但測試從此處匯入。移除前需檢查對外匯出和舊工具相容性。

## 草稿安全測試與驗證結果

新增 [test_draft_delivery_flow.py](../tests/test_draft_delivery_flow.py)。從 `process_audio_task` 入口執行，使用獨立暫存目錄及 SQLite、合成片段、替身模型與品質訊號；保留實際的草稿組裝、狀態、檔案與資料庫寫入邏輯。不衡量真實語音辨識準確率。

| 情境 | 必須成立 |
| --- | --- |
| 中段無法驗收 | 兩側文字仍進摘要，候選文字只在 01:00–02:00 附錄出現一次，不進摘要、翻譯輸入、儲存參數及 JSON 快取。已完成狀態須註明草稿且保留原音。 |
| 三段皆不可靠 | 不呼叫摘要生成模型，沒有決議或待辦。 |
| 摘要後取消 | 任務仍是取消，不發布 Markdown、不寫入會議，保留原檔，清除本次草稿狀態。 |

- 全套隔離測試 `scripts/run_ci_tests.py`：884 項中 883 通過，1 項失敗。`tests/test_dashboard_responsiveness.py:50` 的 `test_slow_health_does_not_block_jobs_liveness_or_readiness` 等到模擬檢查開始花 1.358 秒，門檻為 1 秒。這不是正式站 `/health` 延遲的實測值。
- 原門檻複測儀表板、草稿單元與整合測試、README 設定檢查共 25 項，全數通過。首次超時的原因未確定，列為待追蹤，未放寬測試。
- 兩套 Node 測試、12 個自有獨立 JS 檔語法、架構檢查與安全掃描通過。瀏覽器模擬過的畫面沒出現未捕捉的 JavaScript 例外或整頁水平溢出；沒有提供可播放的媒體串流，不能據此宣稱跳播或播放成功。

[回到 README](../README.md) · [維運與進階操作](operations-reference.md)
