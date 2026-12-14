#!/usr/bin/env python3
"""Resmî Gazete atıflarını komut satırından çözer: sitenin arama kutusunun (site/varliklar/bul.js) Python karşılığı.

  python3 scripts/atif.py "RG 09.11.1982/17863"             # her yanıt için bir satır (bağlantıyla)
  python3 scripts/atif.py "17863" "9 Kasım 1982" "30473 M2"  # birden çok atıf
  python3 scripts/atif.py --json "RG 08.12.2001/24670"       # yapılandırılmış yanıtlar (JSON)
  python3 scripts/atif.py --metin karar.txt                  # bir metindeki bütün atıflar (sitedeki /denetle/ sayfası)
  pbpaste | python3 scripts/atif.py --metin - --json         # metin standart girdiden
  python3 scripts/atif.py --metin karar.txt --csv > denetim.csv  # aynı denetim CSV olarak (sitedeki «CSV olarak indir»)

Yalnızca Python standart kütüphanesi ve deponun data/ dosyaları (scripts/olgular.py Veri()); ağa çıkmaz, hiçbir dosyaya
yazmaz. Çözümleyici verisi sitedekiyle aynıdır (olgular.Veri.arama_verisi(): sitede <script id="rg-veri">).

katla(), cozumle() ve yanitlar(), bul.js'teki aynı adlı işlevlerin birebir karşılığıdır: cozumle() aynı anahtarları ve
değerleri döndürür; yanitlar() aynı sırayla aynı kartları üretir, ama HTML yerine her kart bir sözlüktür (tur, sinif, href,
satirlar, notlar, baglantilar, çözülen sayi/mukerrer/tarih). tests/test_atif.py ikisini site/sinama/ örnekleriyle node
üzerinden karşılaştırır; bul.js değişirse bu dosya da aynı biçimde değişmelidir. ayikla() ve denetle() de öyle (/denetle/
çıkarıcısı site/varliklar/denetle.js; bul.js'in çözümleyicisine eklenir): bir metindeki Resmî Gazete atıflarını (yalnızca bir
Resmî Gazete ibaresine bağlı tarih + sayı; «… sayılı Kanun» değil) sırayla çıkarır. denetim_csv() de denetle.js denetimCsv() ile
aynı baytları üretir.

Bağlantılar: --json çıktısında «href» sitenin içindeki yol (ör. /sayi/17863/) ya da tam bir dış adres, «url» tam adres.
Kök adres site/ayarlar.json «kok_url»'den gelir; boşsa deponun GitHub Pages proje adresi (depo_url'den), --kok-url ile
değiştirilebilir.
"""
import argparse, bisect, datetime, functools, json, os, re, sys, unicodedata
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import olgular as O  # noqa: E402

AYARLAR = os.path.join(REPO, 'site', 'ayarlar.json')
RESMI = 'https://www.resmigazete.gov.tr/'
GUN_KATLI = ['pazartesi', 'sali', 'carsamba', 'persembe', 'cuma', 'cumartesi', 'pazar']

# JavaScript'in \s kümesi (bul.js'teki düzenli ifadeler); Python'un \s'i Unicode'da biraz farklı karakterleri kapsar.
_BOS = '\t\n\x0b\x0c\r \xa0 ' + ''.join(map(chr, range(0x2000, 0x200b))) + '    　﻿'
S = f'[{_BOS}]'


def _re(desen):
    """bul.js düzenli ifadesinin karşılığı: \\d, \\D, \\b JavaScript'teki gibi yalnız ASCII; \\s yerine S kullanılır."""
    return re.compile(desen.replace(r'\s', S), re.ASCII)


# ----------------------------------------------------------------------------- Türkçe katlama (bul.js katla())
_IZ = re.compile('[̀-ͯ]')
_KESME = re.compile('[’‘ʼ`´]')
_EK = re.compile("'[a-z]+")
_BOSLUK = re.compile(f'{S}+')


def katla(s):
    s = str(s).replace('I', 'ı').replace('İ', 'i').lower()   # toLocaleLowerCase('tr')
    s = _IZ.sub('', unicodedata.normalize('NFD', s)).replace('ı', 'i')
    s = _EK.sub('', _KESME.sub("'", s))
    return _BOSLUK.sub(' ', s).strip(_BOS)   # String.prototype.trim() aynı kümeyi siler


def harf_katla(c):
    """denetle.js harfKatla(): tek karakterin katlanmışı (boş olabilir); ayikla() yerleri korumak için karakter karakter katlar."""
    if c in 'Iİ':
        return 'i'
    if c in _BOS:
        return ' '
    if _KESME.match(c):
        return "'"
    return _IZ.sub('', unicodedata.normalize('NFD', c.lower())).replace('ı', 'i')


# ----------------------------------------------------------------------------- tarih yardımcıları
def _parca(iso):
    y, m, d = iso.split('-')
    return int(y), int(m), int(d)


def _tarih(iso):
    return datetime.date(*_parca(iso))


def gecerli(y, m, d):
    """bul.js gecerli(): Date.UTC 0–99 yıllarını 1900'e ekler, bu yüzden o yıllar geçersiz sayılır."""
    if y < 100:
        return False
    try:
        datetime.date(y, m, d)
        return True
    except ValueError:
        return False


def iso_yaz(y, m, d):
    return f'{y:04d}-{m:02d}-{d:02d}'   # bul.js yil4(): yıl hep dört hane (0999)


def hafta_gunu(iso):
    return _tarih(iso).weekday()


# Biçimler bul.js'tekiyle aynı: uzun biçimde yıl baştaki sıfırlar olmadan (1 Ocak 999), noktalı biçimde dört hane (01.01.0999).
def uzun(iso):
    y, m, d = _parca(iso)
    return f'{d} {O.AY[m - 1]} {y}'


def gunlu(iso):
    return f'{uzun(iso)} {O.GUN[hafta_gunu(iso)]}'


def nokta(iso):
    y, m, d = _parca(iso)
    return f'{d:02d}.{m:02d}.{y:04d}'


def hane(a, b):
    a, b = str(a), str(b)
    if len(a) != len(b):
        return ''
    f = [i for i in range(len(a)) if a[i] != b[i]]
    if len(f) == 1:
        return 'Tek hane farklı: yazım hatası olabilir.'
    if len(f) == 2 and f[1] == f[0] + 1 and a[f[0]] == b[f[1]] and a[f[1]] == b[f[0]]:
        return 'Rakamlar yer değiştirmiş olabilir.'
    return ''


def aile_metni(n, muk):
    if not muk:
        return 'Bu numarayla 1 yayın: asıl sayı.'
    return (f'Bu numarayla {muk + 1} yayın: asıl sayı + {"bir mükerrer" if muk == 1 else f"{muk} mükerrer"}. '
            'Aradığınız metin bir mükerrerde olabilir.')


def _kart(tur, sinif, satirlar, eylemler, notlar=(), **ek):
    """bul.js kart(): satirlar kartın paragrafları (ilk satır başlık), eylemler [etiket, href] düğmeleri; ilk düğme «href»."""
    k = {'tur': tur, 'sinif': sinif, 'alt': False, 'href': eylemler[0][1] if eylemler else None,
         'satirlar': list(satirlar), 'notlar': [x for x in notlar if x], 'baglantilar': [list(e) for e in eylemler]}
    k.update({a: d for a, d in ek.items() if d is not None})
    return k


