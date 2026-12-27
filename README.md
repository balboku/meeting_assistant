# 🎙️ AI 語音會議助理 (AI Voice Meeting Assistant)

> 讀取本地音訊/影片或透過 **Web／桌面 GUI** 傳送語音，利用 **Google Gemini API** 原生音訊處理能力，自動生成完整逐字稿與結構化會議記錄。

新增會議品質功能：[操作與安裝說明](docs/meeting-quality-upgrades.md)。包含一般 Windows 桌面收音、整場匿名發言人、共用詞彙、跨會議來源查詢與機密本地逐字稿。日曆自動化不在此範圍。

---

## 🗂️ 完整專案結構

```
meeting_assistant/
├── meeting_assistant.py    # Phase 0：CLI 快速處理腳本
├── backend/                # Phase 1：FastAPI 後端（核心 API）
│   ├── main.py             #   FastAPI 入口與路由
│   ├── database.py         #   SQLite 資料庫（歷史記錄、支援刪除）
│   ├── tasks.py            #   Gemini AI 背景任務（含長音訊/影片自動切割處理）
│   ├── previous_minutes.py #   前次 Word 安全解析、追蹤規則與來源雜湊
│   ├── evidence.py         #   補充資料 / 截圖判讀並追加到會議記錄
│   └── models.py           #   Pydantic 資料結構
├── gui/                    # Phase 2：桌面錄音 GUI
│   ├── app.py              #   Tkinter 主視窗（執行此檔案）
│   ├── recorder.py         #   sounddevice 錄音封裝
│   └── api_client.py       #   後端 HTTP 通訊客戶端
├── static/                 # Phase 4：網頁版前端介面
│   └── index.html          #   提供網頁上傳、歷史瀏覽、原始媒體核對、品質修訂與刪除功能
├── output/                 # AI 生成的 Markdown、原始媒體檔與補充資料附件（自動建立）
│   ├── source_audio/       # 已上傳的原始錄音/錄影保留區（沿用舊資料夾名稱）
│   └── previous_minutes/   # 操作者上傳的前次會議紀錄 .docx 保留區
├── temp/                   # 分段與處理中暫存檔（自動建立）
├── requirements.txt        # 套件相依清單
├── .env                    # 您的私密 API Key（不要上傳 Git！）
└── .env.example            # 環境變數範本
```

---

## 📦 環境建置

### 步驟 1：確認 Python 版本

```bash
python3.14 --version  # 建議 Python 3.14
```

