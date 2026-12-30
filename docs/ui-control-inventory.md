# 表單、按鈕與連結清單

2026-12-27 工作樹快照，對照[專案健檢](project-audit.md)。按原始碼宣告位置列出；同一模板可能生成多個實例，表單、按鈕、連結分別計數。最後一欄為定位線索（函式、ID、委派選擇器、目標或用途），不是已點擊或成功的斷言。動態網址依紀錄、權限與媒體而變。

## [gui/app.py](../gui/app.py)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 108 | 桌面 | `⏺ 開始錄音 → _toggle_recording` |
| 140 | 桌面 | `📄 開啟會議記錄 → _open_output` |

## [gui/desktop_recorder.py](../gui/desktop_recorder.py)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 36 | 桌面 | `同時收錄自己的麥克風 → include_mic` |
| 46 | 桌面 | `開始錄音 → toggle` |
| 48 | 桌面 | `開啟錄音資料夾 → show_files` |
| 50 | 桌面 | `開啟會議系統上傳 → webbrowser.open` |

## [static/confirmation-queue.js](../static/confirmation-queue.js)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 92 | 動態按鈕 | `確認` |
| 93 | 動態按鈕 | `略過` |
| 142 | 動態按鈕 | `關閉` |
| 172 | 按鈕角色 | `openQueue` |

