"""dogrula(): liste yazılmadan önce çalışan bütünlük denetimi. Sorunlu liste SystemExit ile durdurulmalı.

dogrula()'dan geçen her liste sitenin çözümleyicisinden de (scripts/olgular.py Veri.cozumleyici()) birebir geçmeli: yoksa
günlük iş data/'yı yazar, ardından derleme kapısı (site_uret.py --denetle) düşer ve iş elle müdahaleye dek durur."""
import contextlib, csv, datetime, json, os, shutil, tempfile, unittest

from ortak import DEPO, agac_ozeti, gecici_depo, sessiz, yt
import olgular as O

ETIKET = yt.ETIKET['eskiler']


def satir(sayi, tarih, mukerrer=0, kaynak=ETIKET):
    return {'sayi': str(sayi), 'tarih': tarih, 'mukerrer': str(mukerrer), 'tarih_kaynagi': kaynak}


def gecerli():
    # 2'nin 2. mükerreri asıl sayısından sonraki, ama 3'ün gününden önceki bir günde (588'in 1 Mayıs 1927 tarihli mükerreri gibi)
    return [satir(1, '2026-01-01'), satir(2, '2026-01-02'), satir(2, '2026-01-02', 1), satir(2, '2026-01-03', 2),
            satir(3, '2026-01-04'), satir(4, '2026-01-06')]


class Dogrula(unittest.TestCase):
    def reddedilir(self, rows, ileti):
        with self.assertRaises(SystemExit) as c:
            yt.dogrula(rows)
        self.assertIn('DOĞRULAMA BAŞARISIZ', str(c.exception))
        self.assertIn(ileti, str(c.exception))

    def test_gecerli_liste_gecer(self):
        self.assertIsNone(yt.dogrula(gecerli()))

    def test_bilinen_her_etiket_gecer(self):
        rows = [satir(i, f'2026-01-{i:02d}', kaynak=e) for i, e in enumerate(yt.ETIKET.values(), 1)]
        self.assertIsNone(yt.dogrula(rows))

    def test_numara_boslugu(self):
        rows = [r for r in gecerli() if r['sayi'] != '3']
        self.reddedilir(rows, 'kesintisiz değil')

    def test_birden_baslamayan_numaralar(self):
        rows = [satir(n + 1, r['tarih'], r['mukerrer'], r['tarih_kaynagi']) for r in gecerli() for n in [int(r['sayi'])]]
        self.reddedilir(rows, 'kesintisiz değil')

    def test_geriye_giden_tarih(self):
        rows = gecerli()
        rows[-1]['tarih'] = '2026-01-02'
        self.reddedilir(rows, 'tarih sırası ihlali')

    def test_art_arda_ayni_gun(self):
        rows = gecerli()
        rows[1]['tarih'] = '2026-01-01'   # 1 ve 2 aynı günde (mükerrerleri 2'nin günüyle birlikte kalır)
        rows[2]['tarih'] = '2026-01-01'
        self.reddedilir(rows, 'aynı tarihte')

    def test_taninmayan_tarih_kaynagi(self):
        rows = gecerli()
        rows[0]['tarih_kaynagi'] = 'resmi site gunluk sayfasi'   # yazım hatası
        self.reddedilir(rows, 'tanınmayan tarih_kaynagi')

    def test_yetim_mukerrer(self):
        rows = gecerli() + [satir(9, '2026-01-05', 1)]
        self.reddedilir(rows, 'asıl sayısı olmayan mükerrer')

    def test_penceresi_disinda_mukerrer(self):
        rows = gecerli()
        rows[2]['tarih'] = '2026-01-05'   # 2'nin mükerreri, 3'ün tarihinden (2026-01-04) sonra
        self.reddedilir(rows, 'mükerrer tarihi')

    def test_sonraki_asil_sayinin_gununde_mukerrer(self):
        rows = gecerli()
        rows[3]['tarih'] = '2026-01-04'   # 2'nin 2. mükerreri, 3'ün gününde: çözümleyici bu satırı gösteremez
        self.reddedilir(rows, 'bir sonraki asıl sayının tarihinde veya sonrasında')
        self.assertIn("('2', '2', '2026-01-04')", self._ileti(rows))

    def test_sonraki_asil_sayidan_onceki_gunde_mukerrer_gecer(self):
        rows = gecerli()
        rows[3]['tarih'] = '2026-01-03'   # 3'ün gününden bir gün önce: kabul edilir (588/1 biçimi)
        self.assertIsNone(yt.dogrula(rows))

    def test_son_asil_sayidan_sonraki_gunde_mukerrer_gecer(self):
        rows = gecerli() + [satir(4, '2026-01-07', 1)]   # son asıl sayının ardından henüz bir sonraki asıl sayı yok
        self.assertIsNone(yt.dogrula(rows))

    def _ileti(self, rows):
        with self.assertRaises(SystemExit) as c:
            yt.dogrula(rows)
        return str(c.exception)

    def test_asil_sayidan_once_mukerrer(self):
        rows = gecerli()
        rows[2]['tarih'] = '2026-01-01'
        self.reddedilir(rows, 'mükerrer tarihi')

    def test_cift_kayit(self):
        rows = gecerli() + [satir(2, '2026-01-02', 1)]
        self.reddedilir(rows, 'çift kayıt')

    def test_cift_asil_sayi(self):
        rows = gecerli() + [satir(4, '2026-01-05')]
        with self.assertRaises(SystemExit):
            yt.dogrula(rows)

    def test_gecersiz_tarih_bicimi(self):
        rows = gecerli()
        rows[0]['tarih'] = '01.01.2026'
        self.reddedilir(rows, 'geçersiz tarih')

    def test_olmayan_gun(self):
        rows = gecerli()
        rows[0]['tarih'] = '2026-02-30'
        self.reddedilir(rows, 'geçersiz tarih')


