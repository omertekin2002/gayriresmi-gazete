#!/usr/bin/env python3
"""Gayriresmî Gazete'nin bütün rakamlarının, tarih biçimlerinin ve ortak metinlerinin tek kaynağı.

Site (scripts/site_uret.py) ve README (scripts/render_readme.py) rakamları buradan alır; hiçbir sayfada rakam elle yazılmaz.
Yalnızca Python standart kütüphanesi; Python 3.9 ile çalışır.

  python3 scripts/olgular.py son       # listedeki son asıl sayı ve tarihi: «33434 2026-11-18»
  python3 scripts/olgular.py ozet      # temel rakamlar (JSON)
"""
import bisect, collections, csv, datetime, gzip, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
RESMI = 'https://www.resmigazete.gov.tr/'

AY = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']
AY_KISA = ['Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu', 'Eyl', 'Eki', 'Kas', 'Ara']
AY_SLUG = ['ocak', 'subat', 'mart', 'nisan', 'mayis', 'haziran', 'temmuz', 'agustos', 'eylul', 'ekim', 'kasim', 'aralik']
GUN = ['Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar']
GUN_KISA = ['Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt', 'Paz']
# Arşiv PDF'lerindeki büyük dosya notunun sabit ön eki: bu kısım bir süreç bilgisidir, künye kusuru değildir.
SUREC_NOTU = "arşiv PDF'i 10 MB'tan büyük; künye yerel indirmeyle okundu"
MUKERRER_KURALLARI = ('baskiyi_izle', 'hep_sira')


# ----------------------------------------------------------------------------- arama (bul.js ve atif.py ortak verisi)
def rumi_sinirlari():
    """scripts/rgdate.py to_greg_year'ın Rumi kabul ettiği yıllar ve farkı: [ilk, son, fark]."""
    import rgdate
    ys = [y for y in range(1200, 1500) if rgdate.to_greg_year(y) != y]
    return [min(ys), max(ys), rgdate.to_greg_year(min(ys)) - min(ys)]


def arama_aylari():
    """Katlanmış ay adı → ay numarası: rgdate.MONTH_MAP (eski ay adları dahil) ve ay adlarının üç harfli kısaltmaları."""
    import rgdate
    aylar = dict(rgdate.MONTH_MAP)
    for i, s in enumerate(AY_SLUG):
        aylar.setdefault(s[:3], i + 1)
    return aylar


# ----------------------------------------------------------------------------- biçimler
def gun(iso):
    return datetime.date.fromisoformat(iso)


def bicim_sayi(n):
    """35437 → «35.437» (tr-TR). Sayı numaraları bu biçimle YAZILMAZ: atıfta oldukları gibi gruplanmadan yazılır."""
    return f'{n:,}'.replace(',', '.')


def bicim_ondalik(x, hane=1):
    return f'{x:.{hane}f}'.replace('.', ',')


def tarih_uzun(iso):
    d = gun(iso)
    return f'{d.day} {AY[d.month - 1]} {d.year}'


def tarih_gunlu(iso):
    d = gun(iso)
    return f'{d.day} {AY[d.month - 1]} {d.year} {GUN[d.weekday()]}'


def tarih_nokta(iso):
    d = gun(iso)
    return f'{d.day:02d}.{d.month:02d}.{d.year}'


def tarih_kisa(iso, yil=False):
    d = gun(iso)
    return f'{d.day} {AY_KISA[d.month - 1]}' + (f' {d.year}' if yil else '')


def gun_adi(iso):
    return GUN[gun(iso).weekday()]


def tr_upper(s):
    return s.replace('i', 'İ').replace('ı', 'I').upper()


def boyut(bayt):
    """2727616 → «2,7 MB» (10^6 bayt)."""
    if bayt >= 1e6:
        return bicim_ondalik(bayt / 1e6) + ' MB'
    return bicim_sayi(max(1, round(bayt / 1e3))) + ' KB'


def surum(iso):
    """Veri sürümü: oluşturma tarihi, noktalı (2026.11.18)."""
    return iso.replace('-', '.')