### 步驟 2：安裝相依套件

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install --upgrade pip setuptools wheel
.venv/bin/python -m pip install -r requirements.txt
```

若要完全重現目前驗證過的 Python 3.14 環境，請使用 `requirements.lock`。

### 步驟 3：設定環境變數

```bash
cp .env.example .env
# 用您慣用的編輯器打開 .env，填入相關金鑰
```

`.env` 內容如下（詳見各章節取得說明）：
```
GEMINI_API_KEY=your_gemini_api_key_here
TRANSCRIPTION_MODEL=gemini-3.5-transcribe
TRANSCRIPTION_RECOVERY_MODEL=gemini-3.8-flash
GEMINI_PROJECT_ID=your_google_project_id
MODEL_QUOTA_ROUTING_ENABLED=1
GENAI_HTTP_TIMEOUT_SECONDS=180
SUMMARY_MODEL=gemma-4-31b-it
SUMMARY_FALLBACK_MODEL=gemini-3.1-flash-lite
SUMMARY_VERIFIER_MODEL=gemini-3.5-flash
RECORDING_AUDIO_BITRATE=48000
RECORDING_AUDIO_SAMPLE_RATE=24000
RECORDING_AUDIO_CHANNELS=1
RECORDING_COMPACT_AUDIO_BITRATE=32000
RECORDING_COMPACT_AUDIO_SAMPLE_RATE=16000
RECORDING_VIDEO_BITRATE=1000000
RECORDING_VIDEO_FPS=15
APP_API_KEY=change_me_to_a_long_random_value
MEETING_AUTH_ENABLED=0
MEETING_AUTH_USER_HEADER=X-Meeting-User
MEETING_AUTH_DEFAULT_ROLE=viewer
MEETING_AUTH_TRUSTED_PROXY_NETWORKS=127.0.0.0/8,::1/128
MEETING_AUTH_LAN_SESSION_USER=meeting-lan-editor@meeting-assistant.local
MEETING_AUTH_TRUSTED_LOCAL_NETWORKS=
MAX_UPLOAD_MB=500
PREVIOUS_MINUTES_MAX_MB=20
PREVIOUS_MINUTES_MAX_TEXT_CHARS=50000
CORS_ALLOWED_ORIGINS=http://127.0.0.1:8001,http://localhost:8001
MEETING_ASSISTANT_TRUST_LOCAL_NETWORK=0
MEETING_ASSISTANT_SHARE_HOST=
DB_PATH=./meetings.db
MEETING_TEMP_DIR=./temp
MEETING_OUTPUT_DIR=./output
MEETING_SOURCE_AUDIO_DIR=./output/source_audio
MEETING_PLAYBACK_MEDIA_DIR=./output/playback_media
MEETING_PLAYBACK_REMUX_TIMEOUT_SECONDS=300
MEETING_PREVIOUS_MINUTES_DIR=./output/previous_minutes
MEETING_ATTACHMENT_DIR=./output/attachments
MEETING_BACKUP_DIR=./backups
MEETING_OFFSITE_BACKUP_DIR=
BACKUP_MIN_INTERVAL_HOURS=168
MEETING_DOCX_TEMPLATE_PATH=./4-QA-005 V01 會議紀錄.docx
DB_BACKUP_KEEP=4
JOB_RETENTION_DAYS=30
JOB_QUEUE_MAX_ATTEMPTS=5
JOB_QUEUE_QUALITY_MAX_ATTEMPTS=3
JOB_QUEUE_TRANSIENT_RETRY_DELAY_SECONDS=30
JOB_QUEUE_TRANSIENT_RETRY_BACKOFF_MULTIPLIER=2
JOB_QUEUE_TRANSIENT_RETRY_MAX_DELAY_SECONDS=300
AUDIO_PREPROCESSING=1
AUDIO_MIN_DBFS=-55
AUDIO_NORMALIZE_BELOW_DBFS=-28
AUDIO_INITIAL_SPEECH_FOCUS=1
AUDIO_INITIAL_SPEECH_FOCUS_MIN_ACTIVE_RATIO=0.55
AUDIO_INITIAL_SPEECH_FOCUS_CLIP_DBFS=-0.1
SPEECH_FOCUS_LOSSLESS_UPLOAD=1
SEGMENT_SILENCE_WINDOW_SECONDS=45
SEGMENT_OVERLAP_SECONDS=2
TRANSCRIPT_INTRA_SEGMENT_TIMESTAMP_REGRESSION_TOLERANCE_SECONDS=15
INITIAL_DENSE_AUDIO_SPLIT=1
INITIAL_DENSE_AUDIO_SPLIT_MINUTES=5
INITIAL_CLIPPED_DENSE_AUDIO_SPLIT=1
INITIAL_CLIPPED_DENSE_AUDIO_SPLIT_MINUTES=3
INITIAL_CLIPPED_DENSE_AUDIO_CLIP_DBFS=-0.1
INITIAL_DENSE_AUDIO_MIN_ACTIVE_SECONDS=180
INITIAL_DENSE_AUDIO_MIN_ACTIVE_RATIO=0.55
INITIAL_DENSE_AUDIO_SEGMENT_OVERLAP_SECONDS=5
SEGMENT_OVERLAP_LEADING_FILLER_DEDUPLICATION=1
RECOVERY_SUBSEGMENT_OVERLAP_SECONDS=2
RECOVERY_SHORT_SUBSEGMENT_MAX_SECONDS=30
RECOVERY_SHORT_SUBSEGMENT_OVERLAP_SECONDS=4
TRANSCRIPT_SPEECH_GAP_VALIDATION=1
TRANSCRIPT_SPEECH_GAP_SECONDS=60
TRANSCRIPT_SPEECH_GAP_MIN_ACTIVE_SECONDS=12
TRANSCRIPT_SPEECH_GAP_MIN_ACTIVE_RATIO=0.25
TRANSCRIPT_SPEECH_DENSITY_VALIDATION=1
TRANSCRIPT_SPEECH_DENSITY_MIN_ACTIVE_SECONDS=90
TRANSCRIPT_SPEECH_DENSITY_SHORT_SEGMENT_MIN_ACTIVE_SECONDS=15
TRANSCRIPT_SPEECH_DENSITY_MIN_ACTIVE_RATIO=0.45
TRANSCRIPT_SPEECH_DENSITY_MIN_CHARS_PER_ACTIVE_SECOND=2.5
TRANSCRIPT_SPEECH_DENSITY_MIN_RELIABLE_ACTIVE_SECONDS=8
TRANSCRIPT_SPEECH_DENSITY_MAX_CHARS_PER_ACTIVE_SECOND=8
TRANSCRIPT_SPEECH_DENSITY_MAX_WORDS_PER_ACTIVE_SECOND=8
TRANSCRIPT_SPEECH_DENSITY_EXCESS_MIN_CHARACTERS=8
TRANSCRIPT_SPEECH_ACTIVITY_DBFS_FLOOR=-50
TRANSCRIPT_LOCAL_SILENCE_SKIP_MIN_SECONDS=5
TRANSCRIPT_LOCAL_SILENCE_SKIP_MAX_ACTIVE_SECONDS=2
TRANSCRIPT_LOCAL_SILENCE_SKIP_MAX_ACTIVE_RATIO=0.05
TRANSCRIPT_LOCAL_DENSITY_VALIDATION=1
TRANSCRIPT_LOCAL_DENSITY_WINDOW_SECONDS=90
TRANSCRIPT_LOCAL_DENSITY_STEP_SECONDS=45
TRANSCRIPT_LOCAL_DENSITY_MIN_ACTIVE_SECONDS=35
TRANSCRIPT_LOCAL_DENSITY_MIN_ACTIVE_RATIO=0.45
TRANSCRIPT_LOCAL_DENSITY_MIN_CHARS_PER_ACTIVE_SECOND=1.5
TRANSCRIPT_LOCAL_DENSITY_MAX_RANGES=4
TRANSCRIPT_SPEECH_GAP_MAX_RANGES=6
TRANSCRIPT_REPAIR_CONTEXT_SECONDS=6
TRANSCRIPT_REPAIR_DIRECT_SPLIT_SECONDS=180
TRANSCRIPT_CONFIRMED_GAP_RECOVERY_SECONDS=180
TRANSCRIPT_MULTI_GAP_RECOVERY_SECONDS=120
TRANSCRIPT_LOCAL_REPAIR_RECOVERY_SECONDS=60
TRANSCRIPT_SEVERE_LOCAL_DENSITY_MAX_CHARS_PER_ACTIVE_SECOND=0.5
TRANSCRIPT_SEVERE_LOCAL_DENSITY_RECOVERY_SECONDS=30
TRANSCRIPT_CRITICAL_RERUN_ESCALATION=1
TRANSCRIPT_CRITICAL_SUSTAINED_GAP_SECONDS=60
TRANSCRIPT_CRITICAL_REPETITION_MIN_TURNS=8
TRANSCRIPT_SHORT_CYCLE_DUPLICATE_VALIDATION=1
TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MIN_CHARS=20
TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MIN_SIMILARITY=0.88
TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MIN_TURNS=3
TRANSCRIPT_SHORT_CYCLE_DUPLICATE_WINDOW_TURNS=4
TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MAX_SPAN_SECONDS=30
```

安全預設：loopback 可由本機使用，區網入口必須先取得有效的 bootstrap/API session，不把「同 Wi-Fi」當成身分。若明確啟用長效區網網址，必須同時指定精確 CIDR 與獨立的 LAN 使用者；不能將所有私有網段或 LAN 同仁映射成本機管理員。

帳號、角色、稽核紀錄與中央路由權限政策已完成。`MEETING_AUTH_ENABLED=1` 時，本機 loopback 或有效 API session 會映射到 `MEETING_AUTH_LOCAL_SESSION_USER`；明確信任 CIDR 內的直接連線則映射到 `MEETING_AUTH_LAN_SESSION_USER`。只有 `MEETING_AUTH_TRUSTED_PROXY_NETWORKS` 內的代理可以提供身分 header，外部用戶端直接偽造會被拒絕。所有 jobs、meetings、source-media 與 admin 路由都依最小權限檢查，角色只從 `app_users` 讀取。

> 資安提醒：不要提交 `.env`、`meetings.db*`、`temp/`、`output/`、`backups/`、`logs/`、原始錄音、會議記錄或匯出的文件。若金鑰曾暴露，請立即輪換 `GEMINI_API_KEY` 與 `APP_API_KEY`。

---

## 🧰 驗證與維運

常用的本機驗證命令集中在 `scripts/verify.sh`；Windows 可直接跑 PowerShell 版：

```bash
scripts/verify.sh
```

```powershell
.\scripts\verify.ps1
```

它會執行單元測試、Python 編譯檢查、相依套件檢查、網頁 inline JavaScript 語法檢查與不安全分段快取檢查。若偵測到舊快取有時間戳越界或重複幻覺等問題，先以可復原方式隔離，再重新驗證：

```powershell
.\.venv\Scripts\python.exe scripts\prune_bad_segment_cache.py --apply
```

隔離檔與 `manifest.json` 會保留在 `output/segment_cache_quarantine/`，不會永久刪除。若後端已在本機啟動，可再跑前端 smoke：

```bash
BASE_URL=http://127.0.0.1:8001 scripts/smoke_e2e.sh
```

```powershell
$env:BASE_URL = "http://127.0.0.1:8001"
.\scripts\smoke_e2e.ps1
```

若只是想在 Windows 直接啟動臨時後端並跑完 smoke，可用：

```powershell
.\scripts\smoke_with_server.ps1
```

品質警示欄位若懷疑清單、搜尋與詳情顯示不一致，可跑一致性稽核；它也會檢查逐字稿品質警示是否帶有可行動的問題分段或位置。未帶 `--base-url` 時會直接用目前專案的 SQLite 與 FastAPI app 檢查，不需要先啟動後端：

```bash
.venv/bin/python scripts/audit_quality_consistency.py
.venv/bin/python scripts/audit_quality_consistency.py --base-url http://127.0.0.1:8001
```

舊紀錄若已能從 Markdown 推回「第 N 段」問題位置，但資料庫中的 `quality_report_json` 仍是舊式模糊警示，可先 dry-run 檢查會回寫哪些紀錄，再用 `--apply` 寫入結構化問題分段：

```bash
.venv/bin/python scripts/backfill_quality_review_segments.py
.venv/bin/python scripts/backfill_quality_review_segments.py --apply
```

若資料庫已能顯示問題分段，但實體 Markdown 檔案仍缺少「逐字稿品質複核提示」，可用另一個 dry-run 工具檢查並補回檔案提示；這會讓直接開啟或複製舊 Markdown 時也看得到第幾段需要複核：

```bash
.venv/bin/python scripts/backfill_markdown_quality_notes.py
.venv/bin/python scripts/backfill_markdown_quality_notes.py --apply
```

離線會議紀錄品質基準不會呼叫 AI，也不會產生費用：

```bash
.venv/bin/python scripts/run_quality_benchmark.py benchmarks/meeting_quality/cases.example.json --min-score 80
.venv/bin/python scripts/run_quality_benchmark.py --scan-dir output --limit 20 --min-score 75 --format summary
```

第一行適合跑人工確認過的固定案例；第二行會掃描最近產出的 Markdown 會議紀錄，快速找出結構或逐字稿品質疑似退步的檔案。

可調整的維運環境變數：

| 變數 | 預設值 | 用途 |
|------|--------|------|
| `TRANSCRIPTION_MODEL` | `gemini-3.5-transcribe` | 專用語音轉錄使用 Interactions REST API，保留英文原文，中文以本機 OpenCC 轉繁體；逐字時間與片段內匿名發言人標籤來自音訊回應。既有 `GEMINI_MODEL` 設定仍相容。 |
| `GEMINI_PROJECT_ID` | `configured-gemini-project` | 額度與冷卻狀態的專案範圍；同專案多個 API key 不能視為多份額度。模型冷卻保存於 SQLite `model_quota_state`，不儲存憑證或逐字稿。 |
| `MODEL_QUOTA_ROUTING_ENABLED` | `1` | 啟用已確認免費的模型候選池與保守 RPM／TPM／RPD 排程。429 先換可用模型；全部受限則排入等待、不扣失敗次數，恢復後沿用已驗證進度。設 `0` 只保留主模型與既有指定備援，不擴展模型池。這不是保證雲端永遠可用或實際剩餘額度查詢。 |
| `TRANSCRIPTION_RECOVERY_MODEL` | `gemini-3.8-flash` | 轉錄仍有可驗證品質異常時的獨立補救模型；額度路由也先使用此指定備援，再嘗試免費候選池。較佳候選稿可接續剩餘區間。設為與 `TRANSCRIPTION_MODEL` 相同只停用獨立品質補救；額度路由由 `MODEL_QUOTA_ROUTING_ENABLED` 控制。 |
| `TRANSCRIPTION_FULL_RERUN_MODEL` | `gemini-3.8-flash` | 手動「完整重跑」指定分段時使用的模型；按整份「重跑」時，也只會套用到既有品質報告已用音訊證實有重大異常的時間區間。即使新版依語音密度重新切段，系統也會按原始媒體時間重新定位，不會誤用舊分段編號；原本的音訊品質證據會隨佇列保留。預設沿用補救模型，通常以約 60 秒小段轉錄；若本機已確認文字量極端偏低，會直接縮為 30 秒，避免先進行一次已知較不穩定的嘗試。設為與 `TRANSCRIPTION_MODEL` 相同可維持原模型。 |
| `TRANSCRIPT_SEMANTIC_REVIEW_MODEL` | `gemma-4-31b-it` | 手動「語意檢核」使用的文字模型；只標示高度明確的語句失真時間位置，不會改寫逐字稿、摘要或待辦事項。 |
| `TRANSCRIPT_SEMANTIC_REVIEW_FALLBACK_MODEL` | `gemini-3.5-flash` | 語意檢核主模型暫時失敗時使用的備援模型；只在主模型失敗時呼叫。 |
| `GENAI_HTTP_TIMEOUT_SECONDS` | `180` | Gemini 單次 HTTP 請求的逾時秒數，涵蓋上傳、轉錄與摘要；逾時後交由既有任務佇列重試，避免工作永久停在處理中。 |
| `SUMMARY_MODEL` | `gemma-4-31b-it` | 根據完整逐字稿產生討論摘要、最終決議與待辦事項的文字模型。 |
| `SUMMARY_FALLBACK_MODEL` | `gemini-3.1-flash-lite` | 摘要模型失敗時自動改用的備援模型，避免整體任務直接失敗。 |
| `SUMMARY_VERIFIER_MODEL` | `gemini-3.5-flash` | 使用「高品質重整」時，第二階段的證據查核模型。 |
| `RECORDING_AUDIO_BITRATE` | `48000` | 標準瀏覽器錄音的 Opus 位元率（bps）。 |
| `RECORDING_AUDIO_SAMPLE_RATE` | `24000` | 標準錄音取樣率（Hz）。 |
| `RECORDING_AUDIO_CHANNELS` | `1` | 錄音聲道數，會議語音建議單聲道。 |
| `RECORDING_COMPACT_AUDIO_BITRATE` | `32000` | 省容量語音 profile 的 Opus 位元率（bps）。 |
| `RECORDING_COMPACT_AUDIO_SAMPLE_RATE` | `16000` | 省容量語音 profile 的取樣率（Hz）。 |
| `RECORDING_VIDEO_BITRATE` | `1000000` | 錄影平衡 profile 的影像位元率（bps），鏡頭錄影與螢幕錄影皆使用此設定。 |
| `RECORDING_VIDEO_FPS` | `15` | 錄影平衡 profile 的目標幀率。 |
| `DB_PATH` | `./meetings.db` | SQLite 資料庫位置，測試或部署時可換到獨立磁碟路徑。 |
| `MEETING_TEMP_DIR` | `./temp` | 分段與處理中的暫存檔資料夾；過期暫存會自動清理。 |
| `MEETING_OUTPUT_DIR` | `./output` | 生成 Markdown 會議記錄的輸出資料夾。 |
| `MEETING_SOURCE_AUDIO_DIR` | `./output/source_audio` | 已上傳原始錄音/錄影的保留資料夾，處理完成後不會自動刪除。 |
| `MEETING_PLAYBACK_MEDIA_DIR` | `./output/playback_media` | 瀏覽器第一次開啟 WebM 時，用 FFmpeg stream-copy 建立的可拖曳播放快取；不重新編碼，也不改寫或取代原始 SHA-256 檔案。 |
| `MEETING_PLAYBACK_REMUX_TIMEOUT_SECONDS` | `300` | 首次播放建立 WebM 有限時長與 seek 索引的最長處理秒數（10-1800）；成功後沿用內容定址快取。 |
| `MEETING_PREVIOUS_MINUTES_DIR` | `./output/previous_minutes` | 選填前次會議紀錄 `.docx` 的保留資料夾；佇列重試與摘要重整會沿用相同來源。 |
| `PREVIOUS_MINUTES_MAX_MB` | `20` | 前次會議紀錄 Word 的壓縮檔大小上限。 |
| `PREVIOUS_MINUTES_MAX_TEXT_CHARS` | `50000` | 從前次 Word 擷取並提供摘要模型的文字上限；超出內容會標示為已截斷。 |
| `MEETING_ATTACHMENT_DIR` | `./output/attachments` | 會議補充資料、截圖、PDF、文件的保存位置。 |
| `MEETING_BACKUP_DIR` | `./backups` | 啟動維護時保存一致性 SQLite 備份與 v2 完整記錄快照的位置。 |
| `MEETING_OFFSITE_BACKUP_DIR` | 空白 | 可選的不同磁碟或網路分享路徑；設定後會原子複製 v2 快照、再驗證 SHA-256/ZIP/SQLite。不可與本機備份目錄相同。 |
| `MEETING_DATABASE_MAX_BYTES` | `2147483648` | `/health` 的 SQLite 容量上限；超過時降級，避免無聲逼近單機容量。 |
| `MEETING_SOURCE_MEDIA_MAX_BYTES` | `21474836480` | 原始媒體容量健康門檻。 |
| `MEETING_BACKUP_MAX_BYTES` | `21474836480` | 本機備份容量健康門檻。 |
| `MEETING_MIN_FREE_DISK_BYTES` | `5368709120` | 本機資料磁碟的最低可用空間。 |
| `BACKUP_MIN_INTERVAL_HOURS` | `168` | 啟動時及已安裝的排程檢查；資料或媒體有變更且距前份快照至少 7 天才例行新增備份。損壞或缺少可用備份時可提前補建。 |
| `FULL_SNAPSHOT_MIN_INTERVAL_HOURS` | 未設定 | 舊版相容別名；只有未設定 `BACKUP_MIN_INTERVAL_HOURS` 時才採用，建議改用新名稱。 |
| `MEETING_DOCX_TEMPLATE_PATH` | `./4-QA-005 V01 會議紀錄.docx` | Word 匯出使用的本機範本路徑。公司表單範本請保留在本機，不提交到 Git。 |
| `DB_BACKUP_KEEP` | `4` | 本機 SQLite、完整記錄快照與異地快照各保留最近 4 份。 |
| `MEETING_LOCAL_SNAPSHOT_KEEP` | 空白 | 只覆寫日常本機完整 ZIP 的保留份數，至少 2 份；未設定沿用 `DB_BACKUP_KEEP`，不影響 SQLite、異地或發版專用子目錄。可設 2，搭配異地保留 4，降低重複影音副本占用。 |
| `SOURCE_MEDIA_ARCHIVE_RETENTION_DAYS` | `90` | 手動移除原始錄音/錄影後，`backups/source_media_deleted/` 備份保留天數；設為 `0` 可停用自動清理。 |
| `JOB_RETENTION_DAYS` | `30` | 已完成、失敗或取消任務的保留天數。 |
| `JOB_QUEUE_MAX_ATTEMPTS` | `5` | 自動處理任務最多嘗試次數；用於降低 503/暫時性服務忙碌造成的失敗。 |
| `JOB_QUEUE_QUALITY_MAX_ATTEMPTS` | `3` | 非暫時性的轉錄品質失敗最多嘗試次數；避免對穩定缺陷重複消耗模型額度。 |
| `JOB_QUEUE_LEASE_SECONDS` | `90` | 全域 worker 與處理中任務 lease；多 Uvicorn 行程只能有一個有效 worker。 |
| `JOB_QUEUE_HEARTBEAT_SECONDS` | `15` | worker/任務 lease 續約頻率；失去 fencing generation 的行程不可提交結果。 |
| `JOB_QUEUE_TRANSIENT_RETRY_DELAY_SECONDS` | `30` | 偵測到 503、429、UNAVAILABLE、timeout 等暫時性錯誤時，第一次重試前等待秒數。 |
| `JOB_QUEUE_TRANSIENT_RETRY_BACKOFF_MULTIPLIER` | `2` | 暫時性錯誤每次重試的等待倍數；預設依序為 30、60、120 秒。 |
| `JOB_QUEUE_TRANSIENT_RETRY_MAX_DELAY_SECONDS` | `300` | 暫時性錯誤單次等待的上限秒數，避免等待時間無限增加。 |
| `AUDIO_PREPROCESSING` | `1` | 啟用免費本機音訊預檢；音量過低時建立正規化暫存副本，爆音高密度來源可建立語音聚焦暫存副本，原始媒體檔不變。 |
| `AUDIO_MIN_DBFS` | `-55` | 低於此平均音量時視為幾乎沒有可辨識聲音，避免浪費模型額度。 |
| `AUDIO_NORMALIZE_BELOW_DBFS` | `-28` | 平均音量低於此值才進行本機音量正規化。 |
| `AUDIO_INITIAL_SPEECH_FOCUS` | `1` | 首次轉錄若同時有爆音、高語音密度與大動態範圍，建立本機 24 kHz 無損 FLAC 語音聚焦副本；一般錄音與原始媒體檔不受影響。 |
| `AUDIO_INITIAL_SPEECH_FOCUS_MIN_ACTIVE_RATIO` | `0.55` | 首次語音聚焦所需的最小有效語音比例；可避免在大多安靜或間歇性錄音上做不必要的有損暫存處理。 |
| `AUDIO_INITIAL_SPEECH_FOCUS_CLIP_DBFS` | `-0.1` | 首次轉錄只有峰值接近 `0 dBFS` 的實際爆音才建立語音聚焦副本，避免峰值正常的錄音被不必要地重編碼；已確認異常後的補救仍採用較寬的 `RECOVERY_SPEECH_FOCUS_CLIP_DBFS`。 |
| `SPEECH_FOCUS_LOSSLESS_UPLOAD` | `1` | 將系統建立的語音聚焦 FLAC 分段及其後續重跑／局部補救子段直接無損上傳，避免在品質補救前再次壓成 MP3；僅影響已判定高風險的爆音或品質異常分段，一般錄音維持較小 MP3。 |
| `SPEECH_FOCUS_TIMEOUT_SECONDS` | `180` | 本機 `ffmpeg` 建立語音聚焦 FLAC 的最長處理秒數（90-600）；較長錄音不會因舊版 90 秒時限而過早回退原音。 |
| `RECOVERY_SPEECH_FOCUS` | `1` | 僅在已被品質檢核標示、需要重跑的分段中建立 24 kHz 無損 FLAC 語音聚焦暫存副本；避免重複 MP3 壓縮與 `loudnorm` 的過度升頻，原始媒體檔不變。 |
| `RECOVERY_SPEECH_FOCUS_CLIP_DBFS` | `-0.5` | 補救時偵測到接近滿刻度峰值才考慮語音聚焦處理。 |
| `RECOVERY_SPEECH_FOCUS_MIN_DYNAMIC_RANGE_DB` | `14` | 峰值與平均音量至少相差此值才套用動態壓縮，避免不必要處理正常錄音。 |
| `RECOVERY_SPEECH_FOCUS_TARGET_LUFS` | `-19` | 語音聚焦副本的目標響度；搭配壓縮後拉回安靜發言，僅影響問題分段的暫存副本。 |
| `RECOVERY_SPEECH_FOCUS_TRUE_PEAK_DB` | `-1.5` | 語音聚焦副本的真實峰值上限，避免壓縮後再度爆音。 |
| `SEGMENT_SILENCE_WINDOW_SECONDS` | `45` | 在目標切點前後搜尋靜音位置的秒數。 |
| `SEGMENT_OVERLAP_SECONDS` | `2` | 相鄰分段保留的短暫重疊秒數（0-10 秒）；切點優先位於靜音處。 |
| `TRANSCRIPT_CROSS_SEGMENT_TIMESTAMP_REGRESSION_TOLERANCE_SECONDS` | `10` | 跨分段時間戳允許的最大倒退秒數；超過時會阻擋摘要，避免時間軸錯序的逐字稿產出會議結論。 |
| `TRANSCRIPT_INTRA_SEGMENT_TIMESTAMP_REGRESSION_TOLERANCE_SECONDS` | `15` | 單一分段內時間碼可容許的小幅倒退秒數；超過時會完整重轉該段，避免段內發言順序錯置。 |
| `SPEAKER_BOUNDARY_ANCHOR` | `1` | 將相鄰分段的重疊音訊與上一段交界的匿名標籤對齊，避免每段重新從發言者 A 編號；不會傳送先前逐字稿內容。 |
| `SPEAKER_BOUNDARY_ANCHOR_MAX_AGE_SECONDS` | `45` | 尋找交界前最近可用發言者標籤的最大秒數；找不到時不強行指定。 |
| `INITIAL_DENSE_AUDIO_SPLIT` | `1` | 新上傳的長音檔若有效語音非常密集，首次轉錄即改用較短切段；指定分段重跑及僅重整摘要不套用，避免既有分段編號錯位。 |
| `INITIAL_DENSE_AUDIO_SPLIT_MINUTES` | `5` | 高語音密度來源首次轉錄的目標切段分鐘數。 |
| `INITIAL_VERY_DENSE_AUDIO_SPLIT_MINUTES` | `3` | 只有有效語音比例達極高門檻的區塊，首次轉錄會再縮短至此目標；可降低長時間連續討論時提早停寫的風險。 |
| `INITIAL_CLIPPED_DENSE_AUDIO_SPLIT` | `1` | 高語音密度且接近滿刻度峰值的來源，首次轉錄即採較短分段；不影響一般錄音或指定分段重跑。 |
| `INITIAL_CLIPPED_DENSE_AUDIO_SPLIT_MINUTES` | `3` | 爆音高密度來源首次轉錄的目標切段分鐘數。 |
| `INITIAL_CLIPPED_DENSE_AUDIO_CLIP_DBFS` | `-0.1` | 視為接近滿刻度實際爆音的峰值門檻；必須同時達到高語音密度才會觸發較短切段。峰值正常的高密度錄音維持較平衡的切段，減少不必要的交界。 |
| `INITIAL_DENSE_AUDIO_MIN_ACTIVE_SECONDS` | `180` | 觸發首次較短切段前，來源至少要有的有效語音秒數。 |
| `INITIAL_DENSE_AUDIO_MIN_ACTIVE_RATIO` | `0.55` | 觸發首次較短切段前，有效語音佔整段來源的最小比例。 |
| `INITIAL_VERY_DENSE_AUDIO_MIN_ACTIVE_RATIO` | `0.65` | 觸發極高密度短切段前，有效語音佔區塊的最小比例；不可低於一般高密度門檻。 |
| `INITIAL_DENSE_AUDIO_PER_SEGMENT_SPLIT` | `1` | 整場未達密集門檻時，仍逐一檢查各標準分段；只縮短連續發言的區塊，避免混合型會議的少數高密度討論段首次漏轉。 |
| `INITIAL_DENSE_AUDIO_SEGMENT_OVERLAP_SECONDS` | `5` | 僅對首次轉錄已因高密度而縮短的來源或局部討論段，額外保留交界語音上下文（0-10 秒）；一般錄音仍使用 `SEGMENT_OVERLAP_SECONDS`，降低連續句子切點的漏字風險。 |
| `RECOVERY_SUBSEGMENT_OVERLAP_SECONDS` | `2` | 補救小段在交界前後保留的上下文秒數；合併時僅移除完全相同的重疊發言。 |
| `RECOVERY_SHORT_SUBSEGMENT_MAX_SECONDS` | `30` | 小於或等於此秒數的補救小段，改用較長的交界語境；只作用於極端缺字等短小段重跑。 |
| `RECOVERY_SHORT_SUBSEGMENT_OVERLAP_SECONDS` | `4` | 短補救小段在交界前後保留的語音上下文秒數，降低連續發言剛好落在切點時的漏字風險。 |
| `SEGMENT_OVERLAP_DEDUPLICATION_WINDOW_SECONDS` | `15` | 輸出組裝時，在切點前後檢查下一段開頭是否與前段重疊；只移除有時間戳且可安全判定為重複的內容。 |
| `SEGMENT_OVERLAP_LEADING_FILLER_DEDUPLICATION` | `1` | 同一發言者若交界內容只差「好／那／對」等開頭口語詞，仍可安全去重；不同發言者或有新增內容的延續句會保留。 |
| `TRANSCRIPT_SPEECH_GAP_VALIDATION` | `1` | 啟用本機語音活動比對；只有長時間未標時間戳的區間仍有說話聲時，才觸發小段補救。 |
| `TRANSCRIPT_SPEECH_GAP_SECONDS` | `60` | 兩個時間戳相隔超過此秒數時，才進行本機語音活動確認；保留 15 秒容差，以符合逐字稿每 20-45 秒應標示時間戳的規則。 |
| `TRANSCRIPT_SPEECH_GAP_MIN_ACTIVE_SECONDS` | `12` | 缺口內至少需有多少秒非靜音音訊，才視為可能漏字。 |
| `TRANSCRIPT_SPEECH_GAP_MIN_ACTIVE_RATIO` | `0.25` | 缺口內非靜音音訊比例門檻；避免把真正的會議靜默誤判成漏字。 |
| `TRANSCRIPT_SPEECH_DENSITY_VALIDATION` | `1` | 啟用音訊與逐字稿文字量雙向交叉檢查；文字量異常偏低或遠超過有效語音可支持範圍時觸發重跑。 |
| `TRANSCRIPT_SPEECH_DENSITY_MIN_ACTIVE_SECONDS` | `90` | 至少需有此秒數的有效語音，才進行文字密度判定。 |
| `TRANSCRIPT_SPEECH_DENSITY_SHORT_SEGMENT_MIN_ACTIVE_SECONDS` | `15` | 補救用短分段依長度下修文字密度的有效語音門檻時，仍保留的最小秒數；系統同時以分段長度上限約束門檻，避免 30 秒小段因不可能達到 45 秒語音而漏檢。 |
| `TRANSCRIPT_SPEECH_DENSITY_MIN_ACTIVE_RATIO` | `0.45` | 有效語音需佔分段的最小比例，避免背景雜訊造成誤判。 |
| `TRANSCRIPT_SPEECH_DENSITY_MIN_CHARS_PER_ACTIVE_SECOND` | `2.5` | 低於此每秒有效語音文字量時，視為逐字稿可能被過度省略。 |
| `TRANSCRIPT_SPEECH_DENSITY_MIN_RELIABLE_ACTIVE_SECONDS` | `8` | 有效語音少於此秒數時不使用「文字量偏低」速率判斷，避免把極短答覆誤判成漏字；過量文字 gate 仍會運作。 |
| `TRANSCRIPT_SPEECH_DENSITY_MAX_CHARS_PER_ACTIVE_SECOND` | `8` | 中文字／數字的音訊活動字速上限；英文不以字母計數。這是可疑過量文字的啟發式檢查。 |
| `TRANSCRIPT_SPEECH_DENSITY_MAX_WORDS_PER_ACTIVE_SECOND` | `8` | 英文以單字計算的音訊活動詞速上限；中英混合依各自上限合計所需時間，避免正常英文誤觸中文門檻。 |
| `TRANSCRIPT_SPEECH_DENSITY_EXCESS_MIN_CHARACTERS` | `8` | 啟動過量文字 gate 的最小逐字稿字數；短答覆仍低於門檻，靜音區段的完整句子則會被攔截。 |
| `TRANSCRIPT_SPEECH_ACTIVITY_DBFS_FLOOR` | `-50` | 音量高於此 dBFS 才計為可支持逐字稿的語音活動；避免語音聚焦或正規化後的底噪被誤認成發言。 |
| `TRANSCRIPT_LOCAL_SILENCE_SKIP_MIN_SECONDS` | `5` | 至少達此長度的分段才啟用本機低資訊音訊略過；仍須同時符合活動秒數與比例門檻，避免合法短答覆被誤判。 |
| `TRANSCRIPT_LOCAL_SILENCE_SKIP_MAX_ACTIVE_SECONDS` | `2` | 分段高於音量底線的活動不超過此秒數，且同時低於比例門檻時，直接標記 `[聽不清]` 而不呼叫模型。 |
| `TRANSCRIPT_LOCAL_SILENCE_SKIP_MAX_ACTIVE_RATIO` | `0.05` | 本機低資訊音訊略過的最大活動比例；需與秒數門檻同時成立。 |
| `TRANSCRIPT_LOCAL_DENSITY_VALIDATION` | `1` | 啟用滑動視窗檢查，找出整段總字數正常、但局部持續有聲卻被漏掉的內容。 |
| `TRANSCRIPT_LOCAL_DENSITY_WINDOW_SECONDS` | `90` | 局部文字密度的檢查視窗秒數。 |
| `TRANSCRIPT_LOCAL_DENSITY_STEP_SECONDS` | `45` | 相鄰檢查視窗的起點間距；較小可更精準定位，但會增加本機運算。 |
| `TRANSCRIPT_LOCAL_DENSITY_MIN_ACTIVE_SECONDS` | `35` | 視窗內至少需有此秒數有效語音，才進行局部文字量比對。 |
| `TRANSCRIPT_LOCAL_DENSITY_MIN_ACTIVE_RATIO` | `0.45` | 視窗內有效語音的最低比例，避免把正常靜默誤判為漏字。 |
| `TRANSCRIPT_LOCAL_DENSITY_MIN_CHARS_PER_ACTIVE_SECOND` | `1.5` | 低於此每秒有效語音文字量時，標出精確問題時間並交由局部補救。 |
| `TRANSCRIPT_LOCAL_DENSITY_MAX_RANGES` | `4` | 單一分段最多保留多少個局部漏字區間；過多時改採穩定小段重跑。 |
| `TRANSCRIPT_SPEECH_GAP_MAX_RANGES` | `6` | 每個分段最多保留幾個已由本機音訊活動確認的漏字位置；超過局部補救上限時改用穩定小段重跑。 |
| `TRANSCRIPT_REPAIR_CONTEXT_SECONDS` | `6` | 局部補救時額外提供缺口前後語境，改善句子與發言者承接；系統只合併缺口附近的時間戳內容。 |
| `TRANSCRIPT_REPAIR_COALESCE_GAP_SECONDS` | `20` | 已確認的漏字窗口若相隔不超過此秒數，視為同一個討論承接來合併補救，保留其他已驗證的逐字稿。設為 `0` 可關閉。 |
| `TRANSCRIPT_REPAIR_DIRECT_SPLIT_SECONDS` | `180` | 局部補救音檔達此秒數時，略過整段嘗試並直接切成小段轉錄，降低長缺口再次截斷或重複轉錄的機率。 |
| `TRANSCRIPT_CONFIRMED_GAP_RECOVERY_SECONDS` | `180` | 已確認有語音卻漏字或有多個可定位異常時，穩定重跑使用的目標切段秒數。 |
| `TRANSCRIPT_MULTI_GAP_RECOVERY_SECONDS` | `120` | 多個已確認的時間缺口超過局部補救上限，或指定重跑時音訊已證實逐字稿文字量偏低時，直接使用的更短重跑切段秒數；若已精確定位局部漏字、重複或數列異常，系統會優先採用 60 秒局部補救粒度。 |
| `TRANSCRIPT_LOCAL_REPAIR_RECOVERY_SECONDS` | `60` | 已定位的局部漏字、重複或數列異常，在局部補救時優先採用的較短切段秒數；可降低再次省略或按規律續寫的機率。 |
| `TRANSCRIPT_SEVERE_LOCAL_DENSITY_MAX_CHARS_PER_ACTIVE_SECOND` | `0.5` | 僅在本機已確認局部有效語音充足時，判定「文字量極端偏低」的文字密度上限（字/有效語音秒）。 |
| `TRANSCRIPT_SEVERE_LOCAL_DENSITY_RECOVERY_SECONDS` | `30` | 觸發極端局部缺字時的重跑小段秒數；只作用於已被音訊驗證的問題段，正常轉錄與一般局部漏字不受影響。 |
| `TRANSCRIPT_CRITICAL_RERUN_ESCALATION` | `1` | 首次轉錄或使用者選擇重跑時，若品質檢核或本機音訊已證實該段有極端缺字、多個持續語音缺口、數列延伸或長重複迴圈，系統會略過局部拼接，直接改用較短小段完整轉錄；指定分段重跑與整份重跑都會改用完整重跑模型。一般單點缺口與短暫重複仍沿用局部補救。 |
| `TRANSCRIPT_CRITICAL_SUSTAINED_GAP_SECONDS` | `60` | 本機已確認缺口內持續有語音時，單一缺口達此秒數便直接完整替換該分段，避免把近一分鐘漏轉的舊文字拼接回新稿；低於門檻的單點缺口仍優先局部補救。 |
| `TRANSCRIPT_CRITICAL_REPETITION_MIN_TURNS` | `8` | 同一句或同型句連續重複達此數量時，使用者選擇重跑會完整替換整段；低於門檻者保留已驗證文字，僅補救異常時間範圍。最小值為 `5`。 |
| `TRANSCRIPT_FRAGMENTATION_VALIDATION` | `1` | 偵測同一發言者長時間輸出大量短而懸空的片段。命中時會以 60 秒小段交由獨立轉錄模型補救一次；若仍無改善則保留精確警示，不會無限重跑或阻斷交付。 |
| `TRANSCRIPT_FRAGMENTATION_MAX_TURN_CHARS` | `12` | 納入語句碎裂偵測的最長發言字數。 |
| `TRANSCRIPT_FRAGMENTATION_MIN_SHORT_TURNS` | `10` | 同一檢視窗內至少需要多少短發言才會標示。 |
| `TRANSCRIPT_FRAGMENTATION_MIN_DOMINANT_SPEAKER_RATIO` | `0.80` | 短發言需由同一位發言者占的最低比例，可排除多人快速問答。 |
| `TRANSCRIPT_FRAGMENTATION_MIN_DANGLING_SHORT_RATIO` | `0.40` | 短發言中以「都、因為、是」等疑似未完成語句結尾的最低比例，可排除內容完整的短答。 |
| `TRANSCRIPT_FRAGMENTATION_WINDOW_SECONDS` | `120` | 進行語句碎裂偵測的時間視窗；另需跨越至少 `60` 秒。 |
| `TRANSCRIPT_SHORT_CYCLE_DUPLICATE_VALIDATION` | `1` | 偵測短時間內的近似長句重複；命中時僅補救可定位時間範圍。 |
| `TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MIN_CHARS` | `20` | 納入短週期近似重複比對的最短發言長度。 |
| `TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MIN_SIMILARITY` | `0.88` | 兩句文字需達到的相似度門檻。 |
| `TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MIN_TURNS` | `3` | 至少幾句高度相似才視為異常。 |
| `TRANSCRIPT_SHORT_CYCLE_DUPLICATE_WINDOW_TURNS` | `4` | 搜尋異常時採用的相鄰發言視窗大小。 |
| `TRANSCRIPT_SHORT_CYCLE_DUPLICATE_MAX_SPAN_SECONDS` | `30` | 同一近似重複視窗允許的最大時間跨度。 |
| `MEETING_ASSISTANT_TRUST_LOCAL_NETWORK` | `0` | 是否允許 `MEETING_AUTH_TRUSTED_LOCAL_NETWORKS` 內的直接來源使用 LAN 身分開啟 Web；安全預設關閉。 |
| `MEETING_ASSISTANT_SHARE_HOST` | 空白 | 一鍵啟動時顯示的固定 DNS／NetBIOS 主機名；空白時使用目前 DHCP IP。 |
| `MEETING_ASSISTANT_FORCE_SCREEN_AUDIO_DEFAULT` | `1` | Windows 一鍵啟動時在伺服器主機使用獨立 Chrome 錄製設定檔；此設定不會傳到其他同仁的電腦，其他 Windows 電腦須使用頁面內下載的錄製專用啟動器。設為 `0` 改用一般預設瀏覽器。 |
| `MEETING_ASSISTANT_CHROME_PATH` | 空白 | 錄製專用 Chrome 的選用執行檔路徑；空白時自動尋找標準安裝位置。 |
| `MEETING_ASSISTANT_CHROME_PROFILE_DIR` | 空白 | 錄製專用 Chrome 設定檔路徑；空白時使用使用者本機應用程式資料夾，避免既有 Chrome 程序忽略啟動旗標。 |
| `MEETING_AUTH_ENABLED` | `0` | 帳號/角色權限開關。啟用前須先建立 `MEETING_AUTH_LOCAL_SESSION_USER`；啟用後中央政策會保護所有業務路由。 |
| `MEETING_AUTH_LOCAL_SESSION_USER` | `local-admin@meeting-assistant.local` | loopback 或有效 API session 對應的持久化帳號；必須先存在於 `app_users`。 |
| `MEETING_AUTH_LAN_SESSION_USER` | `meeting-lan-editor@meeting-assistant.local` | 長效區網網址使用的獨立持久化帳號；建議只給 `editor` 或 `viewer`，不要給 `admin`。 |
| `MEETING_AUTH_TRUSTED_LOCAL_NETWORKS` | 空白 | 允許長效區網存取的精確 CIDR 清單，例如 `192.168.20.0/24`；空白時即使開啟 trust 也不放行。 |
| `MEETING_AUTH_USER_HEADER` | `X-Meeting-User` | 啟用帳號權限時由可信任代理提供的使用者身分 header；角色必須先寫在 `app_users`。 |
| `MEETING_AUTH_DEFAULT_ROLE` | `viewer` | 啟用帳號權限時，既有使用者資料缺少角色時的保守預設。 |
| `MEETING_AUTH_TRUSTED_PROXY_NETWORKS` | `127.0.0.0/8,::1/128` | 允許提供身分 header 的反向代理網段；不可直接設成所有網路。 |
| `MEETING_ASSISTANT_AUTO_RESTART` | `1` | Uvicorn 異常退出時由 `start.py` 監督重啟。新的 supervisor token 會阻止舊啟動器搶回服務。 |
| `MEETING_ASSISTANT_MAX_RESTARTS` | `5` | 連續異常退出的重啟上限。 |
| `MEETING_ASSISTANT_RESTART_DELAY_SECONDS` | `2` | 指數退避的起始秒數。 |
| `MEETING_ASSISTANT_RESTART_RESET_SECONDS` | `300` | Uvicorn 穩定運行達此秒數後重設連續失敗計數。 |

---

## 🚀 啟動方式

### A. 一鍵啟動（最推薦）

**Mac 使用者**：
直接在 Finder 中雙擊執行 `啟動會議助理.command` 檔案，它會自動啟動後端伺服器並幫您在瀏覽器開啟網頁介面。

**Windows 使用者**：
直接在資料夾中雙擊執行 `啟動會議助理.bat` 檔案，系統會彈出黑色的命令提示字元視窗啟動伺服器，並開啟獨立的錄製專用 Chrome。此獨立設定檔確保啟動旗標不會被已開啟的一般 Chrome 忽略，分享 Chrome 分頁、視窗或整個螢幕時會預設開啟音訊；使用者仍可在 Chrome 分享視窗中自行關閉。

**其他 Windows 同仁錄製**：
先用收到的區網網址開啟系統，在「即時錄製會議 → 螢幕錄影/分頁音訊」下載「錄製專用 Chrome 啟動器」，並於下載後 5 分鐘內執行一次。啟動器只把目前伺服器網址與短效 bootstrap token 寫入檔案，不包含永久 API key；首次執行會在隔離設定檔建立 session，之後可沿用同一啟動器。若首次執行已超過 5 分鐘、伺服器網址已變更或專用 Chrome 網站資料被清除，請重新下載。一般 Chrome 的設定不會被改動。

**其他系統或無介面伺服器**：
在終端機輸入以下指令即可啟動：
```bash
.venv/bin/python start.py
```

網頁介面的「維運狀態」列會顯示原始媒體容量與「待確認欄位」；後者會開啟 `meeting_confirmation_tasks` 佇列，可逐項補回負責人、期限或時間碼，或明確略過。未連結媒體的移除會先搬到 `backups/source_media_deleted/` 並保存 metadata，不會直接永久刪除；啟動維護再依 `SOURCE_MEDIA_ARCHIVE_RETENTION_DAYS` 清理過期封存。

瀏覽器即時錄製會每秒將媒體片段寫入該裝置、該瀏覽器的 IndexedDB。分頁關閉、瀏覽器異常或上傳中斷後，再開啟「即時錄製會議」即可看到「可恢復的中斷錄製」，並重新送出；成功排入後才移除本機副本。操作者明確按下取消或清除網站資料會移除副本，其他裝置與其他瀏覽器不會共用這份清單。若媒體已到達後端但沒有連結會議，可在原始檔清單按「重新處理」，後端直接沿用保留檔排入佇列，不把大型媒體再下載到瀏覽器。

在「上傳音訊/影片」視窗可選擇一份前次會議紀錄 Word（`.docx`）。系統保留原始檔名與 SHA-256，將前次決議／待辦／風險整理到「前次會議追蹤」；本次完成、延期、取消等狀態仍必須有本次逐字稿時間碼。若本次沒有提到，輸出會標示「本次未討論」，不會把前次決議誤列為本次決議。舊 `.doc`、加密檔、含巨集內容、異常壓縮封裝、純掃描圖片或無可讀文字的 Word 會被拒絕。

若會議紀錄已經產生，可在詳情頁按「📄 補前次重產」再上傳一份 `.docx`。系統會保留原紀錄、沿用其完整逐字稿、預設增加第二模型證據查核，並建立一筆新的會議紀錄；新紀錄保存來源會議 ID、來源 job ID、原逐字稿 SHA-256 與前次 Word SHA-256，方便追溯。若原紀錄缺少完整逐字稿或可用的原始媒體，系統會拒絕重產，不會建立脈絡不完整的新紀錄。

### 手機 / 平板開啟 Web 介面

一鍵啟動時，終端機會列出「手機 / 平板」網址，例如：

```text
手機 / 平板：http://192.168.1.20:8001/history?bootstrap_token=...
```

請讓手機與執行後端的 Mac / PC 連到同一個 Wi-Fi，再開啟終端機列出的短效 bootstrap 網址；驗證成功後會換成不含金鑰的 session cookie。區網預設不匿名放行。

若已明確設定固定分享主機、精確區網 CIDR 與 LAN 使用者，終端機會改列出不含 token 的長效網址，例如 `http://NB-RD-BALBO:8001/history`。它只接受該 CIDR 的直接連線，LAN 使用者不會取得本機管理員權限。一般瀏覽器仍通常要求 HTTPS 才能使用麥克風、鏡頭與螢幕錄製；Windows 錄製專用啟動器會只把目前 HTTP 來源視為安全來源且仍保留 Chrome 權限提示，適合內部過渡使用，長期部署仍建議採內部 HTTPS。