# ----------------------------------------------------------------------------- çözümleyici
class Cozumleyici:
    """bul.js kur(V): V, olgular.Veri.arama_verisi() sözlüğü (sitede <script id="rg-veri">)."""

    def __init__(self, V):
        self.V = V
        self.D = D = V['d']
        self.N = len(D)
        self.bas = _tarih(V['bas'])
        self.P, c = [], 0
        for ch in D:
            if '1' <= ch <= '8':
                c += 1
            self.P.append(c)
        self.ek, self.muk_gunu = {}, {}   # asıl sayısından başka bir günde yayımlanan mükerrer adedi; (n, k) → tarihi
        for g, liste in V['x'].items():
            for n, k in liste:
                if k:
                    self.ek[n] = self.ek.get(n, 0) + 1
                    self.muk_gunu[(n, k)] = g
        ay_re = '|'.join(sorted(V['aylar'], key=len, reverse=True))
        self.r_tarih_ay = _re(r'(\d{1,2})\s*(?:\.\s*)?(' + ay_re + r')[a-z]*\s*,?\s*(\d{4})')
        self.r_ay = _re(r'^(?:(' + ay_re + r')[a-z]*\s+(\d{4})|(\d{1,2})\s*[./]\s*(\d{4}))\Z')
        # ayikla() desenleri (bul.js A_TARIH; denetle.js A_DUZ, A_KUNYE, A_ONCE); katlı metinde boşluklar tek ' ' olduğundan \s kullanılmaz
        # issue #43: yıl önce («2001.11.22», «2001/11/22»; cozumle() gibi: «5227/03/10/1942» sayı/gün/ay/yıldır) ve Roma rakamıyla ay («8.XII.2001», «8 XII 2001»); yakalayan grup yok
        tarih = (r'\b(?:\d{4}-\d{1,2}-\d{1,2}|(?:1[39]|20)\d\d(?:\.(?:0?[1-9]|1[0-2])\.(?!(?:0?[1-9]|1[0-2]) *\. *(?:19|20)\d\d(?!\d))|/(?:0?[1-9]|1[0-2])/(?!(?:0?[1-9]|1[0-2]) */ *(?:19|20)\d\d(?!\d)))\d{1,2}|\d{1,2} *\. *\d{1,2} *\. *' + _A_YIL
                 + r'|\d{1,2} */ *\d{1,2} */ *' + _A_YIL + r'|\d{1,2} *- *\d{1,2} *- *' + _A_YIL + r'|\d{1,2} *(?:\. *)?(?:' + ay_re + r')[a-z]* *,? *\d{4}'
                 + r'|\d{1,2}(?:(?: *\. *R *\. *| */ *R */ *| *- *R *- *)Y| +R +\d{4})'.replace('R', _ROMA_RE).replace('Y', _A_YIL) + r')(?!\d)')
        self.r_duz = _re('(' + tarih + ')(?:' + _A_HG + ')? *' + _A_TARIHLI + r'(?: *,)? *(?:ve +)?(' + _A_SAYI + r')(?: *\(? *(' + _A_MUK + r') *\)?)? *sayili\b *'
                         r'(?:\(? *(' + _A_MUK + r') *\)? *)?' + _A_RG + r'(?: *\( *(' + _A_MUK + r') *\)| *[-–—] *(' + _A_MUK + r'))?')
        # künye: 1. grup ibareden «S» etiketine kadarki kısım; «S.»/«S:» yalnızca özgün metinde büyük S ise sayıdır (ayikla()); mükerrer
        # tireyle de ayrılabilir («RG 09.07.2018/30473 - 2. Mükerrer», sayı önce künyede «RG 30473, 09.07.2018 – Mükerrer»)
        self.r_kunye = _re('(' + _A_RG_N + r' *[:,]? *(?:\( *)?(?:(?:tarihi? *(?:ve *sayisi)?|\bt *[.:]) *:? *)?(' + tarih + r') *(?:[,/;-] *)*'
                           r'(?:' + _A_RG + ' *)?)'
                           r'(?:(?:sayisi|sayi|no) *\.? *:? *|\b(s) *[.:] *)?(' + _A_SAYI + r')(?: *-? *m *([1-9])\b| *(?:[-–—] *)?\(? *(' + _A_MUK + r') *\)?)?'
                           r'(?! *(?:sayili\b|numara|nolu|no\b|kanun(?! *(?:numarasi|no\b))|\.? *(?:madde|fikra|bent)))')   # sonra gelen «Kanun Numarası» yeni bir künyedir
        # ibare önce: «Resmî Gazete'nin <tarih> tarihli ve <sayı> sayılı nüshasında»; sayıdan sonra yalnızca izin verilen sözler. Sonraki
        # ibarenin ardından mükerrer geliyorsa («RG, 09.07.2018 tarihli ve 30473 sayılı Resmî Gazete (3. Mükerrer)») ibare de mükerrer de
        # atfa girer: yoksa bu eşleşme, mükerreri okuyan düzyazı eşleşmesini (r_duz) gölgeler ve atıf asıl sayı diye doğrulanır
        self.r_once = _re(_A_RG_N + r'(?: *,)? *(' + tarih + ')(?:' + _A_HG + r')? *(?:tarih(?:li|i|inde)?|gun(?:lu|unde)?)\b(?: *,)? *(?:ve +)?(' + _A_SAYI + r')(?: *\(? *(' + _A_MUK
                          + r') *\)?)? *sayi(?:li)?\b(?: *\(? *(' + _A_MUK + r') *\)?)?'
                          r'(?: *' + _A_RG + r'(?: *\( *(' + _A_MUK + r') *\)| *[-–—] *(' + _A_MUK + r'))'
                          r"|(?= *(?:nusha|sayisi|sayid[ae]\b|ile\b|' *d[ae] +yayimlan|[.;!?)\]»\"”]|\Z)| *" + _A_RG + '))')
        # sayı önce, düzyazı (denetle.js A_TERS): «25611 sayılı ve 12.10.2004 tarihli Resmî Gazete»; ibare şarttır; numaradan önce «.», «/»,
        # «-» olamaz (sorgulu() denetler: «2004/7831 sayılı ve …»)
        self.r_ters = _re('(' + _A_SAYI + r')(?: *\(? *(' + _A_MUK + r') *\)?)? *sayili\b(?: *,)? *(?:ve +)?(' + tarih + ')(?:' + _A_HG + ')? *'
                          + _A_TARIHLI + r' *(?:\(? *(' + _A_MUK + r') *\)? *)?' + _A_RG + r'(?: *\( *(' + _A_MUK + r') *\)| *[-–—] *(' + _A_MUK + r'))?')
        # sayı önce, künye (denetle.js A_NO): «RG 25611 / 12.10.2004», «Resmî Gazete, Sayı: 25611, Tarih: 12.10.2004»; etiketsiz numara en az
        # üç hanedir (ya da binlik ayırıcılıdır); tarihten sonra ([gün adı] «tarihli», «tarihinde», «günlü» …) bir tarih sözü gelirse
        # tarih atfın değil cümlenin ya da başka bir mevzuatındır
        self.r_no = _re(_A_RG_N + r' *[:,]? *(?:\( *)?(?:(?:sayisi|sayi|no) *(?:\. *)?(?:: *)?|(?=\d{3}|[1-9]\d?\.\d{3}))(' + _A_SAYI + ')'
                        r'(?: *-? *m *([1-9])\b| *\(? *(' + _A_MUK + r') *\)?)?(?: *[,/;-] *(?:(?:tarihi?|\bt\b) *(?:\. *)?(?:: *)?)?| *(?:tarihi?|\bt\b) *(?:\. *)?(?:: *)?)'
                        '(' + tarih + ')(?!(?:' + _A_HG_K + r')? *(?:tarih|gun)[a-z]*\b)(?: *-? *m *([1-9])\b| *(?:[-–—] *)?\(? *(' + _A_MUK + r') *\)?)?')
        # yıl/sayı (denetle.js A_YIL_NO, A_NO_YIL, A_YIL_TERS; issue #37): «RG 2004/25611», ters sırada «RG 25611/2004», sayı önce düzyazı
        # «2004/25611 sayılı Resmî Gazete». İbare şarttır; yıl listenin kapsamında olmalıdır (sorgulu() denetler); yıldan sonraki numara
        # en az iki, yıldan önceki en az üç hanedir; künyede numaradan sonra «sayılı», «numara», «kanun», «madde» gelemez
        ysayi = r'\b(?:' + _A_GRUP + r'|\d{2}(?!\d|\.\d)|\d{3,6}(?!\d|\.\d{3}(?!\d)))'
        sayi3 = r'\b(?:' + _A_GRUP + r'|\d{3,6}(?!\d|\.\d{3}(?!\d)))'
        yson = (r'(?! *[./-] *\d)(?: *-? *m *([1-9])\b| *\(? *(' + _A_MUK + r') *\)?)?'
                r'(?! *(?:sayili\b|numara|nolu|no\b|kanun(?! *(?:numarasi|no\b))|\.? *(?:madde|fikra|bent)))')
        self.r_yil_no = _re(_A_RG_N + r' *[:,]? *(?:\( *)?\b(\d{4}) */ *(' + ysayi + ')' + yson)
        self.r_no_yil = _re(_A_RG_N + r' *[:,]? *(?:\( *)?(' + sayi3 + r') */ *(\d{4})(?!\d)' + yson)
        self.r_yil_ters = _re(r'\b(\d{4}) */ *(' + ysayi + r')(?: *\(? *(' + _A_MUK + r') *\)?)? *sayili\b *(?:\(? *(' + _A_MUK + r') *\)? *)?' + _A_RG
                              + r'(?: *\( *(' + _A_MUK + r') *\)| *[-–—] *(' + _A_MUK + r'))?')
        # yalnız tarih (denetle.js A_TSON, A_TDUZ, A_TONCE; issue #39): sayısız atıf, tarih ibareye bitişik olmalı. «12.10.2004 tarihli
        # Resmî Gazete'de», «12.10.2004 tarihinde Resmî Gazete'de» (→ tarih, gün adı) ve «Resmî Gazete'nin 12.10.2004 tarihli sayısında»,
        # «RG 12.10.2004», «Resmî Gazete'de 12.10.2004 tarihinde yayımlanan» (→ tarih, gün adı). Ardından mükerrer («Mükerrer», «M1»)
        # ya da bir numara gelirse alınmaz: künyede her numara, düzyazıda etiketli, ayraçlı ya da «sayılı» numara («Sayı: N», «(N)»,
        # «N sayılı», «N. sayısı»). İbareden sonraki tarihten sonra «tarihli …» gelirse (sayı, nüsha ya da «yayımlan» olmadan) tarih
        # başka bir mevzuatındır; ibare önce gelen eşleşme ibareyi önce alır. «N sayılı ve <tarih>» tarihi numaranındır
        # (_A_TVE); numaralı bir atfa değen eşleşme alınmaz (sorgulu()). Her « *» zorunlu bir karakterle biter (geri izleme; #35).
        t_muk = r"\d(?: *\.)?(?: *'?(?:inci|nci|uncu|ncu|nc|unci)\b)? *(?:mukerrer|muk\b)|mukerrer|muk\b|m *[1-9]\b"
        t_etiket = r'(?:sayisi|sayi|no|nr|s)(?: *\.)?(?: *:)? *'

        def tson(no, ek=''):
            return r"(?![a-z'])(?!(?: *[(\[.,/;:|#–—-])? *(?:" + t_muk + '|' + no + ')' + ek + ')'
        # düzyazıda (tarihten sonra «tarihli», «sayısında», «yayımlanan» …) yalnızca etiketli, ayraçlı ya da «sayılı» numara (binlik
        # ayırıcılı da: «Resmî Gazete'nin 25.612 sayılı nüshasında»); künyede her numara
        dar = tson(t_etiket + r"\d|(?:ve +)?\d+(?:\.\d{3})?(?: *\.|'[a-z]+)? *(?:sayi|nolu|numara)", r'| *[(\[] *\d')
        genis = tson('(?:' + t_etiket + r')?(?:ve +)?\d')
        # «… sayısında», «… tarihinde yayımlanan» sözünün hemen ardından gelen «5237 sayılı Kanun» yayımlanan mevzuatındır; etiketli numara ya
        # da bir ayırıcıdan sonra gelen «N sayılı» («… yayımlandı; 5237 sayılı») alınmaz
        yazi = tson(t_etiket + r'\d', r'| *[(\[.,/;:|#–—-] *(?:ve +)?\d+(?:\.\d{3})?(?: *\.|' + "'" + r'[a-z]+)? *(?:sayi|nolu|numara)')
        self.r_tduz = _re('(' + tarih + ')(?:' + _A_HG + r')? *(?:tarih(?:li|i|inde)?|gun(?:u|lu|unde)?)\b(?: *,)? *' + _A_RG + dar)
        self.r_tonce = _re(_A_RG_N + r' *[:,]? *(?:\( *)?(?:(?:tarihi?|\bt *[.:]) *:? *)?(' + tarih + ')(?:' + _A_HG + ')?'
                           r'(?: *(?:tarih(?:li|i|inde)?|gun(?:u|lu|unde)?)\b *(?:sayi|nusha|yayimlan)[a-z]*\b(?! *:? *\d+\b(?! *(?:sayili|numarali|nolu)))' + yazi
                           + '|(?!(?:' + _A_HG_K + r')? *(?:tarih|gun)[a-z]*\b)' + genis + ')')
        # cozumle(): «[<tarih> tarihli ve] 5237 sayılı [Türk Ceza] Kanunu», «2004/7 sayılı Genelge» → 1. grup önceki karakter (tarihin
        # yılı ya da «RG tarih/sayı» numarası mevzuat numarası sayılmasın diye rakam, harf, «.», «/», «-» ya da binlik işareti U+0001
        # olamaz: «RG 12.10.2004/25.611 sayılı Kanun»daki 611 mevzuat numarası değildir), 2. grup mevzuatın numarası
        self.r_mevzuat_no = _re(r'(^|[^\w./\x01-])(?:(?:' + tarih + r') *tarih(?:li|i)?\b *,? *(?:ve +)?)?((?:(?:\d{4}|[1-9]\x01\d{3}) */ *)?(?:' + _M_GRUP + r'|\d+)) *sayili +(?:(?!resmi\b|rg\b|gazete)[a-z]+ +){0,6}?'
                                r'(?:kanun|khk|cbk|bkk|karar|yonetmeli[gk]|teblig|genelge)[a-z]*\b')
        # cozumle(): etiketi önce gelen mevzuat numarası («Kanun Numarası : 5237», «KHK No: 375», «Karar Sayısı : 2004/7»; bul.js
        # MEVZUAT_ETIKET), kanunun kabul tarihi (KABUL_TARIHI) ve Düstur'un tertip/cilt numaraları (DUSTUR) sorgudan çıkarılır
        self.r_mevzuat_etiket = _re(r'\b(?:kanun|khk|kararname|cbk|karar|bkk|yonetmeli[gk]|teblig|genelge)(?:u|si|i)? +(?:numarasi|no|sayisi)\b *\.? *:? *'
                                    r'((?:(?:\d{4}|[1-9]\x01\d{3}) */ *)?(?:' + _M_GRUP + r'|\d+))(?!\d|\x01| *[./-] *\d| *(?:\. *)?(?:' + ay_re + '))')
        self.r_kabul_tarihi = _re(r'kabul +tarihi *:? *(?:' + tarih + ')')
        self.r_tarih_ay_tam = _re(r'^(\d{1,2}) *(?:\. *)?(' + ay_re + r')[a-z]* *,? *(\d{4})\Z')
        self.r_tarih_roma_tam = _re(r'^(\d{1,2}) *[. /-] *(' + _ROMA_RE + r') *[. /-] *(\d{4}|\d{2})\Z')

    # ------------------------------------------------------------------- bul.js yardımcıları
    def yol(self, p):
        return self.V['onek'] + p

    def sayi_url(self, n, k=0):
        return self.yol(f'/sayi/{n}/') + (f'#m{k}' if k else '')

    def _iso(self, j):
        return (self.bas + datetime.timedelta(days=j)).isoformat()

    def gun_bilgisi(self, iso):
        j = (_tarih(iso) - self.bas).days
        if j < 0:
            return {'tur': 'once'}
        if j >= self.N:
            return {'tur': 'sonra'}
        c = self.D[j]
        if c == '0':
            return {'tur': 'yok', 'j': j}
        if c == 'x':
            return {'tur': 'istisna', 'liste': self.V['x'][iso]}
        n = self.P[j]
        return {'tur': 'asil', 'n': n, 'muk': int(c) - 1 + self.ek.get(n, 0)}

    def sayi_tarihi(self, n):
        if n < 1 or n > self.V['son']['sayi']:
            return None
        lo = bisect.bisect_left(self.P, n)
        return {'tarih': self._iso(lo), 'muk': int(self.D[lo]) - 1 + self.ek.get(n, 0)}

    def baska_gun(self, n, k):
        return self.muk_gunu.get((n, k)) if k else None

    def komsu(self, j, yon):
        i = j + yon
        while 0 <= i < self.N:
            if self.D[i] not in '0x':
                return {'n': self.P[i], 'tarih': self._iso(i)}
            i += yon
        return None

    def kisa_adaylar(self, yy):
        """İki haneli yıl («09.11.82»): listenin kapsamındaki (ilk sayının yılı → son sayının yılı) okumaları, önce 20yy."""
        ilk, son = int(self.V['bas'][:4]), int(self.V['son']['tarih'][:4])
        a = [y for y in (2000 + yy, 1900 + yy) if ilk <= y <= son]
        return a or [2000 + yy if 2000 + yy <= son else 1900 + yy]

    def uyar(self, t, n):
        """n numaralı yayın (asıl sayı ya da yalnız mükerrer yayımlanan günün mükerreri) bu tarihte mi."""
        b = self.gun_bilgisi(t)
        return (b['tur'] == 'asil' and b['n'] == n) or (b['tur'] == 'istisna' and any(p[0] == n for p in b['liste']))

    def yakin(self, ad, n):
        """Hiçbir okuma numarayla uyuşmazsa: numaranın kendi tarihine en yakın okuma (numara listede yoksa en geç okuma)."""
        nb = self.sayi_tarihi(n)
        if not nb:
            return max(ad)
        h = _tarih(nb['tarih'])
        return min(ad, key=lambda a: abs((_tarih(a) - h).days))

    @staticmethod
    def kisa_not(s, t):
        """İki haneli yılın nasıl okunduğunu söyleyen not (t: kartın tarihi)."""
        if not s or s.get('kisa') is None:
            return ''
        y = _parca(t)[0]
        d = [x for x in (_parca(a)[0] for a in s.get('adaylar', [])) if x != y]
        if not d:
            return f"{s['kisa']} yılı {y} olarak okundu."
        if s.get('denendi'):
            return (f"{s['kisa']} yılı {min(y, d[0])} ve {max(y, d[0])} olarak denendi; ikisi de {s['n']} sayısıyla uyuşmuyor. "
                    f"Sayının kendi tarihine yakın olan {y} okumasıyla karşılaştırıldı.")
        if s.get('n'):
            return f"{s['kisa']} yılı {y} olarak okundu; {d[0]} okuması {s['n']} sayısıyla uyuşmuyor."
        return f"{s['kisa']} yılı {y} olarak okundu; {d[0]} olarak da okunabilir."

    @staticmethod
    def grup_not(s):
        """Binlik ayırıcıyla yazılmış numaranın nasıl okunduğunu söyleyen not («25.611 numarası 25611 olarak okundu.»)."""
        return f"{s['grup']} numarası {s['n']} olarak okundu." if s and s.get('grup') else ''

    @staticmethod
    def roma_not(s):
        """bul.js romaNot() (issue #43): ayın Roma rakamıyla yazıldığını söyleyen not («Ay Roma rakamıyla yazılmış (XII → Aralık).»)."""
        return f"Ay Roma rakamıyla yazılmış ({s['roma']} → {O.AY[_ROMA.index(s['roma'])]})." if s and s.get('roma') else ''

    def muk_ad(self, t, k):
        if self.V['kural'] == 'baskiyi_izle' and t is not None and t < self.V['gb'] and k == 1:
            return 'Mükerrer'
        return f'{k}. Mükerrer'

    # ------------------------------------------------------------------- ayrıştırıcı (bul.js cozumle())
    def yil_sayi(self, kalan, ilk):
        """bul.js yilSayi() (issue #37): dört haneli, binlik ayırıcısız yazılmış ve listenin kapsamındaki numara yıldır, «/»nin öteki
        yanı sayı numarasıdır: «2004/25611», ters sırada «25611/2004». Yıldan sonraki numara en az iki, yıldan önceki en az üç hanedir
        («30473/2» mükerrerdir, «12/2004» ay ve yıldır). (yıl, numara, kalanın geri kalanı) ya da None."""
        a, b = int(self.V['bas'][:4]), int(self.V['son']['tarih'][:4])

        def yil(x):
            return a <= int(x) <= b and not ilk.get(int(x))

        m = _YIL_SAYI.search(kalan)
        if m and yil(m[2]) and int(m[3]) > 0:
            return int(m[2]), m[3], kalan.replace(m[0], m[1] + ' ', 1)
        m = _SAYI_YIL.search(kalan)
        if m and yil(m[3]) and int(m[2]) > 0:
            return int(m[3]), m[2], kalan.replace(m[0], m[1] + ' ', 1)
        return None

    def cozumle(self, ham):
        V = self.V
        q, s = katla(grup_isaretle(ham)), {'ham': ham}
        if not q:
            return s
        if _MEVZUAT.search(q):
            s['mevzuat'] = True
        if _SON.search(q):
            s['son'] = True
            return s

        # «5237 sayılı Kanun» numarası ve ona ait tarih Resmî Gazete'nin sayısı ya da tarihi değildir: sorgudan çıkarılır; numara
        # binlik ayırıcıyla da yazılabilir («5.237 sayılı Kanun» → 5237)
        def mevzuat_no(m):
            if 'mevzuatNo' not in s:
                s['mevzuat'], s['mevzuatNo'] = True, _MEVZUAT_AYIRICI.sub('', m[2])
            return m[1] + ' '

        def mevzuat_etiket(m):
            if 'mevzuatNo' not in s:
                s['mevzuat'], s['mevzuatNo'] = True, _MEVZUAT_AYIRICI.sub('', m[1])
            return ' '

        def kanun_bilgisi(m):   # kabul tarihi, Düstur tertip/cilt: kanunun bilgisi, Resmî Gazete'nin değil
            s['mevzuat'] = True
            return ' '

        q = self.r_mevzuat_etiket.sub(mevzuat_etiket, self.r_mevzuat_no.sub(mevzuat_no, q))
        q = re.sub(' +', ' ', _DUSTUR.sub(kanun_bilgisi, self.r_kabul_tarihi.sub(kanun_bilgisi, q))).strip(' ')
        if not q:
            return s
        t = alt = kisa = None
        kalan, on = q, ''
        if m := _ISO.search(q):
            t = [int(m[1]), int(m[2]), int(m[3])]
        # yıl önce, noktalı ya da eğik çizgili («2001.11.22», «2001/11/22»; issue #43): ISO biçimi gibi; yıl 13xx (Rumi), 19xx ya da 20xx'tir, önünde rakam ya da ayırıcı olamaz.
        # Üçüncü parça ay olabiliyorsa (1–12) ve ardından aynı ayırıcıyla bir yıl (19xx, 20xx) geliyorsa baştaki dört hane sayıdır:
        # «RG 5227/03/10/1942» (sayı/gün/ay/yıl); «RG 1932/01/13/2001» yıl önce tarihtir
        elif m := _YIL_ONCE.search(q):
            on, t = m[1], [int(m[2]), int(m[4]), int(m[5])]
        elif m := _NOKTALI.search(q):
            t = [int(m[4]), int(m[3]), int(m[1])]
            if m[2] == '/' and int(m[1]) <= 12 and int(m[3]) <= 12 and m[1] != m[3]:
                alt = [int(m[4]), int(m[1]), int(m[3])]
        elif m := self.r_tarih_ay.search(q):
            t = [int(m[3]), V['aylar'][m[2]], int(m[1])]
        # Roma rakamıyla ay: «8.XII.2001», «22/XI/2001», «8 XII 2001», «09.XI.82»; iki yanda aynı ayırıcı, hiçbir zaman ay/gün okuması yok
        elif m := _ROMA_TARIH.search(q):
            on, s['roma'] = m[1], m[4].upper()
            t = [int(m[5]), _ROMA.index(s['roma']) + 1, int(m[2])]
            if len(m[5]) < 3:
                kisa = m[5]
        # iki haneli yıl: «09.11.82», «12/10/04»; gün ya da ay hiçbir zaman sayı numarası sayılmaz
        elif m := _NOKTALI_KISA.search(q):
            on, kisa, t = m[1], m[5], [int(m[5]), int(m[4]), int(m[2])]
            if m[3] == '/' and int(m[2]) <= 12 and int(m[4]) <= 12 and m[2] != m[4]:
                alt = [int(m[5]), int(m[2]), int(m[4])]
        if m and t:
            kalan = q.replace(m[0], on + ' ', 1)
        # işaretli binlik grupları tarih ayrıldıktan sonra, kalan kısımda birleştirilir; ilk: her numaranın kalan kısımdaki ilk yazılışı
        # (gruplu yazıldıysa «25.611», düz yazıldıysa ''): not, seçilen numaranın kendi yazılışına bağlıdır
        yazilis, kayma = {}, [0]

        def birlestir(g):
            yazilis[g.start() - kayma[0]] = g[1] + '.' + g[2]
            kayma[0] += 1
            return g[1] + g[2]

        kalan = _ISARET.sub(' ', _ISARETLI.sub(birlestir, kalan))
        ilk = {}
        for x in _RAKAM.finditer(kalan):
            ilk.setdefault(int(x[0]), yazilis.get(x.start(), ''))
        rumi = V['rumi']
        if t:
            if kisa is not None:
                ad = [y for y in self.kisa_adaylar(t[0]) if gecerli(y, t[1], t[2])]
                s['kisa'] = kisa
                t[0] = ad[0] if ad else self.kisa_adaylar(t[0])[0]
                if alt:
                    alt[0] = t[0]
                # iki okuma da kapsamda: numara verilmişse onunla seçilir (aşağıda), verilmemişse ikisi de gösterilir (yanitlar())
                if len(ad) > 1:
                    s['adaylar'] = [iso_yaz(y, t[1], t[2]) for y in ad]
            if rumi[0] <= t[0] <= rumi[1]:
                s['rumi'] = t[0]
                t[0] += rumi[2]
            if gecerli(*t):
                s['tarih'] = iso_yaz(*t)
            else:
                s['gecersiz'] = True
            if alt and gecerli(*alt):
                s['alt'] = iso_yaz(*alt)
            w = _GUN.search(kalan)
            if w:
                s['gun'] = GUN_KATLI.index(w[1])
        else:
            m = self.r_ay.search(q)
            if m:
                ay = [int(m[2]), V['aylar'][m[1]]] if m[1] else [int(m[4]), int(m[3])]
                if rumi[0] <= ay[0] <= rumi[1]:
                    ay[0] += rumi[2]
                if 1 <= ay[1] <= 12:
                    s['ay'] = ay
                    return s
            m = _YIL.search(q)
            if m:
                s['yil'] = int(m[1])
                return s
        # mükerrer işareti
        m = _MUK_SOZ.search(kalan)
        if m:
            s['k'] = int(m[2])
            kalan = kalan.replace(m[0], m[1] + ' ', 1)
        else:
            m = _MUK_M.search(kalan)
            if m:
                s['k'] = int(m[2])
                kalan = kalan.replace(m[0], ' ' + m[1] + ' ', 1)
            elif _MUK_SIRASIZ.search(kalan):
                s['k'] = 1
                s['kSirasiz'] = True
            elif not t:
                m = _MUK_BOLU.search(kalan)
                if m:
                    s['k'] = int(m[2])
                    kalan = m[1]
        # yıl/sayı atfı («RG 2004/25611», ters sırada «RG 25611/2004»): numara kalanın başına alınır, yıl s['yilAtif'] olur
        if not t:
            ys = self.yil_sayi(kalan, ilk)
            if ys:
                s['yilAtif'], kalan = ys[0], ys[1] + ' ' + ys[2]
        sayilar = [x for x in map(int, _RAKAM.findall(kalan)) if 0 < x < 1e6]
        if sayilar:
            s['n'] = sayilar[0]
            if ilk.get(s['n']):
                s['grup'] = ilk[s['n']]
        if len(sayilar) > 1 and not t:
            s['fazla'] = sayilar[1:]
        if s.get('adaylar') and s.get('n'):
            uy = [a for a in s['adaylar'] if self.uyar(a, s['n'])]
            if uy:
                s['tarih'] = uy[0]
            else:
                s['tarih'], s['denendi'] = self.yakin(s['adaylar'], s['n']), True
            if s.get('alt'):
                s['alt'] = s['tarih'][:4] + s['alt'][4:]
        return s

    # ------------------------------------------------------------------- yanıt kartları
    @staticmethod
    def muk_yok(muk, k):
        return 'Bu numaranın ' + (f'{muk} mükerreri var; {k}. mükerrer listede yok.' if muk else 'mükerreri yok.')

    def muk_kapsam(self):
        """Listenin mükerrer kapsamı tek cümlede: «listede yok», «hiç yayımlanmadı» demek değildir (EKSIKLER.md §2)."""
        return (f"Listedeki mükerrerler {nokta(self.V['gb'])} tarihinden bu yana resmî günlük sayfalardan, daha öncesi için yalnızca arşive "
                'yüklenmiş dosyalardan gelir; arşivde dosyası olmayan bir mükerrer listede de yer almaz.')

    def sayi_karti(self, n, k=0, ust=None, gn=''):
        """gn: numaranın nasıl okunduğunu söyleyen not (grup_not()), kartın sonunda."""
        b = self.sayi_tarihi(n)
        if not b:
            return self.sonraki_karti(n, gn)
        notlar = []
        if k and k > b['muk']:
            notlar.append(self.muk_yok(b['muk'], k))
        hedef = k if k and k <= b['muk'] else 0
        mt = self.baska_gun(n, hedef)
        t = mt or b['tarih']
        if mt:
            notlar.append(f"Asıl sayı {n} başka bir günde yayımlandı: {gunlu(b['tarih'])}.")
        if gn:
            notlar.append(gn)
        ad = self.muk_ad(t, hedef) if hedef else None
        satirlar = ([ust] if ust else []) + [f'Sayı {n}' + (f' · {ad}' if ad else '') + f' · {gunlu(t)}', aile_metni(n, b['muk'])]
        return _kart('sayi', '', satirlar + notlar, [[f'{n}' + (f' {ad}' if ad else '') + ' sayfasını aç', self.sayi_url(n, hedef)]],
                     notlar, sayi=n, mukerrer=hedef, mukerrer_adi=ad, tarih=t)

    def sonraki_karti(self, n, gn=''):
        son = self.V['son']
        return _kart('sayi', '', [f'Sayı {n} henüz listede yok.',
                                  f"Listedeki son sayı {son['sayi']} ({nokta(son['tarih'])}). Daha yeni sayılar için resmî siteye bakın."]
                     + ([gn] if gn else []),
                     [['Listedeki son sayı', self.sayi_url(son['sayi'])], ['resmigazete.gov.tr', RESMI]], [gn])

    def tarih_karti(self, t, s=None):
        b, V = self.gun_bilgisi(t), self.V
        ek = []
        if s and s.get('gun') is not None and s['gun'] != hafta_gunu(t):
            ek.append(f"Yazdığınız gün adı ({O.GUN[s['gun']]}) bu tarihle uyuşmuyor.")
        if s and s.get('rumi'):
            ek.append(f"Rumi {s['rumi']} yılı miladi {_parca(t)[0]} olarak okundu.")
        ek += [x for x in (self.roma_not(s), self.kisa_not(s, t)) if x]
        if b['tur'] == 'once':
            return _kart('tarih', '', [gunlu(t), V['kurulus']] + ek, [['Sayı 1', self.sayi_url(1)]], ek, tarih=t)
        if b['tur'] == 'sonra':
            son = V['son']
            return _kart('tarih', '', [gunlu(t), f"Listenin son güncellemesinden sonra: liste {nokta(son['tarih'])} tarihli "
                                                 f"{son['sayi']} numaralı sayıya kadar."] + ek,
                         [['Resmî sitede bu günün fihristi', f'{RESMI}fihrist?tarih={t}'], ['Listedeki son sayı', self.sayi_url(son['sayi'])]],
                         ek, tarih=t)
        if b['tur'] == 'yok':
            o, x = self.komsu(b['j'], -1), self.komsu(b['j'], 1)
            arada = ((f"{o['n']} ({nokta(o['tarih'])})" if o else '') + (' ve ' if o and x else '')
                     + (f"{x['n']} ({nokta(x['tarih'])})" if x else ''))
            eylem = [['Bu günün sayfası', self.yol(f'/tarih/{t}/')]]
            if o:
                eylem.append([f"‹ {o['n']}", self.sayi_url(o['n'])])
            if x:
                eylem.append([f"{x['n']} ›", self.sayi_url(x['n'])])
            return _kart('tarih', '', [f'{gunlu(t)} · yayım yok',
                                       f'Bu tarihte Resmî Gazete yayımlanmadı. Numara atlanmadı: {arada} art arda sayılar.'] + ek,
                         eylem, ek, tarih=t, yayim=False)
        if b['tur'] == 'istisna':
            n, k = b['liste'][0]
            ad = self.muk_ad(t, k)
            return _kart('tarih', '', [gunlu(t), f'Bu tarihte yalnız {n} numaralı sayının {ad} yayımlandı.'] + ek,
                         [[f'{n} {ad}', self.sayi_url(n, k)]], ek, sayi=n, mukerrer=k, mukerrer_adi=ad, tarih=t)
        return _kart('tarih', '', [f"Sayı {b['n']} · {gunlu(t)}", aile_metni(b['n'], b['muk'])] + ek,
                     [[f"{b['n']} sayfasını aç", self.sayi_url(b['n'])]], ek, sayi=b['n'], mukerrer=0, tarih=t)

    def eslesme_karti(self, t, n, s):
        b, nb, k = self.gun_bilgisi(t), self.sayi_tarihi(n), s.get('k')
        not_, rn, kn, gn = '', self.roma_not(s), self.kisa_not(s, t), self.grup_not(s)
        # tarih ile sayı uyuşsa da yazılan gün adı tarihe uymuyorsa söylenir (tarih_karti() ile aynı not); sonuç yine uyuşur
        wn = f"Yazdığınız gün adı ({O.GUN[s['gun']]}) bu tarihle uyuşmuyor." if s.get('gun') is not None and s['gun'] != hafta_gunu(t) else ''
        # yalnız mükerrer yayımlanan gün (istisna): atıftaki numara o günün mükerrerlerinden biriyse uyuşur
        if b['tur'] == 'istisna' and nb:
            bu = [p for p in b['liste'] if p[0] == n and p[1]]
            sec = 0
            if k and not s.get('kSirasiz'):
                for p in bu:
                    if p[1] == k:
                        sec = k
            elif bu:
                sec = bu[0][1]
                if len(bu) > 1:
                    not_ = f'Sıra yazılmamış; bu tarihte bu numaranın {len(bu)} mükerreri var, ilki açılıyor.'
            if sec:
                ad = self.muk_ad(t, sec)
                notlar = [f"Asıl sayı {n} başka bir günde yayımlandı: {gunlu(nb['tarih'])}.", not_, wn, rn, kn, gn]
                return _kart('eslesme', 'uyusur', ['✓ Tarih ile sayı uyuşuyor', f'Sayı {n} · {ad} · {gunlu(t)}', aile_metni(n, nb['muk'])]
                             + [x for x in notlar if x], [[f'{n} {ad} sayfasını aç', self.sayi_url(n, sec)]], notlar,
                             sayi=n, mukerrer=sec, mukerrer_adi=ad, tarih=t)
        if b['tur'] == 'asil' and b['n'] == n:
            # atıftaki mükerrer asıl sayının gününde değilse uyuşmaz (sıra yazılmamışsa bu günün ilk mükerreri seçilir)
            if k and k <= b['muk'] and self.baska_gun(n, k) and s.get('kSirasiz'):
                for j in range(1, b['muk'] + 1):
                    if not self.baska_gun(n, j):
                        k = j
                        break
            if not (k and k <= b['muk'] and self.baska_gun(n, k)):
                # atıftaki mükerrer listede yok: tarih ile asıl sayı uyuşsa da atıf doğrulanamaz; nötr kart, asıl sayının sayfası (issue #37)
                if k and k > b['muk']:
                    notlar = [self.muk_yok(b['muk'], k), self.muk_kapsam(), wn, rn, kn, gn]
                    return _kart('eslesme', '', ['Tarih ile asıl sayı uyuşuyor; atıftaki mükerrer listede yok', f'Sayı {n} · {gunlu(t)}',
                                                 aile_metni(n, b['muk'])] + [x for x in notlar if x],
                                 [[f'{n} sayfasını aç', self.sayi_url(n)]], notlar, sayi=n, mukerrer=0, tarih=t)
                if s.get('kSirasiz') and b['muk'] > 1:
                    not_ = f"Sıra yazılmamış; bu numaranın {b['muk']} mükerreri var, ilki açılıyor."
                h = k if k and k <= b['muk'] else 0
                ad = self.muk_ad(t, h) if h else None
                return _kart('eslesme', 'uyusur', ['✓ Tarih ile sayı uyuşuyor', f'Sayı {n}' + (f' · {ad}' if ad else '') + f' · {gunlu(t)}',
                                                   aile_metni(n, b['muk'])] + [x for x in (not_, wn, rn, kn, gn) if x],
                             [[f'{n}' + (f' {ad}' if ad else '') + ' sayfasını aç', self.sayi_url(n, h)]], [not_, wn, rn, kn, gn],
                             sayi=n, mukerrer=h, mukerrer_adi=ad, tarih=t)
        satirlar, eylem, notlar = [], [], []
        mt = self.baska_gun(n, k) if nb and k and k <= nb['muk'] else None
        if mt:
            satirlar.append(f'{n} {self.muk_ad(mt, k)} → {gunlu(mt)}')
            eylem.append([f'{n} {self.muk_ad(mt, k)} sayfasını aç', self.sayi_url(n, k)])
        if nb:
            satirlar.append(f"{n} sayılı Resmî Gazete → {gunlu(nb['tarih'])}")
            eylem.append([f'{n} sayısını aç', self.sayi_url(n)])
        else:
            satirlar.append(f"{n} numaralı sayı listede yok (son sayı {self.V['son']['sayi']}).")
        tarihteki = None
        if b['tur'] == 'asil' and b['n'] == n:
            satirlar.append(f'{nokta(t)} tarihinde {n} numaralı asıl sayı yayımlandı; {self.muk_ad(mt, k).lower()} o gün yayımlanmadı.')
            tarihteki = n
        elif b['tur'] == 'asil':
            tarihteki = b['n']
            satirlar.append(f"{nokta(t)} tarihli sayı → {b['n']}")
            eylem.append([f"{b['n']} sayısını aç", self.sayi_url(b['n'])])
            ipucu = hane(n, b['n'])
            if ipucu:
                satirlar.append(ipucu)
                notlar.append(ipucu)
        elif b['tur'] == 'yok':
            satirlar.append(f'{nokta(t)} tarihinde yayım yok.')
            eylem.append(['Bu günün sayfası', self.yol(f'/tarih/{t}/')])
        elif b['tur'] == 'istisna':
            satirlar.append(f"{nokta(t)} tarihinde yalnız {b['liste'][0][0]} numaralı sayının mükerreri yayımlandı.")
        else:
            satirlar.append(f'{nokta(t)} listenin kapsamı dışında.')
        for x in (rn, kn, gn):
            if x:
                satirlar.append(x)
                notlar.append(x)
        # çözülen değerler: atıftaki numaranın kendi yayını (ilk bağlantının açtığı sayfa)
        ek = {}
        if nb:
            ek = {'sayi': n, 'mukerrer': k if mt else 0, 'mukerrer_adi': self.muk_ad(mt, k) if mt else None, 'tarih': mt or nb['tarih']}
        return _kart('eslesme', 'uyusmaz', ['✕ Tarih ile sayı uyuşmuyor'] + satirlar, eylem, notlar,
                     atif_tarihi=t, tarihteki_sayi=tarihteki, **ek)

    def yil_sayi_karti(self, y, n, s):
        """bul.js yilSayiKarti() (issue #37): yalnız yıl verildiği için tarih karşılaştırılamaz. Numaranın (ya da atıftaki mükerrerin)
        yayım yılı atıftaki yılsa nötr kart «yıl uyuşuyor» der (✓ değil); değilse ✕: numaranın gerçek tarihi ve atıftaki yıl. Yılın
        bir sayı numarası olarak okunuşu yalnızca ✕ kartında, ikincil bir satır olarak verilir."""
        nb, k, gn, yb = self.sayi_tarihi(n), s.get('k'), self.grup_not(s), self.sayi_tarihi(y)
        if not nb and y >= int(self.V['son']['tarih'][:4]):
            return self.sonraki_karti(n, gn)   # numara listenin sonrasında, yıl listenin son yılı
        satirlar, eylem, notlar, ek = [], [], [], {}
        if nb:
            h = k if k and k <= nb['muk'] else 0
            mt = self.baska_gun(n, h)
            t = mt or nb['tarih']
            ad = self.muk_ad(t, h) if h else None
            if _parca(t)[0] == y:
                if mt:
                    notlar.append(f"Asıl sayı {n} başka bir günde yayımlandı: {gunlu(nb['tarih'])}.")
                if k and k > nb['muk']:
                    notlar += [self.muk_yok(nb['muk'], k), self.muk_kapsam()]
                elif s.get('kSirasiz') and nb['muk'] > 1:
                    notlar.append(f"Sıra yazılmamış; bu numaranın {nb['muk']} mükerreri var, ilki açılıyor.")
                notlar.append(f'Atıfta tarih yerine yalnız yıl var ({y}); gün ve ay karşılaştırılamadı.')
                if gn:
                    notlar.append(gn)
                baslik = 'Yıl ile asıl sayı uyuşuyor; atıftaki mükerrer listede yok' if k and k > nb['muk'] else 'Yıl ile sayı uyuşuyor'
                return _kart('eslesme', '', [baslik, f'Sayı {n}' + (f' · {ad}' if ad else '') + f' · {gunlu(t)}', aile_metni(n, nb['muk'])] + notlar,
                             [[f'{n}' + (f' {ad}' if ad else '') + ' sayfasını aç', self.sayi_url(n, h)]], notlar,
                             sayi=n, mukerrer=h, mukerrer_adi=ad, tarih=t, atif_yili=y)
            if mt:
                satirlar.append(f'{n} {ad} → {gunlu(mt)}')
                eylem.append([f'{n} {ad} sayfasını aç', self.sayi_url(n, h)])
            satirlar.append(f"{n} sayılı Resmî Gazete → {gunlu(nb['tarih'])}")
            eylem.append([f'{n} sayısını aç', self.sayi_url(n)])
            if k and k > nb['muk']:
                satirlar.append(self.muk_yok(nb['muk'], k))
                notlar.append(satirlar[-1])
            satirlar.append(f'Atıftaki yıl: {y}.')
            ipucu = hane(y, _parca(t)[0])
            if ipucu:
                satirlar.append(ipucu)
                notlar.append(ipucu)
            ek = {'sayi': n, 'mukerrer': h if mt else 0, 'mukerrer_adi': ad if mt else None, 'tarih': t if mt else nb['tarih']}
        else:
            satirlar += [f"{n} numaralı sayı listede yok (son sayı {self.V['son']['sayi']}).", f'Atıftaki yıl: {y}.']
            eylem.append([f'{y} listesi', self.yol(f'/yil/{y}/')])
        if yb:
            satirlar.append(f"{y} sayı numarası olarak okunursa: Sayı {y} → {gunlu(yb['tarih'])}.")
            eylem.append([f'{y} sayısını aç', self.sayi_url(y)])
        if gn:
            satirlar.append(gn)
            notlar.append(gn)
        return _kart('eslesme', 'uyusmaz', ['✕ Yıl ile sayı uyuşmuyor'] + satirlar, eylem, notlar, atif_yili=y, **ek)

    def yil_karti(self, y, ay=None):
        ilk, son = int(self.V['bas'][:4]), int(self.V['son']['tarih'][:4])
        if y < ilk or y > son:
            return _kart('yil', '', [f'{y}' + (f' {O.AY[ay - 1]}' if ay else ''), f'Liste {ilk}–{son} yıllarını kapsıyor.'], [],
                         yil=y, ay=ay)
        on = f'{O.AY[ay - 1]} ' if ay else ''
        return _kart('yil', '', [f'{on}{y} yılı', 'O yılın bütün sayıları, ay ay.'],
                     [[f'{on}{y} listesi', self.yol(f'/yil/{y}/') + (f'#{O.AY_SLUG[ay - 1]}' if ay else '')]], yil=y, ay=ay)

    def yardim_karti(self, mevzuat, no=None):
        ornek = ('Örnek biçimler: bir sayı numarası, «gün ay yıl», «gg.aa.yyyy» ya da «gg.aa.yy» biçiminde bir tarih, «tarih/sayı» '
                 'biçiminde bir atıf, «numara M1» biçiminde bir mükerrer.')
        if mevzuat:
            ust = [f'{no} bir kanun ya da karar numarası gibi görünüyor, Resmî Gazete sayısı değil.'] if no else []
            return _kart('yardim', '', ust + ['Kanun ya da karar numarasıyla arama henüz yok.',
                                              "Resmî Gazete'nin tarihini ya da sayısını yazın; kanun metinleri için mevzuat.gov.tr.", ornek],
                         [['mevzuat.gov.tr', 'https://www.mevzuat.gov.tr/']])
        return _kart('yardim', '', ['Bunu çözemedik.', ornek], [['Yıllar', self.yol('/yil/')]])

    def yanitlar(self, ham):
        V = self.V
        s, out = self.cozumle(ham), []
        if not katla(ham):
            return out
        if s.get('son'):
            return [self.sayi_karti(V['son']['sayi'], 0, f"Listedeki son sayı ({nokta(V['son']['tarih'])})")]
        if s.get('tarih') and s.get('n'):
            out.append(self.eslesme_karti(s['tarih'], s['n'], s))
        elif s.get('yilAtif'):
            out.append(self.yil_sayi_karti(s['yilAtif'], s['n'], s))
        elif s.get('tarih'):
            out.append(self.tarih_karti(s['tarih'], s))
            if s.get('adaylar'):   # iki haneli yılın iki okuması da kapsamda, numara yok
                out.append(self.tarih_karti(s['adaylar'][1], s))
        elif s.get('ay'):
            out.append(self.yil_karti(*s['ay']))
        elif s.get('yil'):
            out.append(self.yil_karti(s['yil']))
        elif s.get('n'):
            ilk, son = int(V['bas'][:4]), int(V['son']['tarih'][:4])
            # binlik ayırıcıyla yazılan numara («1.982») yıl değildir
            if not s.get('k') and ilk <= s['n'] <= son and not s.get('fazla') and not s.get('grup'):
                out.append(self.yil_karti(s['n']))
            out.append(self.sayi_karti(s['n'], s.get('k'), None, self.grup_not(s)))
        if s.get('alt') and s['alt'] != s.get('tarih'):
            a = self.tarih_karti(s['alt'], {'kisa': s['kisa']} if 'kisa' in s else None)
            a['alt'] = True
            a['satirlar'].insert(0, 'Ay/gün olarak okunursa:')
            out.append(a)
        if s.get('gecersiz'):
            out.insert(0, _kart('gecersiz', 'uyusmaz', ['Böyle bir tarih yok.'], []))
        if s.get('mevzuat'):
            out.append(self.yardim_karti(True, s.get('mevzuatNo')))
        if not out:
            out.append(self.yardim_karti(False))
        return out

    # ------------------------------------------------------------------- metindeki atıflar (denetle.js ayikla(), denetle())
    def tarih_parcalari(self, t):
        """(yıl (yazıldığı gibi), ay, gün, ay Roma rakamıyla yazıldıysa o rakam («XII»; issue #43) ya da None)."""
        m = _A_ISO.search(t) or _A_NOKTALI.search(t)
        if m:
            return (m[1], int(m[2]), int(m[3]), None) if len(m[1]) == 4 else (m[3], int(m[2]), int(m[1]), None)
        if m := self.r_tarih_roma_tam.search(t):
            r = m[2].upper()
            return (m[3], _ROMA.index(r) + 1, int(m[1]), r)
        m = self.r_tarih_ay_tam.search(t)
        return (m[3], self.V['aylar'][m[2]], int(m[1]), None)

    def ayikla(self, metin):
        """Metindeki Resmî Gazete atıfları, metin sırasıyla: [{bas, son, metin, atif}]. bas/son özgün metindeki yerlerdir
        (Python kod noktası sayar, JavaScript UTF-16 birimi: astral karakterli metinlerde yerler farklıdır, alıntı aynıdır)."""
        return [{k: a[k] for k in ('bas', 'son', 'metin', 'atif')} for a in self.sorgulu(metin)]

    def sorgulu(self, metin):
        """denetle.js sorgulu(): ayikla() ile aynı, ama her atıfta numarası metindeki gibi (binlik ayırıcılı) yazılmış sorgu da var;
        denetle() kartın notu için bunu çözümler."""
        s, f, ix = str(metin), [], []
        for i, c in enumerate(s):
            for k in harf_katla(c):
                f.append(k)
                ix.append(i)
        f = ''.join(f)
        bul, ilk_yil, son_yil = [], int(self.V['bas'][:4]), int(self.V['son']['tarih'][:4])

        def bitis(m):
            # eşleşmenin sonu; ayraç açan atıf kapanış ayracını da alır: «Resmî Gazete (12.10.2004, 25611)»; atıftan önce açılmış ayraç alınmaz
            uc, ac = m.end(), m[0].count('(') - m[0].count(')')
            while ac > 0 and (kp := _A_KAPA.match(f, uc)):
                uc, ac = kp.end(), ac - 1
            return uc

        # (desen, tarih (yıl/sayı desenlerinde yıl), sayı, mükerrer grupları, M<k> grupları, «S» etiketi grubu (varsa 1. grup ibareden
        # etikete kadarki kısımdır), gün adı grubu, numaradan önce «.», «/», «-» olamaz, yıl/sayı deseni)
        for desen, gt, gs, gm, gk, ge, gg, sol, yilli in (
                (self.r_duz, 1, 3, (4, 5, 6, 7), (), 0, 2, False, False), (self.r_kunye, 2, 4, (6,), (5,), 3, 0, False, False),
                (self.r_once, 1, 3, (4, 5, 6, 7), (), 0, 2, False, False), (self.r_ters, 3, 1, (2, 5, 6, 7), (), 0, 4, True, False),
                (self.r_no, 4, 1, (3, 6), (2, 5), 0, 0, False, False), (self.r_yil_no, 1, 2, (4,), (3,), 0, 0, False, True),
                (self.r_no_yil, 2, 1, (4,), (3,), 0, 0, False, True), (self.r_yil_ters, 1, 2, (3, 4, 5, 6), (), 0, 0, True, True)):
            for m in desen.finditer(f):
                if ge and m[ge] and s[ix[m.start() + len(m[1])]] != 'S':
                    continue   # küçük «s.» sayfadır, sayı değil
                if sol and m.start() and f[m.start() - 1] in './-':
                    continue   # «2004/7831 sayılı»: numara başka bir numaranın parçası
                if yilli and not ilk_yil <= int(m[gt]) <= son_yil:
                    continue   # yıl listenin kapsamı dışında: yıl/sayı atfı değil
                muk = next((m[g] for g in gm if m[g]), '')
                mk = next((m[g] for g in gk if m[g]), '')
                if mk:
                    muk = 'M' + mk
                elif muk:
                    muk = 'M' + muk[0] if muk[0] in '0123456789' else 'mükerrer'
                no = int(_RAKAM_DISI.sub('', m[gs]))   # binlik ayırıcılı numara («25.611») birleştirilir
                if yilli:
                    on = so = f'{m[gt]}/'   # yıl/sayı: atıf «yıl/sayı» biçiminde (ters sırada yazılmış olsa da)
                else:
                    y, ay, gun, rom = self.tarih_parcalari(m[gt])
                    # iki haneli yıl, çözümleyicinin seçtiği dört haneli yıla yazılır; iki okuma da numarayla uyuşmuyorsa yazıldığı gibi kalır
                    if len(y) == 2:
                        c = self.cozumle(f'{gun:02d}.{ay:02d}.{y}/{no}')
                        if c.get('tarih') and not c.get('denendi'):
                            y = c['tarih'][:4]
                    on = f'{gun:02d}.{ay:02d}.{y}/'
                    # Roma rakamıyla yazılan ay sorguda da öyle kalır: kart bunu not eder (roma_not())
                    so = f'{gun:02d}.{rom or f"{ay:02d}"}.{y}/'
                bul.append({'i': m.start(), 'j': bitis(m), 'atif': f'{on}{no}' + (f' {muk}' if muk else ''),
                            'sorgu': f'{so}{m[gs] if "." in m[gs] else no}' + (f' {muk}' if muk else '')
                            # gün adı yalnızca sorguya girer: kart, tarihe uymayan gün adını not eder (eslesme_karti())
                            + (f' {m[gg]}' if gg and m[gg] else '')})
        # yalnız tarih (issue #39): numaralı bir atfa ya da önce bulunan bir yalnız tarih atfına değen eşleşme alınmaz (atfı bölmez,
        # gölgelemez); ibare önce gelen desen önce aranır. İki haneli yıl tek okumalıysa dört haneli yazılır
        for desen in (self.r_tonce, self.r_tduz):
            for m in desen.finditer(f):
                i0, uc = m.start(), bitis(m)
                if any(b['i'] < uc and i0 < b['j'] for b in bul) or _A_TVE.search(f[max(0, i0 - 30):i0]):
                    continue
                y, ay, gun, rom = self.tarih_parcalari(m[1])
                if len(y) == 2:
                    c = self.cozumle(f'{gun:02d}.{ay:02d}.{y}')
                    if c.get('tarih') and not c.get('adaylar'):
                        y = c['tarih'][:4]
                on = f'{gun:02d}.{ay:02d}.{y}'
                bul.append({'i': i0, 'j': uc, 'atif': on, 'sorgu': f'{gun:02d}.{rom or f"{ay:02d}"}.{y}' + (f' {m[2]}' if m[2] else ''),
                            'yalniz': True})
        bul.sort(key=lambda b: (b['i'], -b['j']))
        out, son = [], -1
        for b in bul:
            if b['i'] < son:   # çakışan eşleşme: önce başlayan (eşitse uzun olan) kalır
                continue
            son = b['j']
            bas, bit = ix[b['i']], ix[b['j']] if b['j'] < len(f) else len(s)
            out.append({'bas': bas, 'son': bit, 'metin': s[bas:bit], 'atif': b['atif'], 'sorgu': b['sorgu'], 'yalniz': b.get('yalniz', False)})
        return out

    def tarih_sonucu(self, t):
        """denetle.js tarihSonucu() (issue #39): yalnız tarih atfında o gün yayın varsa «tarih» (nötr: karşılaştırılacak numara yok), yayım
        yoksa uyusmaz, listenin dışındaysa cozulemedi."""
        b = self.gun_bilgisi(t)['tur']
        return 'tarih' if b in ('asil', 'istisna') else 'uyusmaz' if b == 'yok' else 'cozulemedi'

    def tek_yayin(self, t):
        """denetle.js tekYayin(): o günün tek yayını varsa tamamlanmış atıf; mükerrer de yayımlanmışsa hangi yayın olduğu belirsizdir: None."""
        b = self.gun_bilgisi(t)
        if b['tur'] == 'asil' and self.D[(_tarih(t) - self.bas).days] == '1':
            return f"{nokta(t)} tarihli ve {b['n']} sayılı Resmî Gazete"
        if b['tur'] == 'istisna' and len(b['liste']) == 1:
            n, k = b['liste'][0]
            return f'{nokta(t)} tarihli ve {n} ({self.muk_ad(t, k)}) sayılı Resmî Gazete'
        return None

    def denetle(self, metin):
        """Her atıf için ilk yanıt kartı ve sonuç: uyusur, uyusmaz, tarih (yalnız tarih) ya da cozulemedi. Çözülemeyen: ilk kartı nötr
        olan atıf (istenen mükerrer listede yok, yıl/sayı atfında yalnız yıl uyuşuyor) ve tarihi de sayısı da listenin sonrasında kalan
        atıf. Yalnız tarih atfı (issue #39): o gün yayın varsa «tarih», yoksa uyusmaz, liste dışındaysa çözülemedi."""
        out = []
        for a in self.sorgulu(metin):
            # kart, numara metindeki gibi yazılmış sorgudan: «25.611» birleşir ve kart bunu söyler (cozumle() ile aynı okuma)
            q, yalniz = a.pop('sorgu'), a.pop('yalniz')
            c = self.cozumle(q)
            k = self.yanitlar(q)[0]
            sonuc, kopya = k['sinif'], None
            if yalniz:
                # kart arama kutusununkidir (tarih_karti(); geçersiz tarihte «Böyle bir tarih yok.»); iki haneli yılın iki okuması farklı
                # sonuç verirse çözülemedi
                sonuc = 'uyusmaz' if c.get('gecersiz') else self.tarih_sonucu(c['tarih'])
                if c.get('adaylar') and self.tarih_sonucu(c['adaylar'][1]) != sonuc:
                    sonuc = 'cozulemedi'
                if sonuc == 'tarih' and not c.get('adaylar'):
                    kopya = self.tek_yayin(c['tarih'])
            elif c.get('tarih') and c.get('n', 0) > self.V['son']['sayi'] and self.gun_bilgisi(c['tarih'])['tur'] == 'sonra':
                sonuc, k = 'cozulemedi', self.sonraki_karti(c['n'], self.grup_not(c))
            elif sonuc not in ('uyusur', 'uyusmaz'):
                sonuc = 'cozulemedi'
            m = re.search(r'#m(\d+)\Z', k['href'] or '')
            h = int(m[1]) if m else 0
            if sonuc == 'uyusur':
                kopya = (f"{nokta(c['tarih'])} tarihli ve {c['n']}" + (f" ({self.muk_ad(c['tarih'], h)})" if h else '')
                         + ' sayılı Resmî Gazete')
            out.append({**a, 'sonuc': sonuc, 'kart': k, 'kopya': kopya})
        return out