def _son_hane_okunus(n):
    birler = ['sıfır', 'bir', 'iki', 'üç', 'dört', 'beş', 'altı', 'yedi', 'sekiz', 'dokuz']
    onlar = ['', 'on', 'yirmi', 'otuz', 'kırk', 'elli', 'altmış', 'yetmiş', 'seksen', 'doksan']
    n = abs(n)
    if n == 0:
        return 'sıfır'
    if n % 10:
        return birler[n % 10]
    if n % 100:
        return onlar[(n // 10) % 10]
    if n % 1000:
        return 'yüz'
    if n % 1000000:
        return 'bin'
    return 'milyon'


def _son_unlu(kelime):
    for ch in reversed(kelime):
        if ch in 'aeıioöuü':
            return ch
    return 'e'


def ek_sayi(n, tur):
    """Sayıya ünlü uyumlu ek: tur ∈ {'den', 'e', 'de', 'in'}. ek_sayi(17852, 'den') → «17852'den»."""
    k = _son_hane_okunus(n)
    u = _son_unlu(k)
    kalin = u in 'aıou'
    sert = k[-1] in 'çfhkpsşt'
    if tur == 'den':
        ek = ('t' if sert else 'd') + ('a' if kalin else 'e') + 'n'
    elif tur == 'de':
        ek = ('t' if sert else 'd') + ('a' if kalin else 'e')
    elif tur == 'e':
        son_unlu = k[-1] in 'aeıioöuü'
        ek = ('y' if son_unlu else '') + ('a' if kalin else 'e')
    elif tur == 'in':
        son_unlu = k[-1] in 'aeıioöuü'
        dar = {'a': 'ı', 'ı': 'ı', 'o': 'u', 'u': 'u', 'e': 'i', 'i': 'i', 'ö': 'ü', 'ü': 'ü'}[u]
        ek = ('n' if son_unlu else '') + dar + 'n'
    else:
        raise ValueError(tur)
    return f"{n}'{ek}"


# ----------------------------------------------------------------------------- veri
class Yayin:
    __slots__ = ('sira', 'tarih', 'sayi', 'muk', 'yayin_adi', 'url', 'kaynak', 'not_')

    def __init__(self, r):
        self.sira = int(r['sira'])
        self.tarih = r['tarih']
        self.sayi = int(r['sayi'])
        self.muk = int(r['mukerrer'])
        self.yayin_adi = r['yayin_adi']
        self.url = r['url']
        self.kaynak = r['tarih_kaynagi']
        self.not_ = r['not'] or ''

    @property
    def anahtar(self):
        """Arşiv dosya anahtarı (arsiv/<anahtar>.pdf) ya da günlük sayfa için None."""
        if self.url.startswith(RESMI + 'arsiv/'):
            return self.url[len(RESMI) + len('arsiv/'):-len('.pdf')]
        return None

    @property
    def kimlik(self):
        return f'{self.sayi}' + (f'-m{self.muk}' if self.muk else '')

    @property
    def capa(self):
        return f'm{self.muk}' if self.muk else 'asil'

    def not_parcalari(self):
        return [p.strip() for p in self.not_.split(' | ') if p.strip()] if self.not_ else []


def _oku_json(yol):
    with open(yol, encoding='utf-8') as f:
        return json.load(f)


class Veri:
    """Listenin ve yardımcı dosyaların bellekteki görünümü. Ağır kanıt dosyaları yalnızca istenince okunur."""

    def __init__(self, repo=REPO):
        self.repo = repo
        with open(os.path.join(repo, 'data', 'resmi_gazete_sayilari.csv'), encoding='utf-8', newline='') as f:
            self.satirlar = [Yayin(r) for r in csv.DictReader(f)]
        self.rapor = _oku_json(os.path.join(repo, 'data', 'dogrulama_raporu.json'))
        sz = _oku_json(os.path.join(repo, 'data', 'sozluk.json'))['tarih_kaynagi']
        self.sozluk = {k['etiket']: k for k in sz}
        self.sozluk_kod = {k['kod']: k for k in sz}
        self.kurallar = _oku_json(os.path.join(repo, 'data', 'yayimsiz_gun_kurallari.json'))['kurallar']
        self.site_duzeltmeleri = _oku_json(os.path.join(repo, 'data', 'resmi_site_duzeltmeleri.json'))
        self.aileler = collections.OrderedDict()
        self.gunler = collections.defaultdict(list)
        for y in self.satirlar:
            self.aileler.setdefault(y.sayi, []).append(y)
            self.gunler[y.tarih].append(y)
        for v in self.aileler.values():
            v.sort(key=lambda y: y.muk)
        for v in self.gunler.values():
            v.sort(key=lambda y: (y.sayi, y.muk))
        self.asil = sorted((y for y in self.satirlar if y.muk == 0), key=lambda y: y.sayi)
        self.asil_tarihleri = [y.tarih for y in self.asil]   # sayıya göre sıralı; tarih sırası ihlali yoksa tarihe göre de sıralı
        self.ilk_tarih = min(self.gunler)
        self.son_tarih = max(self.gunler)
        self.son_sayi = self.asil[-1].sayi
        self.son = self.asil[-1]
        self.olusturma = self.rapor['olusturma_tarihi']
        # Günlük sayfa döneminin başlangıcı: resmî sitenin günlük sayfasından tarihlenen ilk yayın
        self.gunluk_baslangic = min(y.tarih for y in self.satirlar if y.url.startswith(RESMI + 'eskiler/'))
        self._dosya = None
        self._resmi_yayimsiz = None
        self._tbmm = None
        self._ocr = {}
        self._kural_onbellek = {}

    # --------------------------------------------------------------- sorgular
    def aile(self, n):
        return self.aileler.get(n, [])

    def asil_sayi(self, n):
        return self.asil[n - 1] if 1 <= n <= len(self.asil) else None

    def onceki_asil(self, iso):
        i = bisect.bisect_left(self.asil_tarihleri, iso)
        return self.asil[i - 1] if i > 0 else None

    def sonraki_asil(self, iso):
        i = bisect.bisect_right(self.asil_tarihleri, iso)
        return self.asil[i] if i < len(self.asil) else None

    def tum_gunler(self):
        d, son = gun(self.ilk_tarih), gun(self.son_tarih)
        while d <= son:
            yield d.isoformat()
            d += datetime.timedelta(days=1)

    def yayimsiz_gunler(self):
        return [g for g in self.tum_gunler() if g not in self.gunler]

    def yillar(self):
        return list(range(gun(self.ilk_tarih).year, gun(self.son_tarih).year + 1))

    def yil_ozeti(self):
        oz = collections.OrderedDict((y, {'asil': 0, 'muk': 0, 'ilk': None, 'son': None, 'yayimsiz': 0}) for y in self.yillar())
        for y in self.satirlar:
            e = oz[int(y.tarih[:4])]
            if y.muk:
                e['muk'] += 1
            else:
                e['asil'] += 1
                e['ilk'] = y.sayi if e['ilk'] is None else min(e['ilk'], y.sayi)
                e['son'] = y.sayi if e['son'] is None else max(e['son'], y.sayi)
        for g in self.yayimsiz_gunler():
            oz[int(g[:4])]['yayimsiz'] += 1
        return oz

    def sozluk_girdisi(self, y):
        return self.sozluk[y.kaynak]

    # --------------------------------------------------------------- kanıt dosyaları (gerekince)
    def dosya_bilgisi(self):
        """Arşiv anahtarı → (sayfa, bayt). kanit/arsiv_pdf_ilk_sayfa.jsonl.gz + 10 MB üstü dosyalar için kanit/yerel_okumalar.jsonl.gz."""
        if self._dosya is None:
            m = {}
            with gzip.open(os.path.join(self.repo, 'kanit', 'arsiv_pdf_ilk_sayfa.jsonl.gz'), 'rt', encoding='utf-8') as fh:
                for l in fh:
                    # yalnızca sayfa/bayt alanları gerekiyor; OCR metni büyük olduğu için tam ayrıştırma yine de en sağlamı
                    d = json.loads(l)
                    if d.get('pages') is not None and d.get('bytes') is not None:
                        m[d['key']] = (d['pages'], d['bytes'])
            with gzip.open(os.path.join(self.repo, 'kanit', 'yerel_okumalar.jsonl.gz'), 'rt', encoding='utf-8') as fh:
                for l in fh:
                    d = json.loads(l)
                    o = d.get('okuma') or {}
                    if o.get('sayfa') and o.get('bayt'):
                        m[d['anahtar']] = (o['sayfa'], o['bayt'])
            self._dosya = m
        return self._dosya

    def ocr_metni(self, anahtar):
        """Arşiv PDF'inin ilk sayfa OCR metni (yalnızca kural alıntılarının denetimi için; birkaç anahtar)."""
        if anahtar not in self._ocr:
            self._ocr[anahtar] = None
            with gzip.open(os.path.join(self.repo, 'kanit', 'arsiv_pdf_ilk_sayfa.jsonl.gz'), 'rt', encoding='utf-8') as fh:
                bas = '{"key": "%s",' % anahtar
                for l in fh:
                    if l.startswith(bas):
                        self._ocr[anahtar] = json.loads(l).get('text1') or ''
                        break
        return self._ocr[anahtar]

    def resmi_yayimsiz(self):
        """Resmî sitenin günlük sayfasının «yayımlanmadı» bildirdiği günler (kanit/gunluk_sayfalar.json.gz, kanit/yerel_gunluk.jsonl.gz)."""
        if self._resmi_yayimsiz is None:
            s = set()
            with gzip.open(os.path.join(self.repo, 'kanit', 'gunluk_sayfalar.json.gz'), 'rt', encoding='utf-8') as fh:
                for k, v in json.load(fh).items():
                    if v.get('no_issue') == 'yes':
                        s.add(k)
            yol = os.path.join(self.repo, 'kanit', 'yerel_gunluk.jsonl.gz')
            if os.path.exists(yol):
                with gzip.open(yol, 'rt', encoding='utf-8') as fh:
                    for l in fh:
                        d = json.loads(l)
                        if (d.get('okunan') or {}).get('yayimlanmadi'):
                            s.add(d['tarih'])
            self._resmi_yayimsiz = s
        return self._resmi_yayimsiz

    def tbmm_kaydi(self, tur, no, rg_sayisi):
        if self._tbmm is None:
            with open(os.path.join(self.repo, 'data', 'tbmm_rg_atiflari.csv'), encoding='utf-8', newline='') as f:
                self._tbmm = list(csv.DictReader(f))
        for r in self._tbmm:
            if r['tur'] == tur and r['no'] == no and r['rg_sayisi_kayitta'] == rg_sayisi:
                return r
        return None

    # --------------------------------------------------------------- mükerrer etiketi ve atıflar
    def mukerrer_etiketi(self, y, kural):
        """Yayının kendi adı: «Asıl sayı», «Mükerrer», «2. Mükerrer» …
        kural «baskiyi_izle»: günlük sayfa döneminden önce ilk mükerrer «Mükerrer», sonrakiler «k. Mükerrer» (künyede basılı olan);
        o dönemden itibaren resmî sitenin sıra numarası («1. Mükerrer»). kural «hep_sira»: her zaman «k. Mükerrer»."""
        if not y.muk:
            return 'Asıl sayı'
        if kural == 'baskiyi_izle' and y.tarih < self.gunluk_baslangic and y.muk == 1:
            return 'Mükerrer'
        return f'{y.muk}. Mükerrer'

    def atiflar(self, y, kural, kalici_url):
        """Kopyalanabilir atıf biçimleri: [(kod, ad, metin, ipucu)]. Mükerrer işareti mukerrer_etiketi() ile aynı kuralı izler."""
        nokta, uzun, d = tarih_nokta(y.tarih), tarih_uzun(y.tarih), gun(y.tarih)
        isaret = f' ({self.mukerrer_etiketi(y, kural)})' if y.muk else ''
        yayin = y.yayin_adi[len('T.C. '):] if y.yayin_adi.startswith('T.C. ') else y.yayin_adi
        bicim = ' |biçim=PDF' if y.url.lower().endswith('.pdf') else ''
        return [
            ('kisa', 'Kısa', f'RG {nokta}/{y.sayi}{isaret}', ''),
            ('uzun', 'Uzun', f'{nokta} tarihli ve {y.sayi}{isaret} sayılı Resmî Gazete', ''),
            ('danistay', 'Danıştay', f'RG, {d.day:02d} {AY[d.month - 1]} {d.year}, Sayı {y.sayi}{isaret}', ''),
            ('vikipedi', 'Vikipedi',
             f'{{{{Web kaynağı |başlık={yayin}, Sayı {y.sayi}{isaret} |url={y.url} |website=resmigazete.gov.tr '
             f'|tarih={uzun}{bicim} |erişimtarihi=}}}}',
             "erişimtarihi: resmî dosyayı açtığınız günü yazın"),
            ('kayit', 'Bu kayıt', f'Gayriresmî Gazete, Sayı {y.sayi}{isaret} kaydı, veri sürümü {surum(self.olusturma)}, {kalici_url}', ''),
        ]

    # --------------------------------------------------------------- yayımsız günlerin nedeni
    def _kural_degerleri(self, k, iso):
        anahtar = (k['kod'], iso[:4] if k['kod'].startswith('duzensiz') else '')
        if anahtar not in self._kural_onbellek:
            self._kural_onbellek[anahtar] = self._kural_degerleri_hesapla(k, iso)
        return self._kural_onbellek[anahtar]

    def _kural_degerleri_hesapla(self, k, iso):
        bas, son = k['bas'], k['son']
        v = {'bas': tarih_uzun(bas), 'son': tarih_uzun(son)}
        if k.get('kanit'):
            v['kanit_sayi'] = k['kanit']['sayi']
            v['alinti'] = k['kanit']['alinti']
        if k.get('dayanak'):
            dy = k['dayanak']
            r = self.tbmm_kaydi(dy['tur'], dy['no'], dy['rg_sayisi'])
            if r:
                rg = r['rg_tarihi_kayitta']
                v.update(kanun_no=dy['no'], kanun_baslik=r['baslik'], kanun_rg_sayi=dy['rg_sayisi'],
                         kanun_rg_tarih=tarih_uzun(f'{rg[6:10]}-{rg[3:5]}-{rg[0:2]}'))
        if k['denetim'] == 'yayinlar_ayni_gunde':
            gunler = {gun_adi(y.tarih) for y in self.asil if bas <= y.tarih <= son}
            v['yayin_gunu'] = ', '.join(sorted(gunler))
        if k['denetim'] == 'aralikta_yayim_yok':
            o, s = self.onceki_asil(bas), self.sonraki_asil(son)
            v.update(onceki_sayi=o.sayi, onceki_tarih=tarih_uzun(o.tarih), sonraki_sayi=s.sayi, sonraki_tarih=tarih_uzun(s.tarih),
                     gun_sayisi=bicim_sayi((gun(s.tarih) - gun(o.tarih)).days - 1))
        if k['kod'].startswith('duzensiz'):
            yil = int(iso[:4])
            v.update(yil=yil, yil_asil=sum(1 for y in self.asil if int(y.tarih[:4]) == yil))
        if k['denetim'] == 'haftanin_gununde_yayim_yok':
            hg = k['haftanin_gunu']
            sonraki = next((y for y in self.asil if y.tarih > son and gun(y.tarih).weekday() == hg), None)
            if sonraki:
                v.update(ilk_sonraki_sayi=sonraki.sayi, ilk_sonraki_tarih=tarih_uzun(sonraki.tarih))
        return v

    def kural(self, iso):
        d = gun(iso)
        for k in self.kurallar:
            if k['bas'] <= iso <= k['son'] and (k['haftanin_gunu'] is None or d.weekday() == k['haftanin_gunu']):
                return k
        return None

    def yayimsiz_neden(self, iso):
        """Yayım olmayan bir gün için: {'kademe': 1|2|None, 'neden': metin|None, 'not': metin|None, 'noindex': bool, 'kural': kod|None}.
        Kademe 1: resmî sitenin kendi «yayımlanmadı» bildirimi. Kademe 2: data/yayimsiz_gun_kurallari.json'daki kaynaklı kural.
        Başka bir şey yoksa neden «kayıtlı değil»."""
        sonuc = {'kademe': None, 'neden': None, 'not': None, 'noindex': False, 'kural': None}
        if iso >= self.gunluk_baslangic and iso in self.resmi_yayimsiz():
            sonuc.update(kademe=1, neden='Resmî sitenin bu güne ait günlük sayfası, o gün Resmî Gazete yayımlanmadığını bildiriyor.')
            return sonuc
        k = self.kural(iso)
        if k:
            metin = k['metin'].format(**self._kural_degerleri(k, iso))
            sonuc.update(kural=k['kod'], noindex=bool(k['noindex']))
            if k['neden']:
                sonuc.update(kademe=2, neden=metin)
            else:
                sonuc['not'] = metin
        return sonuc

    def ayni_gun_gecmisi(self, iso, bas):
        """bas tarihinden itibaren her yılın aynı ay-gününde (iso'nun yılı hariç) sayı çıkıp çıkmadığı: (toplam_yıl, çıkan_yıllar)."""
        d = gun(iso)
        toplam, cikan = 0, []
        for yil in range(gun(bas).year, gun(self.son_tarih).year + 1):
            if yil == d.year:
                continue
            try:
                g = datetime.date(yil, d.month, d.day).isoformat()
            except ValueError:
                continue
            if g < bas or g > self.son_tarih:
                continue
            toplam += 1
            if any(y.muk == 0 for y in self.gunler.get(g, ())):
                cikan.append(yil)
        return toplam, cikan

    # --------------------------------------------------------------- çözümleyici (sitenin arama kutusu)
    def cozumleyici(self):
        """Gün başına bir karakter (ilk yayın gününden son yayın gününe): '0' yayım yok, '1' yalnız asıl sayı,
        '2'…'8' asıl sayı + (k−1) mükerrer, 'x' yalnız mükerrer (istisna listesinde). Asıl sayının numarası, o güne kadarki
        asıl sayılı günlerin sayısıdır (denetimler() bu özelliği sınar)."""
        dizge, istisna = [], {}
        for g in self.tum_gunler():
            ys = self.gunler.get(g, [])
            asil = [y for y in ys if y.muk == 0]
            if not ys:
                dizge.append('0')
            elif asil:
                dizge.append(str(1 + sum(1 for y in ys if y.muk and y.sayi == asil[0].sayi)))
            else:
                dizge.append('x')
                istisna[g] = [[y.sayi, y.muk] for y in ys]
        return {'bas': self.ilk_tarih, 'd': ''.join(dizge), 'x': istisna}

    def arama_verisi(self, kural, onek=''):
        """Arama kutusunun (site/varliklar/bul.js) ve scripts/atif.py'nin çözümleyici verisi: cozumleyici() dizgesi, son sayı,
        ay adları tablosu, Rumi yıl sınırları. Sitede <script id="rg-veri"> olarak gömülür (site_uret.Site.rg_veri());
        onek, sitenin kök yolu (ör. «/gayriresmi-gazete»; atif.py'de boş)."""
        c = self.cozumleyici()
        return {'bas': c['bas'], 'd': c['d'], 'x': c['x'], 'son': {'sayi': self.son_sayi, 'tarih': self.son.tarih},
                'olusturma': self.olusturma, 'gb': self.gunluk_baslangic, 'kural': kural, 'onek': onek, 'aylar': arama_aylari(),
                'rumi': rumi_sinirlari(),
                'kurulus': f'İlk sayı: {tarih_uzun(self.ilk_tarih)} ({self.asil[0].yayin_adi}, Sayı {self.asil[0].sayi}). '
                           f'Liste bu tarihten öncesini kapsamaz.'}

    def cozumleyici_sinamasi(self):
        """cozumleyici() dizgesini geri çözüp listeyle karşılaştırır: (birebir_tutuyor_mu, tutmayan_günler).
        scripts/yerel_tamamla.py dogrula() bu eşlemenin gösteremeyeceği satırları (ör. bir sonraki asıl sayının gününe düşen
        mükerrer) liste yazılmadan önce reddeder; tests/test_dogrula.py ikisinin tutarlılığını sınar."""
        c = self.cozumleyici()
        hata, n, d = [], 0, gun(c['bas'])
        for ch in c['d']:
            iso = d.isoformat()
            ys = self.gunler.get(iso, [])
            if ch == '0':
                if ys:
                    hata.append(iso)
            elif ch == 'x':
                if [[y.sayi, y.muk] for y in ys] != c['x'].get(iso):
                    hata.append(iso)
            else:
                n += 1
                asil = [y for y in ys if y.muk == 0]
                if len(asil) != 1 or asil[0].sayi != n or 1 + sum(1 for y in ys if y.muk) != int(ch):
                    hata.append(iso)
            d += datetime.timedelta(days=1)
        return not hata and n == len(self.asil), hata

    # --------------------------------------------------------------- denetimler
    def denetimler(self):
        """Veri tarafındaki derleme kapıları: [(ad, geçti_mi, ayrıntı)]."""
        out = []
        r = self.rapor
        out.append(('rapor: eksik sayı numarası yok', not r.get('eksik_sayi_numarasi'), str(r.get('eksik_sayi_numarasi'))[:200]))
        out.append(('rapor: tarih sırası ihlali yok', not r.get('tarih_sirasi_ihlali'), str(r.get('tarih_sirasi_ihlali'))[:200]))
        nums = [y.sayi for y in self.asil]
        out.append(('asıl sayılar 1..N kesintisiz', nums == list(range(1, len(nums) + 1)), f'N={len(nums)}'))
        anahtarlar = collections.Counter((y.sayi, y.muk) for y in self.satirlar)
        cift = [k for k, c in anahtarlar.items() if c > 1]
        out.append(('birincil anahtar (sayı, mükerrer) tekil', not cift, str(cift[:5])))
        ihlal = [(a.sayi, b.sayi) for a, b in zip(self.asil, self.asil[1:]) if b.tarih <= a.tarih]
        out.append(('asıl sayılar tarih sırasında ve her gün en çok bir asıl sayı', not ihlal, str(ihlal[:5])))
        yetim = [y.kimlik for y in self.satirlar if y.muk and y.sayi not in {a.sayi for a in self.aile(y.sayi) if a.muk == 0}]
        out.append(('her mükerrerin asıl sayısı var', not yetim, str(yetim[:5])))
        sirasiz = [n for n, a in self.aileler.items() if [y.muk for y in a] != list(range(len(a)))]
        out.append(('mükerrer sıraları 1..k kesintisiz', not sirasiz, str(sirasiz[:5])))
        bilinmeyen = sorted({y.kaynak for y in self.satirlar if y.kaynak not in self.sozluk})
        out.append(('her tarih_kaynagi data/sozluk.json\'da', not bilinmeyen, str(bilinmeyen)))
        eksik_alan = [k['kod'] for k in self.sozluk.values()
                      if not all(k.get(a) for a in ('kod', 'etiket', 'kisa', 'cumle', 'en', 'sira'))]
        out.append(('sözlük girdileri eksiksiz', not eksik_alan, str(eksik_alan)))
        # çözümleyici: dizge geri çözülünce listeyle aynı eşlemeyi vermeli
        ok, hata = self.cozumleyici_sinamasi()
        out.append(('çözümleyici dizgesi listeyi birebir veriyor', ok, str(hata[:5])))
        # yıllık özet dosyası ile hesaplanan özet aynı mı
        with open(os.path.join(self.repo, 'data', 'yillik_ozet.csv'), encoding='utf-8', newline='') as f:
            yo = {int(r['yil']): r for r in csv.DictReader(f)}
        oz = self.yil_ozeti()
        fark = [y for y, e in oz.items() if e['asil'] + e['muk'] and
                (y not in yo or int(yo[y]['asil_sayi']) != e['asil'] or int(yo[y]['mukerrer']) != e['muk'])]
        out.append(('data/yillik_ozet.csv hesaplanan özetle aynı', not fark, str(fark[:5])))
        # yayımsız gün kuralları: her kural veriyle tutmalı
        for k in self.kurallar:
            bas, son = k['bas'], k['son']
            icinde = [y for y in self.satirlar if bas <= y.tarih <= son]
            if k['denetim'] == 'aralikta_yayim_yok':
                o, s = self.onceki_asil(bas), self.sonraki_asil(son)
                ok = not icinde and o and s and gun(o.tarih) == gun(bas) - datetime.timedelta(days=1) \
                    and gun(s.tarih) == gun(son) + datetime.timedelta(days=1)
                out.append((f'kural {k["kod"]}: aralık iki yayın arasındaki boşluğun tamamı', bool(ok), f'{len(icinde)} yayın'))
            elif k['denetim'] == 'haftanin_gununde_yayim_yok':
                kotu = [y.kimlik for y in icinde if gun(y.tarih).weekday() == k['haftanin_gunu']]
                out.append((f'kural {k["kod"]}: aralıkta {GUN[k["haftanin_gunu"]]} günü yayım yok', not kotu, str(kotu[:5])))
            elif k['denetim'] == 'yayinlar_ayni_gunde':
                gunler = {gun(y.tarih).weekday() for y in icinde if y.muk == 0}
                out.append((f'kural {k["kod"]}: aralıktaki asıl sayılar aynı günde', len(gunler) == 1, str(sorted(gunler))))
            if k.get('kanit'):
                from rgdate import fold   # scripts/rgdate.py: OCR metinleriyle aynı katlama
                metin = self.ocr_metni(k['kanit']['anahtar']) or ''
                out.append((f'kural {k["kod"]}: alıntı kanıtta geçiyor', fold(k['kanit']['alinti']) in fold(metin).replace('\n', ' '),
                            f'{k["kanit"]["dosya"]} · {k["kanit"]["anahtar"]}'))
            if k.get('dayanak'):
                dy = k['dayanak']
                r = self.tbmm_kaydi(dy['tur'], dy['no'], dy['rg_sayisi'])
                ok = bool(r) and self.asil_sayi(int(dy['rg_sayisi'])) is not None
                out.append((f'kural {k["kod"]}: dayanak TBMM kaydında', ok, f'{dy["tur"]} {dy["no"]} → RG {dy["rg_sayisi"]}'))
        # kurallar çakışmamalı (bir gün yalnızca bir kurala girer)
        cak = []
        for g in self.yayimsiz_gunler():
            dd = gun(g)
            uyan = [k['kod'] for k in self.kurallar
                    if k['bas'] <= g <= k['son'] and (k['haftanin_gunu'] is None or dd.weekday() == k['haftanin_gunu'])]
            if len(uyan) > 1:
                cak.append((g, uyan))
        out.append(('yayımsız gün kuralları çakışmıyor', not cak, str(cak[:3])))
        # günlük sayfa dönemindeki her yayımsız günde resmî sitenin bildirimi var mı (yoksa sayfa «kayıtlı değil» der)
        ry = self.resmi_yayimsiz()
        bildirimsiz = [g for g in self.yayimsiz_gunler() if g >= self.gunluk_baslangic and g not in ry]
        out.append(('günlük sayfa dönemindeki her yayımsız günde resmî bildirim var', not bildirimsiz, str(bildirimsiz[:5])))
        yanlis = [g for g in ry if g in self.gunler and any(y.muk == 0 for y in self.gunler[g])]
        out.append(('resmî «yayımlanmadı» bildirimi olan günlerde listede asıl sayı yok', not yanlis, str(yanlis[:5])))
        return out


def ozet(v):
    oz = v.yil_ozeti()
    yayimsiz = v.yayimsiz_gunler()
    return {
        'olusturma': v.olusturma, 'toplam_yayin': len(v.satirlar), 'asil_sayi': len(v.asil),
        'mukerrer': len(v.satirlar) - len(v.asil), 'ilk_tarih': v.ilk_tarih, 'son_tarih': v.son_tarih, 'son_sayi': v.son_sayi,
        'yil_sayisi': len(oz), 'yayimsiz_gun': len(yayimsiz), 'gunluk_baslangic': v.gunluk_baslangic,
        'mukerrerli_gun': len({y.tarih for y in v.satirlar if y.muk}),
        'en_cok_mukerrer': max(len(a) - 1 for a in v.aileler.values()),
    }


if __name__ == '__main__':
    komut = sys.argv[1] if len(sys.argv) > 1 else 'ozet'
    v = Veri()
    if komut == 'son':
        print(v.son_sayi, v.son_tarih)
    elif komut == 'ozet':
        print(json.dumps(ozet(v), ensure_ascii=False, indent=1))
    else:
        sys.exit(f'bilinmeyen komut: {komut} (son | ozet)')
