"""scripts/atif.py: arama kutusunun (site/varliklar/bul.js) Python karşılığı.

1. Python yanitlar() site/sinama/bul_ornekleri.json örneklerinin beklentilerini karşılar (ilk_baglanti, kart_sayisi, sinif,
   icerir); katla() site/sinama/katlama.json vektörlerini geçer. Bunlar node istemez.
2. Aynı örnekler ve aşağıdaki ek girdiler için Python ile bul.js birebir aynı sonucu verir: cozumle() aynı sözlüğü, yanitlar()
   aynı sayıda kartı aynı sırayla (sınıf, paragraf metinleri, düğme etiketleri ve bağlantıları). bul.js, gerçek listenin
   çözümleyici verisiyle (olgular.Veri.arama_verisi(), sitedeki rg-veri) `node` ile çalıştırılır. `node` yoksa bu kısım
   yerelde atlanır, CI'da (CI ortam değişkeni varsa) hata verir; tests/test_bul.py ile aynı kural.
3. Komut satırı: --json çıktısı ve okunur çıktı (ağ kilidi altında bir alt süreçte).
Depoya hiçbir şey yazılmaz: geçici dosyalar geçici bir dizinde kalır."""
import html, json, os, re, shutil, subprocess, sys, tempfile, unittest

import ortak
import olgular as O
import atif as A

SINAMA = os.path.join(ortak.DEPO, 'site', 'sinama')
BUL_JS = os.path.join(ortak.DEPO, 'site', 'varliklar', 'bul.js')
ATIF = os.path.join(ortak.BETIKLER, 'atif.py')

# Örnek dosyasında olmayan, yalnızca iki uygulamanın aynı yanıtı verdiğini sınayan girdiler (beklenen yanıt yazılmaz).
EK_GIRDILER = [
    '', '   ', 'RG', 'son sayı', 'En Son', 'güncel', 'İSTANBUL 1982', '09/11/1982', '11/09/1982', '03/03/1990',
    '9.11.1982 Salı 17863', '9 Kas 1982', '9 kasım, 1982', '09 . 11 . 1982', '1982-11-9', '2026-02-29', '2024-02-29',
    '00.00.2000', '01.01.0099', '28.02.1337 Pazartesi', '1 Mart 1340', 'Mart 1340', 'Şubat 2001', '13.1990', '0.1990',
    '1982 yıl', '1921', '2099', '2026', '17863/1', '17863/12', '30473 m 4', '30473-m9', "30473'ün 3'üncü mükerreri",
    '30473 3 üncü mükerrer', '30473 mükerreri', '1 2 3', '0', '1000000', '33452 33453', 'Kanun 5237 ve 7034',
    'KHK 375', 'cbk 1', 'RG 9.11.1982 / 17863 / M1', '09.11.1982 tarihli ve 17863 (2. Mükerrer) sayılı',
    'RG 01.05.1927/588 M2', '01.05.1927/588 mükerrer', 'RG 01.05.1927 / 588 (Mükerrer)', '28.04.1927 tarihli 588 sayılı',
    '28.04.1927 tarihli ve 588 (Mükerrer)', '588', '588 M2', '07.02.1921', '06.02.1921', '07.02.1921/1', '1920-10-07/1',
    '29.10.2002/24921', '29.10.2002/24921 M1', '09.07.2018/30473 M3', '09.07.2018/30473 M9', '30473 m1 m2',
    'RG 09.11.1982/17863', 'RG 09.11.1982 /17863', 'Resmî  Gazete’nin 9 Kasım 1982 tarihli',
    'RG 17863 sayılı 09.11.1982 tarihli', '5/3/1990/20452', '1/13/1990', '13/1/1990', '31/12/1999', '12/31/1999',
]
KATLA_EK = ['İstanbul', 'ÂÎÛ âîû', 'Ǆ', 'ﬁ', 'a҃b', 'x   y', '﻿abc﻿', 'Ö', "Ankara’da 'nin"]