Windows 首次啟用時，請以「系統管理員」PowerShell 執行下列腳本；即使公司政策將 Wi-Fi 分類為公用網路，規則仍只放行指定 CIDR，不會允許其他公用網路來源：

```powershell
.\scripts\enable_lan_access.ps1 -TrustedSubnet 192.168.20.0/24
```

若要撤回區網入口：

```powershell
.\scripts\enable_lan_access.ps1 -Disable
```

如果手機仍無法開啟，請先確認：
- 手機與 Mac / PC 在同一個 Wi-Fi，且不是訪客網路或 AP isolation 網路。
- Mac / Windows 防火牆允許 Python / uvicorn 接受區域網路連線。
- 一鍵啟動終端機仍在執行，且沒有顯示 port 被其他程式佔用。

### B. 手動啟動 FastAPI 後端與網頁介面（Phase 1 & 4）

```bash
# 後端 API Server 與靜態網頁（Port 8001，避免衝突）
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8001

# 🌐 開啟網頁版介面 (Phase 4)
open http://127.0.0.1:8001/history

# 🛠️ Swagger UI 測試介面
open http://127.0.0.1:8001/docs
```

`GET /livez` 只確認 API 程序存活；`GET /readyz` 驗證 schema 與全域 worker lease，未就緒時回 503。`GET /health` 回傳載入中的 Git commit、工作區 commit、程式碼指紋、`matches_workspace`、worker、schema、SQLite quick check、媒體工具、本機／異地備份與容量門檻。大型快照的完整驗證依路徑、大小與修改時間快取，檔案變更即失效。超過 8 天的備份若 durable record-state 與媒體 inventory 仍和現況相同，會標示 `state_current=true` 並維持健康；快照可讀但 manifest 有缺檔時仍會回報 `container_valid=true`、`recoverability_complete=false` 並降級。