# ayikla(): katlı metinde (harf_katla) sayı, mükerrer işareti ve Resmî Gazete ibaresi
# sayı: önce binlik ayırıcılı biçim («25.611»; denetle.js A_GRUP, A_SAYI), sonra düz numara; «.rakam» ile süren 1–2 haneli numara
# ve «.üç hane» ile süren numara alınmaz («25.611.000» 25, «250.000 adet» 250 değildir), «25611.1» 25611'dir
_A_GRUP = r'[1-9]\d?\.\d{3}(?!\d|\.\d| \d{3}(?!\d))'
_A_SAYI = r'\b(?:' + _A_GRUP + r'|\d{1,2}(?!\d|\.\d)|\d{3,6}(?!\d|\.\d{3}(?!\d)))'
_A_YIL = r'(?:\d{4}|\d{2})'   # iki haneli yıl da: «12.10.04 tarihli ve 25611 sayılı Resmî Gazete»
_A_KAPA = re.compile(r' *\)')
_A_TVE = re.compile(r'sayili *(?:, *)?(?:ve +)?\Z')   # «2004/7831 sayılı ve <tarih> tarihli»: tarih numaranındır (denetle.js A_TVE)
_A_MUK = r"(?:\d *\.? *(?:'? *(?:inci|nci|uncu|ncu|nc|unci)\b)? *)?(?:mukerrer[a-z]*|muk\b\.?)"   # «Mük.» kısaltması da
_A_RG = (r"(?:\bresmi *gazete[a-z]*(?:'[a-z]+)?|\br *\. *gazete[a-z]*(?:'[a-z]+)?|\br *\. *g\b\.?(?:'[a-z]+)?|\brg\b(?:'[a-z]+)?|"
         r"\bceride-?i? *resmiye[a-z]*(?:'[a-z]+)?)")
