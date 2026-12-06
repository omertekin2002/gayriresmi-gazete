"""site_uret: /veri/v1/ veri uçları (ozet.json, yil/{yyyy}.json, manifest.json) ve onların derleme kapısı.

Uçlar gerçek listeden (data/) bellekte üretilir ve geçici bir dizine yazılır; bütün site üretilmez, depoya hiçbir şey
yazılmaz. Kapının (veri_denetimi) gerçek uçlarda geçtiği ve bozulan, eksilen ya da fazladan eklenen bir dosyada geçmediği
sınanır."""
import hashlib, json, os, subprocess, sys, tempfile, unittest

import ortak  # noqa: F401  (ağ kilidi ve scripts/ yolu)
import olgular as O
import site_uret as S

AYAR = os.path.join(S.SITE, 'ayarlar.json')
LISTE = os.path.join(ortak.DEPO, 'data', 'resmi_gazete_sayilari.json')


def ayar_oku():
    with open(AYAR, encoding='utf-8') as f:
        return json.load(f)


class VeriUclari(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.v = O.Veri()
        cls.ayar = ayar_oku()
        cls.dosyalar = S.veri_uclari(cls.v, cls.ayar)

    # ------------------------------------------------------------------ yardımcılar
    def yaz(self, kok, dosyalar=None):
        for yol, b in (dosyalar or self.dosyalar).items():
            tam = os.path.join(kok, *S.VERI_DIZINI.split('/'), *yol.split('/'))
            os.makedirs(os.path.dirname(tam), exist_ok=True)
            with open(tam, 'wb') as f:
                f.write(b)

    def tam(self, kok, yol):
        return os.path.join(kok, *S.VERI_DIZINI.split('/'), *yol.split('/'))

    def denetim(self, kok, ayar=None):
        return S.veri_denetimi(kok, self.v, ayar or self.ayar)

    def gecmeyenler(self, sonuc):
        return [(ad, ay) for ad, ok, ay in sonuc if not ok]

    def json_(self, yol):
        return json.loads(self.dosyalar[yol].decode('utf-8'))

    # ------------------------------------------------------------------ içerik
    def test_dosya_kumesi(self):
        yillar = sorted({int(y.tarih[:4]) for y in self.v.satirlar})
        bek = {'ozet.json', 'manifest.json'} | {f'yil/{y}.json' for y in yillar}
        self.assertEqual(set(self.dosyalar), bek)
        for yol, b in self.dosyalar.items():
            with self.subTest(yol=yol):
                s = b.decode('utf-8')   # geçerli UTF-8
                json.loads(s)           # geçerli JSON
                self.assertTrue(s.endswith('\n'))
        # Türkçe harfler kaçışsız (ensure_ascii=False)
        self.assertIn('resmî değildir', self.dosyalar['ozet.json'].decode('utf-8'))
        self.assertNotIn('\\u', self.dosyalar['ozet.json'].decode('utf-8'))

    def test_yil_dosyalari_birlesince_liste(self):
        with open(LISTE, encoding='utf-8') as f:
            liste = json.load(f)
        birlesik = []
        for e in self.json_('ozet.json')['yillar']:
            d = self.json_(e['yol'])
            self.assertEqual((d['surum'], d['yil']), (S.VERI_SURUMU, e['yil']))
            self.assertEqual(list(d), ['surum', 'yil', 'kayitlar'])
            self.assertTrue(all(k['tarih'].startswith(f'{e["yil"]}-') for k in d['kayitlar']))
            birlesik += d['kayitlar']
        self.assertEqual(len(birlesik), len(liste))
        self.assertEqual(birlesik, liste)
        # alan sırası da depodaki JSON'la aynı
        self.assertEqual([list(k) for k in birlesik[:3]], [list(k) for k in liste[:3]])

    def test_ozet_olgularla_ayni(self):
        oz, o = self.json_('ozet.json'), O.ozet(self.v)
        self.assertEqual(oz['surum'], S.VERI_SURUMU)
        self.assertEqual(oz['sayim'], {'toplam_yayin': o['toplam_yayin'], 'asil_sayi': o['asil_sayi'], 'mukerrer': o['mukerrer']})
        self.assertEqual(oz['sayim']['toplam_yayin'], len(self.v.satirlar))
        # «python3 scripts/olgular.py son» ile aynı son sayı ve son gün
        r = subprocess.run([sys.executable, '-B', os.path.join(ortak.BETIKLER, 'olgular.py'), 'son'], capture_output=True,
                           text=True, check=True, env={**os.environ, 'PYTHONPATH': ortak.ALT_SUREC_PYTHONPATH})
        son_sayi, son_tarih = r.stdout.split()
        self.assertEqual(oz['son']['sayi'], int(son_sayi))
        self.assertEqual(oz['tarih_araligi']['son'], son_tarih)
        self.assertEqual(oz['son']['tarih'], self.v.son.tarih)
        self.assertEqual(oz['ilk'], {'sayi': 1, 'tarih': self.v.ilk_tarih})
        self.assertEqual((oz['olusturma'], oz['veri_surumu']), (self.v.olusturma, O.surum(self.v.olusturma)))
        lis = self.ayar['lisans']
        self.assertEqual(oz['lisans'], {'ad': lis['veri'], 'url': lis['url']})
        self.assertIn('resmî değildir', oz['dipnot'])
        yo = self.v.yil_ozeti()
        for e in oz['yillar']:
            self.assertEqual((e['asil_sayi'], e['mukerrer']), (yo[e['yil']]['asil'], yo[e['yil']]['muk']))
        self.assertEqual(sum(e['kayit'] for e in oz['yillar']), len(self.v.satirlar))

    def test_manifest(self):
        man = self.json_('manifest.json')
        self.assertEqual(man['surum'], S.VERI_SURUMU)
        yollar = [g['yol'] for g in man['dosyalar']]
        self.assertEqual(sorted(yollar), sorted(set(self.dosyalar) - {'manifest.json'}))
        for g in man['dosyalar']:
            b = self.dosyalar[g['yol']]
            self.assertEqual(g['bayt'], len(b))
            self.assertEqual(g['sha256'], hashlib.sha256(b).hexdigest())
            bek = 0 if g['yol'] == 'ozet.json' else len(self.json_(g['yol'])['kayitlar'])
            self.assertEqual(g['kayit'], bek)

    def test_belirlenimci(self):
        ikinci = S.veri_uclari(O.Veri(), ayar_oku())
        self.assertEqual(ikinci, self.dosyalar)

    def test_lisanssiz_ayar(self):
        ayar = {k: v for k, v in self.ayar.items() if k != 'lisans'}
        d = S.veri_uclari(self.v, ayar)
        self.assertIsNone(json.loads(d['ozet.json'])['lisans'])

    # ------------------------------------------------------------------ derleme kapısı
    def test_kapi_gercek_uclarda_gecer(self):
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td)
            sonuc = self.denetim(td)
        self.assertGreaterEqual(len(sonuc), 9)
        self.assertEqual(self.gecmeyenler(sonuc), [])

    def test_kapi_bozulan_dosyada_gecmez(self):
        yol = 'yil/1950.json'
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td)
            d = json.loads(self.dosyalar[yol])
            d['kayitlar'][0]['tarih'] = '1950-01-02' if d['kayitlar'][0]['tarih'] != '1950-01-02' else '1950-01-03'
            with open(self.tam(td, yol), 'wb') as f:
                f.write(S._json_bayt(d))
            kotu = self.gecmeyenler(self.denetim(td))
        adlar = ' | '.join(ad for ad, _ in kotu)
        self.assertIn('SHA-256', adlar)
        self.assertIn('data/resmi_gazete_sayilari.json', adlar)
        self.assertTrue(any(yol in ay for _, ay in kotu), kotu)

    def test_kapi_ayni_boyda_bozulmada_gecmez(self):
        yol = 'yil/1990.json'
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td)
            b = bytearray(self.dosyalar[yol])
            i = b.index(b'"sayi":') + len(b'"sayi":')
            b[i] = ord('9') if b[i] != ord('9') else ord('8')   # boyut aynı, içerik farklı
            with open(self.tam(td, yol), 'wb') as f:
                f.write(bytes(b))
            kotu = self.gecmeyenler(self.denetim(td))
        self.assertTrue(any('SHA-256' in ay and yol in ay for _, ay in kotu), kotu)

    def test_kapi_eksik_dosyada_gecmez(self):
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td)
            os.remove(self.tam(td, 'yil/2000.json'))
            kotu = self.gecmeyenler(self.denetim(td))
        self.assertTrue(any('yil/2000.json: dosya yok' in ay for _, ay in kotu), kotu)
        self.assertTrue(any('toplamı' in ad for ad, _ in kotu), kotu)

    def test_kapi_listede_olmayan_dosyada_gecmez(self):
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td)
            with open(self.tam(td, 'yil/fazla.json'), 'wb') as f:
                f.write(b'{}\n')
            kotu = self.gecmeyenler(self.denetim(td))
        self.assertEqual([ad for ad, _ in kotu], [f'veri uçları (/{S.VERI_DIZINI}/): manifestte olmayan dosya yok'])
        self.assertIn('yil/fazla.json', kotu[0][1])

    def test_kapi_manifest_yoksa_gecmez(self):
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td)
            os.remove(self.tam(td, 'manifest.json'))
            sonuc = self.denetim(td)
        self.assertEqual(len(sonuc), 1)
        self.assertFalse(sonuc[0][1])

    def test_kapi_tutarli_ama_yanlis_ozette_gecmez(self):
        """Manifest yeniden hesaplanmış olsa da (bozulma gizlenmiş olsa da) ozet.json'un rakamları olgular.py'ye bağlı."""
        oz = self.json_('ozet.json')
        oz['sayim']['asil_sayi'] += 1
        oz['dipnot'] = 'Gayriresmî Gazete'
        dosyalar = dict(self.dosyalar)
        dosyalar['ozet.json'] = S._json_bayt(oz, 1)
        man = self.json_('manifest.json')
        for g in man['dosyalar']:
            if g['yol'] == 'ozet.json':
                g['bayt'], g['sha256'] = len(dosyalar['ozet.json']), hashlib.sha256(dosyalar['ozet.json']).hexdigest()
        dosyalar['manifest.json'] = S._json_bayt(man, 1)
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td, dosyalar)
            kotu = self.gecmeyenler(self.denetim(td))
        adlar = ' | '.join(ad for ad, _ in kotu)
        self.assertIn('olgular.py ile aynı', adlar)
        self.assertIn('resmî değildir', adlar)
        self.assertEqual(len(kotu), 2, kotu)

    def test_kapi_yol_kacisi_reddedilir(self):
        man = self.json_('manifest.json')
        man['dosyalar'].append({'yol': '../../index.html', 'bayt': 0, 'sha256': '', 'kayit': 0})
        dosyalar = dict(self.dosyalar)
        dosyalar['manifest.json'] = S._json_bayt(man, 1)
        with tempfile.TemporaryDirectory() as td:
            self.yaz(td, dosyalar)
            kotu = self.gecmeyenler(self.denetim(td))
        self.assertTrue(any('geçersiz' in ay for _, ay in kotu), kotu)


class Hakkinda(unittest.TestCase):
    def test_hakkinda_uclara_baglanir(self):
        with open(os.path.join(S.SABLON, 'hakkinda.html'), encoding='utf-8') as f:
            s = f.read()
        for yol in ('ozet.json', 'manifest.json'):
            self.assertIn(f'href="$onek/{S.VERI_DIZINI}/{yol}"', s)


if __name__ == '__main__':
    unittest.main()
