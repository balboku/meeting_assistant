"""Opt-in browser regressions: python tests/ui_recovery_browser.py (Playwright + Chrome).

All requests are intercepted. Nothing is sent to a running meeting service.
"""
from datetime import datetime
import json
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://127.0.0.1:49761"
SAMPLE = {"name": "sample.wav", "mimeType": "audio/wav", "buffer": b"synthetic"}
CAPS = dict(cloud_enabled=True, local_transcription=True, can_approve=False,
            can_propose=True, message="測試")
PART = dict(id="part-1", title="範例", position=1, state="saved", warnings=[],
            created_at="2026-12-01", review_windows=[], has_transcript=False, source_audio=None)
COURSE = dict(id=1, title="合成課程", status="open", version=1, processing_mode="local",
              completed_parts=0, part_count=1, parts=[PART], notes_current=False, notes_markdown="")
FIXTURES = {
    "/config": {}, "/health": {"status": "ok"}, "/metrics": {},
    "/jobs": {"total": 0, "jobs": []}, "/meetings/confirmation-tasks": {"total": 0, "tasks": []},
    "/meetings": {"total": 1, "records": [dict(id=1, title="合成會議", date="2026/12/01",
                  summary="測試", review_status="generated", quality_report={}, source_audio="sample.wav")]},
    "/knowledge/capabilities": CAPS, "/knowledge/vocabulary": {"items": []},
    "/training/courses": dict(courses=[COURSE], can_write=True, cloud_enabled=True),
    "/training/courses/1": COURSE,
}


