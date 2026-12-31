/* Capability checks are independent of the phone-specific picker hints. */
window.RecordingCompat = (() => {
  'use strict';
  const apple = /iPad|iPhone|iPod/.test(navigator.userAgent) ||
    (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const mobile = apple || /Android|Mobile/i.test(navigator.userAgent) || navigator.userAgentData?.mobile;
  const $ = id => document.getElementById(id);
  const courseId = Number(new URLSearchParams(location.search).get('training_course'));
  const canShare = () => typeof navigator.mediaDevices?.getDisplayMedia === 'function';

  function problem(mode) {
    if (window.isSecureContext === false) return '目前不是 HTTPS 安全連線，無法在網頁直接錄製。';
    if (mode === 'screen' && !canShare()) return '此瀏覽器不支援螢幕分享，請改用電腦版 Chrome 或 Edge。';
    if (mode !== 'screen' && typeof navigator.mediaDevices?.getUserMedia !== 'function') {
      return '此瀏覽器無法使用錄製裝置。請用 Safari 或 Chrome 開啟網頁再試。';
    }
    return typeof window.MediaRecorder === 'function' ? '' : '此瀏覽器不支援網頁錄製，請更新瀏覽器或改用檔案。';
  }

  function errorText(mode, error) {
    const device = mode === 'video' ? '攝影機與麥克風' : '麥克風';
    const blocked = problem(mode);
    if (blocked) return blocked;
    if (mode === 'screen') return '螢幕錄製未開始。請選擇實際播放會議聲音的分頁或螢幕，並勾選「分享分頁音訊／系統音訊」。';
    switch (error?.name) {
      case 'NotAllowedError': case 'PermissionDeniedError': case 'SecurityError':
        return '未取得' + device + '權限。請在瀏覽器的網站設定與系統設定允許使用後重試。';
      case 'NotFoundError': case 'DevicesNotFoundError':
        return '找不到可用的' + device + '，請確認裝置已連接，或改用其他裝置。';
      case 'NotReadableError': case 'TrackStartError': case 'AbortError':
        return device + '可能正被占用或已中斷。請關閉其他使用中的程式後重試。';
      case 'OverconstrainedError': case 'ConstraintNotSatisfiedError':
        return '裝置不支援目前的錄製設定。請調整錄製品質或改用檔案。';
      case 'NotSupportedError':
        return '瀏覽器不支援此錄製格式。請更新瀏覽器或改用檔案。';
      default:
        return '錄製未開始。請重試，或改用已錄好的影音檔。';
    }
  }

  function recorder(stream, video, rates) {
    const types = video
      ? ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4']
      : ['audio/webm;codecs=opus', 'audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4'];
    for (const mimeType of types) {
      if (!MediaRecorder.isTypeSupported?.(mimeType)) continue;
      try { return new MediaRecorder(stream, { mimeType, ...rates }); }
      catch {
        try { return new MediaRecorder(stream, { mimeType }); }
        catch { /* An advertised codec may not work with this stream. */ }
      }
    }
    return new MediaRecorder(stream);
  }

  const extensions = {
    'audio/mp4': 'm4a', 'audio/x-m4a': 'm4a', 'audio/m4a': 'm4a', 'video/mp4': 'mp4',
    'video/quicktime': 'mov', 'audio/aac': 'aac', 'audio/mpeg': 'mp3', 'audio/ogg': 'ogg',
    'audio/wav': 'wav', 'audio/x-wav': 'wav', 'audio/flac': 'flac', 'video/webm': 'webm', 'audio/webm': 'webm'
  };
  const extension = type => extensions[type?.split(';')[0].trim().toLowerCase()];
  function mime(chunk, declared, mode) {
    if (extension(chunk)) return chunk;
    return declared || (mode === 'audio' ? 'audio/webm' : 'video/webm');
  }

  function show(mode, failure = '') {
    const reason = problem(mode);
    const fallback = $('rec-alternative');
    const active = !!(reason || failure);
    $('tab-screen').hidden = !!mobile && !canShare();
    $('btn-rec-start').hidden = !!reason;
    $('btn-rec-start').disabled = !!reason || !window.MeetingQuality?.mode(true);
    $('btn-rec-start').parentElement.hidden = !!reason;
    $('record-modal').classList.toggle('file-only', !!reason);
    $('record-modal').classList.toggle('course-file-only', !!reason && !!courseId);
    fallback.hidden = !active;
    if (!active) return;
    $('rec-status').textContent = reason || failure;
    const video = mode === 'video';
    const native = !!mobile && !courseId && (video || (mode === 'audio' && !apple));
    $('rec-native').hidden = !native;
    $('rec-native').textContent = video ? '用手機相機錄影' : '用手機錄音';
    $('rec-upload').hidden = !!courseId;
    $('rec-course-upload').hidden = !courseId;
    if (courseId) $('rec-course-upload').href = '/static/training.html?course=' + courseId + '#upload-parts';
    let text = '請用裝置內建工具錄製並儲存，再選擇影音檔。';
    if (mobile && mode === 'audio') text = apple
      ? '用「語音備忘錄」錄音，點「分享」→「儲存到檔案」，再選取錄音檔。'
      : '若未開啟錄音工具，請用手機錄音程式儲存後再選檔。';
    if (mobile && video) text = '用手機相機錄影，或從相簿、檔案選取影片。';
    $('rec-instructions').textContent = text + (courseId ? '請回原課程上傳本段。' : '確認後才會送出。');
  }

  function capture(mode) {
    const input = $('rec-native-file');
    input.value = '';
    input.accept = mode === 'video' ? 'video/*' : 'audio/*';
    input.setAttribute('capture', mode === 'video' ? 'environment' : 'user');
    input.click();
  }

  function copyUploadOptions() {
    $('rec-native-file').value = '';
    $('custom-title').value = $('rec-title').value;
    $('custom-vocabulary').value = $('rec-vocabulary').value;
    $('custom-vocabulary').dispatchEvent(new Event('input'));
    const mode = $('rec-processing-mode')?.value;
    if (mode) $('upload-processing-mode').value = mode;
  }

  function offerPartial(file) {
    const link = document.createElement('a');
    link.className = 'btn-secondary';
    link.textContent = '下載中斷片段';
    link.href = URL.createObjectURL(file);
    link.download = file.name;
    $('rec-alternative').querySelector('div').prepend(link);
    return () => { URL.revokeObjectURL(link.href); link.remove(); };
  }

  return {problem, errorText, recorder, extension, mime, show, capture, offerPartial, copyUploadOptions, courseId, mobile: !!mobile};
})();