# atfı başlatan ibare noktalı da yazılabilir («RG. 12.10.2004/25611»); yalnızca ibareden sonra tarih ya da sayı gelen desenlerde (denetle.js A_RG_N)
_A_RG_N = _A_RG.replace(r"\brg\b(?:'[a-z]+)?", r"\brg\b(?:'[a-z]+|\.)?")
# tarihle «tarihli» arasındaki gün adı (denetle.js A_HG); «(?: *,)? *»: boşluklar tek bir biçimde bölünür (geri izleme küpe çıkmaz)
_A_HG = r'(?: *,)? *(pazartesi|cumartesi|carsamba|persembe|pazar|sali|cuma)\b'
_A_HG_K = r'(?: *,)? *(?:pazartesi|cumartesi|carsamba|persembe|pazar|sali|cuma)\b'   # yakalamayan
_A_TARIHLI = r'(?:tarih(?:li|i)?|gun(?:lu)?)\b'   # «tarihli», «tarih», «günlü», «gün»
_A_ISO = _re(r'^(\d{4})[-./](\d{1,2})[-./](\d{1,2})\Z')   # yıl önce: ISO, «2001.11.22», «2001/11/22» (issue #43)
_A_NOKTALI = _re(r'^(\d{1,2}) *[./-] *(\d{1,2}) *[./-] *(\d{4}|\d{2})\Z')
_MEVZUAT = _re(r'\b(kanun|kanunu|karari|kararname|khk|cbk|yonetmelik|teblig|genelge)\b')
_DUSTUR = _re(r'(?:tertip|cilt) *\.? *:? *\d+(?!\d)')
_SON = _re(r'^(son|en son|sonuncu|son sayi|bugun|bugunku|guncel)\Z')
_ISO = _re(r'(\d{4})-(\d{1,2})-(\d{1,2})')
_NOKTALI = _re(r'(\d{1,2})\s*([./-])\s*(\d{1,2})\s*\2\s*(\d{4})')
# issue #43 (bul.js ROMA, ROMA_RE): yıl önce noktalı ya da eğik çizgili tarih; Roma rakamıyla ay, yalnız gün-ay-yıl üçlüsünün ortasında
_YIL_ONCE = _re(r'(^|[^\d./-])((?:1[39]|20)\d\d)([./])(0?[1-9]|1[0-2])\3(?!(?:0?[1-9]|1[0-2]) *\3 *(?:19|20)\d\d(?!\d))(\d{1,2})(?!\d)')
_ROMA = 'I II III IV V VI VII VIII IX X XI XII'.split()
_ROMA_RE = r'(?:i[vx]|v?i{1,3}|v|xi{0,2})(?![a-z])'
# boşlukla ayrılmışsa yıl dört hanedir: «3 X 28» bir çarpımdır
_ROMA_TARIH = _re(r'(^|\D)(\d{1,2}) *([./-]|(?= +' + _ROMA_RE + r' +\d{4}) ) *(' + _ROMA_RE + r') *\3 *(\d{4}|\d{2})(?!\d)')
_NOKTALI_KISA = _re(r'(^|\D)(\d{1,2})\s*([./-])\s*(\d{1,2})\s*\3\s*(\d{2})(?!\d)')
_YIL = _re(r'^(\d{4})\s*(?:yili|yil)\Z')
_GUN = _re(r'\b(pazartesi|cumartesi|carsamba|persembe|pazar|sali|cuma)\b')
_MUK_SOZ = _re(r'(^|\D)(\d)\s*\.?\s*(?:inci|nci|uncu|ncu|nc)?\s*(?:mukerrer|muk\b)')   # «Mük.» kısaltması da
_MUK_SIRASIZ = _re(r'mukerrer|\bmuk\b')
_MUK_M = _re(r'(\d+)\s*[- ]?\s*m\s*(\d)\b')
_MUK_BOLU = _re(r'^\s*(\d{1,5})\s*/\s*(\d)\s*\Z')
_YIL_SAYI = _re(r'(^|[^\d/])(\d{4})\s*/\s*(\d{2,6})(?!\d)')   # «2004/25611» (bul.js yilSayi())
_SAYI_YIL = _re(r'(^|[^\d/])(\d{3,6})\s*/\s*(\d{4})(?!\d)')   # «25611/2004»
_RAKAM = _re(r'\d+')
_RAKAM_DISI = _re(r'\D')
_RAKAMLAR = '0123456789'
# binlik ayırıcılı numara (bul.js GRUPLU, grupIsaretle()): 0 ile başlamayan 1–2 hane, tek «.», tam üç hane; ayırıcı yalnızca noktadır, boşlukla
# ayrılmış iki sayı («RG 19.09.1923/25 102. sayfa») birleştirilmez. Arkasından rakam, «.rakam» ya da «boşluk + üç hane» gelmez (tek
# grup). Geçerli ayırıcı katlamadan önce bir işarete (U+0001) çevrilir. İşaret rakam da tarih ayırıcısı da değildir: tarih işaretli
# sorgudan ayrılır, birleşen numara tarih oluşturamaz; mevzuat numarası işaretli grubu tanır. Sorguda zaten bulunan U+0001/U+0002
# önce boşluğa çevrilir: yapıştırılan bir denetim karakteri işaret sanılmaz.
_GRUPLU = re.compile('([1-9]\\d?)\\.(\\d{3})(?!\\d|\\.\\d|[ \xa0\u202f]\\d{3}(?!\\d))', re.ASCII)
_M_GRUP = r'[1-9]\d?\x01\d{3}'
_ISARETLI = re.compile(r'([1-9]\d?)\x01(\d{3})', re.ASCII)
_ISARET = re.compile('\x01')
_DENETIM = re.compile('[\x01\x02]')
_MEVZUAT_AYIRICI = re.compile('[ \x01]')