`/health`、`/metrics` 的同步檔案／統計工作在 thread pool 執行；備份完整驗證另由每個 API 行程的單一背景工作執行，狀態每 60 秒重新檢查。初次驗證或重新驗證尚未完成時，回傳 `verification_pending=true`、`ok=false`，不把未驗證的備份標示正常；重新驗證期間仍保留先前缺檔等警示。異地磁碟讀取緩慢不會佔住 API 的備份請求執行緒，會議列表與統計不必等待 ZIP 解壓縮／雜湊驗證完成。

儀表板的任務與統計輪詢各自只允許一組進行中的請求；任務 15 秒、統計／健康檢查 60 秒逾時，期限涵蓋回應本文讀取。逾時／失敗會釋放輪詢狀態並取消尚未完成的同組請求，按任務區的「更新」可同時重試任務與統計；此機制只用於讀取，不取消錄製、上傳或重跑任務。

啟動維護每次都會驗證現有備份；只有資料或媒體狀態已變更且距前份快照至少 7 天，才新增 `meetings_*.db` 與 `meeting_records_*.zip`，各保留 4 份。損壞／缺少備份會立即補建，未變更的已驗證備份可長期沿用；異地路徑缺檔時會從本機快照補同步。新建預設 v3：ZIP 保存一致性資料庫、Markdown、附件、前次文件與 manifest，已連結原始影音則保存於同目錄 `media_objects/`，以 SHA-256 跨快照共用；同根目錄相同內容只存一次。異地先複製並驗證自己的影音副本，再發布 ZIP，不依賴本機原始影音。既有 v1／v2 完整 ZIP 仍可驗證及還原，不自動轉換。

