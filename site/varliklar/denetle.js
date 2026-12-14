/* Gayriresmî Gazete — metindeki atıflar (/denetle/): çıkarıcı, denetim, işaretli metin, CSV. Bağımlılık yok.
   Yalnızca /denetle/ sayfası yükler, bul.js'ten sonra (ikisi de defer): bul.js çözümleyiciyi (kur(V)) window.rgBul'a koyar,
   bu dosya ona ayikla(), denetle(), isaretle() ve denetimCsv() ekler (genislet(R)); kartlar ve çözümleme bul.js'tedir.
   Python karşılığı scripts/atif.py ayikla(), denetle(), denetim_csv(). node: require('denetle.js')(require('bul.js')(V)). */
(function () {
  'use strict';
  function genislet(R) {
  var I = R.ic, V = I.V, D = I.D, BAS = I.BAS, GUN_MS = 864e5, AY_RE = I.AY_RE, A_TARIH = I.A_TARIH, ROMA = I.ROMA;
  var utc = R.utc, iki = I.iki, nokta = R.nokta, esc = R.esc, gunBilgisi = R.gunBilgisi, cozumle = R.cozumle, yanitlar = R.yanitlar,
    sonrakiKarti = I.sonrakiKarti, grupNot = I.grupNot, mukAd = I.mukAd;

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
  // sayı: önce binlik ayırıcılı biçim («25.611»), sonra düz numara; «.rakam» ile süren 1–2 haneli numara ve «.üç hane» ile süren numara alınmaz («25.611.000» 25, «250.000 adet» 250 değildir), «25611.1» 25611'dir
  var A_SAYI = '\\b(?:' + A_GRUP + '|\\d{1,2}(?!\\d|\\.\\d)|\\d{3,6}(?!\\d|\\.\\d{3}(?!\\d)))';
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
  // «S.»/«S:» yalnızca özgün metinde büyük S ise «sayı» sayılır (ayikla() denetler): küçük «s.» sayfa demektir. Mükerrer tireyle de
  // ayrılabilir («RG 09.07.2018/30473 - 2. Mükerrer», sayı önce künyede «RG 30473, 09.07.2018 – Mükerrer»): asıl sayı diye doğrulanmaz.
  var A_KUNYE = new RegExp('(' + A_RG_N + ' *[:,]? *(?:\\( *)?(?:(?:tarihi? *(?:ve *sayisi)?|\\bt *[.:]) *:? *)?(' + A_TARIH + ') *(?:[,/;-] *)*(?:' + A_RG + ' *)?)' +
    '(?:(?:sayisi|sayi|no) *\\.? *:? *|\\b(s) *[.:] *)?(' + A_SAYI + ')(?: *-? *m *([1-9])\\b| *(?:[-–—] *)?\\(? *(' + A_MUK + ') *\\)?)?' +
    '(?! *(?:sayili\\b|numara|nolu|no\\b|kanun(?! *(?:numarasi|no\\b))|\\.? *(?:madde|fikra|bent)))', 'g');   // sonra gelen «Kanun Numarası» yeni bir künyedir
  // ibare önce: «Resmî Gazete'nin 1 Temmuz 2012 tarihli ve 28340 sayılı nüshasında», «Resmî Gazete'de 12.10.2004 tarih ve 25611 sayı ile»
  // → tarih, sayı, mükerrer, mükerrer, mükerrer, mükerrer. Sayıdan sonra yalnızca nüsha/sayı(sında), «ile», «'de yayımlan…», kapanış
  // noktalaması, metnin sonu ya da başka bir ibare gelebilir: «Resmî Gazete'de 26/9/2004 tarihli ve 5237 sayılı Kanun» alınmaz. Sonraki
  // ibarenin ardından mükerrer geliyorsa («RG, 09.07.2018 tarihli ve 30473 sayılı Resmî Gazete (3. Mükerrer)») ibare de mükerrer de
  // atfa girer: yoksa bu eşleşme, mükerreri okuyan düzyazı eşleşmesini (A_DUZ) gölgeler ve atıf asıl sayı diye doğrulanır.
  var A_ONCE = new RegExp(A_RG_N + '(?: *,)? *(' + A_TARIH + ')(?:' + A_HG + ')? *(?:tarih(?:li|i|inde)?|gun(?:lu|unde)?)\\b(?: *,)? *(?:ve +)?(' + A_SAYI + ')(?: *\\(? *(' + A_MUK + ') *\\)?)? *' +
    "sayi(?:li)?\\b(?: *\\(? *(" + A_MUK + ") *\\)?)?(?: *" + A_RG + '(?: *\\( *(' + A_MUK + ') *\\)| *[-–—] *(' + A_MUK + '))' +
    "|(?= *(?:nusha|sayisi|sayid[ae]\\b|ile\\b|' *d[ae] +yayimlan|[.;!?)\\]»\"”]|$)| *" + A_RG + '))', 'g');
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
    '(' + A_TARIH + ')(?!(?:' + A_HG_K + ')? *(?:tarih|gun)[a-z]*\\b)(?: *-? *m *([1-9])\\b| *(?:[-–—] *)?\\(? *(' + A_MUK + ') *\\)?)?', 'g');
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
  // düzyazıda (tarihten sonra «tarihli», «sayısında», «yayımlanan» …) yalnızca etiketli, ayraçlı ya da «sayılı» numara (binlik ayırıcılı
  // da: «Resmî Gazete'nin 25.612 sayılı nüshasında»); künyede her numara
  var T_DAR = tSon(T_ETIKET + "\\d|(?:ve +)?\\d+(?:\\.\\d{3})?(?: *\\.|'[a-z]+)? *(?:sayi|nolu|numara)", '| *[(\\[] *\\d'), T_GENIS = tSon('(?:' + T_ETIKET + ')?(?:ve +)?\\d');
  // «… sayısında», «… tarihinde yayımlanan» sözünün hemen ardından gelen «5237 sayılı Kanun» yayımlanan mevzuatındır; etiketli numara ya da
  // bir ayırıcıdan sonra gelen «N sayılı» («… yayımlandı; 5237 sayılı») alınmaz
  var T_NO_SAYILI = "(?:ve +)?\\d+(?:\\.\\d{3})?(?: *\\.|'[a-z]+)? *(?:sayi|nolu|numara)";
  var T_YAZI = tSon(T_ETIKET + '\\d', '| *[(\\[.,\\/;:|#–—-] *' + T_NO_SAYILI);
  var A_TDUZ = new RegExp('(' + A_TARIH + ')(?:' + A_HG + ')? *(?:tarih(?:li|i|inde)?|gun(?:u|lu|unde)?)\\b(?: *,)? *' + A_RG + T_DAR, 'g');
  var A_TONCE = new RegExp(A_RG_N + ' *[:,]? *(?:\\( *)?(?:(?:tarihi?|\\bt *[.:]) *:? *)?(' + A_TARIH + ')(?:' + A_HG + ')?' +
    '(?: *(?:tarih(?:li|i|inde)?|gun(?:u|lu|unde)?)\\b *(?:sayi|nusha|yayimlan)[a-z]*\\b(?! *:? *\\d+\\b(?! *(?:sayili|numarali|nolu)))' + T_YAZI +
    '|(?!(?:' + A_HG_K + ')? *(?:tarih|gun)[a-z]*\\b)' + T_GENIS + ')', 'g');
  var A_KAPA = / *\)/y;
  // [yıl (yazıldığı gibi), ay, gün, ay Roma rakamıyla yazıldıysa o rakam («XII»; #43)]
  function tarihParcalari(t) {
    var m = t.match(/^(\d{4})[-.\/](\d{1,2})[-.\/](\d{1,2})$/) || t.match(/^(\d{1,2}) *[.\/-] *(\d{1,2}) *[.\/-] *(\d{4}|\d{2})$/);
    if (m) return m[1].length === 4 ? [m[1], +m[2], +m[3]] : [m[3], +m[2], +m[1]];
    if ((m = t.match(new RegExp('^(\\d{1,2}) *[. \\/-] *(' + I.ROMA_RE + ') *[. \\/-] *(\\d{4}|\\d{2})$')))) {
      var r = m[2].toUpperCase();
      return [m[3], ROMA.indexOf(r) + 1, +m[1], r];
    }
    m = t.match(new RegExp('^(\\d{1,2}) *(?:\\. *)?(' + AY_RE + ')[a-z]* *,? *(\\d{4})$'));
    return [m[3], V.aylar[m[2]], +m[1]];
  }
  // sorgunun tarihi: Roma rakamıyla yazılan ay sorguda da öyle kalır, kart bunu not eder (romaNot())
  function sorguTarihi(t, yil) { return iki(t[2]) + '.' + (t[3] || iki(t[1])) + '.' + yil; }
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
    [[A_DUZ, 1, 3, [4, 5, 6, 7], [], 0, 2], [A_KUNYE, 2, 4, [6], [5], 3, 0], [A_ONCE, 1, 3, [4, 5, 6, 7], [], 0, 2],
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
        var uc = bitis(m), t, yil, c, on, so;
        var no = +m[d[2]].replace(/\D/g, '');   // binlik ayırıcılı numara («25.611») birleştirilir
        if (d[8]) on = so = m[d[1]] + '/';
        else {
          t = tarihParcalari(m[d[1]]); yil = t[0];
          // iki haneli yıl, çözümleyicinin seçtiği dört haneli yıla yazılır; iki okuma da numarayla uyuşmuyorsa yazıldığı gibi kalır
          if (yil.length === 2 && (c = cozumle(iki(t[2]) + '.' + iki(t[1]) + '.' + yil + '/' + no)).tarih && !c.denendi) yil = c.tarih.slice(0, 4);
          on = iki(t[2]) + '.' + iki(t[1]) + '.' + yil + '/'; so = sorguTarihi(t, yil) + '/';
        }
        bul.push({ i: m.index, j: uc, atif: on + no + (muk ? ' ' + muk : ''),
          sorgu: so + (m[d[2]].indexOf('.') >= 0 ? m[d[2]] : no) + (muk ? ' ' + muk : '') + hg });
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
        bul.push({ i: i0, j: uc, atif: on, sorgu: sorguTarihi(t, yil) + (m[2] ? ' ' + m[2] : ''), yalniz: true });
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

  R.ayikla = ayikla; R.denetle = denetle; R.isaretle = isaretle; R.denetimCsv = denetimCsv;
  return R;
  }

  if (typeof module !== 'undefined' && module.exports) { module.exports = genislet; return; }

  // /denetle/: yapıştırılan metindeki bütün atıflar. Metin tarayıcıda kalır: adrese, belleğe ya da bir isteğe yazılmaz.
  var B = window.rgBul, df = document.getElementById('denetle');
  if (B && df) {
    var R = genislet(B.R), V = B.V, duyur = B.duyur, okunan = B.okunan, adlandir = B.adlandir;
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
})();