def grup_isaretle(ham):
    """bul.js grupIsaretle(): geçerli binlik ayırıcısı işarete çevrilir; daha uzun bir sayının ya da tarihin parçası çevrilmez."""
    def isaretle(g):
        i, h = g.start(), g.string
        if i and (h[i - 1] in _RAKAMLAR or (h[i - 1] == '.' and i > 1 and h[i - 2] in _RAKAMLAR)):
            return g[0]
        return g[1] + '\x01' + g[2]
    return _GRUPLU.sub(isaretle, _DENETIM.sub(' ', str(ham)))


# ----------------------------------------------------------------------------- varsayılan veri ve kök adres
def ayarlar():
    with open(AYARLAR, encoding='utf-8') as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def varsayilan():
    """Deponun data/ dosyalarından, sitenin mükerrer adlandırma kuralıyla kurulan çözümleyici (ilk çağrıda okunur)."""
    return Cozumleyici(O.Veri().arama_verisi(ayarlar()['mukerrer_atif_kurali'], ''))


def cozumle(ham):
    return varsayilan().cozumle(ham)


def yanitlar(ham):
    return varsayilan().yanitlar(ham)


def kok_adres(ayar):
    """Bağlantıların kökü: ayarlar.json «kok_url», yoksa deponun GitHub Pages proje adresi (depo_url'den)."""
    if ayar.get('kok_url'):
        return ayar['kok_url'].rstrip('/')
    sahip, depo = urlparse(ayar['depo_url']).path.strip('/').split('/')[:2]
    return f'https://{sahip.lower()}.github.io/{depo}'


