"""gunluk_oku() ve gunluk_oku_beklenen(): resmî günlük sayfaların künyesini okuyan ayrıştırıcı."""
import datetime, gzip, json, os, re, subprocess, sys, unittest

from ortak import ALT_SUREC_PYTHONPATH, DEPO, AgaCikildi, html_sayfa, sayfa_a, sayfa_yayimsiz, yt


def oku(govde, **kw):
    return yt.gunluk_oku(html_sayfa(govde).encode('utf-8'), **kw)


class BicimA(unittest.TestCase):
    """2007 sonrası: «17 Kasım 2026 Tarihli ve 33433 Sayılı Resmî Gazete»"""

    def test_asil_sayi(self):
        p = oku('<p>17 Kasım 2026 Tarihli ve 33433 Sayılı Resmî Gazete</p>')
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer'], p['yayimlanmadi']), ('2026-11-17', 33433, 0, False))
        self.assertTrue(p['kunye'].startswith('17 kasim 2026 tarihli ve 33433'))

    def test_uretilen_sayfa(self):
        p = yt.gunluk_oku(sayfa_a(datetime.date(2026, 12, 6), 33452))
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer']), ('2026-12-06', 33452, 0))

    def test_mukerrer(self):
        p = oku('<p>17 Kasım 2026 Tarihli ve 33433 Sayılı Resmî Gazete - Mükerrer</p>')
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer']), ('2026-11-17', 33433, 1))

    def test_ikinci_mukerrer(self):
        p = oku('<p>31 Aralık 2025 Tarihli ve 33124 Sayılı Resmî Gazete (2. Mükerrer)</p>')
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer']), ('2025-12-31', 33124, 2))

    def test_sayidan_sonra_parantezli_mukerrer(self):
        # «… Tarihli ve 24170 (Mükerrer) Sayılı …»: numaradan hemen sonra «Sayılı» gelmeyen künye
        p = oku('<p>24 Eylül 2000 Tarihli ve 24170 (Mükerrer) Sayılı Resmî Gazete</p>')
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer']), ('2000-09-24', 24170, 1))

    def test_govdedeki_atif_kunyeyi_gecmez(self):
        # gövdedeki «… tarihli ve … sayılı Resmî Gazete'de yayımlanan» atfı künyeden sonra gelir; künye kazanır
        p = oku('<p>3 Aralık 2026 Tarihli ve 33449 Sayılı Resmî Gazete</p>'
                '<p>15 Ocak 2020 tarihli ve 31009 sayılı Resmî Gazete\'de yayımlanan Yönetmeliğin 2 nci maddesi …</p>')
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer']), ('2026-12-03', 33449, 0))

    def test_govdedeki_mukerrer_atfi_sayilmaz(self):
        p = oku('<p>3 Aralık 2026 Tarihli ve 33449 Sayılı Resmî Gazete</p><p>YÜRÜTME VE İDARE BÖLÜMÜ ' + 'x ' * 40 +
                '</p><p>5 Mart 2019 tarihli ve 30705 (2. Mükerrer) sayılı Resmî Gazete\'de yayımlanan …</p>')
        self.assertEqual((p['sayi'], p['mukerrer']), (33449, 0))

    def test_betik_icindeki_metin_okunmaz(self):
        p = yt.gunluk_oku(html_sayfa('<p>6 Aralık 2026 Tarihli ve 33452 Sayılı Resmî Gazete</p>').encode('utf-8'))
        self.assertEqual(p['sayi'], 33452)   # <script> içindeki «1 Ocak 1999 Tarihli ve 99999» atlanır

    def test_html_varliklari(self):
        p = oku('<p>17 Kas&#305;m 2026 Tarihli&nbsp;ve&nbsp;33433 Say&#305;l&#305; Resm&icirc; Gazete</p>')
        self.assertEqual((p['tarih'], p['sayi']), ('2026-11-17', 33433))

    def test_cp1254_kodlamasi(self):
        b = html_sayfa('<p>28 Şubat 2008 Tarihli ve 26801 Sayılı Resmî Gazete</p>').encode('cp1254')
        with self.assertRaises(UnicodeDecodeError):
            b.decode('utf-8')
        p = yt.gunluk_oku(b)
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer']), ('2008-02-28', 26801, 0))


class BicimB(unittest.TestCase):
    """2000–2006: «Kuruluş : 7 Ekim 1920  8 Mart 2003 CUMARTESİ  Sayı : 25042»"""

    def test_asil_sayi(self):
        p = oku('<table><tr><td>Kuruluş : 7 Ekim 1920</td><td>8 Mart 2003 CUMARTESİ</td><td>Sayı : 25042</td></tr></table>')
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer'], p['yayimlanmadi']), ('2003-03-08', 25042, 0, False))

    def test_mukerrer(self):
        p = oku('<p>Kuruluş : 7 Ekim 1920</p><p>31 Aralık 2002 SALI</p><p>Sayı : 24980 (3. Mükerrer)</p>')
        self.assertEqual((p['tarih'], p['sayi'], p['mukerrer']), ('2002-12-31', 24980, 3))

    def test_kurulus_tarihi_alinmaz(self):
        p = oku('<p>Kuruluş : 7 Ekim 1920</p><p>8 Mart 2003 CUMARTESİ</p><p>Sayı : 25042</p>')
        self.assertNotEqual(p['tarih'], '1920-10-07')

    def test_govdedeki_a_bicimli_atif_kunyeyi_gecmez(self):
        p = oku('<p>Kuruluş : 7 Ekim 1920 8 Mart 2003 CUMARTESİ Sayı : 25042</p>'
                '<p>1 Şubat 2002 tarihli ve 24658 sayılı Resmî Gazete\'de yayımlanan Kanun …</p>')
        self.assertEqual((p['tarih'], p['sayi']), ('2003-03-08', 25042))


