"""Isolated operator workflow checks: python tests/operator_ui_browser.py."""
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import io
import wave
import re
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from ui_recovery_browser import FIXTURES, ROOT, SAMPLE


TITLES = ["產品開發週會", "第三季營運回顧與下季目標", "跨部門協調會議", "教育訓練｜新進同仁操作實務",
          "研發專案進度追蹤", "品質管理與流程改善會議", "年度預算規劃", "產品規格討論", "分公司月會"]
NOTES = ["確認本週測試進度，安排下週產品展示與客戶回饋訪談。", "各部門回顧本季執行成果，討論新市場的開發計畫與資源需求。",
         "整理生產排程與到貨時間，確認各組的交付項目。", "介紹常用工具與新進人員的協作流程。", "回顧已完成的里程碑及下一輪測試安排。",
         "核對進料檢驗的標準，整理需追蹤的異常項目。", "確認人力與設備需求，統整各部門的預算。", "比較新版外觀提案與操作需求。", "討論各區銷售進度與行銷活動。"]
RECORDS = [dict(id=80-i, date=f"2026/12/{29-i:02}", title=t, summary_preview=NOTES[i],
                source_audio=f"meeting_{80-i}." + ("mp4" if i in (1, 4) else "wav"),
                source_media_available=True, quality_score=95, review_status="generated",
                created_at=f"2026-12-{29-i:02}T09:30:00", quality_report={},
                full_content="## 討論摘要\n\n" + NOTES[i] + "\n\n## 待辦事項\n\n- 彙整各組進度\n- 確認下次會議時間")
           for i, t in enumerate(TITLES)]
RECORDS[0]["minutes_view"] = dict(
    available=True, review_status="generated", prefix_markdown="", appendix_markdown="",
    discussions=[dict(id="D1", topic="產品測試與展示安排", summary=NOTES[0],
                      impact="展示前需完成相容性測試。", evidence_timecodes=["00:01"])],
    decisions=[dict(id="R1", decision="展示時間訂於下週三。", status="confirmed",
                    related_discussions=["D1"])],
    actions=[dict(id="A1", task="彙整測試結果", owner="研發組", due="週五",
                  priority="高", related_discussions=["D1"], related_decisions=["R1"])])
RECORDS[0]["full_content"] += "\n\n## 完整逐字稿\n\n[00:02] 下週三進行產品展示。"
RECORDS[2].update(quality_score=65, quality_warning_preview="錄音音量偏低，建議核對。",
                  needs_review=True, quality_warning_count=1)
JOBS = [dict(job_id="sample-job", status="processing", message="正在產生摘要", title="行銷企劃討論")]
METRICS = dict(jobs=dict(total=10, by_status=dict(processing=1, done=9)),
               storage=dict(source_media_files=9, source_media_bytes=256 * 1024**2,
                            backup_storage=dict(complete=True, total_bytes=288 * 1024**2)),
               meetings=dict(needs_review=1, quality_recording=1))


class DownloadFixture(BaseHTTPRequestHandler):
    """Chrome can bypass route interception for native <a download> requests."""
    def do_GET(self):
        url = urlsplit(self.path)
        layout = parse_qs(url.query).get("layout", [""])[0]
        if url.path != "/meetings/80/export/docx" or layout not in ("original", "topics"):
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.send_header("Content-Disposition", f'attachment; filename="{layout}.docx"')
        self.end_headers()
        self.wfile.write(b"fixture")


