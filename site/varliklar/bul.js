/* Gayriresmî Gazete — arama kutusu, akıllı 404 ve tazelik uyarısı. Bağımlılık yok.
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
    var m, t = null, alt = null, kalan = q, kisa = null;
    if ((m = q.match(/(\d{4})-(\d{1,2})-(\d{1,2})/))) t = [+m[1], +m[2], +m[3]];
    else if ((m = q.match(/(\d{1,2})\s*([.\/-])\s*(\d{1,2})\s*\2\s*(\d{4})/))) {
      t = [+m[4], +m[3], +m[1]];
      if (m[2] === '/' && +m[1] <= 12 && +m[3] <= 12 && m[1] !== m[3]) alt = [+m[4], +m[1], +m[3]];
    } else if ((m = q.match(new RegExp('(\\d{1,2})\\s*(?:\\.\\s*)?(' + AY_RE + ')[a-z]*\\s*,?\\s*(\\d{4})')))) t = [+m[3], V.aylar[m[2]], +m[1]];
    else if ((m = q.match(/(^|\D)(\d{1,2})\s*([.\/-])\s*(\d{1,2})\s*\3\s*(\d{2})(?!\d)/))) {
      // iki haneli yıl: «09.11.82», «12/10/04»; gün ya da ay hiçbir zaman sayı numarası sayılmaz
      kisa = m[5]; t = [+m[5], +m[4], +m[2]];
      if (m[3] === '/' && +m[2] <= 12 && +m[4] <= 12 && m[2] !== m[4]) alt = [+m[5], +m[2], +m[4]];
    }
    if (m && t) kalan = q.replace(m[0], kisa != null ? m[1] + ' ' : ' ');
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
    var kn = kisaNot(s, t);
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
    var b = gunBilgisi(t), nb = sayiTarihi(n), k = s.k, not = '', j, kn = kisaNot(s, t), gn = grupNot(s);
    // tarih ile sayı uyuşsa da yazılan gün adı tarihe uymuyorsa söylenir (tarihKarti() ile aynı not); sonuç yine uyuşur
    var wn = s.gun != null && s.gun !== haftaGunu(t) ? 'Yazdığınız gün adı (' + GUN[s.gun] + ') bu tarihle uyuşmuyor.' : '';
    var knp = (wn ? '<p>' + wn + '</p>' : '') + (kn ? '<p>' + kn + '</p>' : '') + (gn ? '<p>' + esc(gn) + '</p>' : '');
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

  // ------------------------------------------------------------ metindeki atıflar (/denetle/; scripts/atif.py ayikla() ile aynı)
  // Katlama karakter karakter yapılır ve her katlı karakterin özgün metindeki yeri tutulur: bas/son özgün metne göredir.
  // Boşluklar tek ' ' olur ama sayıları korunur; kesme işaretleri "'" olur; ekler silinmez (desenler ekleri kendisi geçer).
  function harfKatla(c) {
    if (c === 'I' || c === 'İ') return 'i';
    if (/\s/.test(c)) return ' ';
    if (/[’‘ʼ`´]/.test(c)) return "'";
    return c.toLocaleLowerCase('tr').normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/ı/g, 'i');
  }
  // Atıf yalnızca bir Resmî Gazete ibaresine bağlı tarih + sayıdır; «… tarihli ve 5237 sayılı Kanun» gibi atıflar alınmaz.
  // Binlik ayırıcılı numara («25.611»): 0 ile başlamayan 1–2 hane, tek bir «.», tam üç hane. Ayırıcı yalnızca noktadır: boşlukla ayrılmış iki sayı
  // («RG 19.09.1923/25 102. sayfa», «25 611») birleştirilmez. Arkasından rakam, «.rakam» ya da « üç hane» gelmez: tek grup (numaralar
  // en çok beş hanedir; «25.611.000», «25.611 000» birleştirilmez). Önünde rakam ya da «rakam.» olan grup birleştirilmez («1.12.345»,
  // «123.456»).
  var A_GRUP = '[1-9]\\d?\\.\\d{3}(?!\\d|\\.\\d| \\d{3}(?!\\d))';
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
  var A_TARIH = '\\b(?:\\d{4}-\\d{1,2}-\\d{1,2}|\\d{1,2} *\\. *\\d{1,2} *\\. *' + A_YIL + '|\\d{1,2} */ *\\d{1,2} */ *' + A_YIL + '|\\d{1,2} *- *\\d{1,2} *- *' + A_YIL + '|' +
    '\\d{1,2} *(?:\\. *)?(?:' + AY_RE + ')[a-z]* *,? *\\d{4})(?!\\d)';
  // sayı: önce binlik ayırıcılı biçim («25.611»), sonra düz numara; «.rakam» ile süren 1–2 haneli numara ve «.üç hane» ile süren numara alınmaz («25.611.000» 25, «250.000 adet» 250 değildir), «25611.1» 25611'dir
  var A_SAYI = '\\b(?:' + A_GRUP + '|\\d{1,2}(?!\\d|\\.\\d)|\\d{3,6}(?!\\d|\\.\\d{3}(?!\\d)))';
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
  var A_MUK = "(?:\\d *\\.? *(?:'? *(?:inci|nci|uncu|ncu|nc|unci)\\b)? *)?(?:mukerrer[a-z]*|muk\\b\\.?)";   // «Mük.» kısaltması da
  var A_RG = "(?:\\bresmi *gazete[a-z]*(?:'[a-z]+)?|\\br *\\. *gazete[a-z]*(?:'[a-z]+)?|\\br *\\. *g\\b\\.?(?:'[a-z]+)?|\\brg\\b(?:'[a-z]+)?|\\bceride-?i? *resmiye[a-z]*(?:'[a-z]+)?)";
  // atfı başlatan ibare noktalı da yazılabilir: «RG. 12.10.2004/25611», «Rg.12.10.2004». Nokta yalnızca ibareden sonra tarih ya da sayı
  // gelen desenlerde (künye, ibare önce, sayı önce) alınır; düzyazının sonundaki «… sayılı RG.» cümlenin noktasıdır.
  var A_RG_N = A_RG.replace("\\brg\\b(?:'[a-z]+)?", "\\brg\\b(?:'[a-z]+|\\.)?");
  // tarihle «tarihli» arasındaki gün adı: «12 Ekim 2004 Salı tarihli ve 25611 sayılı Resmî Gazete»; denetle() kartında yanlış gün adı not edilir
  // «(?: *,)? *»: boşluklar tek bir biçimde bölünür (« *,? *» uzun boşluk dizilerinde geri izlemeyi küpe çıkarır)
  var A_HG = '(?: *,)? *(pazartesi|cumartesi|carsamba|persembe|pazar|sali|cuma)\\b';
  var A_HG_K = '(?: *,)? *(?:pazartesi|cumartesi|carsamba|persembe|pazar|sali|cuma)\\b';   // yakalamayan
  var A_TARIHLI = '(?:tarih(?:li|i)?|gun(?:lu)?)\\b';   // «tarihli», «tarih», «günlü», «gün»
  // düzyazı: «12/10/2004 tarihli ve 25611 sayılı [Mükerrer] Resmî Gazete'de» ya da «… Resmî Gazete - [2.] Mükerrer» → tarih, sayı, mükerrer
  var A_DUZ = new RegExp('(' + A_TARIH + ')(?:' + A_HG + ')? *' + A_TARIHLI + '(?: *,)? *(?:ve +)?(' + A_SAYI + ')(?: *\\(? *(' + A_MUK + ') *\\)?)? *sayili\\b *' +
    '(?:\\(? *(' + A_MUK + ') *\\)? *)?' + A_RG + '(?: *\\( *(' + A_MUK + ') *\\)| *[-–—] *(' + A_MUK + '))?', 'g');
  // künye: «RG 09.11.1982/17863 M1», «Resmî Gazete Tarihi: 10.12.2003 Sayısı: 25312», «RG: 12.10.2004, S. 25611», «RG T: … S: …»,
  // «Resmî Gazete (12.10.2004, 25611)» → (ibareden sayıya kadarki kısım), tarih, «S» etiketi, sayı, M<k>, mükerrer.
  // «S.»/«S:» yalnızca özgün metinde büyük S ise «sayı» sayılır (ayikla() denetler): küçük «s.» sayfa demektir.
  var A_KUNYE = new RegExp('(' + A_RG_N + ' *[:,]? *(?:\\( *)?(?:(?:tarihi? *(?:ve *sayisi)?|\\bt *[.:]) *:? *)?(' + A_TARIH + ') *(?:[,/;-] *)*(?:' + A_RG + ' *)?)' +
    '(?:(?:sayisi|sayi|no) *\\.? *:? *|\\b(s) *[.:] *)?(' + A_SAYI + ')(?: *-? *m *([1-9])\\b| *\\(? *(' + A_MUK + ') *\\)?)?' +
    '(?! *(?:sayili\\b|numara|nolu|no\\b|kanun(?! *(?:numarasi|no\\b))|\\.? *(?:madde|fikra|bent)))', 'g');   // sonra gelen «Kanun Numarası» yeni bir künyedir
  // ibare önce: «Resmî Gazete'nin 1 Temmuz 2012 tarihli ve 28340 sayılı nüshasında», «Resmî Gazete'de 12.10.2004 tarih ve 25611 sayı ile»
  // → tarih, sayı, mükerrer, mükerrer. Sayıdan sonra yalnızca nüsha/sayı(sında), «ile», «'de yayımlan…», kapanış noktalaması, metnin
  // sonu ya da başka bir ibare gelebilir: «Resmî Gazete'de 26/9/2004 tarihli ve 5237 sayılı Kanun» alınmaz.
  var A_ONCE = new RegExp(A_RG_N + '(?: *,)? *(' + A_TARIH + ')(?:' + A_HG + ')? *(?:tarih(?:li|i|inde)?|gun(?:lu|unde)?)\\b(?: *,)? *(?:ve +)?(' + A_SAYI + ')(?: *\\(? *(' + A_MUK + ') *\\)?)? *' +
    "sayi(?:li)?\\b(?: *\\(? *(" + A_MUK + ") *\\)?)?(?= *(?:nusha|sayisi|sayid[ae]\\b|ile\\b|' *d[ae] +yayimlan|[.;!?)\\]»\"”]|$)| *" + A_RG + ')', 'g');
  // sayı önce, düzyazı: «25611 sayılı ve 12.10.2004 tarihli Resmî Gazete» → sayı, mükerrer, tarih, gün adı, mükerrer, mükerrer, mükerrer.
  // İbare şarttır: «5237 sayılı ve 26.9.2004 tarihli Türk Ceza Kanunu» alınmaz. Numaradan önce «.», «/» ya da «-» olamaz (sorgulu()
  // denetler): «2004/7831 sayılı ve 12.10.2004 tarihli Resmî Gazete'de yayımlanan Karar»daki 7831 bir karar numarasının parçasıdır.
  var A_TERS = new RegExp('(' + A_SAYI + ')(?: *\\(? *(' + A_MUK + ') *\\)?)? *sayili\\b(?: *,)? *(?:ve +)?(' + A_TARIH + ')(?:' + A_HG + ')? *' + A_TARIHLI + ' *' +
    '(?:\\(? *(' + A_MUK + ') *\\)? *)?' + A_RG + '(?: *\\( *(' + A_MUK + ') *\\)| *[-–—] *(' + A_MUK + '))?', 'g');
  // sayı önce, künye: «RG 25611 / 12.10.2004», «R.G. 25611/12.10.2004», «RG 25611, 12.10.2004», «Resmî Gazete, Sayı: 25611, Tarih: 12.10.2004»
  // → sayı, M<k>, mükerrer, tarih, M<k>, mükerrer. Etiketsiz numara en az üç hanedir (ya da binlik ayırıcılıdır): «Resmî Gazete'de 3,
  // 12.10.2004 …» atıf değildir. Sayıyla tarih arasında bir ayırıcı ya da «Tarih:» etiketi olmalıdır. Tarihten sonra ([gün adı]
  // «tarihli», «tarihinde», «günlü», «gün» …) bir tarih sözü gelirse tarih atfın değil cümlenin ya da başka bir mevzuatındır («RG 25611,
  // 26.9.2004 günlü ve 5237 sayılı Kanun», «RG. 2004, 12.10.2004 tarihinde yürürlüğe girdi»): atıf alınmaz.
  var A_NO = new RegExp(A_RG_N + ' *[:,]? *(?:\\( *)?(?:(?:sayisi|sayi|no) *(?:\\. *)?(?:: *)?|(?=\\d{3}|[1-9]\\d?\\.\\d{3}))(' + A_SAYI + ')' +
    '(?: *-? *m *([1-9])\\b| *\\(? *(' + A_MUK + ') *\\)?)?(?: *[,/;-] *(?:(?:tarihi?|\\bt\\b) *(?:\\. *)?(?:: *)?)?| *(?:tarihi?|\\bt\\b) *(?:\\. *)?(?:: *)?)' +
    '(' + A_TARIH + ')(?!(?:' + A_HG_K + ')? *(?:tarih|gun)[a-z]*\\b)(?: *-? *m *([1-9])\\b| *\\(? *(' + A_MUK + ') *\\)?)?', 'g');
  // yıl/sayı (#37; atif.py r_yil_no, r_no_yil, r_yil_ters): «RG 2004/25611 M1», «RG 25611/2004», «2004/25611 sayılı Resmî Gazete»
  var A_YSAYI = '\\b(?:' + A_GRUP + '|\\d{2}(?!\\d|\\.\\d)|\\d{3,6}(?!\\d|\\.\\d{3}(?!\\d)))';
  var A_SAYI3 = '\\b(?:' + A_GRUP + '|\\d{3,6}(?!\\d|\\.\\d{3}(?!\\d)))';
  var A_YSON = '(?! *[.\\/-] *\\d)(?: *-? *m *([1-9])\\b| *\\(? *(' + A_MUK + ') *\\)?)?' +
    '(?! *(?:sayili\\b|numara|nolu|no\\b|kanun(?! *(?:numarasi|no\\b))|\\.? *(?:madde|fikra|bent)))';
  var A_YIL_NO = new RegExp(A_RG_N + ' *[:,]? *(?:\\( *)?\\b(\\d{4}) *\\/ *(' + A_YSAYI + ')' + A_YSON, 'g');
  var A_NO_YIL = new RegExp(A_RG_N + ' *[:,]? *(?:\\( *)?(' + A_SAYI3 + ') *\\/ *(\\d{4})(?!\\d)' + A_YSON, 'g');
  var A_YIL_TERS = new RegExp('\\b(\\d{4}) *\\/ *(' + A_YSAYI + ')(?: *\\(? *(' + A_MUK + ') *\\)?)? *sayili\\b *(?:\\(? *(' + A_MUK + ') *\\)? *)?' + A_RG +
    '(?: *\\( *(' + A_MUK + ') *\\)| *[-–—] *(' + A_MUK + '))?', 'g');
  // yalnız tarih (#39; atif.py r_tduz, r_tonce): sayısız atıf, tarih ibareye bitişik olmalı. «12.10.2004 tarihli Resmî Gazete'de»,
  // «12.10.2004 tarihinde Resmî Gazete'de» (→ tarih, gün adı) ve «Resmî Gazete'nin 12.10.2004 tarihli sayısında», «RG 12.10.2004»,
  // «Resmî Gazete'de 12.10.2004 tarihinde yayımlanan» (→ tarih, gün adı). Ardından mükerrer («Mükerrer», «M1») ya da bir numara gelirse
  // alınmaz: künyede her numara («RG 12.10.2004 - 100.000 TL», «RG 12.10.2004 (25999)», «(RG: 12.10.2004, 5237 sayılı Kanun)»),
  // düzyazıda etiketli, ayraçlı ya da «sayılı» numara («Sayı: N», «(N)», «N sayılı», «N. sayısı»). İbareden sonraki tarihten sonra
  // «tarihli …» gelirse (sayı, nüsha ya da «yayımlan» olmadan) tarih başka bir mevzuatındır: «Resmî Gazete'de 26/9/2004 tarihli ve 5237
  // sayılı Kanun» alınmaz; ibare önce gelen eşleşme ibareyi önce alır («26.09.2004 tarihli, Resmî Gazete'de 12.10.2004 tarihinde
  // yayımlanan»: 12.10.2004). «N sayılı ve <tarih>» tarihi numaranındır (A_TVE); numaralı atfa değen eşleşme alınmaz (sorgulu()).
  // Uzun boşluk dizilerinde geri izleme büyümesin diye her « *» zorunlu bir karakterle biter (#35).
  var T_MUK = "\\d(?: *\\.)?(?: *'?(?:inci|nci|uncu|ncu|nc|unci)\\b)? *(?:mukerrer|muk\\b)|mukerrer|muk\\b|m *[1-9]\\b";
  var T_ETIKET = '(?:sayisi|sayi|no|nr|s)(?: *\\.)?(?: *:)? *';
  function tSon(no, ek) { return "(?![a-z'])(?!(?: *[(\\[.,\\/;:|#–—-])? *(?:" + T_MUK + '|' + no + ')' + (ek || '') + ')'; }
  var A_TVE = /sayili *(?:, *)?(?:ve +)?$/;
  // düzyazıda (tarihten sonra «tarihli», «sayısında», «yayımlanan» …) yalnızca etiketli, ayraçlı ya da «sayılı» numara; künyede her numara
  var T_DAR = tSon(T_ETIKET + "\\d|(?:ve +)?\\d+(?: *\\.|'[a-z]+)? *(?:sayi|nolu|numara)", '| *[(\\[] *\\d'), T_GENIS = tSon('(?:' + T_ETIKET + ')?(?:ve +)?\\d');
  // «… sayısında», «… tarihinde yayımlanan» sözünün hemen ardından gelen «5237 sayılı Kanun» yayımlanan mevzuatındır; etiketli numara ya da
  // bir ayırıcıdan sonra gelen «N sayılı» («… yayımlandı; 5237 sayılı») alınmaz
  var T_NO_SAYILI = "(?:ve +)?\\d+(?: *\\.|'[a-z]+)? *(?:sayi|nolu|numara)";
  var T_YAZI = tSon(T_ETIKET + '\\d', '| *[(\\[.,\\/;:|#–—-] *' + T_NO_SAYILI);
  var A_TDUZ = new RegExp('(' + A_TARIH + ')(?:' + A_HG + ')? *(?:tarih(?:li|i|inde)?|gun(?:u|lu|unde)?)\\b(?: *,)? *' + A_RG + T_DAR, 'g');
  var A_TONCE = new RegExp(A_RG_N + ' *[:,]? *(?:\\( *)?(?:(?:tarihi?|\\bt *[.:]) *:? *)?(' + A_TARIH + ')(?:' + A_HG + ')?' +
    '(?: *(?:tarih(?:li|i|inde)?|gun(?:u|lu|unde)?)\\b *(?:sayi|nusha|yayimlan)[a-z]*\\b(?! *:? *\\d+\\b(?! *(?:sayili|numarali|nolu)))' + T_YAZI +
    '|(?!(?:' + A_HG_K + ')? *(?:tarih|gun)[a-z]*\\b)' + T_GENIS + ')', 'g');
  var A_KAPA = / *\)/y;
  function tarihParcalari(t) {
    var m = t.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/) || t.match(/^(\d{1,2}) *[.\/-] *(\d{1,2}) *[.\/-] *(\d{4}|\d{2})$/);
    if (m) return m[1].length === 4 ? [m[1], +m[2], +m[3]] : [m[3], +m[2], +m[1]];
    m = t.match(new RegExp('^(\\d{1,2}) *(?:\\. *)?(' + AY_RE + ')[a-z]* *,? *(\\d{4})$'));
    return [m[3], V.aylar[m[2]], +m[1]];
  }
  // ayikla() ile aynı, ama her atıfta numarası metindeki gibi (binlik ayırıcılı) yazılmış sorgu da var: denetle() kartın notu için
  // bunu çözümler
  function sorgulu(metin) {
    var s = String(metin), f = '', ix = [], i, j, m, out = [];
    for (i = 0; i < s.length; i++) { var k = harfKatla(s.charAt(i)); for (j = 0; j < k.length; j++) { f += k.charAt(j); ix.push(i); } }
    // eşleşmenin sonu; ayraç açan atıf kapanış ayracını da alır: «Resmî Gazete (12.10.2004, 25611)»; atıftan önce açılmış ayraç alınmaz
    function bitis(m) {
      var uc = m.index + m[0].length, ac = m[0].split('(').length - m[0].split(')').length, kp;
      while (ac-- > 0) { A_KAPA.lastIndex = uc; if (!(kp = A_KAPA.exec(f))) break; uc += kp[0].length; }
      return uc;
    }
    var bul = [], ilkYil = +V.bas.slice(0, 4), sonYil = +V.son.tarih.slice(0, 4);
    // [desen, tarih (yıl/sayı desenlerinde yıl), sayı, mükerrer grupları, M<k> grupları, «S» etiketi grubu (varsa 1. grup ibareden etikete
    //  kadarki kısımdır), gün adı grubu, numaradan önce «.», «/», «-» olamaz, yıl/sayı deseni]
    [[A_DUZ, 1, 3, [4, 5, 6, 7], [], 0, 2], [A_KUNYE, 2, 4, [6], [5], 3, 0], [A_ONCE, 1, 3, [4, 5], [], 0, 2],
      [A_TERS, 3, 1, [2, 5, 6, 7], [], 0, 4, true], [A_NO, 4, 1, [3, 6], [2, 5], 0, 0],
      [A_YIL_NO, 1, 2, [4], [3], 0, 0, false, true], [A_NO_YIL, 2, 1, [4], [3], 0, 0, false, true],
      [A_YIL_TERS, 1, 2, [3, 4, 5, 6], [], 0, 0, true, true]].forEach(function (d) {
      d[0].lastIndex = 0;
      while ((m = d[0].exec(f))) {
        if (d[5] && m[d[5]] && s.charAt(ix[m.index + m[1].length]) !== 'S') continue;   // küçük «s.» sayfadır, sayı değil
        if (d[7] && m.index && /[.\/-]/.test(f.charAt(m.index - 1))) continue;   // «2004/7831 sayılı»: numara başka bir numaranın parçası
        if (d[8] && (+m[d[1]] < ilkYil || +m[d[1]] > sonYil)) continue;   // yıl kapsam dışında
        var muk = '', mk = '';
        d[3].forEach(function (g) { if (!muk && m[g]) muk = m[g]; });
        d[4].forEach(function (g) { if (!mk && m[g]) mk = m[g]; });
        if (mk) muk = 'M' + mk;
        else if (muk) muk = (mk = muk.match(/^\d/)) ? 'M' + mk[0] : 'mükerrer';
        // gün adı yalnızca sorguya girer: kart, tarihe uymayan gün adını not eder (eslesmeKarti())
        var hg = d[6] && m[d[6]] ? ' ' + m[d[6]] : '';
        var uc = bitis(m), t, yil, c, on;
        var no = +m[d[2]].replace(/\D/g, '');   // binlik ayırıcılı numara («25.611») birleştirilir
        if (d[8]) on = m[d[1]] + '/';
        else {
          t = tarihParcalari(m[d[1]]); yil = t[0];
          // iki haneli yıl, çözümleyicinin seçtiği dört haneli yıla yazılır; iki okuma da numarayla uyuşmuyorsa yazıldığı gibi kalır
          if (yil.length === 2 && (c = cozumle(iki(t[2]) + '.' + iki(t[1]) + '.' + yil + '/' + no)).tarih && !c.denendi) yil = c.tarih.slice(0, 4);
          on = iki(t[2]) + '.' + iki(t[1]) + '.' + yil + '/';
        }
        bul.push({ i: m.index, j: uc, atif: on + no + (muk ? ' ' + muk : ''),
          sorgu: on + (m[d[2]].indexOf('.') >= 0 ? m[d[2]] : no) + (muk ? ' ' + muk : '') + hg });
      }
    });
    // yalnız tarih (#39): numaralı bir atfa ya da önce bulunan bir yalnız tarih atfına değen eşleşme alınmaz (atfı bölmez, gölgelemez);
    // ibare önce gelen desen önce aranır. İki haneli yıl tek okumalıysa dört haneli yazılır.
    [A_TONCE, A_TDUZ].forEach(function (r) {
      r.lastIndex = 0;
      while ((m = r.exec(f))) {
        var i0 = m.index, uc = bitis(m), t = tarihParcalari(m[1]), yil = t[0], c, on;
        if (bul.some(function (b) { return b.i < uc && i0 < b.j; }) || A_TVE.test(f.slice(Math.max(0, i0 - 30), i0))) continue;
        if (yil.length === 2 && (c = cozumle(iki(t[2]) + '.' + iki(t[1]) + '.' + yil)).tarih && !c.adaylar) yil = c.tarih.slice(0, 4);
        on = iki(t[2]) + '.' + iki(t[1]) + '.' + yil;
        bul.push({ i: i0, j: uc, atif: on, sorgu: on + (m[2] ? ' ' + m[2] : ''), yalniz: true });
      }
    });
    bul.sort(function (a, b) { return a.i - b.i || b.j - a.j; });
    var son = -1;
    bul.forEach(function (b) {
      if (b.i < son) return;   // çakışan eşleşme: önce başlayan (eşitse uzun olan) kalır
      son = b.j;
      var bas = ix[b.i], bit = b.j < f.length ? ix[b.j] : s.length;
      out.push({ bas: bas, son: bit, metin: s.slice(bas, bit), atif: b.atif, sorgu: b.sorgu, yalniz: b.yalniz });
    });
    return out;
  }
  function ayikla(metin) {
    return sorgulu(metin).map(function (a) { return { bas: a.bas, son: a.son, metin: a.metin, atif: a.atif }; });
  }
  // yalnız tarih atfının sonucu (#39): o gün yayın varsa «tarih» (nötr: karşılaştırılacak numara yok), yoksa uyusmaz, liste dışında cozulemedi
  function tarihSonucu(t) { var b = gunBilgisi(t).tur; return b === 'asil' || b === 'istisna' ? 'tarih' : b === 'yok' ? 'uyusmaz' : 'cozulemedi'; }
  // o günün tek yayını varsa tamamlanmış atıf; mükerrer de yayımlanmışsa hangi yayın olduğu belirsizdir: null
  function tekYayin(t) {
    var b = gunBilgisi(t), p = b.liste && b.liste.length === 1 && b.liste[0];
    if (b.tur === 'asil' && D.charAt(Math.round((utc(t) - BAS) / GUN_MS)) === '1') return nokta(t) + ' tarihli ve ' + b.n + ' sayılı Resmî Gazete';
    return p ? nokta(t) + ' tarihli ve ' + p[0] + ' (' + mukAd(t, p[1]) + ') sayılı Resmî Gazete' : null;
  }
  // her atıf için ilk yanıt kartı ve sonuç: uyusur, uyusmaz, tarih (yalnız tarih) ya da cozulemedi (ilk kart nötr ya da tarih de sayı da
  // listenin sonrasında)
  function denetle(metin) {
    return sorgulu(metin).map(function (a) {
      // kart, numara metindeki gibi yazılmış sorgudan: «25.611» birleşir ve kart bunu söyler (cozumle() ile aynı okuma)
      var c = cozumle(a.sorgu), kartlar = yanitlar(a.sorgu), k = kartlar[0], sonuc = k.sinif, kopya = null, h;
      if (a.yalniz) {
        // kart arama kutusununkidir (tarihKarti(); geçersiz tarihte «Böyle bir tarih yok.»); iki haneli yılın iki okuması farklı sonuç verirse çözülemedi
        sonuc = c.gecersiz ? 'uyusmaz' : tarihSonucu(c.tarih);
        if (c.adaylar && tarihSonucu(c.adaylar[1]) !== sonuc) sonuc = 'cozulemedi';
        if (sonuc === 'tarih' && !c.adaylar) kopya = tekYayin(c.tarih);
      } else if (c.tarih && c.n > V.son.sayi && gunBilgisi(c.tarih).tur === 'sonra') { sonuc = 'cozulemedi'; k = sonrakiKarti(c.n, grupNot(c)); }
      else if (sonuc !== 'uyusur' && sonuc !== 'uyusmaz') sonuc = 'cozulemedi';
      h = +((k.href && k.href.match(/#m(\d+)$/) || [0, 0])[1]);
      if (sonuc === 'uyusur') {
        kopya = nokta(c.tarih) + ' tarihli ve ' + c.n + (h ? ' (' + mukAd(c.tarih, h) + ')' : '') + ' sayılı Resmî Gazete';
      }
      return { bas: a.bas, son: a.son, metin: a.metin, atif: a.atif, sonuc: sonuc, kart: k, kopya: kopya };
    });
  }
  // yapıştırılan metin, denetle() sonuçlarıyla işaretlenmiş güvenli HTML olarak: her parça esc() ile kaçırılır, satır sonları
  // metinde kalır (CSS white-space: pre-wrap). n. atıfın işareti (#isaret-n) sonuç listesindeki satırına (#atif-n) bağlanır;
  // sonuç renkten başka bir simgeyle ve ekran okuyucuya yazıyla da verilir.
  var SONUC_AD = { uyusur: 'uyuşuyor', uyusmaz: 'uyuşmuyor', tarih: 'yalnız tarih', cozulemedi: 'çözülemedi' },
    SIMGE = { uyusur: '✓', uyusmaz: '✕', tarih: '→', cozulemedi: '?' };
  function isaretle(metin, ds) {
    var s = String(metin), h = '', i = 0;
    ds.forEach(function (d, n) {
      n++;
      h += esc(s.slice(i, d.bas)) + '<a class="isaret ' + d.sonuc + '" id="isaret-' + n + '" href="#atif-' + n + '">' + esc(s.slice(d.bas, d.son)) +
        '<span class="isaret-simge" aria-hidden="true">' + SIMGE[d.sonuc] + '</span><span class="gizli"> (' + n + '. atıf: ' + SONUC_AD[d.sonuc] + ')</span></a>';
      i = d.son;
    });
    return h + esc(s.slice(i));
  }
  // denetle() sonuçları CSV olarak (scripts/atif.py denetim_csv() ile bayt bayt aynı): başlık satırı, atıf başına bir satır, «\n»
  // satır sonları, sonda bir satır sonu, BOM yok. Virgül, «"», CR ya da LF içeren hücre tırnak içine alınır ve «"» ikilenir.
  // «=», «+», «-», «@», sekme ya da CR ile başlayan hücrenin başına «'» eklenir: yapıştırılan metin tabloya formül sokamaz.
  // baglanti: kartın ilk bağlantısı; site içi yol (/ ile başlar) kok ile mutlak yapılır, dış adres olduğu gibi kalır.
  var CSV_BASLIK = ['sira', 'alinti', 'atif', 'sonuc', 'atif_onerisi', 'baglanti'];
  function csvHucre(x) {
    x = x == null ? '' : String(x);
    if (/^[=+\-@\t\r]/.test(x)) x = "'" + x;
    if (/[,"\r\n]/.test(x)) x = '"' + x.replace(/"/g, '""') + '"';
    return x;
  }
  function denetimCsv(ds, kok) {
    var satirlar = [CSV_BASLIK];
    ds.forEach(function (d, n) {
      var h = d.kart && d.kart.href;
      satirlar.push([n + 1, d.metin.replace(/\s+/g, ' ').trim(), d.atif, SONUC_AD[d.sonuc], d.kopya || '',
        h ? (h.charAt(0) === '/' ? kok + h : h) : '']);
    });
    return satirlar.map(function (s) { return s.map(csvHucre).join(','); }).join('\n') + '\n';
  }

  return { katla: katla, cozumle: cozumle, yanitlar: yanitlar, ayikla: ayikla, denetle: denetle, isaretle: isaretle, denetimCsv: denetimCsv,
    gunBilgisi: gunBilgisi, sayiTarihi: sayiTarihi,
    tarihKarti: tarihKarti, sayiKarti: sayiKarti, yilKarti: yilKarti, sayiUrl: sayiUrl, utc: utc, nokta: nokta, bugunIst: bugunIst, esc: esc };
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
  var DUYURU_BEKLE = 700;   // yazmaya bu kadar ara verilince özet okunur (kartlar 120 ms'de güncellenir)
  function bagla(form) {
    var giris = form.querySelector('input[name="q"]'), kutu = document.getElementById('yanitlar'), son = [], gosterilen = null, zaman, dz;
    if (!giris || !kutu) return;
    function goster() { clearTimeout(zaman); son = R.yanitlar(giris.value); gosterilen = giris.value; yerlestir(kutu, son); }
    function bildir() { clearTimeout(dz); if (gosterilen !== giris.value) goster(); duyur(ozet(kutu)); }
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

  // /denetle/: yapıştırılan metindeki bütün atıflar. Metin tarayıcıda kalır: adrese, belleğe ya da bir isteğe yazılmaz.
  var df = document.getElementById('denetle');
  if (df) {
    var alan = document.getElementById('metin'), sonucKutu = document.getElementById('denetim'), bicimler = document.getElementById('bicimler');
    var ETIKET = { uyusur: '<span aria-hidden="true">✓</span> Uyuşuyor', uyusmaz: '<span aria-hidden="true">✕</span> Uyuşmuyor',
      tarih: '<span aria-hidden="true">→</span> Yalnız tarih', cozulemedi: '<span aria-hidden="true">?</span> Çözülemedi' };
    df.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!alan.value.trim()) {
        sonucKutu.innerHTML = '<p class="ozet">Önce bir metin yapıştırın.</p>'; bicimler.hidden = true; duyur('Önce bir metin yapıştırın.', true); return;
      }
      var ds = R.denetle(alan.value), say = { uyusur: 0, uyusmaz: 0, tarih: 0, cozulemedi: 0 }, esc = R.esc;
      ds.forEach(function (d) { say[d.sonuc]++; });
      bicimler.hidden = ds.length > 0;
      sonucKutu.innerHTML = (ds.length ? '<div class="ozet-satir"><p class="ozet">' + ds.length + ' atıf bulundu: ' + say.uyusur + ' uyuşuyor, ' +
        say.uyusmaz + ' uyuşmuyor, ' + (say.tarih ? say.tarih + ' yalnız tarih, ' : '') + say.cozulemedi + ' çözülemedi.</p><button type="button" class="csv-indir">CSV olarak indir</button></div><figure class="isaretli"><figcaption class="kucuk">Metniniz; bulunan atıflar işaretli (✓ uyuşuyor, ✕ uyuşmuyor, ' +
        '→ yalnız tarih, ? çözülemedi). «Yalnız tarih»: atıfta sayı yok, o gün Resmî Gazete yayımlanmış. İşaretlenmemiş bir atıf görürseniz onu <a href="' + esc(V.onek) + '/ara/">Ara</a> sayfasında tek başına arayabilirsiniz.</figcaption>' +
        '<div class="isaretli-metin">' + R.isaretle(alan.value, ds) + '</div></figure><ol class="denetim-liste">' + ds.map(function (d, n) {
          n++;
          return '<li class="denetim-satir ' + d.sonuc + '" id="atif-' + n + '" tabindex="-1"><p class="hukum"><b>' + ETIKET[d.sonuc] + '</b> <code>' + esc(d.atif) +
            '</code> <a class="geri" href="#isaret-' + n + '">Metindeki yeri<span class="gizli"> (' + n + '. atıf)</span></a></p>' +
            '<blockquote class="alinti">' + esc(d.metin.replace(/\s+/g, ' ').trim()) + '</blockquote>' + d.kart.html +
            (d.kopya ? '<p class="satir"><code>' + esc(d.kopya) + '</code><button type="button" class="kopyala">Kopyala</button></p>' : '') + '</li>';
        }).join('') + '</ol>' : '<p class="ozet">Metinde Resmî Gazete atfı bulunamadı.</p>');
      adlandir(sonucKutu, 'denetim');
      var indir = sonucKutu.querySelector('.csv-indir');
      if (indir) indir.addEventListener('click', function () { csvIndir(ds); });
      duyur(okunan(sonucKutu.querySelector('.ozet')), true);
    });
  }
  // CSV dosyası tarayıcıda üretilir ve indirilir; hiçbir istek gönderilmez. Kartların bağlantıları V.onek'i zaten taşır, bu yüzden
  // kök yalnızca location.origin'dir (atif.py --metin --csv --kok-url <sitenin kökü> ile aynı adresler). Başa eklenen UTF-8 BOM'u
  // Excel Türkçe harfleri doğru göstersin diye yalnızca indirilen dosya taşır.
  function csvIndir(ds) {
    var blob = new Blob(['\ufeff' + R.denetimCsv(ds, location.origin)], { type: 'text/csv;charset=utf-8' });
    var adres = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = adres; a.download = 'atif-denetimi.csv'; a.hidden = true;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function () { URL.revokeObjectURL(adres); }, 1000);
    duyur('CSV indirildi', true);
  }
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