def mutlak(href, kok):
    return kok + href if href and href.startswith('/') else href


# ----------------------------------------------------------------------------- komut satırı
def satir(k, kok):
    """Bir yanıtın okunur özeti: ilk satır «✓ Sayı 17863 · 09.11.1982 · https://…», altında girintili notlar."""
    isaret = {'uyusur': '✓', 'uyusmaz': '✕'}.get(k['sinif'], '→')
    govde = k['satirlar'][1:] if k['alt'] else k['satirlar']
    if k['tur'] == 'eslesme' and k['sinif'] == 'uyusmaz':
        ozet, ekler = govde[0][2:], govde[1:]   # «✕ Tarih ile sayı uyuşmuyor», «✕ Yıl ile sayı uyuşmuyor»
    elif k.get('sayi') is not None and k.get('tarih'):
        ozet = f"Sayı {k['sayi']}" + (f" · {k['mukerrer_adi']}" if k.get('mukerrer') else '') + f" · {nokta(k['tarih'])}"
        ekler = k['notlar']
    else:
        ozet, ekler = govde[0], govde[1:]
    if k['alt']:
        ozet = 'Ay/gün olarak okunursa: ' + ozet
    url = mutlak(k['href'], kok)
    return '\n'.join([f'{isaret} {ozet}' + (f' · {url}' if url else '')] + [f'    {x}' for x in ekler])


