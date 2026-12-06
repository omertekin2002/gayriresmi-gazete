"""Sınamaların ortak yardımcıları: ağ kilidi, sahte günlük sayfalar ve deponun geçici kopyası.

Bu modül içeri alındığında ağ kilitlenir (bkz. ag_kilidi.py); bütün sınama modülleri onu içeri alır.
"""
import contextlib, csv, datetime, hashlib, io, os, re, shutil, sys, tempfile
from unittest import mock

SINAMALAR = os.path.dirname(os.path.abspath(__file__))
DEPO = os.path.dirname(SINAMALAR)
BETIKLER = os.path.join(DEPO, 'scripts')
if BETIKLER not in sys.path:
    sys.path.insert(0, BETIKLER)

from ag_kilidi import AgaCikildi, kur  # noqa: E402

kur()

import yerel_tamamla as yt  # noqa: E402

# Alt süreçlerde de ağ kilidi: tests/alt_surec/sitecustomize.py, tests/ag_kilidi.py'yi içeri alıp kurar
ALT_SUREC_PYTHONPATH = os.pathsep.join([os.path.join(SINAMALAR, 'alt_surec'), SINAMALAR]
                                       + ([os.environ['PYTHONPATH']] if os.environ.get('PYTHONPATH') else []))

AYLAR = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']


def tr_tarih(d):
    """datetime.date → «17 Kasım 2026»"""
    return f'{d.day} {AYLAR[d.month - 1]} {d.year}'


def html_sayfa(govde):
    return ('<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>T.C. Resmî Gazete</title>'
            '<script>var x = "1 Ocak 1999 Tarihli ve 99999";</script></head><body>' + govde + '</body></html>')


def sayfa_a(d, sayi, k=0, govde_ek=''):
    """2007 sonrası biçimdeki (A) bir günlük sayfa: «17 Kasım 2026 Tarihli ve 33433 Sayılı Resmî Gazete [- Mükerrer]»."""
    ek = '' if not k else (' - Mükerrer' if k == 1 else f' - {k}. Mükerrer')
    return html_sayfa(f'<div class="baslik"><span>{tr_tarih(d)} Tarihli ve {sayi} Sayılı Resmî Gazete{ek}</span></div>'
                      '<div class="html-content"><p>YÜRÜTME VE İDARE BÖLÜMÜ</p><p>YÖNETMELİK</p>' + govde_ek + '</div>'
                      ).encode('utf-8')


def sayfa_yayimsiz():
    return html_sayfa('<div class="html-content"><p>Bugün Resmî Gazete yayımlanmamaktadır.</p></div>').encode('utf-8')


# ----------------------------------------------------------------------------- deponun geçici kopyası
@contextlib.contextmanager
def gecici_depo():
    """data/, kanit/, scripts/ ve README.md'nin geçici bir kopyasını kurar ve yerel_tamamla'nın bütün yol sabitlerini
    (REPO ile başlayan her dizgi: LISTE, JSONF, RAPOR, KANIT_GUNLUK, YEREL, HERE …) o kopyaya çevirir. Deponun kendisine
    hiçbir şey yazılmaz; README de kopyada (kopyadaki scripts/render_readme.py ile) yeniden üretilir."""
    with tempfile.TemporaryDirectory(prefix='gg-sinama-') as kok:
        for ad in ('data', 'kanit', 'scripts'):
            shutil.copytree(os.path.join(DEPO, ad), os.path.join(kok, ad), ignore=shutil.ignore_patterns('__pycache__'))
        shutil.copy2(os.path.join(DEPO, 'README.md'), os.path.join(kok, 'README.md'))
        yamalar = []
        for ad, deger in list(vars(yt).items()):
            if isinstance(deger, str) and (deger == DEPO or deger.startswith(DEPO + os.sep)):
                yamalar.append(mock.patch.object(yt, ad, kok + deger[len(DEPO):]))
        yamalar.append(mock.patch.dict(os.environ, {'PYTHONPATH': ALT_SUREC_PYTHONPATH, 'PYTHONDONTWRITEBYTECODE': '1'}))
        with contextlib.ExitStack() as yigin:
            for y in yamalar:
                yigin.enter_context(y)
            yield kok


def agac_ozeti(kok):
    """Dizindeki her dosyanın (göreli yol → sha256) özeti; __pycache__ dışarıda kalır."""
    ozet = {}
    for d, alt, dosyalar in os.walk(kok):
        alt[:] = [a for a in alt if a != '__pycache__']
        for f in dosyalar:
            yol = os.path.join(d, f)
            with open(yol, 'rb') as fh:
                ozet[os.path.relpath(yol, kok)] = hashlib.sha256(fh.read()).hexdigest()
    return ozet


# ----------------------------------------------------------------------------- sahte site
class SahteSite:
    """yerel_tamamla.istek() yerine geçer. Listedeki günlerin (ve mükerrerlerinin) sayfalarını listedeki tarih ve numarayla
    üretir; `ozel` sözlüğündeki adresler (adres → (durum, gövde)) önce gelir; başka her günlük sayfa 404 döner.
    Günlük sayfa düzenine uymayan bir adres (yıl / ay dizini dosya adıyla tutmayan da) sınamayı düşürür."""
    DESEN = re.compile(re.escape(yt.BASE) + r'eskiler/(\d{4})/(\d{2})/(\d{4})(\d{2})(\d{2})(?:M(\d+))?\.htm')

    def __init__(self, liste_yolu):
        self.ozel, self.istekler, self.liste = {}, [], {}
        with open(liste_yolu, encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                if '/eskiler/' in r['url']:
                    self.liste[(r['tarih'], int(r['mukerrer']))] = int(r['sayi'])

    def istek(self, url, *a, **kw):
        self.istekler.append(url)
        if url in self.ozel:
            return self.ozel[url]
        m = self.DESEN.fullmatch(url)
        if not m or (m.group(1), m.group(2)) != (m.group(3), m.group(4)):
            raise AssertionError(f'beklenmeyen adres: {url}')
        d = datetime.date(int(m.group(3)), int(m.group(4)), int(m.group(5)))
        k = int(m.group(6) or 0)
        sayi = self.liste.get((d.isoformat(), k))
        if sayi is None:
            return 404, b''
        return 200, sayfa_a(d, sayi, k)


def gunluk_adres(d, k=0):
    """Resmî sitedeki günlük sayfa adresi; yt.gunluk_url()'den bağımsız yazılmıştır (sınama onu da denetlesin)."""
    return (f'https://www.resmigazete.gov.tr/eskiler/{d.year:04d}/{d.month:02d}/{d.year:04d}{d.month:02d}{d.day:02d}'
            + (f'M{k}' if k else '') + '.htm')


def sessiz():
    """Komutların ekrana bastıklarını yutar (sınama çıktısı okunur kalsın)."""
    yigin = contextlib.ExitStack()
    yigin.enter_context(contextlib.redirect_stdout(io.StringIO()))
    yigin.enter_context(contextlib.redirect_stderr(io.StringIO()))
    return yigin