def exercise(browser, width, height, scenario, output):
    context = browser.new_context(viewport={"width": width, "height": height},
                                  service_workers="block", locale="zh-TW")
    page = context.new_page()
    page.set_default_timeout(10000)
    page.set_default_navigation_timeout(30000)
    find = page.locator
    errors, events, checks = [], [], []
    policy = "fail"
    uploads = queries = creates = 0
    course = dict(COURSE)

    def route_request(route):
        nonlocal uploads, queries, creates
        request = route.request
        path = urlsplit(request.url).path
        if not request.url.startswith(ORIGIN + "/"):
            errors.append("unexpected origin")
            return route.abort()
        if path.startswith("/static/"):
            file = (ROOT / path[1:]).resolve()
            if file.is_relative_to(ROOT / "static") and file.is_file():
                return route.fulfill(path=file)
        if request.method == "GET":
            if path == "/knowledge/capabilities" and scenario in ("index", "fixed"):
                if policy == "fail":
                    return route.fulfill(status=503, json={})
                if policy == "malformed":
                    return route.fulfill(json={"cloud_enabled": "false"})
                return route.fulfill(json=dict(CAPS, cloud_enabled=policy != "local",
                                               local_transcription=policy != "cloud"))
            if path == "/training/courses/1":
                return route.fulfill(json=course)
            if path in FIXTURES:
                return route.fulfill(json=FIXTURES[path])
        if path == "/knowledge/ask":
            queries += 1
            if queries == 1:
                return route.fulfill(status=502, content_type="text/html", body="<html>proxy error</html>")
            return route.fulfill(json=dict(answer="查詢成功", evidence=[], statements=[]))
        if path == "/training/courses" and request.method == "POST":
            creates += 1
            if request.post_data_json.get("title") != "保留輸入":
                errors.append("unexpected title")
            return route.fulfill(status=422, json={"detail": [{"loc": ["body", "title"], "msg": "invalid"}]})
        if path == "/upload-media":
            uploads += 1
            if b'name="processing_mode"\r\n\r\nlocal' not in request.post_data_buffer:
                errors.append("lost local mode")
            if scenario == "training" and uploads == 2:
                course["parts"] = [dict(PART, state="pending")]
                return route.fulfill(json={"job_id": "synthetic"})
            return route.fulfill(status=503, json={"detail": "模擬中斷"})
        errors.append(f"unexpected {request.method} {path}")
        return route.abort()

    def snapshot(label, target=None, *, clean=False):
        if target:
            find(target).scroll_into_view_if_needed()
        path = output / f"{width}-{scenario}-{label}.png"
        page.screenshot(path=path)
        alerts = find('[role="alert"]:visible,.inline-error:visible,#recording-recovery-status.error:visible').all_inner_texts()
        text = find("body").inner_text()
        checks.append(dict(timestamp=datetime.now().isoformat(), url=page.url, image=path.name, alerts=alerts))
        assert not clean or not any(alerts), alerts
        assert not any(x in text for x in ("[object Object]", "Unexpected token", "Internal Server Error",
                                           "Not Found", "/api/", "proxy error", "Failed to fetch"))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

    context.route("**/*", route_request)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: events.append([r.status, urlsplit(r.url).path]) if r.status >= 400 else None)
    page.on("console", lambda c: events.append(c.text) if c.type == "error" else None)
    page.on("dialog", lambda d: d.dismiss())
    try:
        route = "index.html?training_course=1" if scenario == "fixed" else scenario + ".html"
        page.goto(ORIGIN + "/static/" + route)
        page.reload(wait_until="networkidle")
        # Exercise both failure and recovery in the same tab.
        if scenario == "training":
            expect(find("[data-course]")).to_have_count(1)
            find("#create-section summary").click()
            title = find("#course-title")
            title.fill("   ")
            find("#create-course button").click()
            expect(title).to_be_focused()
            expect(find("#course-title-error")).to_contain_text("空白")
            assert creates == 0
            title.fill("保留輸入")
            find("#create-course button").click()
            expect(find("#course-title-error")).to_contain_text("200")
            expect(title).to_have_value("保留輸入")
            assert creates == 1
            snapshot("validation", "#course-title")
            title.fill("修正")
            find("[data-course]").click()
            field = find("[data-part-file]")
            field.set_input_files(SAMPLE)
            warning = find("#upload-error-part-1")
            expect(warning).to_contain_text("重新選擇")
            expect(field).to_be_enabled()
            expect(field).to_have_value("")
            if width == 1440:
                page.wait_for_timeout(8250)
            find("#refresh-course").click()
            expect(warning).to_be_visible()
            snapshot("retry", "#upload-error-part-1")
            field.set_input_files(SAMPLE)
            expect(find("#part-status")).to_contain_text("已補送")
            expect(field).to_have_count(0)
            assert uploads == 2
            snapshot("success", "#part-status", clean=True)
        elif scenario == "knowledge":
            find("#question").fill("合成查詢")
            find("#ask-button").click()
            expect(find("#page-error")).to_contain_text("502")
            expect(find("#ask-button")).to_be_enabled()
            snapshot("gateway", "#page-error")
            find("#ask-button").click()
            expect(find("#answer-status")).to_have_text("查詢成功")
            assert queries == 2
            snapshot("success", clean=True)
        elif scenario == "index":
            find("#btn-open-upload").click()
            find("#file-input").set_input_files(SAMPLE)
            expect(find("#btn-upload")).to_be_disabled()
            expect(find("#upload-processing-mode")).to_have_value("")
            expect(find("#upload-processing-mode-status")).to_contain_text("無法確認")
            page.evaluate("startUpload()")
            assert uploads == 0
            snapshot("blocked", "#upload-processing-mode-status")
            page.keyboard.press("Escape")
            find("#btn-open-record").click()
            expect(find("#btn-rec-start")).to_be_disabled()
            expect(find("#rec-processing-mode")).to_have_value("")
            expect(find("#rec-status")).to_contain_text("暫時無法錄製")
            snapshot("blocked-recording", "#rec-processing-mode-status + button")
            # A pre-existing local recording must not be cleared or silently
            # resubmitted as cloud data while capabilities are unknown.
            saved_id = page.evaluate("""async () => {
                await RecordingRecovery.begin({title:'合成錄製', processingMode:'local'});
                RecordingRecovery.captureChunk(new Blob(['sample']), 1);
                const saved = await RecordingRecovery.finish({seconds:1});
                RecordingRecovery.detachActive();
                await RecordingRecovery.refresh();
                return saved.id;
            }""")
            resend = find('[data-recovery-action="restart"]')
            resend.click()
            expect(find("#recording-recovery-status")).to_contain_text("本機錄製仍保留")
            expect(resend).to_be_enabled()
            assert uploads == 0
            assert page.evaluate("""async id => (await RecordingRecovery.listSessions())
                .some(s => s.id === id && s.processingMode === 'local' && s.bytes === 6)""", saved_id)
            retry = find("#rec-processing-mode-status + button")
            policy = "malformed"
            with page.expect_response("**/knowledge/capabilities"):
                retry.click()
            expect(retry).to_be_visible()
            expect(find("#btn-rec-start")).to_be_disabled()
            policy = "local"
            retry.click()
            expect(find("#btn-rec-start")).to_be_enabled()
            expect(find("#rec-processing-mode")).to_have_value("local")
            expect(find("#rec-status")).to_contain_text("準備就緒")
            expect(find("#rec-processing-mode option[value=cloud]")).to_be_disabled()
            expect(find("#recording-recovery-status")).to_contain_text("已可用")
            assert uploads == 0
            snapshot("local", "#rec-processing-mode-status", clean=True)
            page.keyboard.press("Escape")
            find("#btn-open-upload").click()
            find("#file-input").set_input_files(SAMPLE)
            expect(find("#btn-upload")).to_be_enabled()
            expect(find("#upload-processing-mode")).to_have_value("local")
            with page.expect_response("**/upload-media"):
                find("#btn-upload").click()
            assert uploads == 1
        else:
            retry = find("#rec-processing-mode-status + button")
            expect(find("#training-recording-title")).to_contain_text("合成課程")
            expect(find("#btn-rec-start")).to_be_disabled()
            policy = "cloud"
            retry.click()
            expect(find("#rec-processing-mode-status")).to_contain_text("無法使用指定")
            expect(find("#btn-rec-start")).to_be_disabled()
            expect(find("#rec-processing-mode")).to_have_value("local")
            snapshot("restricted", "#rec-processing-mode-status")
            policy = "both"
            retry.click()
            expect(find("#btn-rec-start")).to_be_enabled()
            expect(find("#rec-processing-mode")).to_be_disabled()
            expect(find("#rec-processing-mode")).to_have_value("local")
            page.evaluate("() => { MeetingQuality.lock(true); MeetingQuality.lock(false); }")
            expect(find("#rec-processing-mode")).to_be_disabled()
            assert uploads == 0
            snapshot("ready", "#rec-processing-mode-status", clean=True)
        assert not errors, errors
        print(width, scenario, "OK", flush=True)
    finally:
        (output / f"{width}-{scenario}.json").write_text(json.dumps(
            dict(checks=checks, events=events, errors=errors, uploads=uploads),
            ensure_ascii=False, indent=2), encoding="utf-8")
        context.close()


if __name__ == "__main__":
    (ROOT / "tmp").mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="ui-recovery-", dir=ROOT / "tmp"))
    print(directory, flush=True)
    with sync_playwright() as p:
        chrome = p.chromium.launch(channel="chrome", headless=True, args=["--disable-background-networking"])
        for size in ((1440, 900), (1024, 768), (390, 844)):
            for name in ("training", "knowledge", "index", "fixed"):
                exercise(chrome, *size, name, directory)
        chrome.close()
