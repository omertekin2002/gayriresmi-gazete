"""dogrula(): liste yazılmadan önce çalışan bütünlük denetimi. Sorunlu liste SystemExit ile durdurulmalı."""
import unittest

from ortak import yt

ETIKET = yt.ETIKET['eskiler']


def satir(sayi, tarih, mukerrer=0, kaynak=ETIKET):
    return {'sayi': str(sayi), 'tarih': tarih, 'mukerrer': str(mukerrer), 'tarih_kaynagi': kaynak}


def gecerli():
    return [satir(1, '2026-01-01'), satir(2, '2026-01-02'), satir(2, '2026-01-02', 1), satir(2, '2026-01-03', 2),
            satir(3, '2026-01-03'), satir(4, '2026-01-05')]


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
        rows[2]['tarih'] = '2026-01-04'   # 2'nin mükerreri, 3'ün tarihinden (2026-01-03) sonra
        self.reddedilir(rows, 'mükerrer tarihi')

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


if __name__ == '__main__':
    unittest.main()
