const assert = require('assert');
const { convert, detectScript } = require('../public/translit.js');

const cases = [
  // 1. Latin 1995 -> Latin 2026 (all apostrophe variants & cases)
  ['latin1995', 'latin2026', "O'zbekiston, O‘zbekiston, Oʻzbekiston, O`zbekiston", 'Özbekiston, Özbekiston, Özbekiston, Özbekiston'],
  ['latin1995', 'latin2026', "G'alaba, g‘oz, tog‘, bog', shahar, choy", 'Ğalaba, ğoz, toğ, boğ, şahar, çoy'],
  ['latin1995', 'latin2026', "O'ZBEKISTON, SHAHAR, CHORVOQ, G'ALABA", 'ÖZBEKISTON, ŞAHAR, ÇORVOQ, ĞALABA'],
  ['latin1995', 'latin2026', "Shuhrat, Chorsu, tong, keng, obro'", 'Şuhrat, Çorsu, tong, keng, obrö'],
  ['latin1995', 'latin2026', "ma'no, san'at, ta'lim, e'lon, Is'hoq", 'maʼno, sanʼat, taʼlim, eʼlon, Isʼhoq'],
  ['latin1995', 'latin2026', "'blog' va ‘bog‘’", "'blog' va ‘boğ’"],

  // 2. Latin 2026 -> Latin 1995
  ['latin2026', 'latin1995', 'Özbekiston, Ğalaba, Şahar, Çoy', 'Oʻzbekiston, Gʻalaba, Shahar, Choy'],
  ['latin2026', 'latin1995', 'ÖZBEKISTON, ŞAHAR, ÇORSU, ĞALABA', 'OʻZBEKISTON, SHAHAR, CHORSU, GʻALABA'],
  ['latin2026', 'latin1995', 'öğil, boş, kuç, tong, maʼno', 'oʻgʻil, bosh, kuch, tong, maʼno'],

  // 3. Cyrillic -> Latin 2026
  ['cyrillic', 'latin2026', 'Ўзбекистон Республикаси — Тошкент шаҳри.', 'Özbekiston Respublikasi — Toşkent şahri.'],
  ['cyrillic', 'latin2026', 'Ғалаба, чўл, тоғ, шох, чой, тонг.', 'Ğalaba, çöl, toğ, şox, çoy, tong.'],
  ['cyrillic', 'latin2026', 'Ер, етти, Европа, поезд, объект, диета, мен.', 'Yer, yetti, Yevropa, poyezd, obyekt, diyeta, men.'],
  ['cyrillic', 'latin2026', 'Лицей, медицина, конституция, цирк, концерт, акция.', 'Litsey, meditsina, konstitutsiya, sirk, konsert, aksiya.'],
  ['cyrillic', 'latin2026', 'Маъно, таълим, эълон, шеър, мўъжиза, Исҳоқ.', 'Maʼno, taʼlim, eʼlon, şeʼr, möjiza, Isʼhoq.'],
  ['cyrillic', 'latin2026', 'Батальон, компьютер, альбом, феврал, ёрқин, юрак, яшил.', 'Batalyon, kompyuter, albom, fevral, yorqin, yurak, yaşil.'],
  ['cyrillic', 'latin2026', 'ЎЗБЕКИСТОН, ШАҲАР, ЧОРСУ, ЁШЛАР, ЕР, ЛИЦЕЙ', 'ÖZBEKISTON, ŞAHAR, ÇORSU, YOŞLAR, YER, LITSEY'],

  // 4. Cyrillic -> Latin 1995
  ['cyrillic', 'latin1995', 'Ўзбекистон, Ғалаба, Шаҳар, Чой, ШАҲАР', 'Oʻzbekiston, Gʻalaba, Shahar, Choy, SHAHAR'],

  // 5. Latin (1995 & 2026) -> Cyrillic
  ['latin1995', 'cyrillic', "O'zbekiston, Toshkent shahri, Chorsu, g'alaba", 'Ўзбекистон, Тошкент шаҳри, Чорсу, ғалаба'],
  ['latin2026', 'cyrillic', 'Özbekiston, Toşkent şahri, Çorsu, ğalaba', 'Ўзбекистон, Тошкент шаҳри, Чорсу, ғалаба'],
  ['latin2026', 'cyrillic', 'Yer, yetti, Yevropa, poyezd, erkin, teatr, eʼlon', 'Ер, етти, Европа, поезд, эркин, театр, эълон'],
  ['latin2026', 'cyrillic', 'yöl, yöq, yönaliş, yorqin, yurak, yaşil', 'йўл, йўқ, йўналиш, ёрқин, юрак, яшил'],
  ['latin2026', 'cyrillic', 'ketsa, aytsa, ötsa, litsey, meditsina, konstitutsiya', 'кетса, айтса, ўтса, лицей, медицина, конституция'],
  ['latin2026', 'cyrillic', 'maʼno, taʼlim, şeʼr, möjiza, kompyuter, obyekt, Isʼhoq', 'маъно, таълим, шеър, мўъжиза, компьютер, объект, Исҳоқ'],

  // 6. URL / email preservation
  ['latin1995', 'latin2026', "Sayt: https://toshkent.uz/shahar va info@o'zbek.uz!", 'Sayt: https://toshkent.uz/shahar va info@o\'zbek.uz!'],

  // 7. Auto script detection
  ['auto', 'latin2026', 'Салом Тошкент', 'Salom Toşkent'],
  ['auto', 'cyrillic', 'Salom Toşkent şahri', 'Салом Тошкент шаҳри'],
  ['auto', 'latin2026', "Salom O'zbekiston", 'Salom Özbekiston']
];

let failed = 0;
for (const [from, to, input, expected] of cases) {
  const actual = convert(input, from, to);
  try {
    assert.strictEqual(actual, expected);
  } catch (err) {
    failed++;
    console.error(`FAIL [${from} -> ${to}]:\n  input:    ${input}\n  expected: ${expected}\n  actual:   ${actual}`);
  }
}

assert.strictEqual(detectScript('Салом дунё'), 'cyrillic');
assert.strictEqual(detectScript('Özbekiston şahri'), 'latin2026');
assert.strictEqual(detectScript("O'zbekiston shahri"), 'latin1995');

// Performance test: ~5 MB text
const sampleLine = "O'zbekiston Respublikasi Toshkent shahri g'alaba choyxona ma'no ta'lim https://example.com\n";
const largeInput = sampleLine.repeat(60000); // ~5.4 MB
const t0 = Date.now();
const largeOut = convert(largeInput, 'latin1995', 'latin2026');
const dt = Date.now() - t0;
console.log(`Passed ${cases.length - failed}/${cases.length} cases. 5.4 MB convert time: ${dt} ms (output len: ${largeOut.length})`);
if (failed > 0) process.exit(1);
