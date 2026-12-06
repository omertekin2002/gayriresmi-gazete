"""rgdate: künye metninden tarih adayları, gün adı, sayı numarası ve mükerrer ibaresi."""
import datetime, unittest

import ortak  # noqa: F401  (ağ kilidi ve scripts/ yolu)
from rgdate import candidates, fold, to_greg_year


def tarihler(metin):
    return [c[0] for c in candidates(metin)[0] if isinstance(c[0], datetime.date)]


class Adaylar(unittest.TestCase):
    def test_miladi_kunye(self):
        cands, gunler, sayi, muk = candidates('T.C. RESMÎ GAZETE 15 Kasım 1958 Cumartesi Sayı: 10061')
        self.assertEqual(cands[0][0], datetime.date(1958, 11, 15))
        self.assertEqual(cands[0][2], 'after0')
        self.assertEqual((gunler, sayi, muk), ([5], 10061, False))

    def test_rumi_yil_ve_eski_ay_adi(self):
        # Rumi (mali) 1337 → 1921; «Teşrinisani» → Kasım
        cands, gunler, sayi, _ = candidates('Resmî Ceride 7 Teşrinisani 1337 Pazartesi Sayı : 32')
        self.assertEqual(cands[0][0], datetime.date(1921, 11, 7))
        self.assertEqual((gunler, sayi), ([0], 32))

    def test_kanunusani(self):
        self.assertIn(datetime.date(1921, 1, 21), tarihler('21 Kânunusani 1337 Cuma Sayı 1'))

    def test_tesrinievvel(self):
        self.assertIn(datetime.date(1923, 10, 1), tarihler('1 Teşrinievvel 1339 Pazartesi'))

    def test_kurulus_tarihi_aday_olmaz(self):
        self.assertNotIn(datetime.date(1920, 10, 7), tarihler('Kuruluş : 7 Ekim 1920 · 8 Mart 2003 Cumartesi Sayı : 25042'))

    def test_aralikli_ocr_metni(self):
        # OCR'ın harf ve rakamları ayırdığı künye: «1 5 K a s ı m 1 9 5 8»
        self.assertIn(datetime.date(1958, 11, 15), tarihler('1 5 K a s ı m 1 9 5 8 Cumartesi'))

    def test_mukerrer_ibaresi(self):
        cands, gunler, sayi, muk = candidates('Resmî Gazete 2 Mükerrer 31 Aralık 1982 Cuma Sayı: 17915')
        self.assertIn(datetime.date(1982, 12, 31), [c[0] for c in cands])
        self.assertEqual((gunler, sayi, muk), ([4], 17915, True))

    def test_yilsiz_aday(self):
        cands = candidates('15 Kasım Cumartesi')[0]
        self.assertIn((None, 11, 15), [c[0] for c in cands])


class Yardimcilar(unittest.TestCase):
    def test_rumi_yil(self):
        self.assertEqual(to_greg_year(1337), 1921)
        self.assertEqual(to_greg_year(1341), 1925)
        self.assertEqual(to_greg_year(1958), 1958)

    def test_fold(self):
        self.assertEqual(fold('ŞUBAT Çarşamba İĞNE ÂLİ'), 'subat carsamba igne ali')


if __name__ == '__main__':
    unittest.main()