def js_kartlari(h):
    """bul.js kartının HTML'inden sınıf, «alt» işareti, paragraf metinleri ve düğmeler (etiket, bağlantı)."""
    m = re.match(r'<div class="yanit (alt )?([^"]*)">', h)
    return {'alt': bool(m[1]), 'sinif': m[2].strip(),
            'satirlar': [html.unescape(x) for x in re.findall(r'<p[^>]*>(.*?)</p>', h)],
            'baglantilar': [[html.unescape(e), html.unescape(u)] for u, e in re.findall(r'<a [^>]*href="([^"]*)">(.*?)</a>', h)]}


def py_karti(k):
    return {'alt': k['alt'], 'sinif': k['sinif'], 'satirlar': k['satirlar'], 'baglantilar': k['baglantilar']}


class Ortak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(SINAMA, 'bul_ornekleri.json'), encoding='utf-8') as f:
            cls.ornek = json.load(f)
        with open(os.path.join(SINAMA, 'katlama.json'), encoding='utf-8') as f:
            cls.vek = json.load(f)
        cls.veri = O.Veri()
        cls.kural = A.ayarlar()['mukerrer_atif_kurali']
        cls.R = A.Cozumleyici(cls.veri.arama_verisi(cls.kural, ''))


class Beklentiler(Ortak):
    """Örneklerin kendi beklentileri, bul.js'i çalıştırmadan (site_uret.js_sinamalari'nin okuduğu biçimde)."""

    def test_katlama_vektorleri(self):
        for ham, bek in self.vek:
            with self.subTest(ham=ham):
                self.assertEqual(A.katla(ham), bek)

    def test_ornekler(self):
        self.assertGreaterEqual(len(self.ornek), 48)
        for o in self.ornek:
            q = o['q']
            with self.subTest(q=q):
                ys = self.R.yanitlar(q)
                self.assertTrue(ys)
                if 'ilk_baglanti' in o:
                    self.assertEqual(ys[0]['href'], o['ilk_baglanti'].replace('{son}', str(self.veri.son_sayi)))
                if 'kart_sayisi' in o:
                    self.assertEqual(len(ys), o['kart_sayisi'])
                if 'sinif' in o:
                    self.assertEqual(next(y['sinif'] for y in ys if y['sinif']), o['sinif'])
                metin = '\n'.join(x for y in ys for x in y['satirlar'] + [e for e, _ in y['baglantilar']])
                for parca in o.get('icerir', []):
                    self.assertIn(parca, metin)

    def test_kabul_ornekleri(self):
        # issue #14'ün kabul ölçütlerindeki üç atıf
        y = self.R.yanitlar('RG 09.11.1982/17863')[0]
        self.assertEqual((y['tur'], y['sinif'], y['sayi'], y['mukerrer'], y['tarih'], y['href']),
                         ('eslesme', 'uyusur', 17863, 0, '1982-11-09', '/sayi/17863/'))
        y = self.R.yanitlar('RG 08.12.2001/24670')[0]
        self.assertEqual((y['sinif'], y['tarihteki_sayi'], y['notlar']), ('uyusmaz', 24607, ['Rakamlar yer değiştirmiş olabilir.']))
        y = self.R.yanitlar('RG 01.05.1927/588 M1')[0]
        self.assertEqual((y['sinif'], y['sayi'], y['mukerrer'], y['mukerrer_adi'], y['tarih'], y['href']),
                         ('uyusur', 588, 1, 'Mükerrer', '1927-05-01', '/sayi/588/#m1'))
        self.assertIn('Asıl sayı 588 başka bir günde yayımlandı: 28 Nisan 1927 Perşembe.', y['notlar'])

    def test_yanit_turleri_ve_ipuclari(self):
        tur = lambda q: [y['tur'] for y in self.R.yanitlar(q)]  # noqa: E731
        self.assertEqual(tur('31.02.2001'), ['gecersiz'])
        self.assertEqual(tur('1982'), ['yil', 'sayi'])
        self.assertEqual(tur('5/3/1990'), ['tarih', 'tarih'])
        self.assertTrue(self.R.yanitlar('5/3/1990')[1]['alt'])
        self.assertEqual(tur('7034 sayılı Kanun'), ['sayi', 'yardim'])
        self.assertEqual(tur('zzz'), ['yardim'])
        self.assertEqual(self.R.yanitlar('RG 09.11.1982/17864')[0]['notlar'], ['Tek hane farklı: yazım hatası olabilir.'])
        self.assertEqual(self.R.yanitlar('9 Kasım 1982 Pazartesi')[0]['notlar'],
                         ['Yazdığınız gün adı (Pazartesi) bu tarihle uyuşmuyor.'])
        self.assertEqual(self.R.yanitlar('28 Şubat 1337')[0]['notlar'], ['Rumi 1337 yılı miladi 1921 olarak okundu.'])
        self.assertEqual(self.R.yanitlar('kanun 5237')[-1]['href'], 'https://www.mevzuat.gov.tr/')
        self.assertEqual(self.R.yanitlar('   '), [])
        # 0100–0999 yılları: bul.js burada bozuk metin üretir (JavaScript karşılaştırmasına girmez); Python listeden önce der
        y = self.R.yanitlar('01.01.0999')[0]
        self.assertEqual((y['satirlar'][0], y['href']), ('1 Ocak 999 Salı', '/sayi/1/'))

    def test_cozumle(self):
        self.assertEqual(self.R.cozumle('RG 09.11.1982/17863 Salı'),
                         {'ham': 'RG 09.11.1982/17863 Salı', 'tarih': '1982-11-09', 'gun': 1, 'n': 17863})
        self.assertEqual(self.R.cozumle('5/3/1990'), {'ham': '5/3/1990', 'tarih': '1990-03-05', 'alt': '1990-05-03'})
        self.assertEqual(self.R.cozumle('Kasım 1338'), {'ham': 'Kasım 1338', 'ay': [1922, 11]})
        self.assertEqual(self.R.cozumle('01.01.0099'), {'ham': '01.01.0099', 'gecersiz': True})
        self.assertEqual(self.R.cozumle('17863 mükerrer'), {'ham': '17863 mükerrer', 'k': 1, 'kSirasiz': True, 'n': 17863})

    def test_kok_adres(self):
        self.assertEqual(A.kok_adres({'kok_url': None, 'depo_url': 'https://github.com/Ornek/depo-adi'}),
                         'https://ornek.github.io/depo-adi')
        self.assertEqual(A.kok_adres({'kok_url': 'https://alan.adi/', 'depo_url': 'https://github.com/a/b'}), 'https://alan.adi')
        self.assertEqual(A.mutlak('/sayi/1/', 'https://k'), 'https://k/sayi/1/')
        self.assertEqual(A.mutlak('https://www.mevzuat.gov.tr/', 'https://k'), 'https://www.mevzuat.gov.tr/')


