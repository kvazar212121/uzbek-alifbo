(function (root, factory) {
  if (typeof module === 'object' && module.exports) {
    module.exports = factory();
  } else {
    root.UzbekTranslit = factory();
  }
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  var OFFICIAL_APOSTROPHE = '\u02BC'; // ʼ
  var OKINA = '\u02BB'; // ʻ

  // All apostrophe-like marks people use in Uzbek texts
  var APOSTROPHE_CLASS = "[\\x27\\u2018\\u2019\\u02BB\\u02BC\\u0060\\u02B9\\u02CA\\u02CB\\u2032\\u00B4]";
  var APOSTROPHE_CHAR_RE = /^['\u2018\u2019\u02BB\u02BC\u0060\u02B9\u02CA\u02CB\u2032\u00B4]$/;
  var CYRILLIC_RE = /[\u0400-\u04FF]/;
  var CYRILLIC_UPPER_RE = /^[\u0410-\u042F\u0401\u040E\u0492\u049A\u04B2]$/;
  var CYRILLIC_VOWEL_RE = /^[\u0410\u0415\u0401\u0418\u041E\u0423\u040E\u042D\u042E\u042F\u042B\u0430\u0435\u0451\u0438\u043E\u0443\u045E\u044D\u044E\u044F\u044B]$/;
  var LATIN_UPPER_RE = /^[A-Z\u00C7\u00D6\u011E\u015E]$/;
  var LATIN_2026_MARKER_RE = /[\u00D6\u00F6\u011E\u011F\u015E\u015F\u00C7\u00E7]/; // Ö ö Ğ ğ Ş ş Ç ç
  var LATIN_VOWEL_2026_RE = /^[aeiou\u00F6AEIOU\u00D6]$/;

  var CYR_SINGLE = {
    'а': 'a', 'А': 'A',
    'б': 'b', 'Б': 'B',
    'в': 'v', 'В': 'V',
    'г': 'g', 'Г': 'G',
    'д': 'd', 'Д': 'D',
    'ж': 'j', 'Ж': 'J',
    'з': 'z', 'З': 'Z',
    'и': 'i', 'И': 'I',
    'й': 'y', 'Й': 'Y',
    'к': 'k', 'К': 'K',
    'л': 'l', 'Л': 'L',
    'м': 'm', 'М': 'M',
    'н': 'n', 'Н': 'N',
    'о': 'o', 'О': 'O',
    'п': 'p', 'П': 'P',
    'р': 'r', 'Р': 'R',
    'с': 's', 'С': 'S',
    'т': 't', 'Т': 'T',
    'у': 'u', 'У': 'U',
    'ф': 'f', 'Ф': 'F',
    'х': 'x', 'Х': 'X',
    'э': 'e', 'Э': 'E',
    'қ': 'q', 'Қ': 'Q',
    'ҳ': 'h', 'Ҳ': 'H',
    'ы': 'i', 'Ы': 'I'
  };

  var LAT2026_TO_CYR_SINGLE = {
    'a': 'а', 'A': 'А',
    'b': 'б', 'B': 'Б',
    'd': 'д', 'D': 'Д',
    'f': 'ф', 'F': 'Ф',
    'g': 'г', 'G': 'Г',
    'ğ': 'ғ', 'Ğ': 'Ғ',
    'h': 'ҳ', 'H': 'Ҳ',
    'i': 'и', 'I': 'И',
    'j': 'ж', 'J': 'Ж',
    'k': 'к', 'K': 'К',
    'l': 'л', 'L': 'Л',
    'm': 'м', 'M': 'М',
    'n': 'н', 'N': 'Н',
    'o': 'о', 'O': 'О',
    'ö': 'ў', 'Ö': 'Ў',
    'p': 'п', 'P': 'П',
    'q': 'қ', 'Q': 'Қ',
    'r': 'р', 'R': 'Р',
    's': 'с', 'S': 'С',
    'ş': 'ш', 'Ş': 'Ш',
    'ç': 'ч', 'Ç': 'Ч',
    't': 'т', 'T': 'Т',
    'u': 'у', 'U': 'У',
    'v': 'в', 'V': 'В',
    'x': 'х', 'X': 'Х',
    'y': 'й', 'Y': 'Й',
    'z': 'з', 'Z': 'З',
    'c': 'ц', 'C': 'Ц'
  };

  // Stem/prefix exceptions for Latin -> Cyrillic (keys are normalized Latin 2026 lowercase)
  var LAT_TO_CYR_STEMS = [
    ['möjiza', 'мўъжиза'],
    ['mötadil', 'мўътадил'],
    ['mötabar', 'мўътабар'],
    ['kompyuter', 'компьютер'],
    ['subyekt', 'субъект'],
    ['obyekt', 'объект'],
    ['podyezd', 'подъезд'],
    ['syezd', 'съезд'],
    ['adyutant', 'адъютант'],
    ['inyeksiya', 'инъекция'],
    ['obyom', 'объём'],
    ['karyera', 'карьера'],
    ['premyera', 'премьера'],
    ['interyer', 'интерьер'],
    ['baryer', 'барьер'],
    ['kuryer', 'курьер'],
    ['batalyon', 'батальон'],
    ['bulyon', 'бульон'],
    ['medalyon', 'медальон'],
    ['pavilyon', 'павильон'],
    ['poçtalyon', 'почтальон'],
    ['kanyon', 'каньон'],
    ['losyon', 'лосьон'],
    ['albom', 'альбом'],
    ['sentabr', 'сентабр'],
    ['oktabr', 'октабр'],
    ['budjet', 'буджет'],
    ['mayor', 'майор'],
    ['rayon', 'район'],
    ['yoga', 'йога'],
    ['yod', 'ёд'], // fallback; exact 'yod' stays ёд
    ['nyu-york', 'нью-йорк'],
    ['matritsa', 'матрица'],
    ['tablitsa', 'таблица'],
    ['bolnitsa', 'больница'],
    ['granitsa', 'граница'],
    ['teplitsa', 'теплица'],
    ['gostinitsa', 'гостиница'],
    ['edinitsa', 'единица'],
    ['litsenziya', 'лицензия'],
    ['pitsa', 'пицца'],
    ['ritsar', 'рицар']
  ];

  // Protected URL / email pattern
  var PROTECTED_RE = /(?:https?:\/\/|www\.)[^\s<>"')\]}]+|[a-zA-Z0-9._%+-]+@[^\s<>"')\]}]+/g;

  function detectScript(text) {
    if (!text) return 'latin1995';
    // Sample up to 20000 chars for fast detection
    var sample = text.length > 20000 ? text.slice(0, 20000) : text;
    var cyrCount = 0;
    var latCount = 0;
    var lat2026Count = 0;

    for (var i = 0; i < sample.length; i++) {
      var ch = sample[i];
      var code = sample.charCodeAt(i);
      if (code >= 0x0400 && code <= 0x04FF) {
        cyrCount++;
      } else if ((code >= 65 && code <= 90) || (code >= 97 && code <= 122)) {
        latCount++;
      } else if (LATIN_2026_MARKER_RE.test(ch)) {
        lat2026Count++;
        latCount++;
      }
    }

    if (cyrCount > latCount && cyrCount > 0) {
      return 'cyrillic';
    }
    if (lat2026Count > 0) {
      return 'latin2026';
    }
    return 'latin1995';
  }

  function isCyrLetter(ch) {
    return ch ? CYRILLIC_RE.test(ch) : false;
  }

  function isCyrUpper(ch) {
    return ch ? CYRILLIC_UPPER_RE.test(ch) : false;
  }

  function isLatinUpper(ch) {
    return ch ? LATIN_UPPER_RE.test(ch) : false;
  }

  function isWordUpperContext(str, idx, isUpperFn) {
    var prev = idx > 0 ? str[idx - 1] : '';
    var next = idx + 1 < str.length ? str[idx + 1] : '';
    return isUpperFn(prev) || isUpperFn(next);
  }

  function applyDigraphCase(lowerPair, isCurrentUpper, isAllCapsContext) {
    if (!isCurrentUpper) return lowerPair;
    if (isAllCapsContext) return lowerPair.toUpperCase();
    return lowerPair[0].toUpperCase() + lowerPair.slice(1);
  }

  function applyStemCase(originalPrefix, cyrStem) {
    if (!originalPrefix) return cyrStem;
    var first = originalPrefix[0];
    var isFirstUpper = isLatinUpper(first);
    if (!isFirstUpper) return cyrStem;

    // Check if all alphabetic letters in originalPrefix are uppercase
    var allUpper = true;
    var alphaCount = 0;
    for (var i = 0; i < originalPrefix.length; i++) {
      var c = originalPrefix[i];
      if (/[a-zA-Z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]/.test(c)) {
        alphaCount++;
        if (!isLatinUpper(c)) {
          allUpper = false;
          break;
        }
      }
    }
    if (alphaCount > 1 && allUpper) {
      return cyrStem.toUpperCase();
    }
    return cyrStem[0].toUpperCase() + cyrStem.slice(1);
  }

  function getApostrophe(opts) {
    return (opts && opts.apostrophe === "'") ? "'" : OFFICIAL_APOSTROPHE;
  }

  function cyrillicToLatin(text, targetScript, opts) {
    var is2026 = targetScript === 'latin2026';
    var apos = getApostrophe(opts);
    var out = [];
    var len = text.length;

    for (var i = 0; i < len; i++) {
      var ch = text[i];
      var lower = ch.toLowerCase();
      var prev = i > 0 ? text[i - 1] : '';
      var next = i + 1 < len ? text[i + 1] : '';
      var next2 = i + 2 < len ? text[i + 2] : '';

      // Exception: мўъжиза / мўътадил / мўътабар -> mo‘ / mö (skip ъ after ў)
      if (lower === 'ў' && next.toLowerCase() === 'ъ' &&
          (prev.toLowerCase() === 'м' || prev.toLowerCase() === 'с')) {
        var upperO = isCyrUpper(ch);
        if (is2026) {
          out.push(upperO ? 'Ö' : 'ö');
        } else {
          out.push((upperO ? 'O' : 'o') + OKINA);
        }
        i++; // skip ъ
        continue;
      }

      // Exception: сҳ (Исҳоқ, асҳоб, мусҳаф, исҳол) -> sʼh (don't merge into sh/ş)
      if (lower === 'с' && next.toLowerCase() === 'ҳ') {
        var sUpper = isCyrUpper(ch);
        var hUpper = isCyrUpper(next);
        out.push(sUpper ? 'S' : 's');
        out.push(apos);
        out.push(hUpper ? 'H' : 'h');
        i++; // skip ҳ
        continue;
      }

      // Exception: ьо -> yo (батальон, бульон, медальон...)
      if (lower === 'ь' && next.toLowerCase() === 'о') {
        var nextIsUpper = isCyrUpper(next);
        var caps = nextIsUpper && isWordUpperContext(text, i + 1, isCyrUpper);
        out.push(applyDigraphCase('yo', nextIsUpper, caps));
        i++; // skip о
        continue;
      }

      // ъ / ь before е, ё, ю, я -> drop hard/soft sign (объект -> obyekt)
      if ((lower === 'ъ' || lower === 'ь') && /[еёюя]/i.test(next)) {
        continue;
      }

      // Remaining ъ -> apostrophe, remaining ь -> drop
      if (lower === 'ъ') {
        out.push(apos);
        continue;
      }
      if (lower === 'ь') {
        continue;
      }

      // Е / е
      if (lower === 'е') {
        var isUpperE = isCyrUpper(ch);
        var afterStartOrVowel = !isCyrLetter(prev) || CYRILLIC_VOWEL_RE.test(prev) || /[ъь]/i.test(prev);
        if (afterStartOrVowel) {
          var capsE = isUpperE && isWordUpperContext(text, i, isCyrUpper);
          out.push(applyDigraphCase('ye', isUpperE, capsE));
        } else {
          out.push(isUpperE ? 'E' : 'e');
        }
        continue;
      }

      // Ц / ц: after vowel -> ts, otherwise -> s
      if (lower === 'ц') {
        var isUpperTs = isCyrUpper(ch);
        if (CYRILLIC_VOWEL_RE.test(prev)) {
          var capsTs = isUpperTs && isWordUpperContext(text, i, isCyrUpper);
          out.push(applyDigraphCase('ts', isUpperTs, capsTs));
        } else {
          out.push(isUpperTs ? 'S' : 's');
        }
        continue;
      }

      // Ё, Ю, Я
      if (lower === 'ё' || lower === 'ю' || lower === 'я') {
        var isUpperY = isCyrUpper(ch);
        var capsY = isUpperY && isWordUpperContext(text, i, isCyrUpper);
        var pair = lower === 'ё' ? 'yo' : (lower === 'ю' ? 'yu' : 'ya');
        out.push(applyDigraphCase(pair, isUpperY, capsY));
        continue;
      }

      // Ш, Щ, Ч, Ў, Ғ
      if (lower === 'ш' || lower === 'щ') {
        var isUpperSh = isCyrUpper(ch);
        if (is2026) {
          out.push(isUpperSh ? 'Ş' : 'ş');
        } else {
          var capsSh = isUpperSh && isWordUpperContext(text, i, isCyrUpper);
          out.push(applyDigraphCase('sh', isUpperSh, capsSh));
        }
        continue;
      }
      if (lower === 'ч') {
        var isUpperCh = isCyrUpper(ch);
        if (is2026) {
          out.push(isUpperCh ? 'Ç' : 'ç');
        } else {
          var capsCh = isUpperCh && isWordUpperContext(text, i, isCyrUpper);
          out.push(applyDigraphCase('ch', isUpperCh, capsCh));
        }
        continue;
      }
      if (lower === 'ў') {
        var isUpperO = isCyrUpper(ch);
        if (is2026) {
          out.push(isUpperO ? 'Ö' : 'ö');
        } else {
          out.push((isUpperO ? 'O' : 'o') + OKINA);
        }
        continue;
      }
      if (lower === 'ғ') {
        var isUpperG = isCyrUpper(ch);
        if (is2026) {
          out.push(isUpperG ? 'Ğ' : 'ğ');
        } else {
          out.push((isUpperG ? 'G' : 'g') + OKINA);
        }
        continue;
      }

      // Single letters
      if (Object.prototype.hasOwnProperty.call(CYR_SINGLE, ch)) {
        out.push(CYR_SINGLE[ch]);
      } else {
        out.push(ch);
      }
    }

    return out.join('');
  }

  // Convert 1995 Latin (including messy apostrophes) -> clean 2026 Latin
  function latin1995To2026(text, opts) {
    var apos = getApostrophe(opts);
    // Process word/quote tokens safely so closing single quote in 'blog' doesn't turn g' into ğ
    var tokenRe = new RegExp(
      "([\\x27\\u2018])?([A-Za-z\\u00C7\\u00E7\\u00D6\\u00F6\\u011E\\u011F\\u015E\\u015F]+(?:" +
      APOSTROPHE_CLASS + "+[A-Za-z\\u00C7\\u00E7\\u00D6\\u00F6\\u011E\\u011F\\u015E\\u015F]*)*)",
      'g'
    );

    return text.replace(tokenRe, function (_full, leadingQuote, core) {
      var trailingQuote = '';
      // If opened with a single quote (' or ‘) and ends with matching closing quote (' or ’),
      // strip the closing quote before converting the token inside.
      if (leadingQuote && core.length >= 2) {
        var lastChar = core[core.length - 1];
        if ((leadingQuote === "'" && lastChar === "'") ||
            (leadingQuote === '\u2018' && lastChar === '\u2019')) {
          trailingQuote = lastChar;
          core = core.slice(0, -1);
        }
      }

      var converted = convertLatin1995TokenTo2026(core, apos);
      return (leadingQuote || '') + converted + trailingQuote;
    });
  }

  function convertLatin1995TokenTo2026(token, apos) {
    var out = [];
    var len = token.length;
    for (var i = 0; i < len; i++) {
      var ch = token[i];
      var next = i + 1 < len ? token[i + 1] : '';

      // Oʻ / oʻ / Gʻ / gʻ with any apostrophe variant
      if ((ch === 'O' || ch === 'o' || ch === 'G' || ch === 'g') && APOSTROPHE_CHAR_RE.test(next)) {
        if (ch === 'O') out.push('Ö');
        else if (ch === 'o') out.push('ö');
        else if (ch === 'G') out.push('Ğ');
        else out.push('ğ');
        i++; // consume apostrophe
        continue;
      }

      // Sh / sh / SH / sH -> Ş / ş
      if ((ch === 'S' || ch === 's') && (next === 'H' || next === 'h')) {
        out.push(ch === 'S' ? 'Ş' : 'ş');
        i++;
        continue;
      }

      // Ch / ch / CH / cH -> Ç / ç
      if ((ch === 'C' || ch === 'c') && (next === 'H' || next === 'h')) {
        out.push(ch === 'C' ? 'Ç' : 'ç');
        i++;
        continue;
      }

      // Remaining apostrophes inside words (tutuq belgisi: ma'no, Is'hoq, san'at)
      if (APOSTROPHE_CHAR_RE.test(ch)) {
        out.push(apos);
        continue;
      }

      out.push(ch);
    }
    return out.join('');
  }

  function latin2026To1995(text, opts) {
    var apos = getApostrophe(opts);
    var out = [];
    var len = text.length;

    for (var i = 0; i < len; i++) {
      var ch = text[i];

      if (ch === 'Ö') {
        out.push('O' + OKINA);
        continue;
      }
      if (ch === 'ö') {
        out.push('o' + OKINA);
        continue;
      }
      if (ch === 'Ğ') {
        out.push('G' + OKINA);
        continue;
      }
      if (ch === 'ğ') {
        out.push('g' + OKINA);
        continue;
      }
      if (ch === 'Ş') {
        var capsSh = isWordUpperContext(text, i, isLatinUpper);
        out.push(capsSh ? 'SH' : 'Sh');
        continue;
      }
      if (ch === 'ş') {
        out.push('sh');
        continue;
      }
      if (ch === 'Ç') {
        var capsCh = isWordUpperContext(text, i, isLatinUpper);
        out.push(capsCh ? 'CH' : 'Ch');
        continue;
      }
      if (ch === 'ç') {
        out.push('ch');
        continue;
      }

      // Normalize tutuq belgisi inside words (letter + apostrophe + letter)
      if (APOSTROPHE_CHAR_RE.test(ch)) {
        var prev = i > 0 ? text[i - 1] : '';
        var next = i + 1 < len ? text[i + 1] : '';
        if (/[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]/.test(prev) &&
            /[A-Za-z\u00C7\u00E7\u00D6\u00F6\u011E\u011F\u015E\u015F]/.test(next)) {
          out.push(apos);
          continue;
        }
      }

      out.push(ch);
    }

    return out.join('');
  }

  function shouldConvertTsToCyrillicTse(wordLower, idx) {
    // Must be preceded by a vowel in Uzbek official orthography (except ritsar etc. handled by stems)
    if (idx === 0 || !LATIN_VOWEL_2026_RE.test(wordLower[idx - 1])) {
      return false;
    }
    var after = wordLower.slice(idx + 2);
    // Common international / borrowed patterns with ц
    if (/^(iy|io|in|it|id|ik|ia|iu|ey|er|en|es|ez|el|ep|et|al|ul)/.test(after)) {
      return true;
    }
    return false;
  }

  function convertLatin2026WordToCyrillic(word) {
    var lowerWord = word.toLowerCase().replace(new RegExp(APOSTROPHE_CLASS, 'g'), OFFICIAL_APOSTROPHE);
    var out = [];
    var i = 0;

    // Check stem exceptions at the beginning of the word
    for (var s = 0; s < LAT_TO_CYR_STEMS.length; s++) {
      var stem = LAT_TO_CYR_STEMS[s][0];
      var cyrStem = LAT_TO_CYR_STEMS[s][1];
      if (lowerWord.indexOf(stem) === 0) {
        // Special check for 'yod': only exact 'yod' or 'yod...' -> ёд
        out.push(applyStemCase(word.slice(0, stem.length), cyrStem));
        i = stem.length;
        break;
      }
    }

    var len = word.length;
    while (i < len) {
      var ch = word[i];
      var l0 = ch.toLowerCase();
      var n1 = i + 1 < len ? word[i + 1] : '';
      var l1 = n1.toLowerCase();
      var n2 = i + 2 < len ? word[i + 2] : '';
      var l2 = n2.toLowerCase();
      var prev = i > 0 ? word[i - 1] : '';

      // sʼh -> сҳ (Isʼhoq -> Исҳоқ)
      if (l0 === 's' && APOSTROPHE_CHAR_RE.test(n1) && l2 === 'h') {
        out.push(isLatinUpper(ch) ? 'С' : 'с');
        out.push(isLatinUpper(n2) ? 'Ҳ' : 'ҳ');
        i += 3;
        continue;
      }

      // yö -> йў (yo‘l -> йўл, yöq -> йўқ)
      if (l0 === 'y' && l1 === 'ö') {
        out.push(isLatinUpper(ch) ? 'Й' : 'й');
        out.push(isLatinUpper(n1) ? 'Ў' : 'ў');
        i += 2;
        continue;
      }

      // ye: at word start or after vowel -> е, otherwise й + е
      if (l0 === 'y' && l1 === 'e') {
        var atStartOrAfterVowel = i === 0 || LATIN_VOWEL_2026_RE.test(prev);
        if (atStartOrAfterVowel) {
          out.push(isLatinUpper(ch) ? 'Е' : 'е');
          i += 2;
          continue;
        }
      }

      // yo -> ё, yu -> ю, ya -> я
      if (l0 === 'y' && (l1 === 'o' || l1 === 'u' || l1 === 'a')) {
        var isYUpper = isLatinUpper(ch);
        if (l1 === 'o') out.push(isYUpper ? 'Ё' : 'ё');
        else if (l1 === 'u') out.push(isYUpper ? 'Ю' : 'ю');
        else out.push(isYUpper ? 'Я' : 'я');
        i += 2;
        continue;
      }

      // ts -> ц (only when borrowed ц pattern matches) or тс (ketsa -> кетса)
      if (l0 === 't' && l1 === 's') {
        if (shouldConvertTsToCyrillicTse(lowerWord, i)) {
          out.push(isLatinUpper(ch) ? 'Ц' : 'ц');
          i += 2;
          continue;
        }
      }

      // e -> э at start or after vowel, otherwise е
      if (l0 === 'e') {
        if (i === 0 || LATIN_VOWEL_2026_RE.test(prev)) {
          out.push(isLatinUpper(ch) ? 'Э' : 'э');
        } else {
          out.push(isLatinUpper(ch) ? 'Е' : 'е');
        }
        i++;
        continue;
      }

      // Apostrophe inside word -> ъ
      if (APOSTROPHE_CHAR_RE.test(ch)) {
        out.push('ъ');
        i++;
        continue;
      }

      if (Object.prototype.hasOwnProperty.call(LAT2026_TO_CYR_SINGLE, ch)) {
        out.push(LAT2026_TO_CYR_SINGLE[ch]);
      } else {
        out.push(ch);
      }
      i++;
    }

    return out.join('');
  }

  function latinToCyrillic(text, sourceScript, opts) {
    // Normalize first to clean 2026 Latin so o‘, g‘, sh, ch and messy apostrophes are unified
    var normalized2026 = sourceScript === 'latin2026'
      ? normalizeApostrophesIn2026(text, opts)
      : latin1995To2026(text, opts);

    // Match words made of Latin 2026 letters and internal apostrophes
    var wordRe = new RegExp(
      "[A-Za-z\\u00C7\\u00E7\\u00D6\\u00F6\\u011E\\u011F\\u015E\\u015F]+(?:" +
      APOSTROPHE_CLASS + "[A-Za-z\\u00C7\\u00E7\\u00D6\\u00F6\\u011E\\u011F\\u015E\\u015F]+)*",
      'g'
    );

    return normalized2026.replace(wordRe, function (word) {
      return convertLatin2026WordToCyrillic(word);
    });
  }

  function normalizeApostrophesIn2026(text, opts) {
    var apos = getApostrophe(opts);
    var internalAposRe = new RegExp(
      "([A-Za-z\\u00C7\\u00E7\\u00D6\\u00F6\\u011E\\u011F\\u015E\\u015F])" +
      APOSTROPHE_CLASS +
      "([A-Za-z\\u00C7\\u00E7\\u00D6\\u00F6\\u011E\\u011F\\u015E\\u015F])",
      'g'
    );
    return text.replace(internalAposRe, '$1' + apos + '$2');
  }

  function convertSegment(text, from, to, opts) {
    if (!text) return '';

    var effectiveFrom = from === 'auto' ? detectScript(text) : from;
    if (effectiveFrom === to) {
      if (effectiveFrom === 'latin2026') {
        return normalizeApostrophesIn2026(text, opts);
      }
      if (effectiveFrom === 'latin1995') {
        // Normalize messy apostrophes cleanly by passing through 2026 -> 1995 if requested, or preserve
        return latin2026To1995(latin1995To2026(text, opts), opts);
      }
      return text;
    }

    if (effectiveFrom === 'cyrillic' && (to === 'latin1995' || to === 'latin2026')) {
      return cyrillicToLatin(text, to, opts);
    }
    if (effectiveFrom === 'latin1995' && to === 'latin2026') {
      return latin1995To2026(text, opts);
    }
    if (effectiveFrom === 'latin2026' && to === 'latin1995') {
      return latin2026To1995(text, opts);
    }
    if ((effectiveFrom === 'latin1995' || effectiveFrom === 'latin2026') && to === 'cyrillic') {
      return latinToCyrillic(text, effectiveFrom, opts);
    }

    return text;
  }

  function convert(text, from, to, opts) {
    if (typeof text !== 'string' || text.length === 0) {
      return '';
    }
    var options = opts || {};
    var sourceScript = (!from || from === 'auto') ? detectScript(text) : from;
    var preserveUrls = options.preserveUrls !== false;

    if (!preserveUrls) {
      return convertSegment(text, sourceScript, to, options);
    }

    // Split around URLs and emails so they stay intact
    var result = [];
    var lastIndex = 0;
    PROTECTED_RE.lastIndex = 0;
    var match;
    while ((match = PROTECTED_RE.exec(text)) !== null) {
      if (match.index > lastIndex) {
        result.push(convertSegment(text.slice(lastIndex, match.index), sourceScript, to, options));
      }
      result.push(match[0]);
      lastIndex = match.index + match[0].length;
    }
    if (lastIndex === 0) {
      return convertSegment(text, sourceScript, to, options);
    }
    if (lastIndex < text.length) {
      result.push(convertSegment(text.slice(lastIndex), sourceScript, to, options));
    }
    return result.join('');
  }

  return {
    convert: convert,
    detectScript: detectScript,
    OFFICIAL_APOSTROPHE: OFFICIAL_APOSTROPHE,
    OKINA: OKINA
  };
});