## [static/index.html](../static/index.html)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 1767 | 連結 | `/static/knowledge.html` |
| 1768 | 連結 | `/static/training.html` |
| 1773 | 按鈕 | `openRecordModal()` |
| 1776 | 按鈕 | `openUploadModal()` |
| 1805 | 按鈕 | `recheckAllMeetingTranscriptQuality()` |
| 1820 | 按鈕 | `loadJobs(); loadMetrics()` |
| 1821 | 按鈕 | `toggleJobDashboard()` |
| 1835 | 按鈕 | `closeJobEvents()` |
| 1856 | 按鈕角色 | `showQualityTypeMeetings('all')` |
| 1862 | 按鈕角色 | `showQualityTypeMeetings('summary')` |
| 1868 | 按鈕角色 | `showQualityTypeMeetings('recording')` |
| 1874 | 按鈕角色 | `showQualityTypeMeetings('transcript')` |
| 1880 | 按鈕角色 | `showQualityTypeMeetings('rerunnable')` |
| 1886 | 按鈕角色 | `openSourceStorageInventory()` |
| 1892 | 按鈕 | `StorageCapacity.open()` |
| 1931 | 按鈕 | `closeUploadModal()` |
| 1934 | 按鈕角色 | `openUploadFilePicker()` |
| 1962 | 按鈕 | `cancelUploadOrClose()` |
| 1963 | 按鈕 | `startUpload()` |
| 1973 | 按鈕 | `closeSummaryEditor()` |
| 1980 | 按鈕 | `closeSummaryEditor()` |
| 1981 | 按鈕 | `saveSummaryEdit()` |
| 1991 | 按鈕 | `closeTranscriptEditor()` |
| 1998 | 按鈕 | `closeTranscriptEditor()` |
| 1999 | 按鈕 | `saveTranscriptEdit()` |
| 2009 | 按鈕 | `closeRevisionHistory()` |
| 2022 | 按鈕 | `closeSourceStorageInventory()` |
| 2046 | 按鈕 | `refreshSourceStorageInventory()` |
| 2047 | 按鈕 | `archiveUnlinkedSourceMedia()` |
| 2048 | 按鈕 | `resetSourceStorageFilters()` |
| 2054 | 按鈕 | `loadMoreSourceStorageInventory()` |
| 2058 | 按鈕 | `closeSourceStorageInventory()` |
| 2068 | 按鈕 | `closeRecordModal()` |
| 2074 | 按鈕 | `switchRecMode('audio')` |
| 2075 | 按鈕 | `switchRecMode('video')` |
| 2076 | 按鈕 | `switchRecMode('screen')` |
| 2083 | 連結 | `/static/knowledge.html#recording` |
| 2130 | 按鈕 | `startRecording()` |
| 2133 | 按鈕 | `toggleRecordingMic()` |
| 2136 | 按鈕 | `stopRecording()` |
| 2375 | 按鈕 | `previewSourceMedia (video)` |
| 2376 | 按鈕 | `previewSourceMedia (audio)` |
| 2388 | 連結 | `${safeUrl}` |
| 2389 | 連結 | `${safeDownloadUrl}` |
| 2390 | 按鈕 | `closeSourceMediaPreview()` |
| 2472 | 連結 | `/static/training.html?course=${courseId}` |
| 2473 | 按鈕 | `openMeetingFromSourceStorage(${meetingId})` |
| 2475 | 按鈕 | `使用中（刻意停用）` |
| 2476 | 按鈕 | `deleteUnlinkedSourceMedia(this.dataset.sourceFile)` |
| 2478 | 按鈕 | `RecordingRecovery.restartServerMedia` |
| 2479 | 按鈕 | `previewSourceMedia` |
| 2480 | 連結 | `${escapeHtml(sourceUrl)}` |
| 2481 | 連結 | `${escapeHtml(downloadUrl)}` |
| 2522 | 按鈕 | `previewSourceMedia` |
| 2523 | 連結 | `${escapeHtml(archiveUrl)}` |
| 2524 | 連結 | `${escapeHtml(downloadUrl)}` |
| 2525 | 按鈕 | `restoreSourceMediaArchive` |
| 3442 | 按鈕 | `rerunSummaryFromCard(event, ${recordId})` |
| 3445 | 按鈕 | `openDetailAndFocusSourceMedia(event, ${recordId})` |
| 3474 | 按鈕 | `openDetailAndFocusSegment` |
| 3480 | 按鈕 | `rerunReviewSegmentsFromCard` |
| 3583 | 按鈕 | `openDetailAndFocusSourceMedia(event, ${recordId})` |
| 3633 | 按鈕 | `focusSourceMediaEvidence()` |
| 3751 | 按鈕角色 | `openDetail(${r.id})` |
| 3759 | 按鈕 | `deleteMeeting(event, ${r.id})` |
| 4060 | 按鈕 | `recheckMeetingTranscriptQuality(${meetingId})` |
| 4061 | 按鈕 | `reviewMeetingTranscriptSemantics(${meetingId})` |
| 4065 | 按鈕 | `rerunMeeting` |
| 4068 | 按鈕 | `rerunMeeting` |
| 4074 | 按鈕 | `quality-rerun-review-segments-action-button` |
| 4078 | 按鈕 | `rerunMeeting` |
| 4083 | 按鈕 | `focusSourceMediaEvidence()` |
| 4411 | 按鈕 | `focusQualitySegment(${focusArgs})` |
| 4476 | 按鈕 | `${rerunButtonId}` |
| 4479 | 按鈕 | `${fullRerunButtonId}` |
| 4486 | 按鈕 | `focusQualitySegment(${focusArgs})` |
| 4499 | 按鈕 | `focusQualitySegment(${focusArgs})` |
| 4510 | 按鈕 | `quality-rerun-review-segments-button` |
| 4513 | 按鈕 | `quality-rerun-review-full-button` |
| 4871 | 按鈕 | `rerunMeeting(${meeting.id}, ${index})` |
| 4872 | 按鈕 | `full-rerun-segment-${index}` |
| 5054 | 動態按鈕 | `seekSourceAudio` |
| 5192 | 按鈕 | `選擇要還原的媒體` |
| 5205 | 按鈕 | `switchSourceMediaPlayer('video')` |
| 5206 | 按鈕 | `switchSourceMediaPlayer('audio')` |
| 5210 | 連結 | `${sourceUrl}` |
| 5211 | 連結 | `${downloadUrl}` |
| 5789 | 按鈕 | `updateMeetingReview(${meetingId}, 'reviewed')` |
| 5794 | 按鈕 | `updateMeetingReview (approved)` |
| 5801 | 按鈕 | `updateMeetingReview(${meetingId}, 'needs_review')` |
| 5846 | 按鈕 | `updateMeetingItemReview` |
| 5848 | 按鈕 | `updateMeetingItemReview` |
| 5850 | 按鈕 | `updateMeetingItemReview` |
| 5961 | 按鈕 | `toggleReadingMode()` |
| 5962 | 按鈕 | `openSummaryEditor()` |
| 5963 | 按鈕 | `openTranscriptEditor()` |
| 5964 | 按鈕 | `openRevisionHistory()` |
| 5965 | 按鈕 | `rerunMeeting(${id}, null, true)` |
| 5966 | 按鈕 | `rerunMeeting(${id}, null, true, true)` |
| 5967 | 按鈕 | `rerunMeeting(${id})` |
| 5968 | 按鈕 | `previous-minutes-rerun-input` |
| 5972 | 按鈕 | `evidence-file-input` |
| 5978 | 連結 | `${API}/meetings/${id}/export/docx?layout=topics` |
| 5979 | 連結 | `${API}/meetings/${id}/export/docx?layout=original` |
| 6068 | 按鈕 | `loadJobEvents('${escapeHtml(jobId)}')` |
| 6069 | 按鈕 | `retryJob('${escapeHtml(jobId)}')` |
| 6070 | 按鈕 | `deleteJob('${escapeHtml(jobId)}')` |