SONUC_ADI = {'uyusur': 'uyuşuyor', 'uyusmaz': 'uyuşmuyor', 'tarih': 'yalnız tarih', 'cozulemedi': 'çözülemedi'}
CSV_BASLIK = ('sira', 'alinti', 'atif', 'sonuc', 'atif_onerisi', 'baglanti')
_CSV_FORMUL = ('=', '+', '-', '@', '\t', '\r')


def _csv_hucre(x):
    """denetle.js csvHucre(): formül gibi başlayan hücreye «'» eklenir; virgül, «"», CR ya da LF içeren hücre tırnaklanır."""
    x = '' if x is None else str(x)
    if x[:1] in _CSV_FORMUL:
        x = "'" + x
    if any(c in x for c in ',"\r\n'):
        x = '"' + x.replace('"', '""') + '"'
    return x


def denetim_csv(ds, kok):
    """denetle() sonuçları CSV olarak, denetle.js denetimCsv() ile bayt bayt aynı (BOM yok, «\\n» satır sonları, sonda bir satır
    sonu). Kolonlar: sira, alinti (boşlukları tekleştirilmiş alıntı), atif, sonuc (uyuşuyor / uyuşmuyor / yalnız tarih /
    çözülemedi), atif_onerisi (uyuşan atıfta; yalnız tarih atfında o gün tek yayın varsa), baglanti (kartın ilk bağlantısı; site içi yol kok ile mutlak yapılır)."""
    satirlar = [CSV_BASLIK]
    for n, d in enumerate(ds, 1):
        satirlar.append((n, _BOSLUK.sub(' ', d['metin']).strip(_BOS), d['atif'], SONUC_ADI[d['sonuc']], d['kopya'] or '',
                         mutlak(d['kart']['href'], kok) or ''))
    return ''.join(','.join(map(_csv_hucre, s)) + '\n' for s in satirlar)


