"""Isolated browser checks: python tests/mobile_recording_browser.py (Chrome + Playwright).

Never access real devices, meetings, or upload destinations. Browser capture
hints are verified at the file chooser boundary, not in a native camera app.
"""
from datetime import datetime
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from ui_recovery_browser import FIXTURES, ROOT

PHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
ANDROID = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/128 Mobile Safari/537.36"
SOUND = {"name": "memo.m4a", "mimeType": "audio/mp4", "buffer": b"test audio"}
MOVIE = {"name": "camera.mov", "mimeType": "video/quicktime", "buffer": b"test video"}


def check(browser, output, scenario, width=390, height=844):
    secure = scenario in ("direct", "missing", "retry", "video", "empty", "interrupted", "webm", "camera_webm")
    origin = ("https" if secure else "http") + "://meeting.test"
    context = browser.new_context(
        viewport={"width": width, "height": height}, has_touch=True, is_mobile=True,
        user_agent=ANDROID if scenario == "android" else PHONE, service_workers="block",
        locale="zh-TW",
    )
    errors, uploads, parts = [], [], []

    def route_request(route):
        req = route.request
        path = urlsplit(req.url).path
        if req.url.startswith(origin + "/"):
            if req.method == "GET" and path.startswith("/static/"):
                file = (ROOT / path[1:]).resolve()
                if file.is_relative_to(ROOT / "static") and file.is_file():
                    return route.fulfill(path=file)
            if req.method == "GET" and path in FIXTURES:
                return route.fulfill(json=FIXTURES[path])
            if req.method == "POST" and path == "/training/courses/1/parts":
                parts.append(req.post_data_json["client_id"])
                return route.fulfill(json={"id": "segment"})
            if req.method == "POST" and path == "/upload-media":
                uploads.append(req.post_data_buffer)
                return route.fulfill(json={"job_id": "synthetic"})
        errors.append(req.method + " " + req.url)
        return route.abort()

    context.route("**/*", route_request)
    page = context.new_page()
    page.set_default_timeout(6000)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("response", lambda r: errors.append(str(r.status)) if r.status >= 400 else None)
    page.on("console", lambda c: errors.append(c.text) if c.type == "error" else None)
    page.on("dialog", lambda d: (errors.append(d.message), d.dismiss()))
    find = page.locator

    def snapshot(label):
        path = output / f"{width}-{scenario}-{label}.png"
        page.screenshot(path=path, animations="disabled")
        assert not errors, errors
        assert not any(find('[role="alert"]:visible, .inline-error:visible').all_inner_texts())
        assert page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
            [...document.querySelectorAll('.modal-overlay.show .modal-body')].every(el =>
              el.scrollWidth <= el.clientWidth + 1)""")
        text = find("body").inner_text()
        assert not any(x in text for x in ("undefined", "Not Found", "[object Object]", "proxy error",
                                            "Failed to fetch", "Internal Server Error", "TypeError"))
        print(datetime.now().isoformat(), page.url, width, height, path.name, flush=True)

    def send(button, filename):
        assert not uploads and not parts
        with page.expect_response("**/upload-media"):
            find(button).click()
        assert len(uploads) == 1 and filename.encode() in uploads[0]
        assert b'name="processing_mode"\r\n\r\nlocal' in uploads[0]

    try:
        course = scenario == "course"
        page.goto(origin + "/static/index.html" + ("?training_course=1" if course else ""))
        if scenario == "missing":
            page.evaluate("Object.defineProperty(navigator,'mediaDevices',{value:undefined})")
        if not course:
            find("#btn-open-record").click()
        expect(find("#rec-processing-mode")).to_have_value("local" if course else "cloud")
        if not secure or scenario == "missing":
            expect(find("#btn-rec-start")).to_be_disabled()
        else:
            expect(find("#btn-rec-start")).to_be_enabled()
        if not course:
            find("#rec-processing-mode").select_option("local")
        status = find("#rec-status")
        if not secure:
            assert not page.evaluate("window.isSecureContext")
            expect(status).to_contain_text("HTTPS")
            expect(find("#btn-rec-start")).to_be_hidden()
            expect(find("#tab-screen")).to_be_hidden()
            page.evaluate("startRecording()")
            snapshot("blocked")
        if course:
            expect(find("#rec-native")).to_be_hidden()
            expect(find("#rec-upload")).to_be_hidden()
            find("#rec-course-upload").click()
            expect(find("#part-files")).to_be_visible()
            find("#part-files").set_input_files(MOVIE)
            send("#upload-parts button", ".mov")
            assert len(parts) == 1 and parts[0]
            assert b'name="training_part_id"\r\n\r\nsegment' in uploads[0]
        elif scenario == "missing":
            expect(status).to_contain_text("瀏覽器無法使用錄製裝置")
            expect(find("#btn-rec-start")).to_be_hidden()
            snapshot("unsupported")
        elif not secure:
            if scenario == "memo":
                expect(find("#rec-instructions")).to_contain_text("語音備忘錄")
                expect(find("#rec-native")).to_be_hidden()
                expect(find("#rec-upload")).to_be_in_viewport()
                find("#rec-upload").tap()
                for bad in (dict(SOUND, buffer=b""), dict(SOUND, name="bad.txt")):
                    find("#file-input").set_input_files(bad)
                    expect(find("#btn-upload")).to_be_disabled()
                find("#file-input").set_input_files(SOUND)
                snapshot("confirm")
                send("#btn-upload", SOUND["name"])
            else:
                video = scenario == "camera"
                if video:
                    find("#tab-audio").press("End")
                    expect(find("#tab-video")).to_be_focused()
                    expect(find("#tab-video")).to_have_attribute("aria-checked", "true")
                snapshot("choose")
                expect(find("#rec-native")).to_be_in_viewport()
                find("#rec-title").fill("mobile")
                find("#record-modal details.options summary").click()
                find("#rec-vocabulary").fill("Mercury")
                for cancel in [True, False]:
                    with page.expect_file_chooser() as pending:
                        find("#rec-native").tap()
                    picker = pending.value
                    assert picker.element.get_attribute("accept") == ("video/*" if video else "audio/*")
                    assert picker.element.get_attribute("capture") == ("environment" if video else "user")
                    picker.set_files([] if cancel else (MOVIE if video else SOUND))
                    if cancel:
                        expect(find("#record-modal")).to_be_visible()
                        assert not uploads
                expect(find("#custom-title")).to_have_value("mobile")
                expect(find("#custom-vocabulary")).to_have_value("Mercury")
                expect(find("#upload-processing-mode")).to_have_value("local")
                snapshot("confirm")
                send("#btn-upload", MOVIE["name"] if video else SOUND["name"])
        elif scenario in ("webm", "camera_webm"):
            # Real Chrome encoder with a synthetic audio stream and a painted canvas.
            if scenario == "camera_webm":
                find("#tab-video").click()
            page.evaluate("""() => {
                navigator.mediaDevices.getUserMedia = async ({video}) => {
                    const ctx = new AudioContext(), tone = ctx.createOscillator();
                    const sink = ctx.createMediaStreamDestination();
                    tone.connect(sink);
                    tone.start();
                    const stream = sink.stream;
                    if (video) {
                        const canvas = document.createElement('canvas');
                        const paint = canvas.getContext('2d');
                        setInterval(() => {
                            paint.fillStyle = '#348597';
                            paint.fillRect(0, 0, canvas.width, canvas.height);
                            paint.fillStyle = 'white';
                            paint.fillText(String(Date.now()), 10, 30);
                        }, 80);
                        stream.addTrack(canvas.captureStream(10).getVideoTracks()[0]);
                    }
                    return stream;
                }
            }""")
            find("#btn-rec-start").click()
            page.wait_for_function("recordedChunks.length > 0")
            expect(find(".recording-recovery-item")).to_have_count(0)
            snapshot("encoded")
            send("#btn-rec-stop", "recording.webm")
            assert bytes.fromhex("1a45dfa3") in uploads[0]  # WebM EBML header
        elif scenario == "retry":
            find("#tab-video").click()
            for name, hint in [("NotAllowedError", "攝影機與麥克風權限"),
                               ("NotReadableError", "占用"), ("NotFoundError", "找不到"),
                               ("UnknownError", "重試")]:
                page.evaluate("""name => { navigator.mediaDevices.getUserMedia = () =>
                    Promise.reject(new DOMException("undefined", name)) }""", name)
                find("#btn-rec-start").click()
                expect(status).to_contain_text(hint)
                expect(find("#rec-native")).to_be_visible()
                expect(find("#btn-rec-start")).to_be_enabled()
                snapshot(name)
            page.evaluate("""() => { navigator.mediaDevices.getUserMedia = () =>
                new Promise(resolve => window.grant = () => resolve({
                  getTracks: () => [{stop: () => { window.stopped = true }}]
                })) }""")
            find("#btn-rec-start").click()
            find("#rec-close-btn").click()
            page.evaluate("grant()")
            page.wait_for_function("window.stopped")
            assert not uploads
        else:
            video = scenario == "video"
            if video:
                find("#tab-video").click()
            page.evaluate("""([video, empty]) => {
                const type = video ? 'video/mp4' : 'audio/mp4';
                navigator.mediaDevices.getUserMedia = async constraints => {
                    if (constraints.audio !== true) throw new DOMException('', 'OverconstrainedError');
                    return new MediaStream();
                };
                window.MediaRecorder = class {
                    constructor(stream, opts) {
                        if (opts?.audioBitsPerSecond) throw new TypeError();
                        this.state = 'inactive';
                        this.mimeType = opts?.mimeType || '';
                    }
                    start() { this.state = 'recording'; }
                    requestData() {}
                    stop() {
                        this.state = 'inactive';
                        this.ondataavailable({data: new Blob(empty ? [] : ['test'], {type})});
                        this.onstop();
                    }
                };
                if (video) MediaRecorder.isTypeSupported = t => t === type;
            }""", [video, scenario == "empty"])
            find("#btn-rec-start").click()
            expect(find("#btn-rec-stop")).to_be_visible()
            expect(find("#rec-alternative")).to_be_hidden()
            snapshot("recording")
            if scenario == "interrupted":
                page.evaluate("mediaRecorder.stop()")
                expect(status).to_contain_text("中斷，未送出")
                with page.expect_download() as download:
                    find("#rec-alternative a[download]").click()
                assert download.value.suggested_filename == "recording.m4a"
                assert download.value.path().read_bytes() == b"test"
                assert not uploads
                snapshot("partial")
                send('[data-recovery-action="restart"]', 'recovered-recording.m4a')
            elif scenario == "empty":
                find("#btn-rec-stop").click()
                expect(status).to_contain_text("沒有取得任何錄製資料")
                expect(find("#btn-rec-start")).to_be_enabled()
                assert not uploads
                snapshot("empty")
            else:
                send("#btn-rec-stop", "recording.mp4" if video else "recording.m4a")
        assert not errors, errors
    finally:
        context.close()


if __name__ == "__main__":
    (ROOT / "tmp").mkdir(exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix="mobile-", dir=ROOT / "tmp"))
    print(output, flush=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", headless=True,
                                    args=["--disable-background-networking", "--use-fake-device-for-media-stream"])
        for name in ("webm", "camera_webm", "interrupted", "empty", "memo", "camera",
                     "android", "missing", "retry", "direct", "video", "course"):
            check(chrome, output, name)
        for dimensions in ((320, 568), (768, 1024), (1024, 768), (1440, 900)):
            check(chrome, output, "camera", *dimensions)
        chrome.close()
