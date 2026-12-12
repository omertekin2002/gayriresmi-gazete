"""bul.js: sitenin arama kutusu ve akıllı 404'ünün çözümleyicisi.

site/sinama/bul_ornekleri.json ve site/sinama/metin_ornekleri.json örnekleri ile site/sinama/katlama.json vektörleri `node` ile, gerçek listenin çözümleyici
verisiyle (Site.rg_veri()) çalıştırılır; bütün site üretilmez. Karşılaştırmayı derleme kapısıyla aynı kod yapar
(site_uret.js_sinamalari). `node` yoksa sınama yerelde atlanır, CI'da (CI ortam değişkeni varsa) hata verir.
Depoya hiçbir şey yazılmaz: geçici dosyalar geçici bir dizinde kalır."""
import json, os, shutil, tempfile, unittest

import ortak  # noqa: F401  (ağ kilidi ve scripts/ yolu)
import olgular as O
import site_uret as S


class Bul(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('node'):
            if os.environ.get('CI'):
                raise AssertionError('node bulunamadı: CI\'da bul.js sınamaları atlanamaz')
            raise unittest.SkipTest('node bulunamadı; bul.js sınamaları atlandı')
        with open(os.path.join(S.SITE, 'ayarlar.json'), encoding='utf-8') as f:
            cls.ayar = json.load(f)
        with open(os.path.join(S.SINAMA, 'katlama.json'), encoding='utf-8') as f:
            cls.vek = json.load(f)
        cls.veri = O.Veri()

    def sina(self, kok_url):
        with tempfile.TemporaryDirectory(prefix='gg-bul-') as cikti:
            site = S.Site(self.veri, self.ayar, cikti, kok_url)
            sonuc = S.js_sinamalari(site, self.vek)
        # katlama, arama örnekleri, metin örnekleri, işaretli metin ve CSV (/denetle/), kartların erişilebilirliği
        self.assertEqual(len(sonuc), 6, sonuc)
        for ad, ok, ayrinti in sonuc:
            with self.subTest(ad=ad):
                self.assertNotIn('ATLANDI', ad)
                self.assertTrue(ok, f'{ad}: {ayrinti}')

    def test_ornekler_ve_katlama(self):
        self.sina(self.ayar.get('kok_url') or S.YEREL_KOK)

    def test_alt_dizinde_yayin(self):
        # GitHub Pages proje adresi gibi bir alt dizin: bağlantılar önekle başlamalı
        self.sina('https://ornek.github.io/gayriresmi-gazete')


if __name__ == '__main__':
    unittest.main()
