"""Arama kutusu ve yanıt kartlarının ekran okuyucu kuralları (issue #25), çevrimdışı.

- Yanıt kartı denetimi (site_uret.kart_denetimi): her kart role="group" ve başlıklıdır; sonuç simgeleri (✓ ✕) yalnızca
  aria-hidden içinde. Gerçek kartlarla derleme kapısı da (js_sinamalari) çalıştırır; burada kasıtlı bozulmuş kartlarla
  denetimin gerçekten yakaladığı sınanır.
- Canlı bölge denetimi (site_uret.canli_bolge_denetimi): sayfa başına en çok bir canlı bölge, içinde bağlantı ya da düğme yok.
  Şablonlardan üretilen gerçek sayfalar (ana sayfa, ara, 404, /denetle/, son, hakkında, bir sayı, bir tarih ve bir yıl
  sayfası) geçici bir dizine yazılıp denetlenir. Depoya hiçbir şey yazılmaz.
"""
import json, os, re, tempfile, unittest

import ortak  # noqa: F401  (ağ kilidi ve scripts/ yolu)
import olgular as O
import site_uret as S

IYI_KART = ('<div class="yanit uyusur" role="group"><p class="baslik"><span aria-hidden="true">✓</span> Tarih ile sayı uyuşuyor</p>'
            '<p>Sayı 17863</p><div class="eylemler"><a class="dugme ana" href="/sayi/17863/">17863 sayfasını aç</a></div></div>')


class KartDenetimi(unittest.TestCase):
    def test_iyi_kart_gecer(self):
        self.assertEqual(S.kart_denetimi(IYI_KART), [])
        self.assertEqual(S.kart_denetimi(IYI_KART.replace('uyusur"', 'alt uyusur"') + IYI_KART), [])

    def test_aria_hidden_kaldirilmis_simge_yakalanir(self):
        bozuk = IYI_KART.replace('<span aria-hidden="true">✓</span>', '✓')
        self.assertEqual(S.kart_denetimi(bozuk), [('aria-hidden dışında simge', '✓')])
        bozuk = IYI_KART.replace('<span aria-hidden="true">✓</span>', '<span>✕</span>')
        self.assertEqual(S.kart_denetimi(bozuk), [('aria-hidden dışında simge', '✕')])

    def test_grup_olmayan_ya_da_basliksiz_kart_yakalanir(self):
        self.assertEqual([x[0] for x in S.kart_denetimi(IYI_KART.replace(' role="group"', ''))], ['grup değil'])
        self.assertEqual([x[0] for x in S.kart_denetimi(IYI_KART.replace(' class="baslik"', ''))], ['başlıksız kart'])
        # ikinci kart bozuksa da yakalanır
        self.assertEqual([x[0] for x in S.kart_denetimi(IYI_KART + IYI_KART.replace(' role="group"', ''))], ['grup değil'])


class CanliBolgeDenetimi(unittest.TestCase):
    def test_tek_bos_bolge_gecer(self):
        self.assertEqual(S.canli_bolge_denetimi('<main><div id="yanitlar"></div></main><p id="duyuru" role="status" aria-live="polite"></p>'), [])
        # canlı bölge içinde iç içe aynı etiket: kapanış doğru bulunur, sonraki bağlantı bölgeden sayılmaz
        self.assertEqual(S.canli_bolge_denetimi('<div aria-live="polite"><div>x</div><br></div><a href="/">a</a>'), [])
        # betik içindeki metin sayılmaz; aria-live="off" canlı değildir
        self.assertEqual(S.canli_bolge_denetimi('<script>var x = \'<p role="status"><a>\';</script><div aria-live="off"><a href="/">a</a></div>'), [])

    def test_iki_bolge_yakalanir(self):
        s = '<div id="bulunamadi" role="status" aria-live="polite"></div><div id="yanitlar" role="status" aria-live="polite"></div>'
        self.assertEqual(S.canli_bolge_denetimi(s), ['2 canlı bölge'])

    def test_bolgede_baglanti_ya_da_dugme_yakalanir(self):
        self.assertEqual(len(S.canli_bolge_denetimi('<div role="status"><div><a href="/">a</a></div></div>')), 1)
        self.assertEqual(len(S.canli_bolge_denetimi('<section aria-live="assertive"><p><button>b</button></p></section>')), 1)


class UretilenSayfalar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(S.SITE, 'ayarlar.json'), encoding='utf-8') as f:
            cls.ayar = json.load(f)
        cls.veri = O.Veri()

    def test_sablon_sayfalarinda_tek_canli_bolge(self):
        v = self.veri
        with tempfile.TemporaryDirectory(prefix='gg-erisim-') as cikti:
            site = S.Site(v, self.ayar, cikti, S.YEREL_KOK)
            site.ana_sayfa()
            site.ara_sayfasi()
            site.denetle_sayfasi()
            site.bulunamadi_sayfasi()
            site.son_sayfasi()
            site.hakkinda_sayfasi()
            site.sayi_sayfasi(v.son_sayi)
            site.tarih_sayfasi(v.yayimsiz_gunler()[-1])
            site.yil_sayfasi(int(v.son_tarih[:4]), v.yil_ozeti())
            sayfalar = {}
            for d, _, fs in os.walk(cikti):
                for f in fs:
                    if f.endswith('.html'):
                        with open(os.path.join(d, f), encoding='utf-8') as g:
                            sayfalar[os.path.relpath(os.path.join(d, f), cikti)] = g.read()
        self.assertGreaterEqual(len(sayfalar), 9, sorted(sayfalar))
        for ad, s in sayfalar.items():
            with self.subTest(sayfa=ad):
                self.assertEqual(S.canli_bolge_denetimi(s), [])
                # her sayfada tam bir canlı bölge: kopyalama ve arama duyuruları onu kullanır
                self.assertEqual(len(S.CANLI.findall(re.sub(r'<script\b.*?</script>', ' ', s, flags=re.S))), 1)
                self.assertIn('id="duyuru"', s)
        self.assertNotIn('aria-live', re.sub(r'<p id="duyuru"[^>]*>', '', sayfalar['404.html']))


if __name__ == '__main__':
    unittest.main()
