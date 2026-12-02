/* global importScripts, UzbekTranslit */
importScripts('translit.js');

var CHUNK_SIZE = 200000; // ~200 KB per chunk for smooth progress updates

function splitAtBoundary(text, start, targetEnd) {
  if (targetEnd >= text.length) return text.length;
  // Prefer newline boundary, then whitespace, within 4096 chars backwards
  var minBound = Math.max(start + 1, targetEnd - 4096);
  var nl = text.lastIndexOf('\n', targetEnd);
  if (nl >= minBound) return nl + 1;
  var sp = text.lastIndexOf(' ', targetEnd);
  if (sp >= minBound) return sp + 1;
  return targetEnd;
}

function decodeXmlEntities(str) {
  return str
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&amp;/g, '&');
}

function encodeXmlEntities(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function countStats(text) {
  var chars = text.length;
  var lines = chars === 0 ? 0 : 1;
  var words = 0;
  var inWord = false;
  // Fast linear scan (no giant regex arrays in memory)
  for (var i = 0; i < chars; i++) {
    var code = text.charCodeAt(i);
    if (code === 10) lines++;
    var isSpace = code === 32 || code === 10 || code === 13 || code === 9;
    if (isSpace) {
      inWord = false;
    } else if (!inWord) {
      inWord = true;
      words++;
    }
  }
  return { chars: chars, words: words, lines: lines };
}

function convertLargeText(id, text, from, to, opts) {
  var t0 = Date.now();
  var detectedFrom = (!from || from === 'auto') ? UzbekTranslit.detectScript(text) : from;

  if (!text) {
    self.postMessage({
      type: 'done',
      id: id,
      result: '',
      detectedFrom: detectedFrom,
      elapsedMs: 0,
      inputStats: { chars: 0, words: 0, lines: 0 },
      outputStats: { chars: 0, words: 0, lines: 0 }
    });
    return;
  }

  var len = text.length;
  var inputStats = countStats(text);

  if (len <= CHUNK_SIZE) {
    var singleResult = (to === 'keep' || to === detectedFrom) ? text : UzbekTranslit.convert(text, detectedFrom, to, opts);
    self.postMessage({
      type: 'done',
      id: id,
      result: singleResult,
      detectedFrom: detectedFrom,
      elapsedMs: Date.now() - t0,
      inputStats: inputStats,
      outputStats: countStats(singleResult)
    });
    return;
  }

  var parts = [];
  var pos = 0;
  var lastReported = -1;

  while (pos < len) {
    var end = splitAtBoundary(text, pos, pos + CHUNK_SIZE);
    var chunk = text.slice(pos, end);
    parts.push((to === 'keep' || to === detectedFrom) ? chunk : UzbekTranslit.convert(chunk, detectedFrom, to, opts));
    pos = end;

    var percent = Math.min(99, Math.floor((pos / len) * 100));
    if (percent > lastReported) {
      lastReported = percent;
      self.postMessage({ type: 'progress', id: id, percent: percent });
    }
  }

  var fullResult = parts.join('');
  self.postMessage({
    type: 'done',
    id: id,
    result: fullResult,
    detectedFrom: detectedFrom,
    elapsedMs: Date.now() - t0,
    inputStats: inputStats,
    outputStats: countStats(fullResult)
  });
}

function convertDocxXmlList(id, entries, from, to, opts) {
  var t0 = Date.now();
  // Detect script across concatenated text nodes of first XML
  var probeText = '';
  for (var e = 0; e < entries.length && probeText.length < 10000; e++) {
    var m;
    var probeRe = /<w:t(?:\s+[^>]*)?>([\s\S]*?)<\/w:t>/g;
    while ((m = probeRe.exec(entries[e].xml)) !== null && probeText.length < 10000) {
      probeText += decodeXmlEntities(m[1]) + ' ';
    }
  }
  var detectedFrom = (!from || from === 'auto') ? UzbekTranslit.detectScript(probeText) : from;

  var convertedEntries = [];
  var previewParts = [];
  var previewLen = 0;
  var totalChars = 0;

  for (var i = 0; i < entries.length; i++) {
    var xml = entries[i].xml;
    var updatedXml = xml.replace(/(<(?:w|a):t(?:\s+[^>]*)?>)([\s\S]*?)(<\/(?:w|a):t>)/g, function (_all, openTag, inner, closeTag) {
      if (!inner) return _all;
      var decoded = decodeXmlEntities(inner);
      totalChars += decoded.length;
      var converted = (to === 'keep' || to === detectedFrom) ? decoded : UzbekTranslit.convert(decoded, detectedFrom, to, opts);
      if (previewLen < 30000) {
        previewParts.push(converted);
        previewLen += converted.length;
      }
      return openTag + encodeXmlEntities(converted) + closeTag;
    });

    convertedEntries.push({ name: entries[i].name, xml: updatedXml });
    self.postMessage({
      type: 'progress',
      id: id,
      percent: Math.min(99, Math.floor(((i + 1) / entries.length) * 100))
    });
  }

  self.postMessage({
    type: 'docxDone',
    id: id,
    entries: convertedEntries,
    previewText: previewParts.join(''),
    detectedFrom: detectedFrom,
    totalChars: totalChars,
    elapsedMs: Date.now() - t0
  });
}

self.onmessage = function (ev) {
  var msg = ev.data || {};
  try {
    if (msg.type === 'convertText') {
      convertLargeText(msg.id, msg.text, msg.from, msg.to, msg.opts);
    } else if (msg.type === 'convertDocx') {
      convertDocxXmlList(msg.id, msg.entries, msg.from, msg.to, msg.opts);
    }
  } catch (err) {
    self.postMessage({
      type: 'error',
      id: msg.id,
      error: err && err.message ? err.message : String(err)
    });
  }
};