class JavaScriptIleAyni(Ortak):
    """Python ve bul.js aynı girdilere birebir aynı sonucu verir."""

    @classmethod
    def setUpClass(cls):
        node = shutil.which('node')
        if not node:
            if os.environ.get('CI'):
                raise AssertionError('node bulunamadı: CI\'da atif.py ile bul.js karşılaştırması atlanamaz')
            raise unittest.SkipTest('node bulunamadı; atif.py ile bul.js karşılaştırması atlandı')
        super().setUpClass()
        cls.girdiler = [o['q'] for o in cls.ornek] + EK_GIRDILER
        cls.katlanacak = [a for a, _ in cls.vek] + EK_GIRDILER + KATLA_EK
        cls.js = {onek: cls.calistir(node, onek) for onek in ('', '/gayriresmi-gazete')}

    @classmethod
    def calistir(cls, node, onek):
        with tempfile.TemporaryDirectory(prefix='gg-atif-') as td:
            vy, gy = os.path.join(td, 'veri.json'), os.path.join(td, 'girdi.json')
            with open(vy, 'w', encoding='utf-8') as f:
                json.dump(cls.veri.arama_verisi(cls.kural, onek), f, ensure_ascii=False)
            with open(gy, 'w', encoding='utf-8') as f:
                json.dump({'q': cls.girdiler, 'katla': cls.katlanacak}, f, ensure_ascii=False)
            betik = ("const fs=require('fs');const R=require(process.argv[1])(JSON.parse(fs.readFileSync(process.argv[2],'utf8')));"
                     "const G=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));"
                     "process.stdout.write(JSON.stringify({out:G.q.map(q=>({c:R.cozumle(q),k:R.yanitlar(q).map(k=>({html:k.html,href:k.href}))})),"
                     "katla:G.katla.map(R.katla)}));")
            r = subprocess.run([node, '-e', betik, BUL_JS, vy, gy], capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise AssertionError(f'bul.js çalışmadı: {r.stderr[-400:]}')
        return json.loads(r.stdout)

    def test_katla(self):
        js = self.js['']['katla']
        for ham, j in zip(self.katlanacak, js):
            with self.subTest(ham=ham):
                self.assertEqual(A.katla(ham), j)

    def test_cozumle(self):
        for q, j in zip(self.girdiler, self.js['']['out']):
            with self.subTest(q=q):
                self.assertEqual(self.R.cozumle(q), j['c'])

    def test_yanitlar(self):
        for onek, js in self.js.items():
            R = A.Cozumleyici(self.veri.arama_verisi(self.kural, onek))
            for q, j in zip(self.girdiler, js['out']):
                with self.subTest(onek=onek, q=q):
                    ys = R.yanitlar(q)
                    self.assertEqual(len(ys), len(j['k']))
                    self.assertEqual(ys[0]['href'] if ys else None, j['k'][0]['href'] if j['k'] else None)
                    for y, k in zip(ys, j['k']):
                        self.assertEqual(y['href'], k['href'])
                        self.assertEqual(py_karti(y), js_kartlari(k['html']))


class KomutSatiri(unittest.TestCase):
    def calistir(self, *arg):
        r = subprocess.run([sys.executable, '-B', ATIF, *arg], capture_output=True, text=True, timeout=120, cwd=ortak.DEPO,
                           env={**os.environ, 'PYTHONPATH': ortak.ALT_SUREC_PYTHONPATH})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_json(self):
        out = json.loads(self.calistir('--json', 'RG 08.12.2001/24670', '13.10.1994 tarih ve 22079 sayılı'))
        self.assertEqual([o['atif'] for o in out], ['RG 08.12.2001/24670', '13.10.1994 tarih ve 22079 sayılı'])
        y = out[0]['yanitlar'][0]
        self.assertEqual(y['sinif'], 'uyusmaz')
        self.assertIn('Rakamlar yer değiştirmiş olabilir.', y['notlar'])
        self.assertTrue(y['url'].endswith('/sayi/24670/'))
        self.assertEqual(out[1]['yanitlar'][0]['href'], '/sayi/22079/')
        self.assertEqual(out[1]['cozumleme'], {'ham': '13.10.1994 tarih ve 22079 sayılı', 'tarih': '1994-10-13', 'n': 22079})

    def test_okunur(self):
        out = self.calistir('--kok-url', 'https://ornek.org/', 'RG 09.11.1982/17863', 'RG 01.05.1927/588 M1', 'kanun 5237')
        self.assertIn('✓ Sayı 17863 · 09.11.1982 · https://ornek.org/sayi/17863/', out)
        self.assertIn('✓ Sayı 588 · Mükerrer · 01.05.1927 · https://ornek.org/sayi/588/#m1', out)
        self.assertIn('Kanun ya da karar numarasıyla arama henüz yok. · https://www.mevzuat.gov.tr/', out)

    def test_ice_alma_veri_okumaz(self):
        # atif.py'yi içeri almak siteyi üretmez, listeyi okumaz, ağa çıkmaz
        kod = ("import sys, atif; assert 'site_uret' not in sys.modules; "
               "assert atif.varsayilan.cache_info().currsize == 0; print('tamam')")
        r = subprocess.run([sys.executable, '-B', '-c', kod], capture_output=True, text=True, timeout=60,
                           env={**os.environ, 'PYTHONPATH': os.pathsep.join([ortak.ALT_SUREC_PYTHONPATH, ortak.BETIKLER])})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'tamam'), r.stderr)


if __name__ == '__main__':
    unittest.main()
