/* global UzbekTranslit */
(function () {
  'use strict';

  var FREE_LIMIT_BYTES = 20 * 1024 * 1024;
  var UPLOAD_CHUNK_BYTES = 4 * 1024 * 1024;
  var AUTO_SPELL_CHAR_LIMIT = 50000;

  var SCRIPT_LABELS = {
    latin1995: 'Eski lotin',
    latin2026: 'Yangi lotin',
    cyrillic: 'Kirill'
  };

  var FORMAT_META = {
    docx: { title: 'Word (asl format)', desc: 'Tavsiya etiladi', badgeClass: 'is-docx' },
    pdf: { title: 'PDF', desc: 'Chop etish va yuborish uchun', badgeClass: 'is-pdf' },
    xlsx: { title: 'Excel (asl format)', desc: 'Jadval va formula saqlanadi', badgeClass: 'is-xlsx' },
    txt: { title: 'Oddiy matn', desc: 'Formatlashsiz, faqat matn', badgeClass: '' },
    json: { title: 'JSON', desc: 'Tuzilmaviy ma’lumot', badgeClass: '' },
    jsonl: { title: 'JSONL', desc: 'Qatorli JSON oqimi', badgeClass: '' },
    csv: { title: 'CSV', desc: 'Jadval matni', badgeClass: '' },
    tsv: { title: 'TSV', desc: 'Tab bilan ajratilgan', badgeClass: '' },
    html: { title: 'HTML', desc: 'Veb sahifa matni', badgeClass: '' },
    xml: { title: 'XML', desc: 'XML hujjat', badgeClass: '' },
    srt: { title: 'SRT', desc: 'Subtitr fayli', badgeClass: '' },
    vtt: { title: 'VTT', desc: 'Veb subtitr', badgeClass: '' },
    md: { title: 'Markdown', desc: 'Belgilangan matn', badgeClass: '' },
    log: { title: 'LOG', desc: 'Jurnal matni', badgeClass: '' }
  };

  var els = {
    sourceTabs: document.getElementById('sourceTabs'),
    targetTabs: document.getElementById('targetTabs'),
    mobileSourceTabs: document.getElementById('mobileSourceTabs'),
    mobileTargetTabs: document.getElementById('mobileTargetTabs'),
    autoDetectedHint: document.getElementById('autoDetectedHint'),
    mobileAutoHint: document.getElementById('mobileAutoHint'),
    swapBtn: document.getElementById('swapBtn'),
    mobileSwapBtn: document.getElementById('mobileSwapBtn'),
    inputText: document.getElementById('inputText'),
    inputBackdrop: document.getElementById('inputBackdrop'),
    outputText: document.getElementById('outputText'),
    outputBackdrop: document.getElementById('outputBackdrop'),
    clearInputBtn: document.getElementById('clearInputBtn'),
    inlineSpellBar: document.getElementById('inlineSpellBar'),
    inlineSpellCount: document.getElementById('inlineSpellCount'),
    inlineSpellChips: document.getElementById('inlineSpellChips'),
    inlineFixBtn: document.getElementById('inlineFixBtn'),
    wordSuggestPopover: document.getElementById('wordSuggestPopover'),
    inWords: document.getElementById('inWords'),
    inChars: document.getElementById('inChars'),
    inSentences: document.getElementById('inSentences'),
    inLimitCount: document.getElementById('inLimitCount'),
    outWords: document.getElementById('outWords'),
    outChars: document.getElementById('outChars'),
    outTime: document.getElementById('outTime'),
    pasteBtn: document.getElementById('pasteBtn'),
    copyBtn: document.getElementById('copyBtn'),
    copyBtnLabel: document.getElementById('copyBtnLabel'),
    downloadTextBtn: document.getElementById('downloadTextBtn'),
    mobileInputStats: document.getElementById('mobileInputStats'),
    mobileOutputStats: document.getElementById('mobileOutputStats'),
    mobileSpellSummaryBtn: document.getElementById('mobileSpellSummaryBtn'),
    mobilePasteBtn: document.getElementById('mobilePasteBtn'),
    mobileClearBtn: document.getElementById('mobileClearBtn'),
    mobileCopyBtn: document.getElementById('mobileCopyBtn'),
    mobileDownloadTxtBtn: document.getElementById('mobileDownloadTxtBtn'),
    langDropdownBtn: document.getElementById('langDropdownBtn'),
    currentLangLabel: document.getElementById('currentLangLabel'),
    langPopover: document.getElementById('langPopover'),
    userAccountBtn: document.getElementById('userAccountBtn'),
    userInitialLabel: document.getElementById('userInitialLabel'),
    userAccountPopover: document.getElementById('userAccountPopover'),
    themeToggle: document.getElementById('themeToggle'),
    themeIconMoon: document.getElementById('themeIconMoon'),
    themeIconSun: document.getElementById('themeIconSun'),
    mobileMenuBtn: document.getElementById('mobileMenuBtn'),
    mobileDrawer: document.getElementById('mobileDrawer'),
    mobileThemeBtn: document.getElementById('mobileThemeBtn'),
    mobileBillingBtn: document.getElementById('mobileBillingBtn'),
    spellPanel: document.getElementById('spellPanel'),
    spellScriptPill: document.getElementById('spellScriptPill'),
    spellSummaryText: document.getElementById('spellSummaryText'),
    spellFixAllBtn: document.getElementById('spellFixAllBtn'),
    spellRecheckBtn: document.getElementById('spellRecheckBtn'),
    spellCloseBtn: document.getElementById('spellCloseBtn'),
    spellEmptyState: document.getElementById('spellEmptyState'),
    spellIssuesList: document.getElementById('spellIssuesList'),
    // Files section
    filesCard: document.getElementById('filesCard'),
    mobileFileDropzone: document.getElementById('mobileFileDropzone'),
    mobileUploadBtn: document.getElementById('mobileUploadBtn'),
    fileInput: document.getElementById('fileInput'),
    fileBadgeBox: document.getElementById('fileBadgeBox'),
    fileEmptyIcon: document.getElementById('fileEmptyIcon'),
    fileBadgeExt: document.getElementById('fileBadgeExt'),
    fileDoneBadge: document.getElementById('fileDoneBadge'),
    fileSlotTitle: document.getElementById('fileSlotTitle'),
    fileSlotMeta: document.getElementById('fileSlotMeta'),
    removeFileBtn: document.getElementById('removeFileBtn'),
    fileTargetTabs: document.getElementById('fileTargetTabs'),
    splitDownloadBtn: document.getElementById('splitDownloadBtn'),
    fileDownloadMainBtn: document.getElementById('fileDownloadMainBtn'),
    fileFormatMenuBtn: document.getElementById('fileFormatMenuBtn'),
    splitFormatLabel: document.getElementById('splitFormatLabel'),
    formatMenu: document.getElementById('formatMenu'),
    formatMenuItems: document.getElementById('formatMenuItems'),
    copyFileTextBtn: document.getElementById('copyFileTextBtn'),
    fileDropzone: document.getElementById('fileDropzone'),
    dropzoneTitle: document.getElementById('dropzoneTitle'),
    dropzoneSubtitle: document.getElementById('dropzoneSubtitle'),
    dropzoneControls: document.getElementById('dropzoneControls'),
    chooseFileBtn: document.getElementById('chooseFileBtn'),
    filePreviewArea: document.getElementById('filePreviewArea'),
    previewSourceBadge: document.getElementById('previewSourceBadge'),
    previewTargetBadge: document.getElementById('previewTargetBadge'),
    previewSourcePage: document.getElementById('previewSourcePage'),
    previewOutputPage: document.getElementById('previewOutputPage'),
    syncScrollBtn: document.getElementById('syncScrollBtn'),
    fileProgressCard: document.getElementById('fileProgressCard'),
    fileProgressPct: document.getElementById('fileProgressPct'),
    fileProgressFill: document.getElementById('fileProgressFill'),
    stageUploaded: document.getElementById('stageUploaded'),
    stageDetected: document.getElementById('stageDetected'),
    stageConverting: document.getElementById('stageConverting'),
    stagePackaging: document.getElementById('stagePackaging'),
    stageSizeMeta: document.getElementById('stageSizeMeta'),
    stageScriptMeta: document.getElementById('stageScriptMeta'),
    stageUnitsMeta: document.getElementById('stageUnitsMeta'),
    stagePackMeta: document.getElementById('stagePackMeta'),
    fileEtaText: document.getElementById('fileEtaText'),
    cancelJobBtn: document.getElementById('cancelJobBtn'),
    fileErrorView: document.getElementById('fileErrorView'),
    fileErrorDetail: document.getElementById('fileErrorDetail'),
    errorChooseOtherBtn: document.getElementById('errorChooseOtherBtn'),
    errorHelpBtn: document.getElementById('errorHelpBtn'),
    errorReasonsBox: document.getElementById('errorReasonsBox'),
    downloadToast: document.getElementById('downloadToast'),
    toastMeta: document.getElementById('toastMeta'),
    toastNewFileBtn: document.getElementById('toastNewFileBtn'),
    toastCloseBtn: document.getElementById('toastCloseBtn'),
    filesBottomDefault: document.getElementById('filesBottomDefault'),
    bottomIdleRight: document.getElementById('bottomIdleRight'),
    bottomProcessingRight: document.getElementById('bottomProcessingRight'),
    bottomSupportLink: document.getElementById('bottomSupportLink'),
    trySampleFileBtn: document.getElementById('trySampleFileBtn'),
    filesBottomResult: document.getElementById('filesBottomResult'),
    prevPageBtn: document.getElementById('prevPageBtn'),
    nextPageBtn: document.getElementById('nextPageBtn'),
    pageIndicator: document.getElementById('pageIndicator'),
    zoomToggleBtn: document.getElementById('zoomToggleBtn'),
    zoomLabel: document.getElementById('zoomLabel'),
    resWordsCount: document.getElementById('resWordsCount'),
    resChangedCount: document.getElementById('resChangedCount'),
    resSpellPill: document.getElementById('resSpellPill'),
    resSpellLabel: document.getElementById('resSpellLabel'),
    // Auth & Modals
    googleLoginBtn: document.getElementById('googleLoginBtn'),
    userNameLabel: document.getElementById('userNameLabel'),
    userPlanPill: document.getElementById('userPlanPill'),
    openBillingBtn: document.getElementById('openBillingBtn'),
    logoutBtn: document.getElementById('logoutBtn'),
    infoModal: document.getElementById('infoModal'),
    infoModalTitle: document.getElementById('infoModalTitle'),
    infoModalBody: document.getElementById('infoModalBody'),
    closeInfoModalBtn: document.getElementById('closeInfoModalBtn'),
    billingModal: document.getElementById('billingModal'),
    closeBillingModalBtn: document.getElementById('closeBillingModalBtn'),
    cancelBillingBtn: document.getElementById('cancelBillingBtn'),
    billingPendingNotice: document.getElementById('billingPendingNotice'),
    modalAuthLoggedOut: document.getElementById('modalAuthLoggedOut'),
    modalAuthLoggedIn: document.getElementById('modalAuthLoggedIn'),
    modalGoogleLoginBtn: document.getElementById('modalGoogleLoginBtn'),
    modalUserName: document.getElementById('modalUserName'),
    modalUserEmail: document.getElementById('modalUserEmail'),
    modalUserPlanBadge: document.getElementById('modalUserPlanBadge'),
    checkoutResultBanner: document.getElementById('checkoutResultBanner'),
    checkoutAmountLabel: document.getElementById('checkoutAmountLabel'),
    checkoutBtn: document.getElementById('checkoutBtn')
  };

  var state = {
    text: {
      from: 'auto',
      to: 'cyrillic',
      detectedFrom: 'latin1995',
      apostrophe: 'ʼ',
      preserveUrls: true,
      fullOutput: '',
      srcDiffMask: null,
      jobCounter: 0,
      debounceTimer: null,
      spellTimer: null,
      spellReqId: 0,
      spellIssues: [],
      spellTotalWords: 0,
      spellDetectedScript: 'latin1995'
    },
    file: {
      viewState: 'idle', // idle | drag | processing | done | error
      jobId: null,
      runToken: 0,
      pollTimer: null,
      filename: '',
      ext: 'docx',
      inputBytes: 0,
      targetScript: 'latin2026',
      outputFormat: 'auto',
      detectedScript: 'latin1995',
      availableFormats: ['docx', 'pdf', 'txt'],
      sourcePages: [],
      outputPages: [],
      totalPages: 1,
      currentPage: 0,
      zoomIdx: 1, // 0: 75%, 1: 100%, 2: 125%
      syncScroll: true,
      downloadUrl: '',
      outputFilename: '',
      outputBytes: 0,
      previewText: '',
      words: 0,
      changedChars: 0,
      spellIssuesCount: 0,
      autoDownloadAfterReconvert: false
    },
    billing: {
      authenticated: false,
      user: null,
      selectedPlanId: 'pass_24h',
      selectedProvider: 'click',
      pendingFile: null
    }
  };

  var worker = null;
  if (typeof Worker !== 'undefined') {
    try { worker = new Worker('worker.js'); } catch (_e) { worker = null; }
  }

  function formatNumber(n) {
    return String(n || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
  }

  function formatBytesUz(bytes) {
    if (!bytes || bytes < 1024) return (bytes || 0) + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1).replace('.', ',') + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1).replace('.', ',') + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(2).replace('.', ',') + ' GB';
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function countSentences(text) {
    if (!text || !text.trim()) return 0;
    var parts = text.trim().split(/[.!?]+/).filter(function (s) { return s.trim().length > 0; });
    return Math.max(1, parts.length);
  }

  // ---- Script Tabs Sync ----
  function syncScriptTabsUI() {
    [els.sourceTabs, els.mobileSourceTabs].forEach(function (group) {
      if (!group) return;
      group.querySelectorAll('.seg-tab').forEach(function (btn) {
        var active = btn.getAttribute('data-script') === state.text.from;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-selected', active ? 'true' : 'false');
      });
    });
    [els.targetTabs, els.mobileTargetTabs].forEach(function (group) {
      if (!group) return;
      group.querySelectorAll('.seg-tab').forEach(function (btn) {
        var active = btn.getAttribute('data-script') === state.text.to;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-selected', active ? 'true' : 'false');
      });
    });
    var hintText = els.inputText.value.trim()
      ? '✓ ' + (SCRIPT_LABELS[state.text.detectedFrom] || 'Eski lotin')
      : 'Avto';
    els.autoDetectedHint.textContent = hintText;
    els.mobileAutoHint.textContent = hintText;
  }

  function setFromScript(script) {
    state.text.from = script;
    syncScriptTabsUI();
    runTextConversion();
    scheduleAutoSpellcheck(true);
  }

  function setToScript(script) {
    state.text.to = script;
    syncScriptTabsUI();
    runTextConversion();
  }

  [els.sourceTabs, els.mobileSourceTabs].forEach(function (group) {
    if (!group) return;
    group.addEventListener('click', function (ev) {
      var btn = ev.target.closest('.seg-tab');
      if (btn) setFromScript(btn.getAttribute('data-script'));
    });
  });

  [els.targetTabs, els.mobileTargetTabs].forEach(function (group) {
    if (!group) return;
    group.addEventListener('click', function (ev) {
      var btn = ev.target.closest('.seg-tab');
      if (btn) setToScript(btn.getAttribute('data-script'));
    });
  });

  function doSwap() {
    var effectiveFrom = state.text.from === 'auto'
      ? (state.text.detectedFrom || UzbekTranslit.detectScript(els.inputText.value))
      : state.text.from;
    var prevTo = state.text.to;
    state.text.from = prevTo;
    state.text.to = effectiveFrom;

    if (state.text.fullOutput) {
      els.inputText.value = state.text.fullOutput;
    }
    syncScriptTabsUI();
    runTextConversion();
    scheduleAutoSpellcheck(true);
  }

  els.swapBtn.addEventListener('click', doSwap);
  els.mobileSwapBtn.addEventListener('click', doSwap);

  // ---- Input & Output Backdrop Highlighting (Red Diff + Red Spell Underline / Blue Diff) ----
  function renderInputBackdrop() {
    var text = els.inputText.value;
    if (!text) {
      els.inputBackdrop.innerHTML = '';
      return;
    }
    var issues = state.text.spellIssues || [];
    var diffMask = state.text.srcDiffMask;
    var trail = text.endsWith('\n') ? '\u200b' : '';

    if (!issues.length && !diffMask) {
      els.inputBackdrop.textContent = text + trail;
      return;
    }

    var len = text.length;
    var spellMask = null;
    if (issues.length) {
      spellMask = new Int16Array(len);
      spellMask.fill(-1);
      for (var s = 0; s < issues.length; s++) {
        var it = issues[s];
        if (it.start >= 0 && it.end <= len && text.slice(it.start, it.end) === it.word) {
          for (var p = it.start; p < it.end; p++) spellMask[p] = s;
        }
      }
    }

    var hasDiff = diffMask && diffMask.length === len;
    var html = [];
    var i = 0;
    while (i < len) {
      var spIdx = spellMask ? spellMask[i] : -1;
      var df = hasDiff ? diffMask[i] : 0;
      var start = i;
      i++;
      while (
        i < len &&
        (spellMask ? spellMask[i] : -1) === spIdx &&
        (hasDiff ? diffMask[i] : 0) === df
      ) {
        i++;
      }
      var seg = escapeHtml(text.slice(start, i));
      if (spIdx >= 0 && df) {
        html.push('<span class="spell-err diff-src-char" data-spell-idx="' + spIdx + '">' + seg + '</span>');
      } else if (spIdx >= 0) {
        html.push('<span class="spell-err" data-spell-idx="' + spIdx + '">' + seg + '</span>');
      } else if (df) {
        html.push('<span class="diff-src-char">' + seg + '</span>');
      } else {
        html.push(seg);
      }
    }
    if (trail) html.push(trail);
    els.inputBackdrop.innerHTML = html.join('');
  }

  function computeWordDiffPair(srcW, outW) {
    if (srcW === outW) {
      return { srcChanged: null, outHtml: escapeHtml(outW) };
    }
    var n = srcW.length;
    var m = outW.length;
    if (n === 0 || m === 0 || n > 64 || m > 64) {
      var allChanged = new Uint8Array(n);
      allChanged.fill(1);
      return { srcChanged: allChanged, outHtml: '<span class="diff-char">' + escapeHtml(outW) + '</span>' };
    }
    var cols = m + 1;
    var dp = new Uint16Array((n + 1) * cols);
    var i, j;
    for (i = 1; i <= n; i++) {
      var sc = srcW.charCodeAt(i - 1);
      for (j = 1; j <= m; j++) {
        if (sc === outW.charCodeAt(j - 1)) {
          dp[i * cols + j] = dp[(i - 1) * cols + (j - 1)] + 1;
        } else {
          var up = dp[(i - 1) * cols + j];
          var left = dp[i * cols + (j - 1)];
          dp[i * cols + j] = up >= left ? up : left;
        }
      }
    }
    var keepSrc = new Uint8Array(n);
    var keepOut = new Uint8Array(m);
    i = n;
    j = m;
    while (i > 0 && j > 0) {
      if (srcW.charCodeAt(i - 1) === outW.charCodeAt(j - 1)) {
        keepSrc[i - 1] = 1;
        keepOut[j - 1] = 1;
        i--;
        j--;
      } else if (dp[(i - 1) * cols + j] >= dp[i * cols + (j - 1)]) {
        i--;
      } else {
        j--;
      }
    }
    var srcChanged = new Uint8Array(n);
    for (i = 0; i < n; i++) {
      if (!keepSrc[i]) srcChanged[i] = 1;
    }
    var out = [];
    var k = 0;
    while (k < m) {
      var isKeep = keepOut[k];
      var start = k;
      while (k < m && keepOut[k] === isKeep) k++;
      var seg = escapeHtml(outW.slice(start, k));
      out.push(isKeep ? seg : '<span class="diff-char">' + seg + '</span>');
    }
    return { srcChanged: srcChanged, outHtml: out.join('') };
  }

  function renderDiffHighlights(inText, outText, detectedFrom, toScript) {
    state.text.srcDiffMask = null;
    if (!outText) {
      els.outputBackdrop.innerHTML = '';
      renderInputBackdrop();
      return;
    }
    var trail = outText.endsWith('\n') ? '\u200b' : '';
    var isLatinToLatin =
      (detectedFrom === 'latin1995' || detectedFrom === 'latin2026') &&
      (toScript === 'latin1995' || toScript === 'latin2026');

    if (outText.length <= 35000 && isLatinToLatin && detectedFrom !== toScript) {
      var inTokens = inText.split(/(\s+)/);
      var outTokens = outText.split(/(\s+)/);
      if (inTokens.length === outTokens.length) {
        var mask = new Uint8Array(inText.length);
        var srcOffset = 0;
        var html = [];
        for (var i = 0; i < outTokens.length; i++) {
          var sw = inTokens[i];
          var ow = outTokens[i];
          if (ow) {
            if (/^\s+$/.test(ow)) {
              html.push(escapeHtml(ow));
            } else {
              var pair = computeWordDiffPair(sw, ow);
              html.push(pair.outHtml);
              if (pair.srcChanged) {
                for (var c = 0; c < pair.srcChanged.length && (srcOffset + c) < mask.length; c++) {
                  if (pair.srcChanged[c]) mask[srcOffset + c] = 1;
                }
              }
            }
          }
          srcOffset += sw.length;
        }
        state.text.srcDiffMask = mask;
        if (trail) html.push(trail);
        els.outputBackdrop.innerHTML = html.join('');
        renderInputBackdrop();
        return;
      }
    }

    if (outText.length <= 35000 && toScript === 'latin2026' && detectedFrom === 'cyrillic') {
      var cyrMask = new Uint8Array(inText.length);
      for (var ci = 0; ci < inText.length; ci++) {
        if ('ЎўҒғШшЧч'.indexOf(inText[ci]) !== -1) cyrMask[ci] = 1;
      }
      state.text.srcDiffMask = cyrMask;
      var parts = outText.split(/([ÖöĞğŞşÇç]+)/);
      var h = parts.map(function (part) {
        if (!part) return '';
        if (/^[ÖöĞğŞşÇç]+$/.test(part)) {
          return '<span class="diff-char">' + escapeHtml(part) + '</span>';
        }
        return escapeHtml(part);
      });
      if (trail) h.push(trail);
      els.outputBackdrop.innerHTML = h.join('');
      renderInputBackdrop();
      return;
    }

    els.outputBackdrop.textContent = outText + trail;
    renderInputBackdrop();
  }

  els.inputText.addEventListener('scroll', function () {
    els.inputBackdrop.scrollTop = els.inputText.scrollTop;
  });

  // ---- Text Conversion ----
  function runTextConversion() {
    var text = els.inputText.value;
    els.clearInputBtn.classList.toggle('hidden', text.length === 0);

    if (!text) {
      state.text.fullOutput = '';
      state.text.srcDiffMask = null;
      els.outputText.value = '';
      els.outputBackdrop.textContent = '';
      state.text.spellIssues = [];
      renderInputBackdrop();
      renderInlineSpellBar();
      els.inWords.textContent = '0';
      els.inChars.textContent = '0';
      els.inSentences.textContent = '0';
      els.inLimitCount.textContent = '0 / 10 000';
      els.outWords.textContent = '0';
      els.outChars.textContent = '0';
      els.outTime.textContent = '0 ms';
      els.mobileInputStats.textContent = '0 so‘z · 0 belgi';
      els.mobileOutputStats.textContent = '0 belgi · 0 ms';
      syncScriptTabsUI();
      return;
    }

    var jobId = ++state.text.jobCounter;
    var opts = {
      preserveUrls: state.text.preserveUrls,
      apostrophe: state.text.apostrophe
    };

    if (worker) {
      worker.postMessage({
        type: 'convertText',
        id: jobId,
        text: text,
        from: state.text.from,
        to: state.text.to,
        opts: opts
      });
    } else {
      var t0 = Date.now();
      var det = state.text.from === 'auto' ? UzbekTranslit.detectScript(text) : state.text.from;
      var out = det === state.text.to ? text : UzbekTranslit.convert(text, det, state.text.to, opts);
      var wordsIn = text.trim() ? text.trim().split(/\s+/).length : 0;
      var wordsOut = out.trim() ? out.trim().split(/\s+/).length : 0;
      handleTextDone({
        id: jobId,
        result: out,
        detectedFrom: det,
        elapsedMs: Math.max(1, Date.now() - t0),
        inputStats: { chars: text.length, words: wordsIn },
        outputStats: { chars: out.length, words: wordsOut }
      });
    }
  }

  function handleTextDone(msg) {
    if (msg.id !== state.text.jobCounter) return;
    state.text.detectedFrom = msg.detectedFrom;
    state.text.fullOutput = msg.result;
    els.outputText.value = msg.result;
    renderDiffHighlights(els.inputText.value, msg.result, msg.detectedFrom, state.text.to);
    syncScriptTabsUI();

    var inText = els.inputText.value;
    var sents = countSentences(inText);
    var inW = msg.inputStats.words;
    var inC = msg.inputStats.chars;
    var outW = msg.outputStats.words;
    var outC = msg.outputStats.chars;
    var ms = Math.max(1, msg.elapsedMs || 1);

    els.inWords.textContent = formatNumber(inW);
    els.inChars.textContent = formatNumber(inC);
    els.inSentences.textContent = formatNumber(sents);
    els.inLimitCount.textContent = inC <= 10000
      ? formatNumber(inC) + ' / 10 000'
      : formatNumber(inC) + ' belgi';

    els.outWords.textContent = formatNumber(outW);
    els.outChars.textContent = formatNumber(outC);
    els.outTime.textContent = ms + ' ms';

    els.mobileInputStats.textContent = formatNumber(inW) + ' so‘z · ' + formatNumber(inC) + ' belgi';
    els.mobileOutputStats.textContent = formatNumber(outC) + ' belgi · ' + ms + ' ms';
  }

  if (worker) {
    worker.onmessage = function (ev) {
      var msg = ev.data || {};
      if (msg.type === 'done') handleTextDone(msg);
    };
  }

  els.inputText.addEventListener('input', function () {
    closeWordSuggestPopover();
    state.text.spellIssues = [];
    state.text.srcDiffMask = null;
    renderInputBackdrop();
    clearTimeout(state.text.debounceTimer);
    var len = els.inputText.value.length;
    state.text.debounceTimer = setTimeout(runTextConversion, len > 50000 ? 120 : 12);
    scheduleAutoSpellcheck(false);
  });

  function closeWordSuggestPopover() {
    els.wordSuggestPopover.classList.add('hidden');
  }

  function openWordSuggestPopover(issue, issueIdx, fallbackX, fallbackY) {
    var pop = els.wordSuggestPopover;
    pop.innerHTML = '';

    var head = document.createElement('div');
    head.className = 'word-pop-head';
    var bad = document.createElement('span');
    bad.className = 'word-pop-bad';
    bad.textContent = issue.word;
    var closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'word-pop-close';
    closeBtn.setAttribute('aria-label', 'Yopish');
    closeBtn.innerHTML = '<svg class="icon-14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6 6 18"/><path d="m6 6 12 12"/></svg>';
    closeBtn.addEventListener('click', closeWordSuggestPopover);
    head.appendChild(bad);
    head.appendChild(closeBtn);
    pop.appendChild(head);

    var list = document.createElement('div');
    list.className = 'word-pop-list';
    var suggs = (issue.suggestions || []).slice(0, 5);
    if (suggs.length > 0) {
      suggs.forEach(function (sugg, idx) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'word-pop-item' + (idx === 0 ? ' is-primary' : '');
        var wordSpan = document.createElement('span');
        wordSpan.textContent = sugg;
        btn.appendChild(wordSpan);
        if (idx === 0) {
          var tag = document.createElement('span');
          tag.className = 'word-pop-tag';
          tag.textContent = 'Tavsiya';
          btn.appendChild(tag);
        }
        btn.addEventListener('click', function () {
          closeWordSuggestPopover();
          applyIssueFix(issue, sugg);
        });
        list.appendChild(btn);
      });
    } else {
      var empty = document.createElement('div');
      empty.className = 'word-pop-empty';
      empty.textContent = 'Lug‘atda mos tavsiya topilmadi';
      list.appendChild(empty);
    }
    pop.appendChild(list);

    pop.classList.remove('hidden');

    var spanEls = els.inputBackdrop.querySelectorAll('[data-spell-idx="' + issueIdx + '"]');
    var rect = null;
    if (spanEls.length) {
      var r0 = spanEls[0].getBoundingClientRect();
      var minL = r0.left, maxR = r0.right, minT = r0.top, maxB = r0.bottom;
      for (var ri = 1; ri < spanEls.length; ri++) {
        var rN = spanEls[ri].getBoundingClientRect();
        if (rN.left < minL) minL = rN.left;
        if (rN.right > maxR) maxR = rN.right;
        if (rN.top < minT) minT = rN.top;
        if (rN.bottom > maxB) maxB = rN.bottom;
      }
      rect = { left: minL, right: maxR, top: minT, bottom: maxB, width: maxR - minL };
    }
    var anchorX = rect ? (rect.left + rect.width / 2) : (fallbackX || window.innerWidth / 2);
    var anchorBottom = rect ? rect.bottom : (fallbackY || 200);
    var anchorTop = rect ? rect.top : (fallbackY || 200);

    var popW = pop.offsetWidth || 240;
    var popH = pop.offsetHeight || 160;
    var left = Math.max(12, Math.min(window.innerWidth - popW - 12, anchorX - popW / 2));
    var top = anchorBottom + 8;
    if (top + popH > window.innerHeight - 12 && anchorTop - popH - 8 > 12) {
      top = anchorTop - popH - 8;
    }
    pop.style.left = Math.round(left) + 'px';
    pop.style.top = Math.round(top) + 'px';
  }

  els.inputText.addEventListener('click', function (ev) {
    var issues = state.text.spellIssues || [];
    if (!issues.length || els.inputText.selectionStart !== els.inputText.selectionEnd) {
      closeWordSuggestPopover();
      return;
    }
    var pos = els.inputText.selectionStart;
    var val = els.inputText.value;
    for (var i = 0; i < issues.length; i++) {
      var it = issues[i];
      if (pos >= it.start && pos <= it.end && val.slice(it.start, it.end) === it.word) {
        openWordSuggestPopover(it, i, ev.clientX, ev.clientY);
        return;
      }
    }
    closeWordSuggestPopover();
  });

  document.addEventListener('keydown', function (ev) {
    if (ev.key === 'Escape') closeWordSuggestPopover();
  });

  window.addEventListener('scroll', closeWordSuggestPopover, { passive: true });

  // ---- Inline & Drawer Spellcheck ----
  function scheduleAutoSpellcheck(immediate) {
    clearTimeout(state.text.spellTimer);
    var text = els.inputText.value;
    if (!text.trim() || text.length > AUTO_SPELL_CHAR_LIMIT) {
      state.text.spellIssues = [];
      renderInputBackdrop();
      renderInlineSpellBar();
      return;
    }
    state.text.spellTimer = setTimeout(function () {
      fetchSpellcheck(text, state.text.from);
    }, immediate ? 80 : 600);
  }

  function fetchSpellcheck(text, scriptParam) {
    var reqId = ++state.text.spellReqId;
    var snapshot = text;
    fetch('api/spellcheck', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: snapshot, script: scriptParam })
    })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data || reqId !== state.text.spellReqId || els.inputText.value !== snapshot) return;
        state.text.spellIssues = data.issues || [];
        state.text.spellTotalWords = data.total_words || 0;
        state.text.spellDetectedScript = data.detected_script || 'latin1995';
        renderInputBackdrop();
        renderInlineSpellBar();
        if (!els.spellPanel.classList.contains('hidden')) {
          renderSpellDrawer();
        }
      })
      .catch(function () {});
  }

  function applyIssueFix(issue, replacement) {
    var cur = els.inputText.value;
    if (cur.slice(issue.start, issue.end) !== issue.word) {
      scheduleAutoSpellcheck(true);
      return;
    }
    els.inputText.value = cur.slice(0, issue.start) + replacement + cur.slice(issue.end);
    runTextConversion();
    scheduleAutoSpellcheck(true);
  }

  function renderInlineSpellBar() {
    var issues = state.text.spellIssues || [];
    if (!issues.length || !els.inputText.value.trim()) {
      els.inlineSpellBar.classList.add('hidden');
      els.mobileSpellSummaryBtn.classList.add('hidden');
      return;
    }

    els.inlineSpellBar.classList.remove('hidden');
    els.inlineSpellCount.textContent = issues.length + ' ta xato';
    els.mobileSpellSummaryBtn.classList.remove('hidden');
    els.mobileSpellSummaryBtn.textContent = issues.length + ' ta imlo xatosi';

    els.inlineSpellChips.innerHTML = '';
    var shown = issues.slice(0, 3);
    shown.forEach(function (issue) {
      var sugg = issue.suggestions && issue.suggestions[0];
      if (!sugg) return;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'spell-fix-chip';
      btn.title = 'Bir bosishda tuzatish';

      var del = document.createElement('del');
      del.textContent = issue.word;
      var arrow = document.createElement('span');
      arrow.className = 'chip-arrow';
      arrow.textContent = '→';
      var strong = document.createElement('strong');
      strong.textContent = sugg;

      btn.appendChild(del);
      btn.appendChild(arrow);
      btn.appendChild(strong);
      btn.addEventListener('click', function () {
        applyIssueFix(issue, sugg);
      });
      els.inlineSpellChips.appendChild(btn);
    });
  }

  function renderSpellDrawer() {
    var issues = state.text.spellIssues || [];
    els.spellPanel.classList.remove('hidden');
    els.spellScriptPill.textContent = SCRIPT_LABELS[state.text.spellDetectedScript] || 'Eski lotin';
    els.spellSummaryText.textContent = issues.length === 0
      ? formatNumber(state.text.spellTotalWords) + ' so‘z tekshirildi'
      : formatNumber(state.text.spellTotalWords) + ' so‘z · ' + issues.length + ' ta eslatma';

    var hasFixable = issues.some(function (i) { return i.suggestions && i.suggestions.length > 0; });
    els.spellFixAllBtn.classList.toggle('hidden', !hasFixable);
    els.spellEmptyState.classList.toggle('hidden', issues.length > 0);
    els.spellIssuesList.innerHTML = '';

    issues.forEach(function (issue) {
      var li = document.createElement('li');
      li.className = 'spell-issue-row';

      var left = document.createElement('div');
      left.className = 'spell-issue-left';
      var w = document.createElement('span');
      w.className = 'spell-issue-word' + (issue.type === 'alphabet_2026' ? ' is-2026' : '');
      w.textContent = issue.word;
      var ctx = document.createElement('span');
      ctx.className = 'spell-issue-ctx';
      ctx.textContent = issue.context || issue.word;
      left.appendChild(w);
      left.appendChild(ctx);

      var suggs = document.createElement('div');
      suggs.className = 'spell-issue-suggs';
      (issue.suggestions || []).slice(0, 4).forEach(function (s, idx) {
        var sb = document.createElement('button');
        sb.type = 'button';
        sb.className = 'sugg-pill-btn' + (idx === 0 ? ' primary' : '');
        sb.textContent = s;
        sb.addEventListener('click', function () { applyIssueFix(issue, s); });
        suggs.appendChild(sb);
      });

      li.appendChild(left);
      li.appendChild(suggs);
      els.spellIssuesList.appendChild(li);
    });
  }

  els.inlineFixBtn.addEventListener('click', function () {
    renderSpellDrawer();
    els.spellPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  });

  els.mobileSpellSummaryBtn.addEventListener('click', function () {
    renderSpellDrawer();
    els.spellPanel.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  });

  els.spellRecheckBtn.addEventListener('click', function () {
    if (els.inputText.value.trim()) {
      fetchSpellcheck(els.inputText.value, state.text.from);
    }
  });

  els.spellCloseBtn.addEventListener('click', function () {
    els.spellPanel.classList.add('hidden');
  });

  els.spellFixAllBtn.addEventListener('click', function () {
    var fixable = (state.text.spellIssues || []).filter(function (i) { return i.suggestions && i.suggestions.length; });
    if (!fixable.length) return;
    fixable.sort(function (a, b) { return b.start - a.start; });
    var text = els.inputText.value;
    fixable.forEach(function (it) {
      if (text.slice(it.start, it.end) === it.word) {
        text = text.slice(0, it.start) + it.suggestions[0] + text.slice(it.end);
      }
    });
    els.inputText.value = text;
    runTextConversion();
    scheduleAutoSpellcheck(true);
  });

  // ---- Input/Output Buttons (Clear, Paste, Copy, Download) ----
  function clearTextEditor() {
    els.inputText.value = '';
    runTextConversion();
    els.spellPanel.classList.add('hidden');
    els.inputText.focus();
  }

  els.clearInputBtn.addEventListener('click', clearTextEditor);
  els.mobileClearBtn.addEventListener('click', clearTextEditor);

  function pasteFromClipboard() {
    if (navigator.clipboard && navigator.clipboard.readText) {
      navigator.clipboard.readText().then(function (txt) {
        if (txt) {
          els.inputText.value = txt;
          runTextConversion();
          scheduleAutoSpellcheck(true);
        }
      }).catch(function () {
        els.inputText.focus();
      });
    } else {
      els.inputText.focus();
    }
  }

  els.pasteBtn.addEventListener('click', pasteFromClipboard);
  els.mobilePasteBtn.addEventListener('click', pasteFromClipboard);

  function copyOutputText() {
    var out = state.text.fullOutput;
    if (!out) return;
    var doneCopy = function () {
      var prev = els.copyBtnLabel.textContent;
      els.copyBtnLabel.textContent = 'Nusxalandi ✓';
      els.mobileCopyBtn.textContent = 'Nusxalandi ✓';
      setTimeout(function () {
        els.copyBtnLabel.textContent = prev;
        els.mobileCopyBtn.textContent = 'Nusxa olish';
      }, 1400);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(out).then(doneCopy).catch(function () {
        els.outputText.select();
        document.execCommand('copy');
        doneCopy();
      });
    } else {
      els.outputText.select();
      document.execCommand('copy');
      doneCopy();
    }
  }

  els.copyBtn.addEventListener('click', copyOutputText);
  els.mobileCopyBtn.addEventListener('click', copyOutputText);

  function downloadPlainText() {
    var out = state.text.fullOutput;
    if (!out) return;
    var blob = new Blob([out], { type: 'text/plain;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = 'matn-' + state.text.to + '.txt';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () {
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }, 400);
  }

  els.downloadTextBtn.addEventListener('click', downloadPlainText);
  els.mobileDownloadTxtBtn.addEventListener('click', downloadPlainText);

  // ---- UI Language Switcher (O‘zbekcha / Русский / English) & Theme ----
  var UI_I18N = {
    uz: {
      label: 'O‘zbekcha',
      navConverter: 'Matn o‘girish',
      navFiles: 'Fayllar',
      navAntiplag: 'Antiplag tekshirish',
      navAi: 'SI detektorga tekshirish',
      inputPlaceholder: 'Matn yozing yoki joylashtiring (Ctrl+V)...',
      outputPlaceholder: 'O‘girilgan matn natijasi shu yerda ko‘rinadi...',
      paste: 'Joylashtirish',
      copy: 'Nusxa olish',
      filesHeading: 'Fayllarni o‘girish',
      chooseFile: 'Kompyuterdan tanlash',
      dropTitle: 'Faylni shu yerga tashlang',
      dropSub: 'O‘girish avtomatik boshlanadi — tugmani bosish shart emas',
      download: 'Yuklab olish'
    },
    ru: {
      label: 'Русский',
      navConverter: 'Конвертация',
      navFiles: 'Файлы',
      navAntiplag: 'Проверка Antiplag',
      navAi: 'ИИ-детектор',
      inputPlaceholder: 'Введите или вставьте текст (Ctrl+V)...',
      outputPlaceholder: 'Результат конвертации появится здесь...',
      paste: 'Вставить',
      copy: 'Копировать',
      filesHeading: 'Конвертация файлов',
      chooseFile: 'Выбрать с компьютера',
      dropTitle: 'Перетащите файл сюда',
      dropSub: 'Конвертация начнётся автоматически — нажимать кнопку не нужно',
      download: 'Скачать'
    },
    en: {
      label: 'English',
      navConverter: 'Text converter',
      navFiles: 'Files',
      navAntiplag: 'Antiplag check',
      navAi: 'AI detector',
      inputPlaceholder: 'Type or paste text (Ctrl+V)...',
      outputPlaceholder: 'Converted text will appear here...',
      paste: 'Paste',
      copy: 'Copy',
      filesHeading: 'Convert files',
      chooseFile: 'Choose from computer',
      dropTitle: 'Drop your file here',
      dropSub: 'Conversion starts automatically — no need to press a button',
      download: 'Download'
    }
  };

  function applyUiLanguage(lang) {
    var t = UI_I18N[lang] || UI_I18N.uz;
    if (!UI_I18N[lang]) lang = 'uz';
    els.currentLangLabel.textContent = t.label;
    els.langPopover.querySelectorAll('.lang-option').forEach(function (btn) {
      var active = btn.getAttribute('data-ui-lang') === lang;
      btn.classList.toggle('active', active);
      var chk = btn.querySelector('.lang-check');
      if (chk) chk.classList.toggle('hidden', !active);
    });
    var navConv = document.querySelector('[data-nav="converter"]');
    var navFiles = document.querySelector('[data-nav="files"]');
    var extLinks = document.querySelectorAll('.header-nav .nav-external span');
    if (navConv) navConv.textContent = t.navConverter;
    if (navFiles) navFiles.textContent = t.navFiles;
    if (extLinks[0]) extLinks[0].textContent = t.navAntiplag;
    if (extLinks[1]) extLinks[1].textContent = t.navAi;
    els.inputText.placeholder = t.inputPlaceholder;
    els.outputText.placeholder = t.outputPlaceholder;
    var pasteSpan = els.pasteBtn.querySelector('span');
    if (pasteSpan) pasteSpan.textContent = t.paste;
    els.copyBtnLabel.textContent = t.copy;
    els.mobileCopyBtn.textContent = t.copy;
    var secH2 = document.querySelector('#filesSection .section-header h2');
    if (secH2) secH2.textContent = t.filesHeading;
    var chooseSpan = els.chooseFileBtn.querySelector('span');
    if (chooseSpan) chooseSpan.textContent = t.chooseFile;
    if (state.file.viewState === 'idle') {
      els.dropzoneTitle.textContent = t.dropTitle;
      els.dropzoneSubtitle.textContent = t.dropSub;
    }
    var dlSpan = els.fileDownloadMainBtn.querySelector('span');
    if (dlSpan) dlSpan.textContent = t.download;
    try { localStorage.setItem('matn_ui_lang', lang); } catch (_e) {}
  }

  var savedUiLang = 'uz';
  try { savedUiLang = localStorage.getItem('matn_ui_lang') || 'uz'; } catch (_e) {}
  applyUiLanguage(savedUiLang);

  els.langDropdownBtn.addEventListener('click', function (ev) {
    ev.stopPropagation();
    els.userAccountPopover.classList.add('hidden');
    var hidden = els.langPopover.classList.toggle('hidden');
    els.langDropdownBtn.setAttribute('aria-expanded', hidden ? 'false' : 'true');
  });

  els.langPopover.addEventListener('click', function (ev) {
    var btn = ev.target.closest('[data-ui-lang]');
    if (!btn) return;
    applyUiLanguage(btn.getAttribute('data-ui-lang'));
    els.langPopover.classList.add('hidden');
    els.langDropdownBtn.setAttribute('aria-expanded', 'false');
  });

  els.userAccountBtn.addEventListener('click', function (ev) {
    ev.stopPropagation();
    els.langPopover.classList.add('hidden');
    var hidden = els.userAccountPopover.classList.toggle('hidden');
    els.userAccountBtn.setAttribute('aria-expanded', hidden ? 'false' : 'true');
  });

  els.mobileMenuBtn.addEventListener('click', function () {
    els.mobileDrawer.classList.toggle('hidden');
  });

  document.addEventListener('click', function (ev) {
    if (!els.wordSuggestPopover.contains(ev.target) && ev.target !== els.inputText) {
      closeWordSuggestPopover();
    }
    if (!els.langPopover.contains(ev.target) && !els.langDropdownBtn.contains(ev.target)) {
      els.langPopover.classList.add('hidden');
      els.langDropdownBtn.setAttribute('aria-expanded', 'false');
    }
    if (!els.userAccountPopover.contains(ev.target) && !els.userAccountBtn.contains(ev.target)) {
      els.userAccountPopover.classList.add('hidden');
      els.userAccountBtn.setAttribute('aria-expanded', 'false');
    }
    if (!els.formatMenu.contains(ev.target) && !els.fileFormatMenuBtn.contains(ev.target)) {
      els.formatMenu.classList.add('hidden');
      els.fileFormatMenuBtn.classList.remove('open');
      els.fileFormatMenuBtn.setAttribute('aria-expanded', 'false');
    }
  });

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    els.themeIconSun.classList.toggle('hidden', theme !== 'dark');
    els.themeIconMoon.classList.toggle('hidden', theme === 'dark');
    try { localStorage.setItem('uz_alifbo_theme', theme); } catch (_e) {}
  }

  var savedTheme = 'light';
  try { if (localStorage.getItem('uz_alifbo_theme') === 'dark') savedTheme = 'dark'; } catch (_e) {}
  applyTheme(savedTheme);

  function toggleTheme() {
    var cur = document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
    applyTheme(cur === 'dark' ? 'light' : 'dark');
  }

  els.themeToggle.addEventListener('click', toggleTheme);
  els.mobileThemeBtn.addEventListener('click', function () {
    els.mobileDrawer.classList.add('hidden');
    toggleTheme();
  });

  // ---- Files Converter (Variant C+ States 1..7) ----
  var LATIN2026_CHANGED_RE = /[ÖöĞğŞşÇç]/g;

  function renderChangedParagraph(srcText, outText) {
    var p = document.createElement('p');
    if (outText.length < 75 && !/[.:]$/.test(outText)) {
      p.className = 'is-h2';
    }
    if (!srcText || srcText === outText) {
      p.textContent = outText;
      return p;
    }
    // Highlight converted Uzbek characters & tokens that differ from source
    if (state.file.targetScript === 'latin2026') {
      var parts = outText.split(/([ÖöĞğŞşÇç]+)/);
      parts.forEach(function (part) {
        if (!part) return;
        if (LATIN2026_CHANGED_RE.test(part)) {
          LATIN2026_CHANGED_RE.lastIndex = 0;
          var sp = document.createElement('span');
          sp.className = 'diff-hl';
          sp.textContent = part;
          p.appendChild(sp);
        } else {
          p.appendChild(document.createTextNode(part));
        }
      });
      return p;
    }
    // Word-level diff highlight for Latin1995 / Cyrillic
    var sWords = srcText.split(/(\s+)/);
    var oWords = outText.split(/(\s+)/);
    for (var i = 0; i < oWords.length; i++) {
      var ow = oWords[i];
      if (!ow) continue;
      if (/^\s+$/.test(ow) || sWords[i] === ow) {
        p.appendChild(document.createTextNode(ow));
      } else {
        var span = document.createElement('span');
        span.className = 'diff-hl';
        span.textContent = ow;
        p.appendChild(span);
      }
    }
    return p;
  }

  function renderPageList(container, paras, isOutput, srcParas) {
    container.innerHTML = '';
    if (!paras || !paras.length) {
      var sk = document.createElement('div');
      sk.className = 'skeleton-stack';
      sk.innerHTML =
        '<div class="sk-line title"></div>' +
        '<div class="sk-line sub"></div>' +
        '<div class="sk-line full"></div>' +
        '<div class="sk-line full"></div>' +
        '<div class="sk-line med"></div>' +
        '<div class="sk-line full"></div>' +
        '<div class="sk-line short"></div>' +
        '<div class="sk-line full"></div>' +
        '<div class="sk-line med"></div>';
      container.appendChild(sk);
      return;
    }

    paras.forEach(function (line, idx) {
      if (isOutput) {
        var srcLine = srcParas && srcParas[idx] ? srcParas[idx] : '';
        var p = renderChangedParagraph(srcLine, line);
        if (idx === 0 && line.length < 70) p.className = 'is-h1';
        container.appendChild(p);
      } else {
        var pSrc = document.createElement('p');
        if (idx === 0 && line.length < 70) pSrc.className = 'is-h1';
        else if (idx === 1 && line.length < 85) pSrc.className = 'is-h2';
        pSrc.textContent = line;
        container.appendChild(pSrc);
      }
    });
  }

  function renderCurrentPreviewPages() {
    var f = state.file;
    var pageIdx = Math.max(0, Math.min(f.currentPage, Math.max(0, f.sourcePages.length - 1)));
    var srcParas = f.sourcePages[pageIdx] || [];
    var outParas = f.viewState === 'done' ? (f.outputPages[pageIdx] || []) : [];

    renderPageList(els.previewSourcePage, srcParas, false, null);
    renderPageList(els.previewOutputPage, outParas, f.viewState === 'done', srcParas);

    els.previewSourceBadge.textContent = SCRIPT_LABELS[f.detectedScript] || 'Avtomatik';
    els.previewTargetBadge.textContent = SCRIPT_LABELS[f.targetScript] || 'Yangi lotin';

    var maxPreview = Math.max(1, f.sourcePages.length);
    var displayTotal = Math.max(maxPreview, f.totalPages || 1);
    els.pageIndicator.textContent = (pageIdx + 1) + ' / ' + displayTotal + ' bet';
    els.prevPageBtn.disabled = pageIdx <= 0;
    els.nextPageBtn.disabled = pageIdx >= maxPreview - 1;
  }

  function syncFileTargetTabs() {
    els.fileTargetTabs.querySelectorAll('.seg-tab').forEach(function (btn) {
      var active = btn.getAttribute('data-script') === state.file.targetScript;
      btn.classList.toggle('active', active);
    });
  }

  function renderFormatMenu() {
    var f = state.file;
    var activeFmt = (f.outputFormat === 'auto' ? f.ext : f.outputFormat) || 'docx';
    els.splitFormatLabel.textContent = activeFmt.toUpperCase();
    els.formatMenuItems.innerHTML = '';

    (f.availableFormats || ['docx', 'pdf', 'txt']).forEach(function (fmt) {
      var meta = FORMAT_META[fmt] || { title: fmt.toUpperCase(), desc: '', badgeClass: '' };
      var isSelected = fmt === activeFmt;
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'format-item-btn' + (isSelected ? ' active' : '');

      var badge = document.createElement('span');
      badge.className = 'format-item-badge ' + meta.badgeClass;
      badge.textContent = fmt.toUpperCase();

      var copy = document.createElement('div');
      copy.className = 'format-item-copy';
      var strong = document.createElement('strong');
      strong.textContent = meta.title;
      var span = document.createElement('span');
      span.textContent = isSelected && f.outputBytes
        ? meta.desc + ' · ' + formatBytesUz(f.outputBytes)
        : meta.desc;
      copy.appendChild(strong);
      copy.appendChild(span);

      btn.appendChild(badge);
      btn.appendChild(copy);

      if (isSelected) {
        var chk = document.createElement('span');
        chk.className = 'format-item-check';
        chk.innerHTML = '<svg class="icon-16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
        btn.appendChild(chk);
      }

      btn.addEventListener('click', function () {
        els.formatMenu.classList.add('hidden');
        els.fileFormatMenuBtn.classList.remove('open');
        if (fmt === activeFmt) {
          triggerCurrentFileDownload();
          return;
        }
        state.file.outputFormat = fmt;
        state.file.autoDownloadAfterReconvert = true;
        reconvertCurrentJob();
      });

      els.formatMenuItems.appendChild(btn);
    });
  }

  function setFileViewState(mode, opts) {
    opts = opts || {};
    state.file.viewState = mode;
    var f = state.file;

    // Mobile idle toggle
    var isIdleLike = mode === 'idle' || mode === 'drag';
    els.filesCard.classList.toggle('is-idle', isIdleLike);
    els.mobileFileDropzone.classList.toggle('hidden-mobile', !isIdleLike);

    // Dropzone / Preview / Error visibility
    els.fileDropzone.classList.toggle('hidden', !isIdleLike);
    els.fileDropzone.classList.toggle('drag-over', mode === 'drag');
    els.filePreviewArea.classList.toggle('hidden', !(mode === 'processing' || mode === 'done'));
    els.fileProgressCard.classList.toggle('hidden', mode !== 'processing');
    els.fileErrorView.classList.toggle('hidden', mode !== 'error');

    // Bottom bars
    els.filesBottomDefault.classList.toggle('hidden', mode === 'done');
    els.filesBottomResult.classList.toggle('hidden', mode !== 'done');
    els.bottomIdleRight.classList.toggle('hidden', !isIdleLike);
    els.bottomProcessingRight.classList.toggle('hidden', mode !== 'processing');
    els.bottomSupportLink.classList.toggle('hidden', mode !== 'error');

    // Toolbar file slot
    if (isIdleLike) {
      els.fileBadgeBox.className = 'file-badge-box is-empty';
      els.fileEmptyIcon.classList.remove('hidden');
      els.fileBadgeExt.classList.add('hidden');
      els.fileDoneBadge.classList.add('hidden');
      els.fileSlotTitle.textContent = 'Fayl tanlanmagan';
      els.fileSlotTitle.classList.add('is-muted');
      els.fileSlotMeta.textContent = 'Avval faylni yuklang';
      els.fileSlotMeta.className = 'file-slot-sub';
      els.removeFileBtn.classList.add('hidden');

      if (mode === 'drag') {
        els.dropzoneTitle.textContent = 'Qo‘yib yuboring';
        els.dropzoneSubtitle.textContent = 'Fayl qo‘yib yuborilgach darhol o‘giriladi';
        els.dropzoneControls.classList.add('hidden');
      } else {
        els.dropzoneTitle.textContent = 'Faylni shu yerga tashlang';
        els.dropzoneSubtitle.textContent = 'O‘girish avtomatik boshlanadi — tugmani bosish shart emas';
        els.dropzoneControls.classList.remove('hidden');
      }
    } else if (mode === 'processing') {
      els.fileBadgeBox.className = 'file-badge-box is-ready';
      els.fileEmptyIcon.classList.add('hidden');
      els.fileBadgeExt.classList.remove('hidden');
      els.fileBadgeExt.textContent = (f.ext || 'FILE').toUpperCase();
      els.fileDoneBadge.classList.add('hidden');
      els.fileSlotTitle.textContent = f.filename;
      els.fileSlotTitle.classList.remove('is-muted');
      els.fileSlotMeta.className = 'file-slot-sub is-loading';
      els.fileSlotMeta.textContent = 'O‘girilmoqda · ' + (opts.percent || 5) + '%';
      els.removeFileBtn.classList.remove('hidden');
    } else if (mode === 'done') {
      els.fileBadgeBox.className = 'file-badge-box is-ready';
      els.fileEmptyIcon.classList.add('hidden');
      els.fileBadgeExt.classList.remove('hidden');
      els.fileBadgeExt.textContent = (f.ext || 'FILE').toUpperCase();
      els.fileDoneBadge.classList.remove('hidden');
      els.fileSlotTitle.textContent = f.filename;
      els.fileSlotTitle.classList.remove('is-muted');
      els.fileSlotMeta.className = 'file-slot-sub';
      els.fileSlotMeta.textContent = formatBytesUz(f.inputBytes) + ' · ' + (SCRIPT_LABELS[f.detectedScript] || f.detectedScript) + ' aniqlandi';
      els.removeFileBtn.classList.remove('hidden');
    } else if (mode === 'error') {
      els.fileBadgeBox.className = 'file-badge-box is-error';
      els.fileEmptyIcon.classList.add('hidden');
      els.fileBadgeExt.classList.remove('hidden');
      els.fileBadgeExt.textContent = (f.ext || 'FILE').toUpperCase();
      els.fileDoneBadge.classList.add('hidden');
      els.fileSlotTitle.textContent = f.filename || 'Fayl';
      els.fileSlotTitle.classList.remove('is-muted');
      els.fileSlotMeta.className = 'file-slot-sub is-error';
      els.fileSlotMeta.textContent = 'Ochib bo‘lmadi';
      els.removeFileBtn.classList.remove('hidden');
      els.fileErrorDetail.textContent = opts.message || 'Faylni qayta ishlab bo‘lmadi.';
    }

    // Download split button state
    var canDownload = mode === 'done' && Boolean(f.downloadUrl);
    els.splitDownloadBtn.classList.toggle('is-disabled', !canDownload);
    els.fileDownloadMainBtn.disabled = !canDownload;
    els.fileFormatMenuBtn.disabled = !canDownload;

    renderFormatMenu();
    syncFileTargetTabs();
  }

  function resetFileState() {
    clearTimeout(state.file.pollTimer);
    if (state.file.jobId && state.file.viewState === 'processing') {
      fetch('api/jobs/' + encodeURIComponent(state.file.jobId) + '/cancel', { method: 'POST' }).catch(function () {});
    }
    state.file.runToken++;
    state.file.jobId = null;
    state.file.filename = '';
    state.file.ext = 'docx';
    state.file.inputBytes = 0;
    state.file.outputFormat = 'auto';
    state.file.sourcePages = [];
    state.file.outputPages = [];
    state.file.currentPage = 0;
    state.file.downloadUrl = '';
    state.file.outputFilename = '';
    state.file.autoDownloadAfterReconvert = false;
    els.fileInput.value = '';
    els.downloadToast.classList.add('hidden');
    els.formatMenu.classList.add('hidden');
    setFileViewState('idle');
  }

  function updateStageRow(el, status, metaEl, metaText) {
    el.classList.remove('done', 'active', 'pending');
    el.classList.add(status);
    if (metaEl && metaText !== undefined) {
      metaEl.textContent = metaText;
    }
  }

  function renderProcessingProgress(opts) {
    var pct = Math.max(1, Math.min(100, opts.percent || 5));
    els.fileProgressPct.textContent = pct + '%';
    els.fileProgressFill.style.width = pct + '%';
    els.fileSlotMeta.textContent = 'O‘girilmoqda · ' + pct + '%';

    var stage = opts.stage || 'uploaded';
    if (stage === 'uploading') {
      updateStageRow(els.stageUploaded, 'active', els.stageSizeMeta, formatBytesUz(opts.uploadedBytes || 0) + ' / ' + formatBytesUz(state.file.inputBytes));
      updateStageRow(els.stageDetected, 'pending', els.stageScriptMeta, 'Kutilmoqda');
      updateStageRow(els.stageConverting, 'pending', els.stageUnitsMeta, '-');
      updateStageRow(els.stagePackaging, 'pending', els.stagePackMeta, '');
    } else if (stage === 'uploaded') {
      updateStageRow(els.stageUploaded, 'done', els.stageSizeMeta, formatBytesUz(state.file.inputBytes));
      updateStageRow(els.stageDetected, 'active', els.stageScriptMeta, 'Aniqlanmoqda...');
      updateStageRow(els.stageConverting, 'pending', els.stageUnitsMeta, '-');
      updateStageRow(els.stagePackaging, 'pending', els.stagePackMeta, '');
    } else if (stage === 'detected') {
      updateStageRow(els.stageUploaded, 'done', els.stageSizeMeta, formatBytesUz(state.file.inputBytes));
      updateStageRow(els.stageDetected, 'done', els.stageScriptMeta, SCRIPT_LABELS[opts.detectedScript] || 'Aniqlangan');
      updateStageRow(els.stageConverting, 'active', els.stageUnitsMeta, pct + '%');
      updateStageRow(els.stagePackaging, 'pending', els.stagePackMeta, '');
    } else if (stage === 'converting') {
      updateStageRow(els.stageUploaded, 'done', els.stageSizeMeta, formatBytesUz(state.file.inputBytes));
      updateStageRow(els.stageDetected, 'done', els.stageScriptMeta, SCRIPT_LABELS[opts.detectedScript || state.file.detectedScript] || 'Aniqlangan');
      var unitsStr = opts.totalUnits && opts.totalUnits < 20000
        ? (opts.processedUnits + ' / ' + opts.totalUnits + ' bet')
        : (pct + '%');
      updateStageRow(els.stageConverting, 'active', els.stageUnitsMeta, unitsStr);
      updateStageRow(els.stagePackaging, 'pending', els.stagePackMeta, '');
    } else if (stage === 'packaging') {
      updateStageRow(els.stageUploaded, 'done', els.stageSizeMeta, formatBytesUz(state.file.inputBytes));
      updateStageRow(els.stageDetected, 'done', els.stageScriptMeta, SCRIPT_LABELS[opts.detectedScript || state.file.detectedScript] || 'Aniqlangan');
      updateStageRow(els.stageConverting, 'done', els.stageUnitsMeta, '100%');
      updateStageRow(els.stagePackaging, 'active', els.stagePackMeta, 'Yig‘ilmoqda');
    }

    if (opts.etaSeconds && opts.etaSeconds > 0) {
      els.fileEtaText.textContent = 'Taxminan ' + opts.etaSeconds + ' soniya qoldi';
    } else {
      els.fileEtaText.textContent = 'Hisoblanmoqda...';
    }
  }

  function pollFileJob(jobId, runToken) {
    if (runToken !== state.file.runToken) return;
    fetch('api/jobs/' + encodeURIComponent(jobId))
      .then(function (r) {
        if (!r.ok) throw new Error('Vazifa holatini olishda xatolik');
        return r.json();
      })
      .then(function (job) {
        if (runToken !== state.file.runToken) return;
        if (job.status === 'cancelled') return;

        if (job.detected_script) {
          state.file.detectedScript = job.detected_script;
        }
        if (job.source_pages && job.source_pages.length) {
          state.file.sourcePages = job.source_pages;
          state.file.totalPages = job.total_pages || job.source_pages.length;
          renderCurrentPreviewPages();
        }

        if (job.status === 'processing') {
          renderProcessingProgress({
            percent: job.percent || 10,
            stage: job.stage || 'converting',
            detectedScript: job.detected_script,
            processedUnits: job.processed_units,
            totalUnits: job.total_units,
            etaSeconds: job.eta_seconds
          });
          state.file.pollTimer = setTimeout(function () {
            pollFileJob(jobId, runToken);
          }, 420);
          return;
        }

        if (job.status === 'error') {
          setFileViewState('error', { message: job.error || 'Faylni qayta ishlab bo‘lmadi.' });
          return;
        }

        if (job.status === 'done') {
          state.file.downloadUrl = job.download_url;
          state.file.outputFilename = job.output_filename;
          state.file.outputBytes = job.output_bytes || 0;
          state.file.outputFormat = job.output_format || state.file.ext;
          state.file.availableFormats = job.available_formats || ['docx', 'pdf', 'txt'];
          state.file.sourcePages = job.source_pages || [];
          state.file.outputPages = job.output_pages || [];
          state.file.totalPages = job.total_pages || Math.max(1, state.file.sourcePages.length);
          state.file.currentPage = 0;
          state.file.previewText = job.preview_text || '';
          state.file.words = job.words || 0;
          state.file.changedChars = job.changed_chars || 0;
          state.file.spellIssuesCount = job.spell_issues_count || 0;

          els.resWordsCount.textContent = formatNumber(state.file.words);
          els.resChangedCount.textContent = formatNumber(state.file.changedChars);
          if (state.file.spellIssuesCount > 0) {
            els.resSpellPill.classList.add('has-issues');
            els.resSpellLabel.textContent = state.file.spellIssuesCount + ' ta imlo xatosi';
          } else {
            els.resSpellPill.classList.remove('has-issues');
            els.resSpellLabel.textContent = 'Imlo xatosi yo‘q';
          }

          setFileViewState('done');
          renderCurrentPreviewPages();

          if (state.file.autoDownloadAfterReconvert) {
            state.file.autoDownloadAfterReconvert = false;
            triggerCurrentFileDownload();
          }
        }
      })
      .catch(function (err) {
        if (runToken !== state.file.runToken) return;
        setFileViewState('error', { message: err.message || 'Server bilan aloqa uzildi.' });
      });
  }

  function startFileUpload(file) {
    if (!file) return;
    clearTimeout(state.file.pollTimer);
    var runToken = ++state.file.runToken;
    var name = file.name || 'hujjat.txt';
    var extMatch = name.match(/\.([^.]+)$/);
    var ext = extMatch ? extMatch[1].toLowerCase() : 'txt';

    state.file.jobId = null;
    state.file.filename = name;
    state.file.ext = ext;
    state.file.inputBytes = file.size;
    state.file.outputFormat = 'auto';
    state.file.sourcePages = [];
    state.file.outputPages = [];
    state.file.currentPage = 0;
    state.file.downloadUrl = '';
    els.downloadToast.classList.add('hidden');

    if (file.size > FREE_LIMIT_BYTES && !(state.billing.user && state.billing.user.is_pro)) {
      setFileViewState('error', {
        message: '«' + name + '» (' + formatBytesUz(file.size) + ') 20 MB bepul chegaradan katta. 2 GB gacha fayllar uchun Google bilan kirib tarif tanlang.'
      });
      openBillingModal('20 MB dan katta fayllar (2 GB gacha) uchun Google orqali kirib tarif tanlang.', file);
      return;
    }

    setFileViewState('processing', { percent: 2 });
    renderCurrentPreviewPages();
    renderProcessingProgress({ percent: 2, stage: 'uploading', uploadedBytes: 0 });

    fetch('api/upload/init', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename: name, total_size: file.size })
    })
      .then(function (r) {
        if (!r.ok) return r.json().then(function (e) { throw new Error(e.detail || 'Yuklash boshlanmadi'); });
        return r.json();
      })
      .then(function (initData) {
        var uploadId = initData.upload_id;
        var offset = 0;

        function nextChunk() {
          if (runToken !== state.file.runToken) return Promise.reject(new Error('Bekor qilindi'));
          if (offset >= file.size) return Promise.resolve(uploadId);

          var end = Math.min(file.size, offset + UPLOAD_CHUNK_BYTES);
          var slice = file.slice(offset, end);
          return fetch('api/upload/chunk?upload_id=' + encodeURIComponent(uploadId) + '&offset=' + offset, {
            method: 'POST',
            headers: { 'Content-Type': 'application/octet-stream' },
            body: slice
          }).then(function (r) {
            if (!r.ok) return r.json().then(function (e) { throw new Error(e.detail || 'Bo‘lak yuklanmadi'); });
            offset = end;
            var pct = file.size > 0 ? Math.min(20, Math.max(4, Math.floor((offset / file.size) * 20))) : 15;
            renderProcessingProgress({ percent: pct, stage: 'uploading', uploadedBytes: offset });
            return nextChunk();
          });
        }

        return nextChunk();
      })
      .then(function (uploadId) {
        if (runToken !== state.file.runToken) return null;
        renderProcessingProgress({ percent: 22, stage: 'uploaded' });
        return fetch('api/upload/complete', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            upload_id: uploadId,
            from_script: 'auto',
            to_script: state.file.targetScript,
            output_format: state.file.outputFormat,
            apostrophe: state.text.apostrophe,
            preserve_urls: state.text.preserveUrls
          })
        });
      })
      .then(function (r) {
        if (!r) return null;
        if (!r.ok) return r.json().then(function (e) { throw new Error(e.detail || 'O‘girish boshlanmadi'); });
        return r.json();
      })
      .then(function (data) {
        if (!data || runToken !== state.file.runToken) return;
        state.file.jobId = data.job_id;
        pollFileJob(data.job_id, runToken);
      })
      .catch(function (err) {
        if (runToken !== state.file.runToken) return;
        var msg = err.message || String(err);
        if (msg === 'Bekor qilindi') return;
        setFileViewState('error', { message: msg });
        if (msg.indexOf('Google') !== -1 || msg.indexOf('tarif') !== -1) {
          openBillingModal(msg, file);
        }
      });
  }

  function reconvertCurrentJob() {
    var jobId = state.file.jobId;
    if (!jobId) return;
    clearTimeout(state.file.pollTimer);
    var runToken = ++state.file.runToken;
    setFileViewState('processing', { percent: 10 });
    renderCurrentPreviewPages();
    renderProcessingProgress({ percent: 10, stage: 'uploaded' });

    fetch('api/jobs/' + encodeURIComponent(jobId) + '/reconvert', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        to_script: state.file.targetScript,
        output_format: state.file.outputFormat,
        apostrophe: state.text.apostrophe,
        preserve_urls: state.text.preserveUrls
      })
    })
      .then(function (r) {
        if (!r.ok) return r.json().then(function (e) { throw new Error(e.detail || 'Qayta o‘girishda xatolik'); });
        return r.json();
      })
      .then(function (data) {
        if (runToken !== state.file.runToken) return;
        state.file.jobId = data.job_id;
        pollFileJob(data.job_id, runToken);
      })
      .catch(function (err) {
        if (runToken !== state.file.runToken) return;
        setFileViewState('error', { message: err.message || 'Qayta o‘girib bo‘lmadi.' });
      });
  }

  function triggerCurrentFileDownload() {
    if (!state.file.downloadUrl) return;
    var a = document.createElement('a');
    a.href = state.file.downloadUrl;
    a.download = state.file.outputFilename || 'natija';
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { document.body.removeChild(a); }, 400);

    els.toastMeta.textContent = (state.file.outputFilename || 'natija') + ' · ' + formatBytesUz(state.file.outputBytes);
    els.downloadToast.classList.remove('hidden');
  }

  // File Events
  els.chooseFileBtn.addEventListener('click', function (ev) {
    ev.stopPropagation();
    els.fileInput.click();
  });

  els.fileDropzone.addEventListener('click', function () {
    els.fileInput.click();
  });

  els.mobileFileDropzone.addEventListener('click', function () {
    els.fileInput.click();
  });

  els.mobileUploadBtn.addEventListener('click', function (ev) {
    ev.stopPropagation();
    els.fileInput.click();
  });

  els.errorChooseOtherBtn.addEventListener('click', function () {
    els.fileInput.click();
  });

  els.fileInput.addEventListener('change', function (ev) {
    if (ev.target.files && ev.target.files[0]) {
      startFileUpload(ev.target.files[0]);
    }
  });

  els.removeFileBtn.addEventListener('click', resetFileState);
  els.cancelJobBtn.addEventListener('click', resetFileState);
  els.toastNewFileBtn.addEventListener('click', function () {
    resetFileState();
    els.fileInput.click();
  });
  els.toastCloseBtn.addEventListener('click', function () {
    els.downloadToast.classList.add('hidden');
  });

  els.fileTargetTabs.addEventListener('click', function (ev) {
    var btn = ev.target.closest('.seg-tab');
    if (!btn) return;
    var nextScript = btn.getAttribute('data-script');
    if (nextScript === state.file.targetScript) return;
    state.file.targetScript = nextScript;
    syncFileTargetTabs();
    if (state.file.jobId && state.file.viewState === 'done') {
      reconvertCurrentJob();
    }
  });

  els.fileDownloadMainBtn.addEventListener('click', triggerCurrentFileDownload);

  els.fileFormatMenuBtn.addEventListener('click', function (ev) {
    ev.stopPropagation();
    var hidden = els.formatMenu.classList.toggle('hidden');
    els.fileFormatMenuBtn.classList.toggle('open', !hidden);
    els.fileFormatMenuBtn.setAttribute('aria-expanded', hidden ? 'false' : 'true');
  });

  els.copyFileTextBtn.addEventListener('click', function () {
    els.formatMenu.classList.add('hidden');
    if (!state.file.previewText) return;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(state.file.previewText);
      els.toastMeta.textContent = 'Matn buferga nusxalandi';
      els.downloadToast.classList.remove('hidden');
    }
  });

  // Pagination & Zoom & Sync Scroll
  els.prevPageBtn.addEventListener('click', function () {
    if (state.file.currentPage > 0) {
      state.file.currentPage--;
      renderCurrentPreviewPages();
    }
  });

  els.nextPageBtn.addEventListener('click', function () {
    if (state.file.currentPage < state.file.sourcePages.length - 1) {
      state.file.currentPage++;
      renderCurrentPreviewPages();
    }
  });

  var ZOOM_LEVELS = [
    { label: '75%', cls: 'zoom-75' },
    { label: '100%', cls: '' },
    { label: '125%', cls: 'zoom-125' }
  ];

  els.zoomToggleBtn.addEventListener('click', function () {
    state.file.zoomIdx = (state.file.zoomIdx + 1) % ZOOM_LEVELS.length;
    var z = ZOOM_LEVELS[state.file.zoomIdx];
    els.zoomLabel.textContent = z.label;
    els.previewSourcePage.className = 'a4-page ' + z.cls;
    els.previewOutputPage.className = 'a4-page ' + z.cls;
  });

  els.syncScrollBtn.addEventListener('click', function () {
    state.file.syncScroll = !state.file.syncScroll;
    els.syncScrollBtn.classList.toggle('active', state.file.syncScroll);
  });

  var syncingScroll = false;
  els.previewSourcePage.addEventListener('scroll', function () {
    if (!state.file.syncScroll || syncingScroll) return;
    syncingScroll = true;
    els.previewOutputPage.scrollTop = els.previewSourcePage.scrollTop;
    syncingScroll = false;
  });

  els.previewOutputPage.addEventListener('scroll', function () {
    if (!state.file.syncScroll || syncingScroll) return;
    syncingScroll = true;
    els.previewSourcePage.scrollTop = els.previewOutputPage.scrollTop;
    syncingScroll = false;
  });

  // Sample file button
  els.trySampleFileBtn.addEventListener('click', function () {
    clearTimeout(state.file.pollTimer);
    var runToken = ++state.file.runToken;
    state.file.filename = 'namuna_hujjat.docx';
    state.file.ext = 'docx';
    state.file.inputBytes = 38400;
    state.file.outputFormat = 'docx';
    setFileViewState('processing', { percent: 15 });
    renderCurrentPreviewPages();
    renderProcessingProgress({ percent: 15, stage: 'uploaded' });

    fetch('api/sample/start', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        to_script: state.file.targetScript,
        output_format: 'docx',
        apostrophe: state.text.apostrophe,
        preserve_urls: state.text.preserveUrls
      })
    })
      .then(function (r) {
        if (!r.ok) return r.json().then(function (e) { throw new Error(e.detail || 'Namuna ochilmadi'); });
        return r.json();
      })
      .then(function (data) {
        if (runToken !== state.file.runToken) return;
        state.file.jobId = data.job_id;
        state.file.inputBytes = data.input_bytes || 38400;
        pollFileJob(data.job_id, runToken);
      })
      .catch(function (err) {
        if (runToken !== state.file.runToken) return;
        setFileViewState('error', { message: err.message || 'Namuna faylni ochib bo‘lmadi.' });
      });
  });

  // Drag & drop on files card
  ['dragenter', 'dragover'].forEach(function (evtName) {
    els.filesCard.addEventListener(evtName, function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      if (state.file.viewState === 'idle') {
        setFileViewState('drag');
      }
    });
  });

  ['dragleave', 'drop'].forEach(function (evtName) {
    els.filesCard.addEventListener(evtName, function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      if (evtName === 'dragleave' && !els.filesCard.contains(ev.relatedTarget)) {
        if (state.file.viewState === 'drag') setFileViewState('idle');
      }
    });
  });

  els.filesCard.addEventListener('drop', function (ev) {
    var dt = ev.dataTransfer;
    if (dt && dt.files && dt.files[0]) {
      startFileUpload(dt.files[0]);
    } else if (state.file.viewState === 'drag') {
      setFileViewState('idle');
    }
  });

  // Paste file with Ctrl+V anywhere outside textarea
  document.addEventListener('paste', function (ev) {
    if (document.activeElement === els.inputText) return;
    var items = ev.clipboardData && ev.clipboardData.files;
    if (items && items.length > 0) {
      ev.preventDefault();
      document.getElementById('filesSection').scrollIntoView({ behavior: 'smooth' });
      startFileUpload(items[0]);
    }
  });

  // ---- Info Modals (About / Guide / API / Contact / Help) ----
  var INFO_CONTENT = {
    about: {
      title: 'Loyiha haqida',
      html: '<p><strong>matn.antiplag.uz</strong> — o‘zbek tili uchun tezkor alifbo konvertori va imlo tekshiruvi platformasi.</p>' +
        '<p>Eski lotin (1995: O‘, G‘, Sh, Ch), Yangi lotin (Ö, Ğ, Ş, Ç) va Kirill (Ў, Ғ, Ш, Ч) alifbolari o‘rtasida kontekstual qoidalar asosida aniq o‘giradi.</p>'
    },
    guide: {
      title: 'Qo‘llanma va muammolarni hal qilish',
      html: '<p><strong>Matn o‘girish:</strong> Chap oynaga matn kiriting — alifbo avtomatik aniqlanadi va imlo xatolari qizil chiziq bilan belgilanadi.</p>' +
        '<p><strong>Fayllar:</strong> DOCX, PDF, XLSX, TXT, CSV, JSON, SRT fayllarini tashlang (20 MB gacha bepul, 2 GB gacha Pro tarifda). Eski .doc/.xls fayllarni avval .docx/.xlsx ga saqlang; parolli PDF lardan parolni olib tashlang.</p>'
    },
    api: {
      title: 'Dasturchilar uchun API',
      html: '<p>Matnni dasturiy tarzda o‘girish va imlo tekshirish uchun ochiq JSON API:</p>' +
        '<pre>POST https://matn.antiplag.uz/api/translit\nContent-Type: application/json\n\n{\n  "text": "O‘zbekiston Respublikasi",\n  "from_script": "auto",\n  "to_script": "latin2026"\n}</pre>' +
        '<pre>POST https://matn.antiplag.uz/api/spellcheck\nContent-Type: application/json\n\n{\n  "text": "Normatv hujjat",\n  "script": "auto"\n}</pre>'
    },
    contact: {
      title: 'Aloqa va yordam',
      html: '<p>Takliflar, xatoliklar yoki hamkorlik bo‘yicha:</p>' +
        '<p>Sayt: <strong>matn.antiplag.uz</strong><br>Asosiy platforma: <strong>antiplag.uz</strong></p>'
    }
  };

  function openInfoModal(tab) {
    var c = INFO_CONTENT[tab] || INFO_CONTENT.guide;
    els.infoModalTitle.textContent = c.title;
    els.infoModalBody.innerHTML = c.html;
    els.infoModal.classList.remove('hidden');
  }

  document.querySelectorAll('.footer-link-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      openInfoModal(btn.getAttribute('data-info-tab'));
    });
  });

  els.errorHelpBtn.addEventListener('click', function () { openInfoModal('guide'); });
  els.bottomSupportLink.addEventListener('click', function () { openInfoModal('contact'); });
  els.closeInfoModalBtn.addEventListener('click', function () { els.infoModal.classList.add('hidden'); });
  els.infoModal.addEventListener('click', function (ev) {
    if (ev.target === els.infoModal) els.infoModal.classList.add('hidden');
  });

  // ---- Auth & Billing Modal ----
  var PLAN_PRICES = { pass_24h: '15 000 so‘m', pro_monthly: '49 000 so‘m' };
  var PROVIDER_NAMES = { click: 'Click', payme: 'Payme', uzcard: 'Uzcard / Humo' };

  function updateCheckoutLabel() {
    els.checkoutAmountLabel.textContent =
      'Tanlangan: ' + (PLAN_PRICES[state.billing.selectedPlanId] || '15 000 so‘m') +
      ' (' + (PROVIDER_NAMES[state.billing.selectedProvider] || 'Click') + ')';
  }

  function renderAuthState() {
    var b = state.billing;
    if (b.authenticated && b.user) {
      els.googleLoginBtn.classList.add('hidden');
      els.userAccountBtn.classList.remove('hidden');
      els.userInitialLabel.textContent = (b.user.name || 'U').trim().charAt(0).toUpperCase() || 'U';
      els.userNameLabel.textContent = b.user.name;
      els.userPlanPill.textContent = b.user.is_pro ? 'Pro 2 GB' : 'Tekin';

      els.modalAuthLoggedOut.classList.add('hidden');
      els.modalAuthLoggedIn.classList.remove('hidden');
      els.modalUserName.textContent = b.user.name;
      els.modalUserEmail.textContent = b.user.email;
      els.modalUserPlanBadge.textContent = b.user.is_pro ? 'Pro faol (2 GB)' : 'Tekin (20 MB)';
    } else {
      els.googleLoginBtn.classList.remove('hidden');
      els.userAccountBtn.classList.add('hidden');
      els.userAccountPopover.classList.add('hidden');
      els.modalAuthLoggedOut.classList.remove('hidden');
      els.modalAuthLoggedIn.classList.add('hidden');
    }
    updateCheckoutLabel();
  }

  function refreshAuthMe() {
    fetch('api/auth/me')
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) {
        if (!data) return;
        state.billing.authenticated = Boolean(data.authenticated);
        state.billing.user = data.user || null;
        renderAuthState();
      })
      .catch(function () {});
  }

  function openBillingModal(notice, pendingFile) {
    state.billing.pendingFile = pendingFile || null;
    if (notice) {
      els.billingPendingNotice.textContent = notice;
      els.billingPendingNotice.classList.remove('hidden');
    } else {
      els.billingPendingNotice.classList.add('hidden');
    }
    els.checkoutResultBanner.classList.add('hidden');
    renderAuthState();
    els.billingModal.classList.remove('hidden');
  }

  els.openBillingBtn.addEventListener('click', function () {
    els.userAccountPopover.classList.add('hidden');
    openBillingModal('');
  });

  els.mobileBillingBtn.addEventListener('click', function () {
    els.mobileDrawer.classList.add('hidden');
    openBillingModal('');
  });

  els.closeBillingModalBtn.addEventListener('click', function () { els.billingModal.classList.add('hidden'); });
  els.cancelBillingBtn.addEventListener('click', function () { els.billingModal.classList.add('hidden'); });
  els.billingModal.addEventListener('click', function (ev) {
    if (ev.target === els.billingModal) els.billingModal.classList.add('hidden');
  });

  els.googleLoginBtn.addEventListener('click', function () { window.location.href = 'api/auth/google/login'; });
  els.modalGoogleLoginBtn.addEventListener('click', function () { window.location.href = 'api/auth/google/login'; });
  els.logoutBtn.addEventListener('click', function () {
    fetch('api/auth/logout', { method: 'POST' }).then(function () {
      state.billing.authenticated = false;
      state.billing.user = null;
      renderAuthState();
    });
  });

  document.querySelectorAll('.plan-card').forEach(function (card) {
    card.addEventListener('click', function () {
      document.querySelectorAll('.plan-card').forEach(function (c) { c.classList.remove('active'); });
      card.classList.add('active');
      state.billing.selectedPlanId = card.getAttribute('data-plan-id');
      updateCheckoutLabel();
    });
  });

  document.querySelectorAll('.provider-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      document.querySelectorAll('.provider-btn').forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      state.billing.selectedProvider = btn.getAttribute('data-provider');
      updateCheckoutLabel();
    });
  });

  els.checkoutBtn.addEventListener('click', function () {
    if (!state.billing.authenticated) {
      els.checkoutResultBanner.textContent = 'To‘lov qilish uchun avval Google orqali tizimga kiring.';
      els.checkoutResultBanner.classList.remove('hidden');
      return;
    }
    fetch('api/billing/checkout', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        plan_id: state.billing.selectedPlanId,
        provider: state.billing.selectedProvider
      })
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (data.checkout_url) {
          window.location.href = data.checkout_url;
          return;
        }
        els.checkoutResultBanner.textContent = data.message || data.detail || 'Buyurtma yaratildi.';
        els.checkoutResultBanner.classList.remove('hidden');
      })
      .catch(function (err) {
        els.checkoutResultBanner.textContent = err.message || 'To‘lovda xatolik.';
        els.checkoutResultBanner.classList.remove('hidden');
      });
  });

  // Nav active highlight on scroll
  document.querySelectorAll('.header-nav a.nav-item').forEach(function (link) {
    link.addEventListener('click', function () {
      document.querySelectorAll('.header-nav .nav-item').forEach(function (n) { n.classList.remove('active'); });
      link.classList.add('active');
    });
  });

  // Init
  syncScriptTabsUI();
  setFileViewState('idle');
  refreshAuthMe();
})();
