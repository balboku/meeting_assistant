// Presentation state only. Requests, permissions and recording stay in their owners.
const OperatorUI = (() => {
  const byId = id => document.getElementById(id);
  const reader = byId('detail-panel');
  const app = document.querySelector('.app');
  const mobile = matchMedia('(max-width: 860px)');
  let requestId = 0;

  function disclosure(button, panel) {
    const set = open => {
      panel.hidden = !open;
      button.setAttribute('aria-expanded', String(open));
    };
    button.addEventListener('click', () => set(panel.hidden));
    panel.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        set(false);
        button.focus();
      }
    });
    return set;
  }
  const showFilters = disclosure(byId('filter-toggle'), byId('review-options'));
  const showOps = disclosure(byId('ops-toggle'), byId('ops-tools'));
  function openFilters() {
    showOps(false);
    showFilters(true);
    byId('quality-type-filter').focus();
  }

  function clearFilters() {
    clearTimeout(debounceTimer);
    byId('search-input').value = '';
    byId('needs-review-filter').checked = false;
    byId('quality-type-filter').value = 'all';
    showFilters(false);
    byId('search-input').focus();
    loadMeetings();
  }

  function showFilterState(reviewOnly, query) {
    byId('filter-toggle').classList.toggle('filter-active', reviewOnly);
    byId('search-status').classList.toggle('sr-only', !reviewOnly && !query);
    byId('total-count').textContent = '–';
  }

  function updateAttention() {
    const health = byId('ops-health');
    const failed = byId('ops-failed-jobs');
    const issues = [];
    if (health.classList.contains('warn')) issues.push(health.textContent);
    if (failed.classList.contains('warn')) issues.push('失敗 ' + failed.textContent);
    const pending = byId('ops-confirmation-count')?.textContent;
    if (pending === '!') issues.push('確認清單讀取失敗');
    else if (Number(pending)) issues.push('待確認 ' + pending);
    byId('ops-attention').textContent = issues.join(' · ');
  }
  new MutationObserver(updateAttention).observe(byId('ops-dashboard'), {
    childList: true, subtree: true, characterData: true,
  });

  function syncReader() {
    const full = !reader.hidden && (mobile.matches || app.classList.contains('reading-mode'));
    document.querySelector('.workspace').inert = full;
    document.querySelector('header').inert = full;
    document.documentElement.classList.toggle('reader-full', full);
  }
  mobile.addEventListener('change', syncReader);
  reader.addEventListener('toggle', e => {
    if (e.target.matches('.playback') && !e.target.open) byId('source-media-player')?.pause();
  }, true);

  function openReader() {
    byId('source-media-player')?.pause();
    reader.hidden = false;
    app.classList.add('viewing');
    syncReader();
    reader.scrollTop = 0;
    byId('back-to-meetings').focus({preventScroll: true});
    return ++requestId;
  }

  function closeReader() {
    if (reader.hidden) return;
    requestId++;
    const origin = document.querySelector('.card.active');
    origin?.classList.remove('active');
    currentId = currentMeetingData = null;
    setDetailBusy(false);
    byId('source-media-player')?.pause();
    byId('detail-content').replaceChildren();
    reader.hidden = true;
    app.classList.remove('viewing', 'reading-mode');
    syncReader();
    (origin?.querySelector('.card-header') || byId('search-input')).focus({preventScroll: true});
  }
  document.addEventListener('keydown', e => {
    if (reader.hidden || e.defaultPrevented || activeModalOverlay() || document.querySelector('dialog[open]')) return;
    if (e.key === 'Escape') closeReader();
    if (reader.contains(e.target)) trapModalFocus(e, reader);
  });
  document.addEventListener('click', e => {
    if (reader.hidden || !app.contains(e.target) || e.target.closest('#detail-panel, .card')) return;
    closeReader();
  }, true);

  function resetOptions(modal) {
    const formats = modal.querySelector('.formats');
    if (formats) formats.open = false;
    const options = modal.querySelector('details.options');
    const vocabulary = options.querySelector('input[type=text]');
    const label = options.querySelector('.option-state');
    const update = () => label.textContent = vocabulary.value.trim() ? '已填詞彙' : '';
    options.open = false;
    vocabulary.oninput = update;
    update();
  }
  return {openReader, closeReader, syncReader, isCurrent: id => id === requestId,
    showFilterState, clearFilters, openFilters, resetOptions};
})();