def check(browser, width, height, origin):
    context = browser.new_context(viewport=dict(width=width, height=height),
                                  service_workers="block", locale="zh-TW")
    page = context.new_page()
    page.set_default_timeout(9000)
    page.set_default_navigation_timeout(30000)
    find = page.locator
    out = ROOT / "tmp" / "operator-ui" / "after"
    out.mkdir(exist_ok=True, parents=True)
    errors, dialogs = [], []
    failures = set()
    state = dict(FIXTURES, **{"/metrics": METRICS, "/jobs": dict(total=1, jobs=JOBS)})

    def route_request(route):
        req = route.request
        url = urlsplit(req.url)
        path = url.path
        if "confirmation-tasks" in path or "confirmation-queue" in path:
            errors.append("Unexpected queue request: " + path)
            return route.abort()
        if req.url.startswith(origin + "/") and req.method == "GET":
            if path in failures:
                return route.fulfill(status=503, json={"detail": "暫時中斷"})
            if path.startswith("/static/"):
                file = (ROOT / path[1:]).resolve()
                if file.is_relative_to(ROOT / "static") and file.is_file():
                    return route.fulfill(path=file)
            if path in ("/meetings", "/meetings/search"):
                query = parse_qs(url.query)
                records = [r for r in state.get("records", RECORDS) if query.get("q", [""])[0] in r["title"]
                           and ("needs_review" not in query or r.get("needs_review"))]
                return route.fulfill(json=dict(total=state.get("total", len(records)), records=records))
            if re.fullmatch("/meetings/[0-9]+", path):
                if path in state:
                    return route.fulfill(json=state[path])
                return route.fulfill(json=next(r for r in RECORDS if r["id"] == int(path[10:])))
            if path == "/meetings/80/export/docx":
                return route.continue_()
            if path.endswith("/source-media"):
                audio = io.BytesIO()
                with wave.open(audio, "wb") as track:
                    track.setparams((1, 2, 8000, 0, "NONE", ""))
                    track.writeframes(bytes(48000))
                data = audio.getvalue()
                headers = {"Accept-Ranges": "bytes"}
                offset = re.fullmatch(r"bytes=(\d+)-(\d*)", req.headers.get("range", ""))
                if offset:
                    start = int(offset[1])
                    end = min(len(data)-1, int(offset[2] or len(data)-1))
                    headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
                    data = data[start:end+1]
                return route.fulfill(status=206 if offset else 200, content_type="audio/wav",
                                     headers=headers, body=data)
            if path in state:
                return route.fulfill(json=state[path])
        errors.append(f"Unmocked {req.method} {path}")
        return route.abort()

    def snapshot(label, *, negative=False):
        image = out / f"{width}-{label}.png"
        page.screenshot(path=image, animations="disabled")
        alerts = find('[role="alert"]:visible,.inline-error:visible,#recording-recovery-status.error:visible').all_inner_texts()
        messages = re.findall(r"HTTP [45]\d\d|Not Found|Internal Server Error|/api/|載入失敗|讀取失敗", find("body").inner_text())
        print(datetime.now().isoformat(), page.url, width, height, image.name, alerts, messages, errors, flush=True)
        if negative:
            assert alerts and 503 in errors
            assert all(e == 503 or "503" in str(e) for e in errors), errors
            errors.clear()
        else:
            assert not any(alerts) and not messages and not errors
        assert page.evaluate("""() => [document.documentElement, ...document.querySelectorAll(
          '.modal-overlay.show .modal-body, #detail-panel:not([hidden]), #list-panel'
        )].every(el => el.scrollWidth <= el.clientWidth + 1)"""), label

    context.route("**/*", route_request)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    page.on("response", lambda r: errors.append(r.status) if r.status >= 400 else None)
    page.on("console", lambda c: errors.append(c.text) if c.type == "error" else None)
    try:
        page.goto(origin + "/static/index.html")
        page.reload(wait_until="networkidle")
        expect(find(".card")).to_have_count(9)
        expect(find("#total-count")).to_have_text("9")
        expect(find("#ops-dashboard")).not_to_be_visible()
        expect(find("#job-dashboard-summary")).to_have_text("處理中 1")
        expect(find("#detail-panel")).not_to_be_visible()
        expect(find(".card").first).to_be_in_viewport()
        expect(find(".card-delete-button")).not_to_be_visible()
        snapshot("home")
        expect(find(".card-check, .row-warnings, #ops-confirmation-count")).to_have_count(0)
        expect(find("#ops-attention")).to_be_empty()
        find("#btn-open-record").click()
        expect(find("#btn-rec-start")).to_be_enabled()
        expect(find("#rec-processing-mode")).to_be_visible()
        expect(find("#rec-vocabulary")).not_to_be_visible()
        expect(find("#btn-rec-start")).to_be_in_viewport()
        snapshot("record")
        find("#tab-screen").click()
        expect(find(".rec-screen-audio-requirement")).to_be_visible()
        expect(find("#rec-include-mic")).to_be_checked()
        find("#record-modal summary").click()
        find("#rec-vocabulary").fill("新產品團隊")
        expect(find("#rec-quality-profile")).to_have_value("video_balanced")
        find("#record-modal summary").click()
        expect(find("#record-modal summary")).to_contain_text("已填詞彙")
        snapshot("screen")
        page.keyboard.press("Escape")
        expect(find("#btn-open-record")).to_be_focused()
        find("#btn-open-upload").click()
        expect(find("#btn-upload")).to_be_disabled()
        expect(find("#btn-upload")).to_be_in_viewport()
        expect(find("#upload-processing-mode")).to_be_visible()
        expect(find("#previous-minutes-input")).not_to_be_visible()
        snapshot("upload")
        find("#file-input").set_input_files(SAMPLE)
        find("#upload-processing-mode").select_option("local")
        find("#upload-modal .options summary").click()
        find("#previous-minutes-input").set_input_files(dict(name="會議.docx", mimeType="application/octet-stream", buffer=b"test"))
        find("#upload-modal .options summary").click()
        expect(find("#previous-minutes-status")).to_contain_text("會議.docx")
        expect(find("#btn-upload")).to_be_enabled()
        expect(find("#upload-processing-mode")).to_have_value("local")
        page.keyboard.press("Escape")
        find(".card-header").first.press("Enter")
        expect(find("#detail-content .md-content").first).to_be_attached()
        expect(find(".detail-title")).to_have_text(TITLES[0])
        expect(find("#back-to-meetings")).to_be_focused()
        for kind in ("topics", "original"):
            expect(find(f'a[download][href$="export/docx?layout={kind}"]')).to_be_visible()
        expect(find("#rerun-meeting-button")).not_to_be_visible()
        expect(find(".optional-review > summary")).to_have_text("人工複核（選用）")
        expect(find(".optional-review > p")).not_to_be_visible()
        expect(find(".mr-body")).to_contain_text("展示時間訂於下週三")
        expect(find(".mr-body")).to_contain_text("彙整測試結果")
        snapshot("detail")
        find(".optional-review > summary").press("Enter")
        expect(find(".optional-review > p")).to_be_visible()
        expect(find(".meeting-review-action").first).to_be_visible()
        find(".optional-review > summary").click()
        find(".reader-tools summary").click()
        expect(find("#edit-summary-button")).to_be_visible()
        find(".card-delete-button").click()
        assert len(dialogs) == 1 and TITLES[0] in dialogs[0] and "無法復原" in dialogs[0]
        find(".reader-tools summary").click()
        find(".source-media-meta-chip").click()
        expect(find("#source-media-player")).to_be_visible()
        find(".playback summary").click()
        find('[data-mr-mode="actions"]').click()
        expect(find(".mr-actions")).to_contain_text("彙整測試結果")
        find('[data-mr-mode="map"]').click()
        find('[data-mr-item="D1"]').first.click()
        expect(find(".mr-drawer")).to_be_visible()
        page.keyboard.press("Escape")
        expect(find(".mr-drawer")).not_to_be_visible()
        find('[data-mr-mode="topics"]').click()
        find('[data-mr-seek="1"]').first.click()
        page.wait_for_function("document.querySelector('#source-media-player').currentTime === 1")
        expect(find("#source-media-player")).to_be_visible()
        assert find(".audio-evidence-label").bounding_box()["height"] < 80
        snapshot("player")
        find(".playback summary").click()
        find('[data-mr-mode="original"]').click()
        find(".timecode-button").first.click()
        expect(find("#source-media-player")).to_be_visible()
        page.wait_for_function("document.querySelector('#source-media-player').currentTime >= 2")
        find(".playback summary").click()
        page.wait_for_function("document.querySelector('#source-media-player').paused")
        if width > 860:
            find("#reading-mode-button").click()
            expect(find(".app")).to_have_class(re.compile("reading-mode"))
            find("#reading-mode-button").click()
            if width == 1440:
                # Delay one response in the browser, then switch rows without closing.
                page.evaluate("""() => {
                    const original = window.fetch;
                    window.fetch = async (...args) => {
                        if (!String(args[0]).endsWith('/meetings/78')) return original(...args);
                        window.fetch = original;
                        await new Promise(resolve => {window.releaseDetail = resolve});
                        return original(...args);
                    };
                }""")
                find(".card-header").nth(2).click()
                expect(find("#detail-panel")).to_have_attribute("aria-busy", "true")
                snapshot("loading")
                find(".card-header").first.click()
                expect(find(".detail-title")).to_have_text(TITLES[0])
                with page.expect_response("**/meetings/78"):
                    page.evaluate("releaseDetail()")
                page.wait_for_load_state("networkidle")
                expect(find(".detail-title")).to_have_text(TITLES[0])
        page.keyboard.press("Escape")
        expect(find(".card-header").first).to_be_focused()
        find("#job-dashboard-toggle").click()
        expect(find("#job-list")).to_be_visible()
        find("#job-dashboard-toggle").click()
        find("#ops-toggle").click()
        expect(find("#ops-needs-review")).to_have_text("1")
        expect(find("#ops-total-jobs")).to_have_text("10")
        expect(find("#ops-backup-storage")).to_contain_text("288")
        snapshot("system")
        expect(find("#ops-quality-recording-tile")).not_to_be_visible()
        find(".quality-stats summary").click()
        find("#ops-quality-recording-tile").press("Enter")
        expect(find(".card")).to_have_count(1)
        expect(find("#quality-type-filter")).to_have_value("recording")
        find(".row-warnings summary").click()
        expect(find(".card-quality-action").first).to_be_visible()
        expect(find("#detail-panel")).not_to_be_visible()
        find("#needs-review-filter").uncheck()
        expect(find(".card")).to_have_count(9)
        find("#filter-toggle").click()
        find("#search-input").fill("無符合項目")
        expect(find(".empty-state button")).to_be_visible()
        snapshot("no-results")
        find(".empty-state button").click()
        expect(find(".card")).to_have_count(9)
        assert not errors
        if width in (1440, 390):
            exercise_states(page, state, failures, snapshot)
    finally:
        context.close()