**v3 ZIP 不是獨立完整備份：搬移時必須連同同目錄的 `media_objects/`，不可單獨刪除物件。** 共用物件損壞會影響引用它的多份本機快照，因此仍需保留異地獨立副本。只輪替快照 ZIP，不自動清除共用物件；已移除來源的歷史仍保留。舊完整 ZIP／發版專用資料夾不會自動清理，因此不會立即降低既有容量。新的發版備份可沿用已驗證且資料狀態一致的受保護專用快照，避免另建相同影音副本；不可只引用會被日常輪替的 ZIP。不同備份根目錄保有獨立物件庫，不宣稱跨所有發版子目錄去重。需要單一可攜 ZIP 時執行 `python scripts/export_record_snapshot.py <快照.zip> <新的完整備份.zip>`，匯出會重新驗證、拒絕覆寫，且需要額外完整容量。程式呼叫可用 `shared_media=False` 明確建立舊 v2 完整 ZIP。

前端「影音容量」為現存原始影音加已移除保留檔；「本機備份容量」為 backups 目錄內的 ZIP、共用影音、發版／修復專用備份、歷史 DB 與其他收據，不含原始影音、異地或回收筒。點擊備份可查看分類及精確 bytes；讀取不完整不顯示假0。1024進位容量正確標示 GiB／MiB／KiB（1 GiB = 1,073,741,824 bytes），不再標成十進位 GB／MB／KB。

