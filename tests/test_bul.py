"""bul.js: sitenin arama kutusu ve akıllı 404'ünün çözümleyicisi; denetle.js: /denetle/ çıkarıcısı (bul.js'e eklenir).

site/sinama/bul_ornekleri.json ve site/sinama/metin_ornekleri.json örnekleri ile site/sinama/katlama.json vektörleri `node` ile, gerçek listenin çözümleyici
verisiyle (Site.rg_veri()) çalıştırılır; bütün site üretilmez. Karşılaştırmayı derleme kapısıyla aynı kod yapar
(site_uret.js_sinamalari). `node` yoksa sınama yerelde atlanır, CI'da (CI ortam değişkeni varsa) hata verir.
Yükleme sınamaları (node istemez): denetle.js yalnızca /denetle/ sayfasından, bul.js'ten sonra yüklenir; bul.js çıkarıcıyı taşımaz.
Depoya hiçbir şey yazılmaz: geçici dosyalar geçici bir dizinde kalır."""
import json, os, re, shutil, tempfile, unittest
from unittest import mock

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

    def test_denetle_js_olmadan_kapilar_gecmez(self):
        # /denetle/ kapıları denetle.js'i gerçekten yükler: o dosya yoksa (yalnız bul.js) geçemezler (issue #41)
        with tempfile.TemporaryDirectory(prefix='gg-bul-') as td:
            varlik = os.path.join(td, 'varliklar')
            os.makedirs(varlik)
            shutil.copy(os.path.join(S.VARLIK, 'bul.js'), varlik)
            site = S.Site(self.veri, self.ayar, os.path.join(td, 'cikti'), S.YEREL_KOK)
            with mock.patch.object(S, 'VARLIK', varlik):
                sonuc = S.js_sinamalari(site, self.vek)
        self.assertTrue(sonuc and not all(ok for _, ok, _ in sonuc), sonuc)


class Yukleme(unittest.TestCase):
    """denetle.js yalnızca /denetle/ sayfasında ve bul.js'ten sonra; arama sayfaları yalnız bul.js yükler (issue #41)."""

    @classmethod
    def setUpClass(cls):
        with open(os.path.join(S.SITE, 'ayarlar.json'), encoding='utf-8') as f:
            ayar = json.load(f)
        cls.sayfalar = {}
        for kok in (S.YEREL_KOK, 'https://ornek.github.io/gayriresmi-gazete'):
            with tempfile.TemporaryDirectory(prefix='gg-bul-') as cikti:
                site = S.Site(O.Veri(), ayar, cikti, kok)
                site.ana_sayfa()
                site.ara_sayfasi()
                site.denetle_sayfasi()
                site.bulunamadi_sayfasi()
                for d, _, fs in os.walk(cikti):
                    for f in fs:
                        if f.endswith('.html'):
                            with open(os.path.join(d, f), encoding='utf-8') as g:
                                cls.sayfalar[(kok, os.path.relpath(os.path.join(d, f), cikti))] = g.read()

    def denetimli(self, kok):
        return [(y, s) for (k, y), s in sorted(self.sayfalar.items()) if k == kok and S.DENETLE_JS.search(s)]

    def test_yalniz_denetle_sayfasi(self):
        for kok in (S.YEREL_KOK, 'https://ornek.github.io/gayriresmi-gazete'):
            with self.subTest(kok=kok):
                self.assertTrue(S.denetle_js_denetimi(self.denetimli(kok)))
                for ad in ('index.html', os.path.join('ara', 'index.html'), '404.html'):
                    s = self.sayfalar[(kok, ad)]
                    self.assertIsNotNone(S.BUL_JS.search(s), ad)
                    self.assertIsNone(S.DENETLE_JS.search(s), ad)

    def test_kapi_yanlis_yuklemeyi_yakalar(self):
        d = self.denetimli(S.YEREL_KOK)
        ana = ('index.html', self.sayfalar[(S.YEREL_KOK, 'index.html')] + '<script src="/assets/denetle.js" defer></script>')
        self.assertFalse(S.denetle_js_denetimi(d + [ana]))   # arama sayfası da yüklüyor
        self.assertFalse(S.denetle_js_denetimi([]))   # /denetle/ yüklemiyor
        y, s = d[0]
        b, t = S.BUL_JS.search(s).group(0), S.DENETLE_JS.search(s).group(0)
        self.assertFalse(S.denetle_js_denetimi([(y, s.replace(b, '@').replace(t, b).replace('@', t))]))   # bul.js'ten önce

    def test_bul_js_cikarici_tasimaz(self):
        with open(os.path.join(S.VARLIK, 'bul.js'), encoding='utf-8') as f:
            self.assertEqual(S.CIKARICI.findall(f.read()), [])
        with open(os.path.join(S.VARLIK, 'denetle.js'), encoding='utf-8') as f:
            tanimli = {m for m in re.findall(r'\bfunction (\w+)', f.read())}
        self.assertLessEqual({'ayikla', 'sorgulu', 'denetle', 'isaretle', 'denetimCsv', 'harfKatla'}, tanimli)
        self.assertTrue(S.CIKARICI.search('  function ayikla(metin) {'))


if __name__ == '__main__':
    unittest.main()