def exercise_states(page, state, failures, snapshot):
    find = page.locator
    state["records"] = []
    page.evaluate("loadMeetings()")
    expect(find(".empty-state")).to_contain_text("開始錄製")
    snapshot("empty")
    state["records"] = [dict(RECORDS[0], title="2026 年度討論" + "RND123456" * 10)]
    state["total"] = 81
    page.evaluate("loadMeetings()")
    expect(find("#search-status")).to_contain_text("較早的紀錄請用搜尋")
    snapshot("long")
    del state["records"], state["total"]
    failures.add("/meetings")
    page.evaluate("loadMeetings()")
    snapshot("failed-list", negative=True)
    failures.clear()
    find(".empty-state button").click()
    expect(find(".card")).to_have_count(9)
    failures.add("/meetings/80")
    find(".card-title").first.click()
    expect(find(".detail-placeholder button")).to_be_visible()
    snapshot("failed-detail", negative=True)
    failures.clear()
    state["/meetings/80"] = dict(RECORDS[0], review_status="reviewed",
                                 quality_report={"blocking_segment_indices": [0], "warnings": ["錄音音量偏低"]},
                                 structured_items=[dict(item_key="A1", item_type="action", review_status="generated",
                                                        payload={"task": "彙整測試結果"})])
    find(".detail-placeholder button").click()
    expect(find(".detail-title")).to_have_text(TITLES[0])
    expect(find(".quality-tools > summary")).to_contain_text("有提示")
    find(".optional-review > summary").click()
    expect(find(".meeting-review-action.approve")).to_be_disabled()
    expect(find(".meeting-review-copy")).to_contain_text("部分分段有品質問題、尚未完成逐項複核")
    expect(find(".meeting-review-copy")).to_contain_text("仍可閱讀及下載")
    snapshot("optional-review")
    for kind in ("topics", "original"):
        with page.expect_download() as download:
            find(f'a[download][href$="export/docx?layout={kind}"]').click()
        assert download.value.failure() is None, (download.value.url, download.value.failure())
        assert download.value.suggested_filename == kind + ".docx", download.value.suggested_filename
    find("#back-to-meetings").click()
    state["/health"] = dict(status="warning", runtime=dict(backup=dict(ok=False)))
    state["/jobs"] = dict(total=2, jobs=JOBS + [dict(job_id="demo-failed", status="failed")])
    page.evaluate("Promise.all([loadMetrics(), loadJobs()])")
    expect(find("#ops-backup-warning")).to_be_visible()
    expect(find("#ops-attention")).to_contain_text("需注意")
    expect(find("#job-dashboard-summary")).to_contain_text("失敗")
    expect(find("#ops-dashboard")).not_to_be_visible()
    snapshot("warning")


if __name__ == "__main__":
    with sync_playwright() as pw, ThreadingHTTPServer(("127.0.0.1", 0), DownloadFixture) as server:
        origin = f"http://127.0.0.1:{server.server_port}"
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            chrome = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-background-networking"])
            for dims in [(1440, 900), (390, 844), (1024, 768), (768, 1024), (320, 568), (900, 460)]:
                check(chrome, *dims, origin)
            chrome.close()
        finally:
            server.shutdown()
