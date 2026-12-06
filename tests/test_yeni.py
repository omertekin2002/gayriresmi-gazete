"""cmd_yeni(): günlük otomatik işin eklediği yeni sayılar. Siteye gitmez (istek() sahte siteyle değiştirilir), deponun
geçici bir kopyasında çalışır; deponun kendisine hiçbir şey yazılmaz."""
import argparse, contextlib, csv, datetime, gzip, json, os, unittest
from unittest import mock

from ortak import SahteSite, agac_ozeti, gecici_depo, gunluk_adres, sayfa_a, sayfa_yayimsiz, sessiz, yt


def liste_oku():
    with open(yt.LISTE, encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def kanit_oku():
    with gzip.open(yt.KANIT_GUNLUK, 'rt', encoding='utf-8') as f:
        return [json.loads(l) for l in f]


class Yeni(unittest.TestCase):
    def setUp(self):
        yigin = contextlib.ExitStack()
        self.addCleanup(yigin.close)
        self.kok = yigin.enter_context(gecici_depo())
        self.site = SahteSite(yt.LISTE)
        yigin.enter_context(mock.patch.object(yt, 'istek', self.site.istek))
        yigin.enter_context(mock.patch.object(yt.time, 'sleep', lambda s: None))
        rows = liste_oku()
        son = max((r for r in rows if r['mukerrer'] == '0'), key=lambda r: int(r['sayi']))
        self.son_n, self.son_t = int(son['sayi']), datetime.date.fromisoformat(son['tarih'])
        self.muk_son = sum(1 for r in rows if r['mukerrer'] != '0' and r['sayi'] == son['sayi'])
        self.ilk_satir = len(rows)
        self.ilk_kanit = len(kanit_oku())   # kanıt dosyası yalnızca sona eklenir: bu çalışmanın yazdıkları bu sıradan sonradır

    def calistir(self, bitis):
        with sessiz():
            yt.cmd_yeni(argparse.Namespace(bitis=bitis.isoformat(), bekle=0, kuru=False))

    def url(self, d, k=0):
        return gunluk_adres(d, k)

    def yeni_kanit(self):
        """Bu çalışmanın kanıt dosyasına eklediği kayıtlar (depodan gelen eski kayıtlar sayılmaz: günlük iş her gün yenilerini ekler)."""
        hepsi = kanit_oku()
        self.assertGreaterEqual(len(hepsi), self.ilk_kanit, 'kanıt dosyasından kayıt silindi')
        return hepsi[self.ilk_kanit:]

    def satirlar(self, **kosul):
        return [r for r in liste_oku() if all(r[k] == v for k, v in kosul.items())]

    def json_kaydi(self, sayi, mukerrer):
        with open(yt.JSONF, encoding='utf-8') as f:
            return [e for e in json.load(f) if e['sayi'] == sayi and e['mukerrer'] == mukerrer]

    # ------------------------------------------------------------------ eklenen satırlar
    def test_yeni_gun_eklenir(self):
        d, n = self.son_t + datetime.timedelta(days=1), self.son_n + 1
        self.site.ozel[self.url(d)] = (200, sayfa_a(d, n))
        self.calistir(d)
        yeni = self.satirlar(sayi=str(n))
        self.assertEqual(len(yeni), 1)
        r = yeni[0]
        self.assertEqual((r['tarih'], r['mukerrer'], r['url'], r['tarih_kaynagi']),
                         (d.isoformat(), '0', self.url(d), yt.ETIKET['eskiler']))
        self.assertEqual(r['gun'], yt.GUN[d.weekday()])
        self.assertEqual(len(liste_oku()), self.ilk_satir + 1)
        self.assertEqual(liste_oku()[-1]['sayi'], str(n))
        j = self.json_kaydi(n, 0)
        self.assertEqual(len(j), 1)
        self.assertEqual((j[0]['tarih'], j[0]['tarih_kaynagi']), (d.isoformat(), 'eskiler'))
        k = [e for e in self.yeni_kanit() if e['tarih'] == d.isoformat()]
        self.assertEqual(len(k), 1)
        self.assertEqual((k[0]['okunan']['sayi'], k[0]['mukerrer_sayfalari']), (n, [{'k': 1, 'durum': 404}]))
        with open(yt.RAPOR, encoding='utf-8') as f:
            rap = json.load(f)
        self.assertEqual(rap['son'], f'{d.isoformat()} / Sayı {n}')
        self.assertFalse(os.path.exists(yt.YAZIM), 'yazım işareti kaldırılmadı')

    def test_yeni_gun_mukerreriyle_eklenir(self):
        d, n = self.son_t + datetime.timedelta(days=1), self.son_n + 1
        self.site.ozel[self.url(d)] = (200, sayfa_a(d, n))
        self.site.ozel[self.url(d, 1)] = (200, sayfa_a(d, n, 1))
        self.calistir(d)
        self.assertEqual(sorted((r['mukerrer'], r['tarih'], r['url']) for r in self.satirlar(sayi=str(n))),
                         [('0', d.isoformat(), self.url(d)), ('1', d.isoformat(), self.url(d, 1))])
        self.assertIn(self.url(d, 2), self.site.istekler)   # M sayfaları 404'e kadar yoklanır

    def test_son_gunun_gec_mukerreri_eklenir(self):
        d, n, k = self.son_t, self.son_n, self.muk_son + 1
        self.site.ozel[self.url(d, k)] = (200, sayfa_a(d, n, k))
        self.calistir(d)   # yeni gün yok; yalnızca son günlerin geç gelen mükerrerleri
        eklenen = self.satirlar(sayi=str(n), mukerrer=str(k))
        self.assertEqual(len(eklenen), 1)
        self.assertEqual((eklenen[0]['tarih'], eklenen[0]['url']), (d.isoformat(), self.url(d, k)))
        self.assertEqual(len(liste_oku()), self.ilk_satir + 1)
        self.assertEqual(len(self.json_kaydi(n, k)), 1)
        # son günün kanıt kaydı varsa yalnızca M{muk_son+1}'den sonrası yoklanır ('gec_mukerrer_sayfalari'); kaydı yoksa (satır
        # elle eklenmiş) gün baştan okunur ('mukerrer_sayfalari'). İkisinde de M{k} bulunmuş, M{k+1} 404 olmalı.
        gec = [e for e in self.yeni_kanit() if e['tarih'] == d.isoformat()]
        self.assertEqual(len(gec), 1)
        sayfalar = gec[0].get('gec_mukerrer_sayfalari') or gec[0].get('mukerrer_sayfalari')
        self.assertEqual([(m['k'], m['durum']) for m in sayfalar[-2:]], [(k, 200), (k + 1, 404)])

    def test_yayimlanmayan_gun_satir_eklemez(self):
        d = self.son_t + datetime.timedelta(days=1)
        self.site.ozel[self.url(d)] = (200, sayfa_yayimsiz())
        # günlük iş bu günü yayımsız olarak zaten kaydetmişse (sonraki sayı henüz listede değilken) kayıt yinelenmez
        zaten = any(e['tarih'] == d.isoformat() and (e.get('okunan') or {}).get('yayimlanmadi') for e in kanit_oku())
        once = agac_ozeti(self.kok)
        self.calistir(d)
        sonra = agac_ozeti(self.kok)
        for yol in ('data/resmi_gazete_sayilari.csv', 'data/resmi_gazete_sayilari.json', 'data/yillik_ozet.csv',
                    'data/dogrulama_raporu.json'):
            self.assertEqual(once[yol], sonra[yol], f'{yol} değişti')
        k = self.yeni_kanit()
        if not zaten:
            self.assertEqual(len(k), 1)   # gazetenin yayımlanmadığı gün kanıta bir kez yazılır
            self.assertEqual(k[0]['tarih'], d.isoformat())
            self.assertTrue(k[0]['okunan']['yayimlanmadi'])
            self.assertIsNone(k[0]['okunan']['sayi'])
        self.assertIn(self.url(d, 1), self.site.istekler)   # yayımlanmayan günün M sayfaları da yoklanır
        # Ertesi sabahki çalışma (sonraki sayı henüz yok) aynı günü yeniden okur ama kanıta yeniden yazmaz
        self.ilk_kanit = len(kanit_oku())
        self.calistir(d)
        self.assertEqual(self.yeni_kanit(), [], 'yayımlanmayan gün kanıta ikinci kez yazıldı')
        sonra2 = agac_ozeti(self.kok)
        for yol in ('data/resmi_gazete_sayilari.csv', 'data/resmi_gazete_sayilari.json'):
            self.assertEqual(once[yol], sonra2[yol], f'{yol} değişti')

    # ------------------------------------------------------------------ hiçbir şey yazmadan durması gerekenler
    def durur(self, bitis, ileti):
        once = agac_ozeti(self.kok)
        with self.assertRaises(SystemExit) as c:
            self.calistir(bitis)
        self.assertIn(ileti, str(c.exception))
        self.assertEqual(agac_ozeti(self.kok), once, 'durdurulan çalışma bir dosya yazdı ya da değiştirdi')
        self.assertFalse(os.path.exists(yt.YEREL), 'durdurulan çalışma yerel/ dizinini kurdu')

    def test_oz_sinama_tutmazsa_durur(self):
        # sayfa düzeni değişmiş: bilinen son günlerin hiçbiri listedeki numarayla okunmuyor
        for (t, k), n in list(self.site.liste.items()):
            if k == 0:
                self.site.ozel[self.url(datetime.date.fromisoformat(t))] = (200, sayfa_a(datetime.date.fromisoformat(t), n + 7))
        d = self.son_t + datetime.timedelta(days=1)
        self.site.ozel[self.url(d)] = (200, sayfa_a(d, self.son_n + 1))
        self.durur(d, 'Ayrıştırıcı bilinen son 8 günün hiçbirini doğru okumadı')
        self.assertNotIn(self.url(d), self.site.istekler, 'öz-sınama geçmeden yeni günlere gidildi')

    def test_beklenmeyen_sayi_numarasi_durur(self):
        d = self.son_t + datetime.timedelta(days=1)
        self.site.ozel[self.url(d)] = (200, sayfa_a(d, self.son_n + 2))   # bir numara atlanmış
        self.durur(d, 'beklenmeyen künye')

    def test_beklenmeyen_tarih_durur(self):
        d = self.son_t + datetime.timedelta(days=1)
        self.site.ozel[self.url(d)] = (200, sayfa_a(d + datetime.timedelta(days=1), self.son_n + 1))
        self.durur(d, 'beklenmeyen künye')

    def test_gecici_hata_durur(self):
        d = self.son_t + datetime.timedelta(days=1)
        self.site.ozel[self.url(d)] = (None, b'TimeoutError: timed out')
        self.durur(d, 'günün ana sayfası okunamadı')


if __name__ == '__main__':
    unittest.main()