# ----------------------------------------------------------------------------- yazım yolu
class HicbirSeyYazilmaz(unittest.TestCase):
    def test_sonraki_asil_sayinin_gununde_mukerrer_yazilmaz(self):
        """Bütün yazma yollarının (yeni, uygula, yeniden_yaz) ortak ucu yaz_ciktilar(): deponun geçici kopyasında gerçek listeye
        sondan bir önceki asıl sayının, son asıl sayının gününe düşen bir mükerreri eklenir; hiçbir dosya değişmemeli."""
        with gecici_depo() as kok:
            with open(yt.LISTE, encoding='utf-8', newline='') as f:
                rows = list(csv.DictReader(f))
            asil = sorted((r for r in rows if r['mukerrer'] == '0'), key=lambda r: int(r['sayi']))
            onceki, son = asil[-2], asil[-1]
            k = 1 + max(int(r['mukerrer']) for r in rows if r['sayi'] == onceki['sayi'])
            rows.append(dict(onceki, mukerrer=str(k), tarih=son['tarih'], url=yt.gunluk_url(yt.iso(son['tarih']), k)))
            once = agac_ozeti(kok)
            with self.assertRaises(SystemExit) as c, sessiz():
                yt.yaz_ciktilar(rows, {'tarih': '2026-01-01', 'elle_duzeltme': 1})
            self.assertIn('DOĞRULAMA BAŞARISIZ', str(c.exception))
            self.assertIn('bir sonraki asıl sayının tarihinde veya sonrasında', str(c.exception))
            self.assertEqual(agac_ozeti(kok), once, 'reddedilen liste bir dosya yazdı ya da değiştirdi')
            self.assertFalse(os.path.exists(yt.YEREL), 'reddedilen liste yerel/ dizinini kurdu')


# ----------------------------------------------------------------------------- çözümleyiciyle tutarlılık
ALANLAR = ['sira', 'tarih', 'gun', 'sayi', 'mukerrer', 'yayin_adi', 'url', 'tarih_kaynagi', 'not']


