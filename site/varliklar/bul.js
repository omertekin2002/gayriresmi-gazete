/* Gayriresmî Gazete — arama kutusu, akıllı 404 ve tazelik uyarısı. Bağımlılık yok. Metindeki atıflar (/denetle/): denetle.js.
   Veri: sayfadaki <script id="rg-veri" type="application/json"> (scripts/site_uret.py üretir; çözümleyici dizgesi
   scripts/olgular.py Veri.cozumleyici()). Her gün bir karakter: '0' yayım yok, '1'…'8' asıl sayı + (k−1) mükerrer,
   'x' yalnız mükerrer (istisna listesi). Asıl sayının numarası = o güne kadarki asıl sayılı günlerin sayısı. */
(function () {
  'use strict';
  function kur(V) {
  var AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];
  var AY_SLUG = ['ocak', 'subat', 'mart', 'nisan', 'mayis', 'haziran', 'temmuz', 'agustos', 'eylul', 'ekim', 'kasim', 'aralik'];
  var GUN = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'];
  var GUN_KATLI = ['pazartesi', 'sali', 'carsamba', 'persembe', 'cuma', 'cumartesi', 'pazar'];
  var GUN_MS = 864e5;
  // Roma rakamıyla ay («8.XII.2001»; #43): yalnız gün-ay-yıl üçlüsünün ortasında; denetle.js A_TARIH ile de paylaşır
  var ROMA = 'I II III IV V VI VII VIII IX X XI XII'.split(' '), ROMA_RE = '(?:i[vx]|v?i{1,3}|v|xi{0,2})(?![a-z])';
  var D = V.d, N = D.length;
  var BAS = utc(V.bas);
  var P = new Int32Array(N);
  var ek = {}, mukGunu = {};   // ek: asıl sayısından başka bir günde yayımlanan mükerrer adedi; mukGunu['n/k']: o mükerrerin tarihi
  (function () {
    var c = 0;
    for (var i = 0; i < N; i++) { var k = D.charCodeAt(i); if (k >= 49 && k <= 56) c++; P[i] = c; }
    for (var g in V.x) V.x[g].forEach(function (p) { if (p[1]) { ek[p[0]] = (ek[p[0]] || 0) + 1; mukGunu[p[0] + '/' + p[1]] = g; } });
  })();

  // ------------------------------------------------------------ tarih yardımcıları
  function utc(iso) { return Date.UTC(+iso.slice(0, 4), +iso.slice(5, 7) - 1, +iso.slice(8, 10)); }
  function iso(t) { return new Date(t).toISOString().slice(0, 10); }
  function iki(n) { return (n < 10 ? '0' : '') + n; }
  function yil4(y) { return ('000' + y).slice(-4); }   // ISO tarihte yıl hep dört hane (0999)
  function gecerli(y, m, d) { var t = Date.UTC(y, m - 1, d), x = new Date(t); return x.getUTCFullYear() === y && x.getUTCMonth() === m - 1 && x.getUTCDate() === d; }
  function haftaGunu(i) { return (new Date(utc(i)).getUTCDay() + 6) % 7; }
  function uzun(i) { return +i.slice(8, 10) + ' ' + AY[+i.slice(5, 7) - 1] + ' ' + +i.slice(0, 4); }
  function gunlu(i) { return uzun(i) + ' ' + GUN[haftaGunu(i)]; }
  function nokta(i) { return i.slice(8, 10) + '.' + i.slice(5, 7) + '.' + i.slice(0, 4); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function yol(p) { return V.onek + p; }
  function bugunIst() {
    try { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Istanbul' }).format(new Date()).slice(0, 10); }
    catch (e) { return iso(Date.now()); }
  }

  // ------------------------------------------------------------ çözümleyici
  function gunBilgisi(i) {
    var j = Math.round((utc(i) - BAS) / GUN_MS);
    if (j < 0) return { tur: 'once' };
    if (j >= N) return { tur: 'sonra' };
    var c = D.charAt(j);
    if (c === '0') return { tur: 'yok', j: j };
    if (c === 'x') return { tur: 'istisna', liste: V.x[i] };
    var n = P[j];
    return { tur: 'asil', n: n, muk: (+c - 1) + (ek[n] || 0) };
  }
  function sayiTarihi(n) {
    if (n < 1 || n > V.son.sayi) return null;
    var lo = 0, hi = N - 1;
    while (lo < hi) { var mid = (lo + hi) >> 1; if (P[mid] >= n) hi = mid; else lo = mid + 1; }
    return { tarih: iso(BAS + lo * GUN_MS), muk: (+D.charAt(lo) - 1) + (ek[n] || 0) };
  }
  function baskaGun(n, k) { return k ? mukGunu[n + '/' + k] || null : null; }   // mükerrer asıl sayısından başka bir günde ise tarihi
  function komsu(j, yon) { for (var i = j + yon; i >= 0 && i < N; i += yon) { var c = D.charAt(i); if (c !== '0' && c !== 'x') return { n: P[i], tarih: iso(BAS + i * GUN_MS) }; } return null; }
  function mukAd(t, k) { return (V.kural === 'baskiyi_izle' && t < V.gb && k === 1) ? 'Mükerrer' : k + '. Mükerrer'; }
  function sayiUrl(n, k) { return yol('/sayi/' + n + '/') + (k ? '#m' + k : ''); }
  // iki haneli yıl («09.11.82»): listenin kapsamındaki (ilk sayının yılı → son sayının yılı) okumaları, önce 20yy
  function kisaAdaylar(yy) {
    var ilk = +V.bas.slice(0, 4), son = +V.son.tarih.slice(0, 4);
    var a = [2000 + yy, 1900 + yy].filter(function (y) { return y >= ilk && y <= son; });
    return a.length ? a : [2000 + yy <= son ? 2000 + yy : 1900 + yy];
  }
  // n numaralı yayın (asıl sayı ya da yalnız mükerrer yayımlanan günün mükerreri) bu tarihte mi
  function uyar(t, n) {
    var b = gunBilgisi(t);
    return (b.tur === 'asil' && b.n === n) || (b.tur === 'istisna' && b.liste.some(function (p) { return p[0] === n; }));
  }
  // hiçbir okuma numarayla uyuşmazsa: numaranın kendi tarihine en yakın okuma (numara listede yoksa en geç okuma)
  function yakin(ad, n) {
    var nb = sayiTarihi(n);
    if (!nb) return ad.slice().sort().pop();
    var h = utc(nb.tarih), en = ad[0];
    ad.forEach(function (a) { if (Math.abs(utc(a) - h) < Math.abs(utc(en) - h)) en = a; });
    return en;
  }
  // iki haneli yılın nasıl okunduğunu söyleyen not (t: kartın tarihi)
  function kisaNot(s, t) {
    if (!s || s.kisa == null) return '';
    var y = +t.slice(0, 4), d = (s.adaylar || []).map(function (a) { return +a.slice(0, 4); }).filter(function (x) { return x !== y; });
    if (!d.length) return s.kisa + ' yılı ' + y + ' olarak okundu.';
    if (s.denendi) return s.kisa + ' yılı ' + Math.min(y, d[0]) + ' ve ' + Math.max(y, d[0]) + ' olarak denendi; ikisi de ' + s.n +
      ' sayısıyla uyuşmuyor. Sayının kendi tarihine yakın olan ' + y + ' okumasıyla karşılaştırıldı.';
    if (s.n) return s.kisa + ' yılı ' + y + ' olarak okundu; ' + d[0] + ' okuması ' + s.n + ' sayısıyla uyuşmuyor.';
    return s.kisa + ' yılı ' + y + ' olarak okundu; ' + d[0] + ' olarak da okunabilir.';
  }
  // binlik ayırıcıyla yazılmış numaranın nasıl okunduğunu söyleyen not («25.611 numarası 25611 olarak okundu.»)
  function grupNot(s) { return s && s.grup ? s.grup + ' numarası ' + s.n + ' olarak okundu.' : ''; }
  // ayın Roma rakamıyla yazıldığını söyleyen not («Ay Roma rakamıyla yazılmış (XII → Aralık).»)
  function romaNot(s) { return s && s.roma ? 'Ay Roma rakamıyla yazılmış (' + s.roma + ' → ' + AY[ROMA.indexOf(s.roma)] + ').' : ''; }

  // ------------------------------------------------------------ Türkçe katlama (scripts/site_uret.py katla() ile aynı)
  function katla(s) {
    s = String(s).toLocaleLowerCase('tr').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/ı/g, 'i');
    s = s.replace(/[’‘ʼ`´]/g, "'").replace(/'[a-z]+/g, '');
    return s.replace(/\s+/g, ' ').trim();
  }
  var ayAdlari = Object.keys(V.aylar).sort(function (a, b) { return b.length - a.length; });
  var AY_RE = ayAdlari.join('|');

  // ------------------------------------------------------------ ayrıştırıcı
  // yıl/sayı (#37; atif.py yil_sayi()): «2004/25611», «25611/2004» → [yıl, numara, kalan]
  function yilSayi(kalan, ilk) {
    var a = +V.bas.slice(0, 4), b = +V.son.tarih.slice(0, 4), m;
    function yil(x) { return +x >= a && +x <= b && !ilk[+x]; }
    if ((m = kalan.match(/(^|[^\d\/])(\d{4})\s*\/\s*(\d{2,6})(?!\d)/)) && yil(m[2]) && +m[3] > 0) return [+m[2], m[3], kalan.replace(m[0], m[1] + ' ')];
    if ((m = kalan.match(/(^|[^\d\/])(\d{3,6})\s*\/\s*(\d{4})(?!\d)/)) && yil(m[3]) && +m[2] > 0) return [+m[3], m[2], kalan.replace(m[0], m[1] + ' ')];
    return null;
  }
  function cozumle(ham) {
    var q = katla(grupIsaretle(ham)), s = { ham: ham };
    if (!q) return s;
    if (/\b(kanun|kanunu|karari|kararname|khk|cbk|yonetmelik|teblig|genelge)\b/.test(q)) s.mevzuat = true;
    if (/^(son|en son|sonuncu|son sayi|bugun|bugunku|guncel)$/.test(q)) { s.son = true; return s; }
    // mevzuat numarası binlik ayırıcıyla da yazılabilir («5.237 sayılı Kanun» → 5237)
    q = q.replace(MEVZUAT_NO, function (x, p, n) { if (s.mevzuatNo == null) { s.mevzuat = true; s.mevzuatNo = n.replace(/[ \u0001]/g, ''); } return p + ' '; })
      .replace(MEVZUAT_ETIKET, function (x, n) { if (s.mevzuatNo == null) { s.mevzuat = true; s.mevzuatNo = n.replace(/[ \u0001]/g, ''); } return ' '; })
      .replace(KABUL_TARIHI, function () { s.mevzuat = true; return ' '; }).replace(DUSTUR, function () { s.mevzuat = true; return ' '; }).replace(/ +/g, ' ').trim();
    if (!q) return s;
    var m, t = null, alt = null, kalan = q, kisa = null, on = '';
    if ((m = q.match(/(\d{4})-(\d{1,2})-(\d{1,2})/))) t = [+m[1], +m[2], +m[3]];
    // yıl önce, noktalı ya da eğik çizgili («2001.11.22», «2001/11/22»; #43): ISO biçimi gibi; yıl 13xx (Rumi), 19xx ya da 20xx'tir, önünde rakam ya da ayırıcı olamaz.
    // Üçüncü parça ay olabiliyorsa (1–12) ve ardından aynı ayırıcıyla bir yıl (19xx, 20xx) geliyorsa baştaki dört hane sayıdır:
    // «RG 5227/03/10/1942» (sayı/gün/ay/yıl); «RG 1932/01/13/2001» yıl önce tarihtir
    else if ((m = q.match(/(^|[^\d.\/-])((?:1[39]|20)\d\d)([.\/])(0?[1-9]|1[0-2])\3(?!(?:0?[1-9]|1[0-2]) *\3 *(?:19|20)\d\d(?!\d))(\d{1,2})(?!\d)/))) { on = m[1]; t = [+m[2], +m[4], +m[5]]; }
    else if ((m = q.match(/(\d{1,2})\s*([.\/-])\s*(\d{1,2})\s*\2\s*(\d{4})/))) {
      t = [+m[4], +m[3], +m[1]];
      if (m[2] === '/' && +m[1] <= 12 && +m[3] <= 12 && m[1] !== m[3]) alt = [+m[4], +m[1], +m[3]];
    } else if ((m = q.match(new RegExp('(\\d{1,2})\\s*(?:\\.\\s*)?(' + AY_RE + ')[a-z]*\\s*,?\\s*(\\d{4})')))) t = [+m[3], V.aylar[m[2]], +m[1]];
    // Roma rakamıyla ay: «8.XII.2001», «22/XI/2001», «8 XII 2001», «09.XI.82»; iki yanda aynı ayırıcı, hiçbir zaman ay/gün okuması yok.
    // Boşlukla ayrılmışsa yıl dört hanedir: «3 X 28» bir çarpımdır
    else if ((m = q.match(new RegExp('(^|\\D)(\\d{1,2}) *([.\\/-]|(?= +' + ROMA_RE + ' +\\d{4}) ) *(' + ROMA_RE + ') *\\3 *(\\d{4}|\\d{2})(?!\\d)')))) {
      on = m[1]; s.roma = m[4].toUpperCase(); t = [+m[5], ROMA.indexOf(s.roma) + 1, +m[2]];
      if (m[5].length < 3) kisa = m[5];
    } else if ((m = q.match(/(^|\D)(\d{1,2})\s*([.\/-])\s*(\d{1,2})\s*\3\s*(\d{2})(?!\d)/))) {
      // iki haneli yıl: «09.11.82», «12/10/04»; gün ya da ay hiçbir zaman sayı numarası sayılmaz
      on = m[1]; kisa = m[5]; t = [+m[5], +m[4], +m[2]];
      if (m[3] === '/' && +m[2] <= 12 && +m[4] <= 12 && m[2] !== m[4]) alt = [+m[5], +m[2], +m[4]];
    }
    if (m && t) kalan = q.replace(m[0], on + ' ');
    // işaretli binlik grupları tarih ayrıldıktan sonra, kalan kısımda birleştirilir; ilk: her numaranın kalan kısımdaki ilk yazılışı
    // (gruplu yazıldıysa «25.611», düz yazıldıysa ''): not, seçilen numaranın kendi yazılışına bağlıdır
    var yazilis = {}, kayma = 0, ilk = {}, r = /\d+/g, sx;
    kalan = kalan.replace(/([1-9]\d?)\u0001(\d{3})/g, function (x, a, b, i) {
      yazilis[i - kayma++] = a + '.' + b; return a + b;
    }).replace(/\u0001/g, ' ');
    while ((sx = r.exec(kalan))) if (ilk[+sx[0]] == null) ilk[+sx[0]] = yazilis[sx.index] || '';
    if (t) {
      if (kisa != null) {
        var ad = kisaAdaylar(t[0]).filter(function (y) { return gecerli(y, t[1], t[2]); });
        s.kisa = kisa;
        t[0] = ad.length ? ad[0] : kisaAdaylar(t[0])[0];
        if (alt) alt[0] = t[0];
        // iki okuma da kapsamda: numara verilmişse onunla seçilir (aşağıda), verilmemişse ikisi de gösterilir (yanitlar())
        if (ad.length > 1) s.adaylar = ad.map(function (y) { return yil4(y) + '-' + iki(t[1]) + '-' + iki(t[2]); });
      }
      if (t[0] >= V.rumi[0] && t[0] <= V.rumi[1]) { s.rumi = t[0]; t[0] += V.rumi[2]; }
      if (gecerli(t[0], t[1], t[2])) s.tarih = yil4(t[0]) + '-' + iki(t[1]) + '-' + iki(t[2]);
      else s.gecersiz = true;
      if (alt && gecerli(alt[0], alt[1], alt[2])) s.alt = yil4(alt[0]) + '-' + iki(alt[1]) + '-' + iki(alt[2]);
      var w = kalan.match(/\b(pazartesi|cumartesi|carsamba|persembe|pazar|sali|cuma)\b/);
      if (w) s.gun = GUN_KATLI.indexOf(w[1]);
    } else {
      if ((m = q.match(new RegExp('^(?:(' + AY_RE + ')[a-z]*\\s+(\\d{4})|(\\d{1,2})\\s*[.\\/]\\s*(\\d{4}))$')))) {
        s.ay = m[1] ? [+m[2], V.aylar[m[1]]] : [+m[4], +m[3]];
        if (s.ay[0] >= V.rumi[0] && s.ay[0] <= V.rumi[1]) s.ay[0] += V.rumi[2];
        if (s.ay[1] < 1 || s.ay[1] > 12) delete s.ay; else return s;
      }
      if ((m = q.match(/^(\d{4})\s*(?:yili|yil)$/))) { s.yil = +m[1]; return s; }
    }
    // mükerrer işareti («Mük.» kısaltması da; /denetle/ ayikla() ile aynı)
    if ((m = kalan.match(/(^|\D)(\d)\s*\.?\s*(?:inci|nci|uncu|ncu|nc)?\s*(?:mukerrer|muk\b)/))) { s.k = +m[2]; kalan = kalan.replace(m[0], m[1] + ' '); }
    else if ((m = kalan.match(/(\d+)\s*[- ]?\s*m\s*(\d)\b/))) { s.k = +m[2]; kalan = kalan.replace(m[0], ' ' + m[1] + ' '); }
    else if (/mukerrer|\bmuk\b/.test(kalan)) { s.k = 1; s.kSirasiz = true; }
    else if (!t && (m = kalan.match(/^\s*(\d{1,5})\s*\/\s*(\d)\s*$/))) { s.k = +m[2]; kalan = m[1]; }
    if (!t && (m = yilSayi(kalan, ilk))) { s.yilAtif = m[0]; kalan = m[1] + ' ' + m[2]; }
    var sayilar = (kalan.match(/\d+/g) || []).map(Number).filter(function (x) { return x > 0 && x < 1e6; });
    if (sayilar.length) s.n = sayilar[0];
    if (s.n && ilk[s.n]) s.grup = ilk[s.n];
    if (sayilar.length > 1 && !t) s.fazla = sayilar.slice(1);
    if (s.adaylar && s.n) {
      var uy = s.adaylar.filter(function (a) { return uyar(a, s.n); });
      if (uy.length) s.tarih = uy[0];
      else { s.tarih = yakin(s.adaylar, s.n); s.denendi = true; }
      if (s.alt) s.alt = s.tarih.slice(0, 4) + s.alt.slice(4);
    }
    return s;
  }

  // ------------------------------------------------------------ yanıt kartları
  // Her kart adlandırılmış bir gruptur (role="group"; adını sayfaya yerleştirilirken başlık paragraflarından alır, adlandir()).
  // Sonuç simgeleri (✓ ✕) aria-hidden'dır: sonucu başlığın kendi sözcükleri söyler, renk de tek başına taşımaz.
  function simge(c) { return '<span aria-hidden="true">' + c + '</span> '; }
  function kart(sinif, govde, eylemler) {
    var h = '<div class="yanit ' + (sinif || '') + '" role="group">' + govde;
    if (eylemler && eylemler.length) h += '<div class="eylemler">' + eylemler.map(function (e, i) {
      return '<a class="dugme' + (i ? '' : ' ana') + '" href="' + esc(e[1]) + '">' + esc(e[0]) + '</a>'; }).join('') + '</div>';
    return { html: h + '</div>', href: eylemler && eylemler.length ? eylemler[0][1] : null, sinif: sinif || '' };
  }
  function aileMetni(n, muk) {
    if (!muk) return 'Bu numarayla 1 yayın: asıl sayı.';
    return 'Bu numarayla ' + (muk + 1) + ' yayın: asıl sayı + ' + (muk === 1 ? 'bir mükerrer' : muk + ' mükerrer') + '. Aradığınız metin bir mükerrerde olabilir.';
  }
  function mukYok(muk, k) { return 'Bu numaranın ' + (muk ? muk + ' mükerreri var; ' + k + '. mükerrer listede yok.' : 'mükerreri yok.'); }
  function mukKapsam() {
    return 'Listedeki mükerrerler ' + nokta(V.gb) + ' tarihinden bu yana resmî günlük sayfalardan, daha öncesi için yalnızca arşive yüklenmiş dosyalardan gelir; ' +
      'arşivde dosyası olmayan bir mükerrer listede de yer almaz.';
  }
  // gn: numaranın nasıl okunduğunu söyleyen not (grupNot()), kartın sonunda
  function sayiKarti(n, k, ust, gn) {
    var b = sayiTarihi(n);
    if (!b) return sonrakiKarti(n, gn);
    var notlar = '';
    if (k && k > b.muk) notlar = '<p>' + mukYok(b.muk, k) + '</p>';
    var hedef = k && k <= b.muk ? k : 0, mt = baskaGun(n, hedef), t = mt || b.tarih;
    if (mt) notlar += '<p>Asıl sayı ' + n + ' başka bir günde yayımlandı: ' + gunlu(b.tarih) + '.</p>';
    if (gn) notlar += '<p>' + esc(gn) + '</p>';
    var baslik = (ust ? '<p class="baslik">' + ust + '</p>' : '') + '<p class="baslik">Sayı ' + n + (hedef ? ' · ' + mukAd(t, hedef) : '') + ' · ' + gunlu(t) + '</p>';
    return kart('', baslik + '<p>' + aileMetni(n, b.muk) + '</p>' + notlar, [[n + (hedef ? ' ' + mukAd(t, hedef) : '') + ' sayfasını aç', sayiUrl(n, hedef)]]);
  }
  function sonrakiKarti(n, gn) {
    return kart('', '<p class="baslik">Sayı ' + n + ' henüz listede yok.</p><p>Listedeki son sayı ' + V.son.sayi + ' (' + nokta(V.son.tarih) +
      '). Daha yeni sayılar için resmî siteye bakın.</p>' + (gn ? '<p>' + esc(gn) + '</p>' : ''), [['Listedeki son sayı', sayiUrl(V.son.sayi)], ['resmigazete.gov.tr', 'https://www.resmigazete.gov.tr/']]);
  }
  function tarihKarti(t, s) {
    var b = gunBilgisi(t), ek = '';
    if (s && s.gun != null && s.gun !== haftaGunu(t)) ek += '<p>Yazdığınız gün adı (' + GUN[s.gun] + ') bu tarihle uyuşmuyor.</p>';
    if (s && s.rumi) ek += '<p>Rumi ' + s.rumi + ' yılı miladi ' + t.slice(0, 4) + ' olarak okundu.</p>';
    var rn = romaNot(s), kn = kisaNot(s, t);
    if (rn) ek += '<p>' + rn + '</p>';
    if (kn) ek += '<p>' + kn + '</p>';
    if (b.tur === 'once') return kart('', '<p class="baslik">' + gunlu(t) + '</p><p>' + esc(V.kurulus) + '</p>' + ek, [['Sayı 1', sayiUrl(1)]]);
    if (b.tur === 'sonra') return kart('', '<p class="baslik">' + gunlu(t) + '</p><p>Listenin son güncellemesinden sonra: liste ' + nokta(V.son.tarih) +
      ' tarihli ' + V.son.sayi + ' numaralı sayıya kadar.</p>' + ek, [['Resmî sitede bu günün fihristi', 'https://www.resmigazete.gov.tr/fihrist?tarih=' + t], ['Listedeki son sayı', sayiUrl(V.son.sayi)]]);
    if (b.tur === 'yok') {
      var o = komsu(b.j, -1), x = komsu(b.j, 1);
      return kart('', '<p class="baslik">' + gunlu(t) + ' · yayım yok</p><p>Bu tarihte Resmî Gazete yayımlanmadı. Numara atlanmadı: ' +
        (o ? o.n + ' (' + nokta(o.tarih) + ')' : '') + (o && x ? ' ve ' : '') + (x ? x.n + ' (' + nokta(x.tarih) + ')' : '') + ' art arda sayılar.</p>' + ek,
        [['Bu günün sayfası', yol('/tarih/' + t + '/')]].concat(o ? [['‹ ' + o.n, sayiUrl(o.n)]] : [], x ? [[x.n + ' ›', sayiUrl(x.n)]] : []));
    }
    if (b.tur === 'istisna') {
      var p = b.liste[0];
      return kart('', '<p class="baslik">' + gunlu(t) + '</p><p>Bu tarihte yalnız ' + p[0] + ' numaralı sayının ' + mukAd(t, p[1]) + ' yayımlandı.</p>' + ek,
        [[p[0] + ' ' + mukAd(t, p[1]), sayiUrl(p[0], p[1])]]);
    }
    return kart('', '<p class="baslik">Sayı ' + b.n + ' · ' + gunlu(t) + '</p><p>' + aileMetni(b.n, b.muk) + '</p>' + ek, [[b.n + ' sayfasını aç', sayiUrl(b.n)]]);
  }
  function hane(a, b) {
    a = String(a); b = String(b);
    if (a.length !== b.length) return '';
    var f = [];
    for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) f.push(i);
    if (f.length === 1) return 'Tek hane farklı: yazım hatası olabilir.';
    if (f.length === 2 && f[1] === f[0] + 1 && a[f[0]] === b[f[1]] && a[f[1]] === b[f[0]]) return 'Rakamlar yer değiştirmiş olabilir.';
    return '';
  }
  function eslesmeKarti(t, n, s) {
    var b = gunBilgisi(t), nb = sayiTarihi(n), k = s.k, not = '', j, rn = romaNot(s), kn = kisaNot(s, t), gn = grupNot(s);
    // tarih ile sayı uyuşsa da yazılan gün adı tarihe uymuyorsa söylenir (tarihKarti() ile aynı not); sonuç yine uyuşur
    var wn = s.gun != null && s.gun !== haftaGunu(t) ? 'Yazdığınız gün adı (' + GUN[s.gun] + ') bu tarihle uyuşmuyor.' : '';
    var knp = (wn ? '<p>' + wn + '</p>' : '') + (rn ? '<p>' + rn + '</p>' : '') + (kn ? '<p>' + kn + '</p>' : '') + (gn ? '<p>' + esc(gn) + '</p>' : '');
    // yalnız mükerrer yayımlanan gün (istisna): atıftaki numara o günün mükerrerlerinden biriyse uyuşur
    if (b.tur === 'istisna' && nb) {
      var bu = b.liste.filter(function (p) { return p[0] === n && p[1]; }), sec = 0;
      if (k && !s.kSirasiz) { for (j = 0; j < bu.length; j++) if (bu[j][1] === k) sec = k; }
      else if (bu.length) {
        sec = bu[0][1];
        if (bu.length > 1) not = '<p>Sıra yazılmamış; bu tarihte bu numaranın ' + bu.length + ' mükerreri var, ilki açılıyor.</p>';
      }
      if (sec) return kart('uyusur', '<p class="baslik">' + simge('✓') + 'Tarih ile sayı uyuşuyor</p><p>Sayı ' + n + ' · ' + mukAd(t, sec) + ' · ' + gunlu(t) + '</p><p>' +
        aileMetni(n, nb.muk) + '</p><p>Asıl sayı ' + n + ' başka bir günde yayımlandı: ' + gunlu(nb.tarih) + '.</p>' + not + knp,
        [[n + ' ' + mukAd(t, sec) + ' sayfasını aç', sayiUrl(n, sec)]]);
    }
    if (b.tur === 'asil' && b.n === n) {
      // atıftaki mükerrer asıl sayının gününde değilse uyuşmaz (sıra yazılmamışsa bu günün ilk mükerreri seçilir)
      if (k && k <= b.muk && baskaGun(n, k) && s.kSirasiz) for (j = 1; j <= b.muk; j++) if (!baskaGun(n, j)) { k = j; break; }
      if (!(k && k <= b.muk && baskaGun(n, k))) {
        // atıftaki mükerrer listede yok: nötr kart (#37)
        if (k && k > b.muk) return kart('', '<p class="baslik">Tarih ile asıl sayı uyuşuyor; atıftaki mükerrer listede yok</p><p>Sayı ' + n + ' · ' + gunlu(t) +
          '</p><p>' + aileMetni(n, b.muk) + '</p><p>' + mukYok(b.muk, k) + '</p><p>' + esc(mukKapsam()) + '</p>' + knp, [[n + ' sayfasını aç', sayiUrl(n)]]);
        if (s.kSirasiz && b.muk > 1) not = '<p>Sıra yazılmamış; bu numaranın ' + b.muk + ' mükerreri var, ilki açılıyor.</p>';
        var h = k && k <= b.muk ? k : 0;
        return kart('uyusur', '<p class="baslik">' + simge('✓') + 'Tarih ile sayı uyuşuyor</p><p>Sayı ' + n + (h ? ' · ' + mukAd(t, h) : '') + ' · ' + gunlu(t) + '</p><p>' +
          aileMetni(n, b.muk) + '</p>' + not + knp, [[n + (h ? ' ' + mukAd(t, h) : '') + ' sayfasını aç', sayiUrl(n, h)]]);
      }
    }
    var satirlar = [], eylem = [], mt = nb && k && k <= nb.muk ? baskaGun(n, k) : null;
    if (mt) { satirlar.push(n + ' ' + mukAd(mt, k) + ' → ' + gunlu(mt)); eylem.push([n + ' ' + mukAd(mt, k) + ' sayfasını aç', sayiUrl(n, k)]); }
    if (nb) { satirlar.push(n + ' sayılı Resmî Gazete → ' + gunlu(nb.tarih)); eylem.push([n + ' sayısını aç', sayiUrl(n)]); }
    else satirlar.push(n + ' numaralı sayı listede yok (son sayı ' + V.son.sayi + ').');
    if (b.tur === 'asil' && b.n === n) satirlar.push(nokta(t) + ' tarihinde ' + n + ' numaralı asıl sayı yayımlandı; ' + mukAd(mt, k).toLocaleLowerCase('tr') + ' o gün yayımlanmadı.');
    else if (b.tur === 'asil') {
      satirlar.push(nokta(t) + ' tarihli sayı → ' + b.n); eylem.push([b.n + ' sayısını aç', sayiUrl(b.n)]);
      var ipucu = hane(n, b.n); if (ipucu) satirlar.push(ipucu);
    } else if (b.tur === 'yok') { satirlar.push(nokta(t) + ' tarihinde yayım yok.'); eylem.push(['Bu günün sayfası', yol('/tarih/' + t + '/')]); }
    else if (b.tur === 'istisna') satirlar.push(nokta(t) + ' tarihinde yalnız ' + b.liste[0][0] + ' numaralı sayının mükerreri yayımlandı.');
    else satirlar.push(nokta(t) + ' listenin kapsamı dışında.');
    if (rn) satirlar.push(rn);
    if (kn) satirlar.push(kn);
    if (gn) satirlar.push(gn);
    return kart('uyusmaz', '<p class="baslik">' + simge('✕') + 'Tarih ile sayı uyuşmuyor</p>' + satirlar.map(function (x) { return '<p>' + esc(x) + '</p>'; }).join(''), eylem);
  }
  // yıl/sayı atfı (#37; atif.py yil_sayi_karti()): yıl uyuşursa nötr kart, uyuşmazsa ✕; yıl numaralı sayı yalnızca ikincil satır
  function yilSayiKarti(y, n, s) {
    var nb = sayiTarihi(n), k = s.k, gn = grupNot(s), yb = sayiTarihi(y), satirlar = [], eylem = [];
    function p(x) { return '<p>' + esc(x) + '</p>'; }
    if (!nb && y >= +V.son.tarih.slice(0, 4)) return sonrakiKarti(n, gn);
    if (nb) {
      var h = k && k <= nb.muk ? k : 0, mt = baskaGun(n, h), t = mt || nb.tarih, ty = +t.slice(0, 4), notlar = [];
      if (ty === y) {
        if (mt) notlar.push('Asıl sayı ' + n + ' başka bir günde yayımlandı: ' + gunlu(nb.tarih) + '.');
        if (k && k > nb.muk) notlar.push(mukYok(nb.muk, k), mukKapsam());
        else if (s.kSirasiz && nb.muk > 1) notlar.push('Sıra yazılmamış; bu numaranın ' + nb.muk + ' mükerreri var, ilki açılıyor.');
        notlar.push('Atıfta tarih yerine yalnız yıl var (' + y + '); gün ve ay karşılaştırılamadı.');
        if (gn) notlar.push(gn);
        return kart('', '<p class="baslik">' + (k && k > nb.muk ? 'Yıl ile asıl sayı uyuşuyor; atıftaki mükerrer listede yok' : 'Yıl ile sayı uyuşuyor') +
          '</p><p>Sayı ' + n + (h ? ' · ' + mukAd(t, h) : '') + ' · ' + gunlu(t) + '</p><p>' + aileMetni(n, nb.muk) + '</p>' + notlar.map(p).join(''),
          [[n + (h ? ' ' + mukAd(t, h) : '') + ' sayfasını aç', sayiUrl(n, h)]]);
      }
      if (mt) { satirlar.push(n + ' ' + mukAd(mt, h) + ' → ' + gunlu(mt)); eylem.push([n + ' ' + mukAd(mt, h) + ' sayfasını aç', sayiUrl(n, h)]); }
      satirlar.push(n + ' sayılı Resmî Gazete → ' + gunlu(nb.tarih)); eylem.push([n + ' sayısını aç', sayiUrl(n)]);
      if (k && k > nb.muk) satirlar.push(mukYok(nb.muk, k));
      satirlar.push('Atıftaki yıl: ' + y + '.');
      var ipucu = hane(y, ty); if (ipucu) satirlar.push(ipucu);
    } else {
      satirlar.push(n + ' numaralı sayı listede yok (son sayı ' + V.son.sayi + ').', 'Atıftaki yıl: ' + y + '.');
      eylem.push([y + ' listesi', yol('/yil/' + y + '/')]);
    }
    if (yb) { satirlar.push(y + ' sayı numarası olarak okunursa: Sayı ' + y + ' → ' + gunlu(yb.tarih) + '.'); eylem.push([y + ' sayısını aç', sayiUrl(y)]); }
    if (gn) satirlar.push(gn);
    return kart('uyusmaz', '<p class="baslik">' + simge('✕') + 'Yıl ile sayı uyuşmuyor</p>' + satirlar.map(p).join(''), eylem);
  }
  function yilKarti(y, ay) {
    var ilk = +V.bas.slice(0, 4), son = +V.son.tarih.slice(0, 4);
    if (y < ilk || y > son) return kart('', '<p class="baslik">' + y + (ay ? ' ' + AY[ay - 1] : '') + '</p><p>Liste ' + ilk + '–' + son + ' yıllarını kapsıyor.</p>', []);
    return kart('', '<p class="baslik">' + (ay ? AY[ay - 1] + ' ' : '') + y + ' yılı</p><p>O yılın bütün sayıları, ay ay.</p>',
      [[(ay ? AY[ay - 1] + ' ' : '') + y + ' listesi', yol('/yil/' + y + '/') + (ay ? '#' + AY_SLUG[ay - 1] : '')]]);
  }
  function yardimKarti(mevzuat, no) {
    return kart('', (no ? '<p class="baslik">' + no + ' bir kanun ya da karar numarası gibi görünüyor, Resmî Gazete sayısı değil.</p>' : '') +
      (mevzuat ? '<p' + (no ? '>' : ' class="baslik">') + 'Kanun ya da karar numarasıyla arama henüz yok.</p><p>Resmî Gazete\'nin tarihini ya da sayısını yazın; kanun metinleri için mevzuat.gov.tr.</p>'
      : '<p class="baslik">Bunu çözemedik.</p>') + '<p>Örnek biçimler: bir sayı numarası, «gün ay yıl», «gg.aa.yyyy» ya da «gg.aa.yy» biçiminde bir tarih, «tarih/sayı» biçiminde bir atıf, «numara M1» biçiminde bir mükerrer.</p>',
      mevzuat ? [['mevzuat.gov.tr', 'https://www.mevzuat.gov.tr/']] : [['Yıllar', yol('/yil/')]]);
  }
  function yanitlar(ham) {
    var s = cozumle(ham), out = [];
    if (s.ham == null || !katla(ham)) return out;
    if (s.son) return [sayiKarti(V.son.sayi, 0, 'Listedeki son sayı (' + nokta(V.son.tarih) + ')')];
    if (s.tarih && s.n) out.push(eslesmeKarti(s.tarih, s.n, s));
    else if (s.yilAtif) out.push(yilSayiKarti(s.yilAtif, s.n, s));
    else if (s.tarih) {
      out.push(tarihKarti(s.tarih, s));
      if (s.adaylar) out.push(tarihKarti(s.adaylar[1], s));   // iki haneli yılın iki okuması da kapsamda, numara yok
    } else if (s.ay) out.push(yilKarti(s.ay[0], s.ay[1]));
    else if (s.yil) out.push(yilKarti(s.yil));
    else if (s.n) {
      var ilk = +V.bas.slice(0, 4), son = +V.son.tarih.slice(0, 4);
      // binlik ayırıcıyla yazılan numara («1.982») yıl değildir
      if (!s.k && s.n >= ilk && s.n <= son && !s.fazla && !s.grup) out.push(yilKarti(s.n));
      out.push(sayiKarti(s.n, s.k, null, grupNot(s)));
    }
    if (s.alt && s.alt !== s.tarih) {
      var a = tarihKarti(s.alt, s.kisa != null ? { kisa: s.kisa } : null);
      a.html = a.html.replace('<div class="yanit ', '<div class="yanit alt ').replace('<p class="baslik">', '<p class="kucuk">Ay/gün olarak okunursa:</p><p class="baslik">');
      out.push(a);
    }
    if (s.gecersiz) out.unshift(kart('uyusmaz', '<p class="baslik">Böyle bir tarih yok.</p>', []));
    if (s.mevzuat) out.push(yardimKarti(true, s.mevzuatNo));
    if (!out.length) out.push(yardimKarti(false));
    return out;
  }

  // ------------------------------------------------------------ binlik ayırıcı ve mevzuat numarası (cozumle(); /denetle/ çıkarıcısı da
  // kullanır: site/varliklar/denetle.js)
  // cozumle(): geçerli ayırıcı katlamadan önce bir işarete (U+0001) çevrilir. İşaret rakam da tarih ayırıcısı da değildir: tarih
  // işaretli sorgudan ayrılır, birleşen numara tarih oluşturamaz; mevzuat numarası işaretli grubu tanır (M_GRUP). Sorguda zaten
  // bulunan U+0001/U+0002 önce boşluğa çevrilir: yapıştırılan bir denetim karakteri işaret sanılmaz.
  var GRUPLU = /([1-9]\d?)\.(\d{3})(?!\d|\.\d|[ \u00a0\u202f]\d{3}(?!\d))/g;
  var M_GRUP = '[1-9]\\d?\\u0001\\d{3}';
  function grupIsaretle(ham) {
    return String(ham).replace(/[\u0001\u0002]/g, ' ').replace(GRUPLU, function (x, a, b, i, h) {
      if (i && (/\d/.test(h.charAt(i - 1)) || (h.charAt(i - 1) === '.' && /\d/.test(h.charAt(i - 2))))) return x;   // daha uzun bir sayının ya da tarihin parçası
      return a + '\u0001' + b;
    });
  }
  var A_YIL = '(?:\\d{4}|\\d{2})';   // iki haneli yıl da: «12.10.04 tarihli ve 25611 sayılı Resmî Gazete»
  // #43: yıl önce («2001.11.22», «2001/11/22»; cozumle() gibi: sayı/gün/ay/yıl değilse) ve Roma rakamıyla ay («8.XII.2001», «8 XII 2001»); yakalayan grup yok (desenler gömer)
  var A_TARIH = '\\b(?:\\d{4}-\\d{1,2}-\\d{1,2}|(?:1[39]|20)\\d\\d(?:\\.(?:0?[1-9]|1[0-2])\\.(?!(?:0?[1-9]|1[0-2]) *\\. *(?:19|20)\\d\\d(?!\\d))|\\/(?:0?[1-9]|1[0-2])\\/(?!(?:0?[1-9]|1[0-2]) *\\/ *(?:19|20)\\d\\d(?!\\d)))\\d{1,2}|\\d{1,2} *\\. *\\d{1,2} *\\. *' + A_YIL + '|\\d{1,2} */ *\\d{1,2} */ *' + A_YIL + '|\\d{1,2} *- *\\d{1,2} *- *' + A_YIL + '|' +
    '\\d{1,2} *(?:\\. *)?(?:' + AY_RE + ')[a-z]* *,? *\\d{4}|\\d{1,2}(?:(?: *\\. *R *\\. *| *\\/ *R *\\/ *| *- *R *- *)Y| +R +\\d{4})'.replace(/R/g, ROMA_RE).replace('Y', A_YIL) + ')(?!\\d)';
  // cozumle(): «[tarih tarihli ve] 5237 sayılı [Türk Ceza] Kanunu», «2004/7 sayılı Genelge»; sorgudan çıkarılır
  // önceki karakter işaret (U+0001) de olamaz: «RG 12.10.2004/25.611 sayılı Kanun»daki 611 mevzuat numarası değildir
  var MEVZUAT_NO = new RegExp('(^|[^\\w.\\/\\u0001-])(?:(?:' + A_TARIH + ') *tarih(?:li|i)?\\b *,? *(?:ve +)?)?((?:(?:\\d{4}|[1-9]\\u0001\\d{3}) *\\/ *)?(?:' + M_GRUP + '|\\d+)) *sayili +(?:(?!resmi\\b|rg\\b|gazete)[a-z]+ +){0,6}?' +
    '(?:kanun|khk|cbk|bkk|karar|yonetmeli[gk]|teblig|genelge)[a-z]*\\b', 'g');
  // cozumle(): mevzuat.gov.tr künyesindeki gibi etiketi önce gelen numara: «Kanun Numarası : 5237», «KHK No: 375», «Cumhurbaşkanlığı
  // Kararnamesi Numarası: 1», «Karar Sayısı : 2004/7» → mevzuatın numarası. Etiket bir kanun ya da karar adı olmalı: «Resmî Gazete
  // Sayısı: 25611» ve «Sayı : 25611» alınmaz. Kanunun kabul tarihi ile Düstur'un tertip ve cilt numaraları da sorgudan çıkarılır;
  // bunlarda \b aranmaz: arama kutusu yapıştırılan künyenin satır sonlarını siler («5237Kabul Tarihi», «5Cilt : 43»).
  var MEVZUAT_ETIKET = new RegExp('\\b(?:kanun|khk|kararname|cbk|karar|bkk|yonetmeli[gk]|teblig|genelge)(?:u|si|i)? +(?:numarasi|no|sayisi)\\b *\\.? *:? *' +
    '((?:(?:\\d{4}|[1-9]\\u0001\\d{3}) *\\/ *)?(?:' + M_GRUP + '|\\d+))(?!\\d|\\u0001| *[.\\/-] *\\d| *(?:\\. *)?(?:' + AY_RE + '))', 'g');   // «Karar Sayısı: 12.10.2004», «… 7 Ekim 2004» tarihtir, numara değil
  var KABUL_TARIHI = new RegExp('kabul +tarihi *:? *(?:' + A_TARIH + ')', 'g');
  var DUSTUR = /(?:tertip|cilt) *\.? *:? *\d+(?!\d)/g;

  // ic: /denetle/ çıkarıcısının (site/varliklar/denetle.js; ayikla(), denetle(), isaretle(), denetimCsv()) kullandığı iç parçalar
  return { katla: katla, cozumle: cozumle, yanitlar: yanitlar, gunBilgisi: gunBilgisi, sayiTarihi: sayiTarihi,
    tarihKarti: tarihKarti, sayiKarti: sayiKarti, yilKarti: yilKarti, sayiUrl: sayiUrl, utc: utc, nokta: nokta, bugunIst: bugunIst, esc: esc,
    ic: { V: V, D: D, BAS: BAS, iki: iki, mukAd: mukAd, grupNot: grupNot, sonrakiKarti: sonrakiKarti, AY_RE: AY_RE, A_TARIH: A_TARIH, ROMA: ROMA, ROMA_RE: ROMA_RE } };
  }

  if (typeof module !== 'undefined' && module.exports) { module.exports = kur; return; }
  var kaynak = document.getElementById('rg-veri');
  if (!kaynak) return;
  var V = JSON.parse(kaynak.textContent), R = kur(V), GUN_MS = 864e5;

  // ------------------------------------------------------------ sayfaya bağlama
  // Ekran okuyucu duyuruları: sayfa başına tek canlı bölge (#duyuru, site/sablon/sayfa.html). Kartlar canlı bölgede durmaz;
  // duyuruya yalnızca kısa bir özet yazılır, metni değişmedikçe yeniden yazılmaz (yine: aynı metni bir daha okut).
  var duyuruKutu = document.getElementById('duyuru'), sonDuyuru = '', duyuruZaman;
  function duyur(metin, yine) {
    if (!duyuruKutu || (metin === sonDuyuru && !yine)) return;
    sonDuyuru = metin;
    clearTimeout(duyuruZaman);
    if (!yine) { duyuruKutu.textContent = metin; return; }
    duyuruKutu.textContent = '';
    duyuruZaman = setTimeout(function () { duyuruKutu.textContent = metin; }, 60);
  }
  // görünen metin, aria-hidden parçalar (simgeler) olmadan
  function okunan(el) {
    var k = el.cloneNode(true), g = k.querySelectorAll('[aria-hidden="true"]');
    for (var i = 0; i < g.length; i++) g[i].parentNode.removeChild(g[i]);
    return k.textContent.replace(/\s+/g, ' ').trim();
  }
  // kartları yerleştirir; her kartın grup adı kendi başlık paragraflarıdır (aria-labelledby, sayfada tekil kimliklerle)
  function yerlestir(kap, kartlar) {
    kap.innerHTML = kartlar.map(function (k) { return k.html; }).join('');
    adlandir(kap, kap.id);
  }
  function adlandir(kap, onek) {
    var y = kap.querySelectorAll('.yanit');
    for (var i = 0; i < y.length; i++) {
      var b = y[i].querySelectorAll('.baslik'), idler = [];
      for (var j = 0; j < b.length; j++) { b[j].id = onek + '-k' + (i + 1) + '-b' + (j + 1); idler.push(b[j].id); }
      if (idler.length) y[i].setAttribute('aria-labelledby', idler.join(' '));
    }
  }
  // «2 yanıt. İlki: Sayı 17863, 9 Kasım 1982 Salı.»
  function ozet(kap) {
    var y = kap.querySelectorAll('.yanit');
    if (!y.length) return '';
    var b = y[0].querySelectorAll('.baslik'), t = [];
    for (var i = 0; i < b.length; i++) t.push(okunan(b[i]));
    t = t.join('. ').replace(/ · /g, ', ');
    return (y.length === 1 ? '1 yanıt: ' : y.length + ' yanıt. İlki: ') + t + (/[.!?]$/.test(t) ? '' : '.');
  }
  // /denetle/ sayfası (site/varliklar/denetle.js, bul.js'ten sonra yüklenir) aynı çözümleyiciyi ve aynı canlı bölge yardımcılarını kullanır
  window.rgBul = { R: R, V: V, duyur: duyur, okunan: okunan, adlandir: adlandir };
  var DUYURU_BEKLE = 700;   // yazmaya bu kadar ara verilince özet okunur (kartlar 120 ms'de güncellenir)
  function bagla(form) {
    var giris = form.querySelector('input[name="q"]'), kutu = document.getElementById('yanitlar'), son = [], gosterilen = null, duyulan, zaman, dz;
    if (!giris || !kutu) return;
    function goster() { clearTimeout(zaman); son = R.yanitlar(giris.value); gosterilen = giris.value; yerlestir(kutu, son); }
    // kartlar değiştiyse özet aynı kalsa da («1 yanıt: Tarih ile sayı uyuşuyor.») yeniden okunur
    function bildir() { clearTimeout(dz); if (gosterilen !== giris.value) goster(); var h = kutu.innerHTML; duyur(ozet(kutu), h !== duyulan); duyulan = h; }
    giris.addEventListener('input', function () {
      clearTimeout(zaman); zaman = setTimeout(goster, 120);
      clearTimeout(dz); dz = setTimeout(bildir, DUYURU_BEKLE);
    });
    form.addEventListener('submit', function (e) {
      e.preventDefault(); bildir();
      if (son.length && son[0].href) location.href = son[0].href;
    });
    var q = new URLSearchParams(location.search).get('q');
    if (q) { giris.value = q; bildir(); }
  }
  var form = document.getElementById('bul');
  if (form) bagla(form);

  // «/»: arama kutusuna geç. Yazı alanlarında ve kısayol tuşlarıyla çalışmaz; görünür bir arama kutusu yoksa tuşu yutmaz.
  document.addEventListener('keydown', function (e) {
    var hedef = e.target || {};
    if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || hedef.isContentEditable || /input|textarea|select/i.test(hedef.tagName || '')) return;
    var g = document.querySelector('#bul input[name="q"]') || document.getElementById('ust-q');
    if (g && g.getClientRects().length) { e.preventDefault(); g.focus(); }
  });

  // akıllı 404: adresi çözümler; yayın günü ise sayı sayfasına gönderir (HTTP durumu 404 kalır; kalıcı bağlantı değildir)
  var b404 = document.getElementById('bulunamadi');
  if (b404) {
    var p = decodeURIComponent(location.pathname.slice(V.onek.length)), m, kartlar = [];
    if ((m = p.match(/^\/tarih\/(\d{4}-\d{2}-\d{2})\/?$/))) {
      var gb = R.gunBilgisi(m[1]);
      if (gb.tur === 'asil') { location.replace(R.sayiUrl(gb.n)); return; }
      kartlar = [R.tarihKarti(m[1])];
    } else if ((m = p.match(/^\/sayi\/(\d+)(?:-m(\d+))?\/?$/))) kartlar = [R.sayiKarti(+m[1], m[2] ? +m[2] : 0)];
    else if ((m = p.match(/^\/yil\/(\d{4})\/?$/))) kartlar = [R.yilKarti(+m[1])];
    else {
      var parca = p.split('/').filter(Boolean).pop() || '';
      if (/\d/.test(parca)) kartlar = R.yanitlar(parca.replace(/_/g, ' '));
    }
    if (kartlar.length) { yerlestir(b404, kartlar); duyur(ozet(b404)); }
  }

  // tazelik: liste 7 günden eski ise uyarı (güncelleme tarihine göre; son sayının tarihine göre değil)
  var tz = document.getElementById('tazelik');
  if (tz) {
    var fark = Math.floor((R.utc(R.bugunIst()) - R.utc(V.olusturma)) / GUN_MS);
    if (fark > 7) { tz.textContent = 'Liste ' + fark + ' gündür güncellenmedi (son güncelleme ' + R.nokta(V.olusturma) + '). Daha yeni sayılar için resmigazete.gov.tr.'; tz.hidden = false; }
  }
})();