既有完整 v1／v2 可用 `python scripts/deduplicate_record_snapshot.py <舊快照.zip> <全新目標.zip>` 轉成 v3。此命令只建立新副本，不刪舊 ZIP／原始影音；拒絕覆寫、缺檔、未列入 manifest 的內容與損壞物件。新舊歷史 manifest 除儲存格式外須一致。正式永久替換須另確認精確清單，先全量驗證及逐份隔離還原，保留資料指紋與映射收據。跨原發版子目錄共用時，可將專用薄 ZIP 存於同備份根目錄並保留 `release_`／`hotfix_` 前綴，避免誤入日常 `meeting_records_*.zip` 輪替；不得只搬 ZIP 而遺漏其共用物件池。

可用 `MEETING_LOCAL_SNAPSHOT_KEEP=2` 只減少日常本機完整 ZIP，SQLite 與異地仍依 `DB_BACKUP_KEEP=4`。只有新快照完整驗證且缺檔 0 才輪替本機 ZIP；不完整快照不會淘汰既有本機或異地快照。此設定不會立即清理舊檔，也不會遞迴刪除發版／修復專用快照或原始媒體。首次清理需列出精確對象、確認影音／Markdown 被保留快照涵蓋、保留歷史 DB，並採可復原操作。資源回收筒仍占磁碟空間，不應把受管資料夾容量下降當成實體磁碟已釋出。