def metin_denetimi(R, yol, json_mu, kok, csv_mu=False):
    """--metin: metindeki her atıf için (metin sırasıyla) alıntı ve ilk yanıt; sonda bir özet satırı."""
    if yol == '-':
        metin = sys.stdin.read()
    else:
        with open(yol, encoding='utf-8', newline='') as f:
            metin = f.read()
    ds = R.denetle(metin)
    if csv_mu:   # baytlar olduğu gibi (UTF-8, «\n»): sitenin indirdiği dosyayla BOM dışında aynı
        sys.stdout.flush()
        sys.stdout.buffer.write(denetim_csv(ds, kok).encode('utf-8'))
        sys.stdout.buffer.flush()
        return 0
    if json_mu:
        for d in ds:
            d['kart']['url'] = mutlak(d['kart']['href'], kok)
        json.dump(ds, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write('\n')
        return 0
    if not ds:
        print('Metinde Resmî Gazete atfı bulunamadı.')
        return 0
    for i, d in enumerate(ds):
        alinti = _BOSLUK.sub(' ', d['metin']).strip(_BOS)
        print(('\n' if i else '') + f"» «{alinti}» → {d['atif']} · {SONUC_ADI[d['sonuc']]}")
        print(satir(d['kart'], kok))
        if d['sonuc'] == 'tarih' and not d['kopya'] and 'mükerrer' in d['kart']['satirlar'][1].lower():
            print(f"    {d['kart']['satirlar'][1]}")   # yalnız tarih, o gün mükerrer de var: kartın yayın sayısı
        if d['kopya']:
            print(f"    Atıf: {d['kopya']}")
    say = {k: sum(1 for d in ds if d['sonuc'] == k) for k in SONUC_ADI}
    print(f"\n{len(ds)} atıf: {say['uyusur']} uyuşuyor, {say['uyusmaz']} uyuşmuyor, "
          + (f"{say['tarih']} yalnız tarih, " if say['tarih'] else '') + f"{say['cozulemedi']} çözülemedi.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Resmî Gazete atıflarını çözer (sitenin arama kutusuyla aynı yanıtlar).")
    ap.add_argument('atif', nargs='*', help='atıf, tarih ya da sayı (ör. "RG 09.11.1982/17863", "17863", "30473 M2")')
    ap.add_argument('--metin', metavar='DOSYA', help='bu metindeki bütün atıfları denetle («-»: standart girdi)')
    ap.add_argument('--json', action='store_true', help='yanıtları yapılandırılmış JSON olarak yaz')
    ap.add_argument('--csv', action='store_true', help='--metin denetimini CSV olarak yaz (sitedeki «CSV olarak indir» gibi; BOM yok)')
    ap.add_argument('--kok-url', default=None, help='bağlantıların kökü (yoksa site/ayarlar.json, o da boşsa GitHub Pages adresi)')
    a = ap.parse_args(argv)
    if bool(a.atif) == bool(a.metin):
        ap.error('ya atıflar ya da --metin verin (ikisi birden değil)')
    if a.csv and a.json:
        ap.error('--csv ile --json birlikte verilemez')
    if a.csv and not a.metin:
        ap.error('--csv yalnızca --metin ile kullanılır')
    kok = (a.kok_url or '').rstrip('/') or kok_adres(ayarlar())
    R = varsayilan()
    if a.metin:
        return metin_denetimi(R, a.metin, a.json, kok, a.csv)
    if a.json:
        out = []
        for q in a.atif:
            ys = R.yanitlar(q)
            for y in ys:
                y['url'] = mutlak(y['href'], kok)
            out.append({'atif': q, 'cozumleme': R.cozumle(q), 'yanitlar': ys})
        json.dump(out, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write('\n')
        return 0
    for i, q in enumerate(a.atif):
        if len(a.atif) > 1:
            print(('\n' if i else '') + f'» {q}')
        for y in R.yanitlar(q):
            print(satir(y, kok))
    return 0


if __name__ == '__main__':
    sys.exit(main())