class YayimlanmayanGun(unittest.TestCase):
    def test_yayimlanmamaktadir(self):
        p = yt.gunluk_oku(sayfa_yayimsiz())
        self.assertTrue(p['yayimlanmadi'])
        self.assertIsNone(p['sayi'])

    def test_yayimlanmamistir(self):
        p = oku('<p>Bu tarihte Resmî Gazete yayımlanmamıştır.</p>')
        self.assertTrue(p['yayimlanmadi'])
        self.assertIsNone(p['sayi'])


class BolunmusEtiket(unittest.TestCase):
    """«<b>2</b><b>8 Mayıs …»: olağan okuma «2 8 mayıs» görür; yalnızca bitişik okuma «28 mayıs» verir."""
    GOVDE = '<p><b>2</b><b>8 Mayıs 2010 Tarihli ve 27594 Sayılı Resmî Gazete</b></p>'

    def test_olagan_okuma_yanlis_gunu_verir(self):
        self.assertEqual(oku(self.GOVDE)['tarih'], '2010-05-08')

    def test_bitisik_okuma(self):
        p = oku(self.GOVDE, bitisik=True)
        self.assertEqual((p['tarih'], p['sayi']), ('2010-05-28', 27594))

    def test_beklenen_bitisik_okumayla_bulunur(self):
        p = yt.gunluk_oku_beklenen(html_sayfa(self.GOVDE).encode('utf-8'), '2010-05-28', 27594)
        self.assertEqual((p['tarih'], p['sayi']), ('2010-05-28', 27594))

    def test_beklenen_sayfada_yoksa_uydurulmaz(self):
        # beklenen değer sayfada yazmıyorsa olağan okuma döner (bitişik okuma da onu vermez)
        p = yt.gunluk_oku_beklenen(html_sayfa(self.GOVDE).encode('utf-8'), '2010-05-29', 27595)
        self.assertEqual((p['tarih'], p['sayi']), ('2010-05-08', 27594))

    def test_beklenen_dogru_okunan_sayfayi_degistirmez(self):
        b = sayfa_a(datetime.date(2026, 11, 17), 33433)
        self.assertEqual(yt.gunluk_oku_beklenen(b, '2026-11-17', 33433), yt.gunluk_oku(b))


class KanittakiOkumalar(unittest.TestCase):
    """kanit/yerel_gunluk.jsonl.gz'deki her kaydın saklanan künye metni yeniden okunduğunda aynı sonucu vermeli.

    Saklanan `kunye` sayfanın tamamı değil, bir kesittir: künyenin başından sayı numarasından sonraki 40 karaktere kadar.
    Ayrıştırıcı ise «Mükerrer» ibaresini numaradan sonraki 60 karakterde arar. Bu yüzden mükerrer sırası yalnızca ibare
    kesitte varsa karşılaştırılır; künyesi tanınan iki biçimle başlamayan kayıtlar (yedek okuma yoluyla, `sayi :` çevresinden
    alınmış kesitler) yeniden okunmaz."""
    KUNYE_BASI = re.compile(r'\d{1,2} [a-z]+ \d{4} ')

    def okumalar(self):
        with gzip.open(os.path.join(DEPO, 'kanit', 'yerel_gunluk.jsonl.gz'), 'rt', encoding='utf-8') as f:
            for satir in f:
                e = json.loads(satir)
                yield e['url'], e.get('okunan')
                for alan in ('mukerrer_sayfalari', 'gec_mukerrer_sayfalari'):
                    for m in e.get(alan) or []:
                        yield f'{e["url"]} M{m.get("k")}', m.get('okunan')

    def test_kunye_yeniden_okunur(self):
        sayac = 0
        for url, o in self.okumalar():
            if not o or not o.get('kunye') or o.get('tarih') is None or o.get('sayi') is None or 'mukerrer' not in o:
                continue
            if not self.KUNYE_BASI.match(o['kunye']):
                continue
            with self.subTest(url=url):
                p = oku(f'<p>{o["kunye"]}</p>')
                self.assertEqual((p['tarih'], p['sayi']), (o['tarih'], o['sayi']))
                if o['mukerrer'] == 0 or 'mukerrer' in o['kunye']:
                    self.assertEqual(p['mukerrer'], o['mukerrer'])
            sayac += 1
        self.assertGreater(sayac, 0, 'kanıt dosyasında yeniden okunacak kayıt bulunamadı')


class AgKilidi(unittest.TestCase):
    def test_istek_aga_cikamaz(self):
        # istek() her Exception'ı yakalayıp yeniden dener; kilit BaseException olduğu için yutulamaz
        with self.assertRaises(AgaCikildi):
            yt.istek(yt.BASE + 'eskiler/2026/11/20261101.htm', deneme=1)

    def test_alt_surec_aga_cikamaz(self):
        # yaz_ciktilar()ın çalıştırdığı render_readme.py gibi alt süreçler de kilitli (tests/alt_surec/sitecustomize.py)
        for kod in ('import urllib.request; urllib.request.urlopen("https://www.resmigazete.gov.tr/")',
                    'import socket; socket.create_connection(("www.resmigazete.gov.tr", 443), timeout=1)'):
            with self.subTest(kod=kod):
                r = subprocess.run([sys.executable, '-B', '-c', kod], capture_output=True, text=True, timeout=60,
                                   env=dict(os.environ, PYTHONPATH=ALT_SUREC_PYTHONPATH))
                self.assertNotEqual(r.returncode, 0)
                self.assertIn('AgaCikildi', r.stderr)


if __name__ == '__main__':
    unittest.main()