發版專用完整快照也計入 `MEETING_BACKUP_MAX_BYTES`：發版前後應檢查總容量、可恢復性與既有專用快照；不得藉調高門檻、隱藏子目錄或自動刪除來源消除警示。若後續錄音增長使必要備份再次超額，另評估儲存與保留政策，不擴大自動刪除範圍。

### 例行檢查

長時間不重啟的 Windows 主機，使用可掛載異地磁碟的帳號執行一次 `.\ops\install_backup_check.ps1`。不覆蓋同名工作。工作排程器的 `MeetingAssistant-BackupCheck` 在 00:30、08:30、16:30 檢查，錯過時可補執行；需電腦開機且該帳號已登入，異地同步需磁碟可用。搬遷專案或更換帳號時要核對工作路徑、執行身分與掛載位置。

排程與啟動備份共用維護鎖。近期備份及異地標記齊全時快速略過，這不代表重新通過全量驗證。達到間隔後依既有變更與保留策略判斷；不呼叫強制備份、錄音清理或任務重排。異地未掛載時仍可補本機，待下次檢查再補同步。

維運檢查：`Get-ScheduledTaskInfo -TaskName MeetingAssistant-BackupCheck`、`logs/scheduled-backup.log` 及 `/health`。結果 0 代表完成檢查（含未到期），2 代表與其他工作重疊或有進行中任務，1 代表異常。若連續延後、失敗或兩地時效警示未解除，先查掛載與任務狀態，再核對最新快照與還原結果。

### 手動備份與還原演練

高風險操作前或需要立即建立備份時，先確認沒有 pending／processing 任務，再執行手動強制備份；此命令不受 7 天週期限制：

```powershell
.\.venv\Scripts\python.exe scripts\run_backup.py
```

還原工具只接受空目錄，並另建 `runtime/meetings.db`、`runtime/output/`、`runtime/evidence/`，重寫資料庫路徑後執行 integrity/FK 檢查：

```bash
.venv/bin/python scripts/verify_record_snapshot.py backups/meeting_records_YYYYMMDD_HHMMSS.zip
.venv/bin/python scripts/restore_record_snapshot.py backups/meeting_records_YYYYMMDD_HHMMSS.zip restore-drill
```

部署依賴固定於 `requirements.lock` 並含套件雜湊；`.python-version`、Windows/Linux CI 均使用 Python 3.14。CI 另執行 `pip-audit` 與 `scripts/check_architecture.py`，阻擋已知相依弱點及既有大型模組繼續成長。

大型入口檔的職責已分離：重複轉錄定位診斷位於 `backend/transcript_diagnostics.py`（純文字處理，不載入 API 或背景工作，分段秒數由入口傳入）；對話框鍵盤／焦點控制位於 `static/modal-accessibility.js`，以同步 classic script 在主程式之前載入；設定與啟動健康回歸位於 `tests/test_runtime_config.py`，共用 ASGI 請求工具位於 `tests/http_helpers.py`。新增相關邏輯與測試應放入對應模組，勿提高既有行數上限；`tests/test_module_extraction.py` 保護分段定位、載入順序與鍵盤行為，CI 另檢查抽離 JavaScript 的語法。

對話框的響應式版面集中於 `static/responsive-layout.css`，在既有樣式之後載入。六種對話框皆限制於可用視窗高度，保留標題／關閉鈕及操作列，長內容只在 `.modal-body` 捲動；編輯文字區會隨低高度縮小，避免雙重捲動。開啟對話框時鎖住背景捲動，關閉後恢復原入口焦點。手機版只隱藏統計數字，保留「開始錄製」與「上傳音訊/影片」入口及至少 44px 的操作高度。`tests/test_responsive_dialogs.py` 保護上述結構與載入順序；實際錄製仍受裝置與瀏覽器的媒體權限／支援限制。

### B. 啟動桌面錄音 GUI（Phase 2）

```bash
# 確保後端已在 Port 8001 執行後，再開啟此視窗
.venv/bin/python gui/app.py
```

### C. CLI 快速處理單一音檔（Phase 0）

```bash
.venv/bin/python meeting_assistant.py --audio path/to/meeting.mp3
```

---

## 📄 輸出格式

生成的 Markdown 檔案包含以下四個區塊：

| 區塊 | 說明 |
|------|------|
| 🔁 **前次會議追蹤** | 上傳前次 Word 時才出現；列出前次事項、本次狀態、本次更新與本次逐字稿佐證 |
| 📋 **會議摘要** | 300 字以內重點概述 |
| ✅ **重要決議** | 明確達成的決議（條列式） |
| 📌 **待辦事項** | 任務 / 負責人 / 期限（表格） |
| 📝 **完整逐字稿** | 區分講者 + 時間戳記 |
| 📎 **補充資料與佐證** | 使用者追加截圖 / 文件後，由 AI 判讀關聯性並補入；此區塊只有在上傳補充資料後出現 |

長音訊會先切成 10 分鐘分段轉錄，再合併為完整逐字稿。合併時會把分段內的 `[00:00]`、`[09:59]` 等相對時間戳轉成全會議時間，例如第二段會顯示為 `[10:00]`、`[19:59]`。

### Web 品質修訂工具