@contextlib.contextmanager
def kucuk_depo(rows):
    """Yalnızca Veri()'nin okuduğu dosyalarla küçük bir depo: verilen satırlardan liste, gerçek sözlük ve kurallar."""
    with tempfile.TemporaryDirectory(prefix='gg-cozumleyici-') as kok:
        os.makedirs(os.path.join(kok, 'data'))
        for ad in ('sozluk.json', 'yayimsiz_gun_kurallari.json', 'resmi_site_duzeltmeleri.json'):
            shutil.copy2(os.path.join(DEPO, 'data', ad), os.path.join(kok, 'data', ad))
        with open(os.path.join(kok, 'data', 'dogrulama_raporu.json'), 'w', encoding='utf-8') as f:
            json.dump({'olusturma_tarihi': '2026-01-01'}, f)
        sirali = sorted(rows, key=lambda r: (r['tarih'], int(r['sayi']), int(r['mukerrer'])))
        with open(os.path.join(kok, 'data', 'resmi_gazete_sayilari.csv'), 'w', encoding='utf-8', newline='') as f:
            w = csv.DictWriter(f, fieldnames=ALANLAR)
            w.writeheader()
            for i, r in enumerate(sirali, 1):
                d = yt.iso(r['tarih'])
                w.writerow({'sira': i, 'tarih': r['tarih'], 'gun': yt.GUN[d.weekday()], 'sayi': r['sayi'], 'mukerrer': r['mukerrer'],
                            'yayin_adi': 'T.C. Resmî Gazete', 'url': yt.gunluk_url(d, int(r['mukerrer'])),
                            'tarih_kaynagi': r['tarih_kaynagi'], 'not': ''})
        yield kok


def cozumleyici_tutuyor(rows):
    with kucuk_depo(rows) as kok:
        return O.Veri(kok).cozumleyici_sinamasi()[0]


def dogrula_gecer(rows):
    try:
        yt.dogrula([dict(r) for r in rows])
    except SystemExit:
        return False
    return True


class CozumleyiciyleTutarlilik(unittest.TestCase):
    def test_gecerli_liste_cozumleyiciden_gecer(self):
        self.assertTrue(dogrula_gecer(gecerli()))
        self.assertTrue(cozumleyici_tutuyor(gecerli()))

    def test_ayni_gun_mukerrer(self):
        rows = [satir(1, '2026-01-01'), satir(1, '2026-01-01', 1), satir(1, '2026-01-01', 2), satir(2, '2026-01-02')]
        self.assertTrue(dogrula_gecer(rows))
        self.assertTrue(cozumleyici_tutuyor(rows))

    def test_sonraki_asil_sayinin_gununde_mukerrer_ikisi_de_reddeder(self):
        rows = [satir(1, '2026-01-01'), satir(1, '2026-01-02', 1), satir(2, '2026-01-02')]
        self.assertFalse(cozumleyici_tutuyor(rows), 'çözümleyici bu biçimi artık gösterebiliyor: dogrula() gevşetilebilir')
        self.assertFalse(dogrula_gecer(rows))

    def test_dogrulamadan_gecen_her_mukerrer_tarihi_cozumleyiciden_de_gecer(self):
        """2'nin bir mükerreri, ilk yayından bir gün öncesinden son yayından bir gün sonrasına kadar her güne konur:
        dogrula() kabul ettiyse çözümleyici de birebir tutmalı."""
        temel = [satir(1, '2026-01-01'), satir(2, '2026-01-02'), satir(3, '2026-01-05'), satir(3, '2026-01-05', 1)]
        d, kabul = datetime.date(2025, 12, 31), []
        while d <= datetime.date(2026, 1, 6):
            rows = temel + [satir(2, d.isoformat(), 1)]
            with self.subTest(tarih=d.isoformat()):
                if dogrula_gecer(rows):
                    kabul.append(d.isoformat())
                    self.assertTrue(cozumleyici_tutuyor(rows))
            d += datetime.timedelta(days=1)
        self.assertEqual(kabul, ['2026-01-02', '2026-01-03', '2026-01-04'])


if __name__ == '__main__':
    unittest.main()
