/* Source-specific monitoring and explicit, persistent processing policy. */
window.MeetingQuality = (() => {
  let context=null, timer=null, interrupted=false, recordedMode=null;
  let policy = null, loading = false, locked = false;
  // undefined = ordinary recording; null = still waiting for a course's fixed mode.
  let courseMode = Number(new URLSearchParams(location.search).get('training_course')) ? null : undefined;
  const fields = [];

  function allowed(value) {
    if (loading) return false;
    return value === 'local' ? policy?.local_transcription === true :
      value === 'cloud' && policy?.cloud_enabled === true;
  }

  function mode(recording = false) {
    if (recording && recordedMode) return recordedMode;
    const select = document.getElementById(recording ? 'rec-processing-mode' : 'upload-processing-mode');
    const value = recording && courseMode !== undefined ? courseMode : select?.value;
    return allowed(value) ? value : null;
  }

  function controls() {
    for (const [inputId, id] of [['custom-vocabulary','upload-processing-mode'], ['rec-vocabulary','rec-processing-mode']]) {
      const anchor = document.getElementById(inputId)?.closest('.form-group');
      if (!anchor) continue;
      const group = document.createElement('div');
      group.className = 'form-group';
      const label = document.createElement('label');
      label.className = 'form-label';
      label.htmlFor = id;
      label.textContent = '資料處理方式';
      const select = document.createElement('select');
      select.className = 'form-input';
      select.id = id;
      select.add(new Option('一般：雲端轉錄與摘要', 'cloud'));
      select.add(new Option('機密：本地逐字稿，摘要人工整理', 'local'));
      const note = document.createElement('p');
      note.className = 'form-hint';
      note.id = id + '-status';
      note.setAttribute('role', 'status');
      select.setAttribute('aria-describedby', note.id);
      const retry = document.createElement('button');
      retry.type = 'button';
      retry.className = 'btn-secondary';
      retry.textContent = '重新確認處理方式';
      retry.addEventListener('click', configurePolicy);
      group.append(label, select, note, retry);
      (anchor.closest('.options') || anchor).before(group);
      fields.push({select, note, retry, recording: id === 'rec-processing-mode'});
    }
  }

  function refreshControls(updateStatus = true) {
    for (const {select, note, retry, recording} of fields) {
      const fixed = recording && courseMode !== undefined;
      select.options[0].disabled = !allowed('cloud');
      select.options[1].disabled = !allowed('local');
      if (fixed) select.value = courseMode || '';
      else if (!policy || (!policy.cloud_enabled && !policy.local_transcription)) select.value = '';
      else if (!select.value && !loading) select.value = allowed('cloud') ? 'cloud' : 'local';
      const available = allowed(select.value);
      select.hidden = !policy || loading;
      select.disabled = !available || fixed || (recording && locked);
      retry.hidden = loading || available || (policy && fixed && !courseMode);
      retry.disabled = loading || locked;
      if (loading) note.textContent = '正在確認可用的處理方式…';
      else if (!policy) note.textContent = '無法確認處理方式，請重試。確認前不會送出影音。';
      else if (fixed && !courseMode) note.textContent = '請先確認課程已開放錄製。';
      else if (!available) note.textContent = '目前無法使用指定的處理方式。請先保留原檔，聯絡管理員後重試。';
      else if (!allowed('local')) note.textContent = '本地模型尚未就緒，機密錄音請先保留，待管理員安裝後上傳。';
      else note.textContent = allowed('cloud') ? '機密模式不外送；本地逐字稿仍需人工整理摘要。' : '此服務禁止外送，只使用本地轉錄。';
    }
    document.getElementById('btn-rec-start').disabled = locked || !mode(true);
    if (updateStatus && !locked) updateRecordingModeOptions();
    updateUploadActionState();
  }

  async function configurePolicy() {
    if (loading || locked) return;
    loading = true;
    refreshControls();
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch('/knowledge/capabilities', {cache:'no-store', signal:controller.signal});
      if (!response.ok) throw new Error();
      const caps = await response.json();
      if (typeof caps.cloud_enabled !== 'boolean' || typeof caps.local_transcription !== 'boolean') throw new Error();
      policy = caps;
    } catch {
      policy = null;
    } finally {
      clearTimeout(timeout);
      loading = false;
      refreshControls();
      window.RecordingRecovery?.policyUpdated?.();
    }
  }
  async function stop() { if(timer)clearInterval(timer);timer=null; if(context){await context.close().catch(()=>{});context=null;} }
  async function monitor(stream) {
    await stop(); interrupted=false;
    let indicator=document.getElementById('system-audio-status');
    if(!indicator){indicator=document.createElement('p');indicator.id='system-audio-status';indicator.setAttribute('role','status');document.getElementById('rec-status').after(indicator);}
    context=new (window.AudioContext||window.webkitAudioContext)();
    const analyser=context.createAnalyser();analyser.fftSize=2048;
    context.createMediaStreamSource(new MediaStream(stream.getAudioTracks())).connect(analyser);
    await context.resume();const samples=new Float32Array(analyser.fftSize);let lastSignal=Date.now(),heard=false;
    for(const track of stream.getAudioTracks())track.addEventListener('ended',()=>{interrupted=true;},{once:true});
    timer=setInterval(()=>{
      analyser.getFloatTimeDomainData(samples); const peak=samples.reduce((value,sample)=>Math.max(value,Math.abs(sample)),0);
      if(peak>.005){lastSignal=Date.now();heard=true;}
      indicator.textContent=interrupted?'系統音訊已中斷，請停止並重新分享音訊。':
        !heard?'等待同仁發言：請確認系統音訊有聲音。':Date.now()-lastSignal>30000?'系統音訊已安靜 30 秒；若同仁正在說話，請檢查分享來源。':`系統音訊：已收到聲音（音量 ${Math.round(peak*100)}%）`;
    },500);
  }
  controls();
  configurePolicy();
  return {mode,allowed,monitor,stop,warning:()=>interrupted?'音訊品質警示：系統音訊曾中斷，請檢查錄製完整性。':'',
    setCourseMode(value) { courseMode = value ?? null; refreshControls(); },
    lock(value) {
      recordedMode = value ? mode(true) : null;
      locked = value;
      if (locked) interrupted = false;
      refreshControls(false);
    },
    openCitation:async()=>{
      const params=new URLSearchParams(location.search), id=Number(params.get('meeting')),seconds=Number(params.get('t'));
      if(Number.isInteger(id)&&id>0){await openDetail(id);if(params.has('t')&&Number.isFinite(seconds)&&seconds>=0)cueSourceMedia(seconds);}
    }};
})();