- 每筆會議都有獨立人工審查狀態：`AI 產出`、`待人工複核`、`已人工複核`、`已核准`。核准時會保存當下 Markdown SHA-256；摘要、逐字稿或補充佐證有任何變更，都會自動撤銷核准並退回待複核。仍有阻擋交付問題的分段不能核准。
- 新產生的討論 D、決議 R、待辦 A 除了寫入 Markdown，也會保存為結構化 JSON 與逐項索引；可逐項複核／核准，補充佐證可關聯到指定 D/R/A 代碼。舊會議維持原內容，不會因 schema 升級而被重寫。
- 每個逐字稿分段都有「重跑本段」與「完整重跑」按鈕。「重跑本段」若品質檢查已定位到原始媒體仍有聲音的時間缺口，或可由連續時間戳安全界定的重複轉錄/數列延伸異常，會先只轉錄該異常區間並安全合併回既有逐字稿；局部補救無法通過檢查時才改用整段穩定重跑。「完整重跑」則明確略過舊稿與局部補救，以約 60 秒小段、設定的完整重跑模型重新轉錄指定段，適合時間戳完整但文字內容已失真的情況；它只做一輪轉錄，不會額外重複呼叫模型。按整份「重跑」也會從原始媒體重新轉錄所有新切段而不使用快取；若舊品質報告已有重大問題，會按問題的實際時間範圍對應新切段後自動改用完整重跑模型。舊紀錄缺少有效起訖時間時，系統會保守地將整份改用完整重跑策略，不會猜測舊索引。「完整逐字稿品質檢核」同時會套用不需模型的術語正規化；只會寫入確實有差異的紀錄，並保留「術語正規化前版本」以便復原。
- 無論是單段短音檔或多段長音檔，若主模型與第二模型都尚未完全通過音訊品質檢查，系統只會保存可驗證問題較少的「補救候選稿」到受原始檔 SHA-256、分段範圍、模型與詞彙表綁定的續跑資料；它不會產生摘要或覆蓋既有會議。下次同一段重跑時，系統會以該候選稿為底，只補救剩餘問題範圍。
- 轉錄遇到無法確認、且無法組成合理句子的字詞時，會保守標記為 `[聽不清]`，不會依前後文硬補。品質報告會列出含此標記的分段；摘要與第二階段查核不會把這些未確認內容推論為決議、負責人、期限或待辦事項。
- 「語意檢核」是手動背景任務，使用文字模型只找出高度明確的語句失真，並把分段與時間位置標為需回聽。它不讀取或改寫音檔、不改寫逐字稿與摘要、不自動重跑；判定結果僅供選擇「完整重跑」前複核。主模型失敗時才會使用一次備援模型。
- 「重新檢核」只用既有逐字稿與原始媒體檔重新計算問題分段，不呼叫 Gemini、不產生新會議。已成功補救的舊歷程會保留為註記，只有目前仍有音訊佐證的缺口或仍存在的轉錄異常會列為可重跑問題。
- 搜尋列的「全部檢核」會以背景任務逐份更新所有會議的品質報告；同樣不呼叫 Gemini、不產生新會議。完成後可用「只看需複核」直接查看已定位的問題分段並指定重跑。
- 「重整摘要」沿用完整逐字稿，只重新產生摘要、決議與待辦，不會再次轉錄音訊。
- 「高品質重整」會在一般摘要後增加一次第二模型證據查核，因此會多使用一次模型請求；只有手動點選時才會啟用。
- 詳情頁會直接載入保留的原始錄音或錄影；逐字稿中的時間戳可跳回對應媒體時間，也可用「開啟」在新分頁播放或用「下載」保存原始檔。
- 「摘要」只修改摘要、決議與待辦；「逐字稿」只修改完整逐字稿。兩種修改都會在儲存前把完整舊版保存在「版本」中，第一次修改保留的版本即為 AI 原稿。
- 修正逐字稿後，可再按「重整摘要」或「高品質重整」，系統會沿用修正版逐字稿重新產出討論摘要、最終決議與待辦事項。

### 補充資料與截圖佐證

新上傳、允許雲端處理且含實際視訊軌的會議，可自動將畫面補充併入對應議題。系統在本機每半秒掃描畫面，依掃描到的錄影長度與去重後的畫面變化調整選圖量，優先保留短暫但清楚、有投影片或表格特徵的畫面。為控制額度，每場最多一次畫面分析請求、不自動重試；圖片不超過 24 張且 JPEG 合計不超過 4.8 MB。長時間靜態畫面不會湊滿張數。

系統再用逐字稿與議題分析畫面上的數字、單位與名詞。每筆附投影片／表格來源、可跳播的錄影時間與引用截圖；在網頁可點圖開啟完整截圖。與逐字稿衝突會標「待確認」並顯示口述來源，不會變成決議、待辦或逐字稿內容。畫面排序是本機視覺特徵判斷，並非逐頁 OCR；停留太短、無法清楚擷取或超出分析預算的畫面仍可能略過。本機畫面掃描範圍最多為錄影前 3 小時，不影響原有轉錄範圍。

畫面補充必須通過同一張截圖的本機 OCR 核對：來源名稱與數字須在該圖可讀，純文字補充須可在畫面讀到原文。等待畫面、跨圖引用或無法核對的結果不會寫入。Windows 使用系統 OCR 語言套件；其他平台可用本機 Tesseract（預設 `chi_tra+eng`，可用 `MEETING_VISUAL_OCR_LANG` 設定）。缺少 OCR 或語言時照常輸出逐字稿版，不額外呼叫雲端，也不回填既有會議。

只儲存會議紀錄實際引用的 JPEG，同一張圖重複引用只存一份；每場最多 8 張、每張最多 400 KB，隨會議文件納入既有快照及還原。未引用的候選圖不落盤，截圖寫入或讀取失敗仍保留文字來源與跳播。議題式與原格式 Word 會將截圖、圖說、來源及錄影時間碼排在同一個不可分頁的段落，可離線看圖。未儲存或損壞的截圖只保留文字、來源與時間碼，不會重新擷取錄影。

機密本地模式、純音訊、教育訓練及既有會議的重新產生均不啟用。畫面擷取或模型請求失敗（含額度不足）不重試畫面辨識、不阻擋逐字稿版，詳情頁會說明本次未完成畫面補充。不回填歷史資料。可用 `MEETING_VISUAL_EVIDENCE=0` 關閉；`MEETING_VISUAL_MODEL` 可指定可讀圖片的模型，留空沿用摘要備援模型。原有的手動附件佐證流程如下。

在 Web 歷史記錄打開任一會議後，可點選「補充資料」上傳會議相關檔案；系統會將檔案保存到 `output/attachments/meeting_<會議ID>/`，再請 Gemini 檢視內容、判斷與該會議的關聯性，最後把分析結果追加到同一份 Markdown 的「📎 五、補充資料與佐證」區塊。成功後會同步保存附件 SHA-256、分析 metadata、舊版 Markdown revision 並更新全文搜尋；分析或入庫失敗時不保留孤立附件。

目前支援 `.png`、`.jpg`、`.jpeg`、`.webp`、`.pdf`、`.txt`、`.md`、`.csv`、`.docx`。圖片與 PDF 會直接交由 Gemini 視覺/文件能力判讀；文字、Markdown、CSV 與 Word 會先抽取文字再分析。

AI 會輸出「系統判斷」、「擷取重點」、「對會議記錄的影響」、「可能矛盾或待確認」與「來源註記」，並要求明確區分「逐字稿提到」、「補充資料顯示」、「系統推論」、「需人工確認」。系統不會自動改寫原摘要、決議或待辦事項，而是以佐證區塊保留 AI 建議，方便人工確認後再採用；追加佐證也會讓已核准記錄退回待複核。

### 多語言會議處理

音訊文字密度檢查對中文按字、英文按單字計算；不以英文字母數套用中文字速門檻。只有 `[聽不清]` 的舊快取不視為完成，會隔離保存並重新辨識。Gemini 3 系列的轉錄、摘要及其備援呼叫採用官方預設取樣設定，避免沿用低溫度設定造成重複輸出迴圈；其他模型維持既有設定，所有內容品質檢查仍保留。參考 [Google 的 Gemini 3 溫度設定說明](https://ai.google.dev/gemini-api/docs/gemini-3#temperature)。

系統會以繁體中文輸出摘要、決議與待辦事項；完整逐字稿則盡量保留實際發言語言：

- 中文國語：以繁體中文轉寫。
- 英文：完整逐字稿只保留英文原文，不把翻譯混入實際發言；另於「英文中譯對照（AI 翻譯，僅供參考）」區塊顯示原文與繁體中文翻譯，保留原始時間戳與發言者供對照。
- 台語：標記為 `[台語]`，以繁體中文做語意轉寫；聽不清楚處會標記 `[台語音訊不清晰]`。
- 人名、公司名、產品名、技術名詞與英文縮寫會盡量保留原文。

英文中譯預設開啟，可透過 `TRANSCRIPT_CHINESE_TRANSLATION_ENABLED=0` 停用。系統只挑出可辨識的英文發言或較完整的中英混語，分批使用本次摘要模型及其備援模型翻譯；純中文、只有少量英文術語的中文發言不另外翻譯。翻譯會增加文字模型呼叫，但不會重新轉錄音訊。新會議會自動產生對照；舊會議可按「重整摘要」建立含翻譯的新紀錄，原會議不會被覆寫。

翻譯與原始逐字稿分開保存於同一份 Markdown，Web 與 Word 匯出均可查看；摘要、決議、待辦與逐字稿品質檢核只使用原始逐字稿。翻譯不得補寫 `[聽不清]` 的內容，且系統會檢查回傳項目及數字是否與來源對應；不完整或異常的批次顯示「本段翻譯未完成」與重試方式，不阻斷會議紀錄交付。人工修改原始逐字稿後，舊翻譯會移除並提示重新產生，避免顯示失效中譯。

---

## ⚠️ 常見問題排除

### Q：後端啟動失敗 `ImportError`
確認已安裝所有套件：`pip3 install -r requirements.txt`

### Q：媒體檔上傳逾時
確認網路穩定，或在 `backend/tasks.py` 調大 `MAX_UPLOAD_WAIT_SECONDS`

---

*Powered by Google Gemini API | AI 語音會議助理*
