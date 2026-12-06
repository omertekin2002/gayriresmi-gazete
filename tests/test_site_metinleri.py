"""site_uret: listenin nasıl güncellendiğini söyleyen metinler (/hakkinda/ «Bakım durumu» ve /son/ cümlesi).

Metinler site/ayarlar.json'daki «guncelleme» ve «bakim_durumu» ayarlarından üretilir. Metin işlevleri doğrudan, iki sayfa
da gerçek listeyle geçici bir dizine üretilerek sınanır; bütün site üretilmez, depoya hiçbir şey yazılmaz."""
import json, os, re, subprocess, sys, tempfile, unittest

import ortak  # noqa: F401  (ağ kilidi ve scripts/ yolu)
import olgular as O
import site_uret as S

AYAR = os.path.join(S.SITE, 'ayarlar.json')
# «elle» bir sözcük olarak («güncellenir», «güncelleme» içindeki harfler sayılmaz)
ELLE = re.compile(r'(?<!\w)elle(?!\w)|düzensiz')


def ayar_oku():
    with open(AYAR, encoding='utf-8') as f:
        return json.load(f)


def metinler(guncelleme, bakim='etkin'):
    ayar = {'guncelleme': guncelleme, 'bakim_durumu': bakim}
    return S.bakim_metni(ayar, '2026-12-06', 33452, '2026-12-05'), S.guncelleme_cumlesi(ayar)


class Metinler(unittest.TestCase):
    def test_gunluk_otomatik(self):
        hakkinda, son = metinler('gunluk_otomatik')
        for m in (hakkinda, son):
            self.assertNotRegex(m, ELLE)
            self.assertIn('her gün', m)
            self.assertIn('kendiliğinden güncellenir', m)
        self.assertTrue(hakkinda.startswith('Etkin. '))
        self.assertIn('06.12.2026', hakkinda)
        self.assertIn('33452 (05.12.2026)', hakkinda)
        self.assertIn('resmigazete.gov.tr', son)

    def test_elle_eski_ifade(self):
        hakkinda, son = metinler('elle')
        self.assertRegex(hakkinda, ELLE)
        self.assertEqual(hakkinda, "Etkin. Liste elle, Türkiye'den ve düzensiz aralıklarla güncellenir; son güncelleme "
                                   "06.12.2026, listedeki son sayı 33452 (05.12.2026).")
        self.assertTrue(son.startswith('Liste elle güncellenir; daha yeni sayılar için <a href="https://www.resmigazete.gov.tr/">'))

    def test_sinirli(self):
        for g in S.GUNCELLEME_BICIMLERI:
            with self.subTest(guncelleme=g):
                hakkinda, son = metinler(g, 'sinirli')
                self.assertTrue(hakkinda.startswith('Sınırlı. Liste artık düzenli güncellenmiyor; 05.12.2026'))
                self.assertTrue(son.startswith('Liste artık düzenli güncellenmiyor;'))
                self.assertNotIn('her gün', hakkinda + son)

    def test_yasak_sozler_yok(self):
        for g in S.GUNCELLEME_BICIMLERI:
            for b in S.BAKIM_DURUMLARI:
                for m in metinler(g, b):
                    for r in S.YASAK_SOZLER:
                        self.assertNotRegex(m.lower(), r, (g, b))

    def test_bilinmeyen_deger_reddedilir(self):
        for deger in ('gunluk', 'otomatik', '', None):
            with self.subTest(deger=deger):
                with self.assertRaisesRegex(ValueError, '«guncelleme»'):
                    metinler(deger)
        with self.assertRaisesRegex(ValueError, '«guncelleme»'):
            S.guncelleme_cumlesi({})
        with self.assertRaisesRegex(ValueError, '«bakim_durumu»'):
            metinler('gunluk_otomatik', 'durdu')

    def test_depodaki_ayar(self):
        ayar = ayar_oku()
        self.assertIn(S.guncelleme_bicimi(ayar), S.GUNCELLEME_BICIMLERI)
        self.assertIn(S.bakim_durumu(ayar), S.BAKIM_DURUMLARI)