## [static/knowledge.html](../static/knowledge.html)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 9 | 連結 | `/history` |
| 12 | 按鈕 | `data-page="ask"` |
| 12 | 按鈕 | `data-page="recording"` |
| 12 | 按鈕 | `data-page="vocabulary"` |
| 15 | 表單 | `question-form` |
| 21 | 按鈕 | `ask-button` |
| 28 | 表單 | `term-form` |
| 32 | 按鈕 | `propose-button` |
| 34 | 按鈕 | `refresh-terms` |
| 40 | 連結 | `/downloads/desktop-recorder` |
| 49 | 按鈕 | `review-confirm` |
| 49 | 按鈕 | `cancel` |
| 49 | 表單 | `review-dialog` |

## [static/knowledge.js](../static/knowledge.js)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 27 | 動態連結 | `來源會議與時間碼` |
| 61 | 動態按鈕 | `核准／停用` |

## [static/minutes-reader.js](../static/minutes-reader.js)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 44 | 按鈕 | `data-mr-seek="${time}"` |
| 67 | 連結 | `${url}` |
| 74 | 按鈕 | `data-mr-seek="${time}"` |
| 99 | 按鈕 | `data-mr-topic="${esc(b.discussion.id)}"` |
| 108 | 按鈕 | `data-mr-item="${esc(item.id)}"` |
| 112 | 按鈕 | `data-mr-expand="false"` |
| 112 | 按鈕 | `data-mr-expand="true"` |
| 126 | 按鈕 | `data-mr-mode="${key}"` |
| 132 | 按鈕 | `data-mr-close` |
| 187 | 按鈕 | `data-mr-topic="${esc(id)}"` |

## [static/recording-recovery.js](../static/recording-recovery.js)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 205 | 按鈕 | `data-recovery-action="refresh"` |
| 264 | 按鈕 | `data-recovery-action="restart"` |
| 265 | 按鈕 | `data-recovery-action="delete"` |
| 466 | 動態連結 | `本機錄製副本` |

## [static/storage-capacity.js](../static/storage-capacity.js)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 49 | 動態按鈕 | `dialog.close` |

## [static/training-recording.js](../static/training-recording.js)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 14 | 動態連結 | `返回課程` |
| 63 | 動態連結 | `下載本段` |

## [static/training.html](../static/training.html)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 12 | 連結 | `/history` |
| 12 | 連結 | `/static/knowledge.html` |
| 19 | 表單 | `create-course` |
| 23 | 按鈕 | `create-course` |
| 29 | 按鈕 | `back-courses` |
| 32 | 連結 | `record-part` |
| 32 | 按鈕 | `finish-course` |
| 32 | 按鈕 | `open-draft` |
| 32 | 按鈕 | `refresh-course` |
| 34 | 按鈕 | `close-draft` |
| 41 | 按鈕 | `upload-parts` |
| 41 | 表單 | `upload-parts` |
| 42 | 按鈕 | `attach-meeting` |
| 42 | 表單 | `attach-meeting` |
| 46 | 按鈕 | `show-transcript` |
| 47 | 連結 | `download-notes` |

## [static/training.js](../static/training.js)

| 行 | 類型 | 定位線索 |
| ---: | --- | --- |
| 43 | 按鈕 | `data-play="${escape(part.id)}"` |
| 81 | 按鈕 | `data-play="${escape(p.id)}"` |
| 151 | 按鈕 | `data-course="${c.id}"` |
| 159 | 按鈕 | `data-local-download="${escape(s.id)}"` |
| 159 | 按鈕 | `data-local-send="${escape(s.id)}"` |
| 180 | 按鈕 | `data-play="${part.id}"` |
| 190 | 按鈕 | `data-play="${part.id}"` |
| 192 | 按鈕 | `data-retry="${part.job_id}"` |
| 196 | 按鈕 | `data-move (上移)` |
| 197 | 按鈕 | `data-move (下移)` |