class Sayfalar(unittest.TestCase):
    """İki sayfa, gerçek listeyle ve depodaki ayarlarla üretilir."""

    @classmethod
    def setUpClass(cls):
        cls.veri = O.Veri()

    def uret(self, **degisiklik):
        ayar = dict(ayar_oku(), **degisiklik)
        with tempfile.TemporaryDirectory(prefix='gg-metin-') as cikti:
            site = S.Site(self.veri, ayar, cikti, S.YEREL_KOK)
            site.hakkinda_sayfasi()
            site.son_sayfasi()
            sayfalar = {}
            for ad in ('hakkinda', 'son'):
                with open(os.path.join(cikti, ad, 'index.html'), encoding='utf-8') as f:
                    sayfalar[ad] = f.read()
        return sayfalar

    def test_gunluk_otomatik(self):
        s = self.uret(guncelleme='gunluk_otomatik', bakim_durumu='etkin')
        for ad, metin in s.items():
            with self.subTest(sayfa=ad):
                self.assertNotRegex(metin, ELLE)
        self.assertIn("Etkin. Liste her gün, Türkiye'deki bir bilgisayardan kendiliğinden güncellenir", s['hakkinda'])
        self.assertIn('Liste her gün kendiliğinden güncellenir; daha yeni sayılar için', s['son'])

    def test_depodaki_ayarla(self):
        ayar = ayar_oku()
        s = self.uret()
        self.assertIn(S.bakim_metni(ayar, self.veri.olusturma, self.veri.son_sayi, self.veri.son_tarih), s['hakkinda'])
        self.assertIn(S.guncelleme_cumlesi(ayar), s['son'])

    def test_elle(self):
        s = self.uret(guncelleme='elle', bakim_durumu='etkin')
        self.assertIn('Liste elle, Türkiye', s['hakkinda'])
        self.assertIn('Liste elle güncellenir;', s['son'])

    def test_sinirli(self):
        s = self.uret(guncelleme='gunluk_otomatik', bakim_durumu='sinirli')
        self.assertIn('Sınırlı. Liste artık düzenli güncellenmiyor;', s['hakkinda'])
        self.assertIn('Liste artık düzenli güncellenmiyor; daha yeni sayılar için', s['son'])


class KomutSatiri(unittest.TestCase):
    def test_bilinmeyen_deger_derlemeyi_durdurur(self):
        """site_uret.py ayarı Veri'yi yüklemeden ve hiçbir şey yazmadan önce denetler; çıkış kodu sıfır olmaz."""
        with tempfile.TemporaryDirectory(prefix='gg-metin-') as td:
            kopya = os.path.join(td, 'site')
            os.makedirs(kopya)
            with open(os.path.join(kopya, 'ayarlar.json'), 'w', encoding='utf-8') as f:
                json.dump(dict(ayar_oku(), guncelleme='haftalik'), f, ensure_ascii=False)
            betik = ('import sys, site_uret as S; S.SITE = sys.argv[1]; sys.argv = ["site_uret.py", "--cikti", sys.argv[2]]; '
                     'S.main()')
            ortam = dict(os.environ, PYTHONPATH=os.pathsep.join([ortak.ALT_SUREC_PYTHONPATH, ortak.BETIKLER]))
            r = subprocess.run([sys.executable, '-B', '-c', betik, kopya, os.path.join(td, 'cikti')],
                               capture_output=True, text=True, env=ortam, cwd=td)
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertIn('«guncelleme»', r.stderr)
            self.assertIn("'haftalik'", r.stderr)
            self.assertFalse(os.path.exists(os.path.join(td, 'cikti')))


if __name__ == '__main__':
    unittest.main()
