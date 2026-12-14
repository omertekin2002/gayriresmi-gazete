#!/usr/bin/env python3
"""Gayriresmî Gazete'nin durağan sitesini data/ ve kanit/ dosyalarından üretir (yalnızca Python standart kütüphanesi, 3.9+).

  python3 scripts/site_uret.py                      # bütün siteyi _site/ dizinine yazar
  python3 scripts/site_uret.py --denetle            # yazar ve derleme kapılarını çalıştırır; bir kapı geçmezse çıkış kodu 1
  python3 scripts/site_uret.py --yil 1982           # önizleme: ana sayfalar + yalnızca 1982 (bağlantı denetimi yapılmaz)
  python3 scripts/site_uret.py --onizle [8000]      # _site/'ı yerelde sunar (bulunamayan adreslerde 404.html, durum 404)
  python3 scripts/site_uret.py --kok-url https://alan.adi   # kalıcı kök adres (yoksa site/ayarlar.json, o da boşsa yerel önizleme)

Çıktı dizini git'e girmez (.gitignore: _site/). Rakamların hepsi scripts/olgular.py'den gelir; şablonlarda rakam yazılmaz
(--denetle bunu da sınar). Sayfa düzeni: site/sablon/*.html; stil ve betikler: site/varliklar/. Tam derleme listeyi
/veri/v1/ altında JSON olarak da yazar (veri_uclari(); şema site/YAYIN.md «Veri uçları»).
"""
import argparse, collections, csv, datetime, gzip, hashlib, html, http.server, io, json, os, re, shutil, string, subprocess, sys
import tempfile, time, unicodedata
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import olgular as O  # noqa: E402

SITE = os.path.join(REPO, 'site')
SABLON = os.path.join(SITE, 'sablon')
VARLIK = os.path.join(SITE, 'varliklar')
SINAMA = os.path.join(SITE, 'sinama')
YEREL_KOK = 'http://localhost:8000'
UNLEM = ' — Gayriresmî Gazete (resmî değildir)'
DIPNOT = "Gayriresmî Gazete'de otomatik üretildi; resmî değildir. Esas olan resmigazete.gov.tr'deki resmî metindir."
RESMI_ANA = 'https://www.resmigazete.gov.tr/'
YASAK_SOZLER = [r'\bbugün', r'\btahmin', r'\bkesin\b', r'\bdoğrulanmış']   # araştırma raporu §5.3 yazım kuralları


def h(x):
    return html.escape(str(x), quote=True)


def katla(s):
    """Arama için Türkçe katlama (site/varliklar/bul.js katla() ile aynı; site/sinama/katlama.json ikisini de sınar)."""
    s = str(s).replace('I', 'ı').replace('İ', 'i').lower()
    s = unicodedata.normalize('NFD', s)
    s = ''.join(c for c in s if not unicodedata.combining(c)).replace('ı', 'i')
    s = re.sub("[’‘ʼ`´]", "'", s)
    s = re.sub(r"'[a-z]+", '', s)
    return re.sub(r'\s+', ' ', s).strip()


rumi_sinirlari = O.rumi_sinirlari


def yayin_kisa(y):
    return y.yayin_adi[len('T.C. '):] if y.yayin_adi.startswith('T.C. ') else y.yayin_adi


GUNCELLEME_BICIMLERI = ('gunluk_otomatik', 'elle')   # site/ayarlar.json «guncelleme»
BAKIM_DURUMLARI = ('etkin', 'sinirli')                  # site/ayarlar.json «bakim_durumu»


def guncelleme_bicimi(ayar):
    """site/ayarlar.json «guncelleme» değeri; eksik ya da bilinmeyen değer ValueError (sessizce bir ifade seçilmez)."""
    g = ayar.get('guncelleme')
    if g not in GUNCELLEME_BICIMLERI:
        raise ValueError(f'site/ayarlar.json «guncelleme» geçersiz: {g!r} (geçerli değerler: {", ".join(GUNCELLEME_BICIMLERI)})')
    return g


def bakim_durumu(ayar):
    """site/ayarlar.json «bakim_durumu» değeri (yoksa «etkin»); bilinmeyen değer ValueError."""
    b = ayar.get('bakim_durumu', 'etkin')
    if b not in BAKIM_DURUMLARI:
        raise ValueError(f'site/ayarlar.json «bakim_durumu» geçersiz: {b!r} (geçerli değerler: {", ".join(BAKIM_DURUMLARI)})')
    return b


def bakim_metni(ayar, olusturma, son_sayi, son_tarih):
    """/hakkinda/ sayfasının «Bakım durumu» metni: «bakim_durumu» ve «guncelleme» ayarlarından."""
    if bakim_durumu(ayar) == 'sinirli':
        return (f'Sınırlı. Liste artık düzenli güncellenmiyor; {O.tarih_nokta(son_tarih)} tarihine kadarki sayılar için tarihli '
                f'bir başvuru olarak duruyor.')
    nasil = {'gunluk_otomatik': "her gün, Türkiye'deki bir bilgisayardan kendiliğinden",
             'elle': "elle, Türkiye'den ve düzensiz aralıklarla"}[guncelleme_bicimi(ayar)]
    return (f'Etkin. Liste {nasil} güncellenir; son güncelleme {O.tarih_nokta(olusturma)}, '
            f'listedeki son sayı {son_sayi} ({O.tarih_nokta(son_tarih)}).')


def guncelleme_cumlesi(ayar):
    """/son/ sayfasında listenin nasıl güncellendiğini söyleyen cümle (HTML)."""
    if bakim_durumu(ayar) == 'sinirli':
        nasil = 'Liste artık düzenli güncellenmiyor'
    else:
        nasil = {'gunluk_otomatik': 'Liste her gün kendiliğinden güncellenir',
                 'elle': 'Liste elle güncellenir'}[guncelleme_bicimi(ayar)]
    return f'{nasil}; daha yeni sayılar için <a href="{RESMI_ANA}">resmigazete.gov.tr</a>.'


class Site:
    def __init__(self, v, ayar, cikti, kok_url, yil=None):
        self.v, self.ayar, self.cikti, self.yil = v, ayar, cikti, yil
        self.kural = ayar['mukerrer_atif_kurali']
        self.kok = kok_url.rstrip('/')
        self.onek = urlparse(self.kok).path.rstrip('/')
        with open(os.path.join(SABLON, 'sayfa.html'), encoding='utf-8') as f:
            self.sablon = string.Template(f.read())
        self.surum = O.surum(v.olusturma)
        with open(os.path.join(VARLIK, 'site.css'), 'rb') as f:
            self.css_surum = hashlib.sha256(f.read()).hexdigest()[:10]
        self.dosya = v.dosya_bilgisi()
        self.yazilan = collections.Counter()
        self.bayt = collections.Counter()
        self.harita = collections.defaultdict(list)
        self.noindex = set()
        self.depo = ayar['depo_url'].rstrip('/')
        self.duzenli_bas = O.gun(max(k['son'] for k in v.kurallar if k['denetim'] == 'haftanin_gununde_yayim_yok')) \
            + datetime.timedelta(days=1)

    # ------------------------------------------------------------ yazma
    def u(self, p):
        return self.onek + p

    def mutlak(self, p):
        return self.kok + p

    def yaz(self, yol, icerik, tur):
        tam = os.path.join(self.cikti, yol)
        os.makedirs(os.path.dirname(tam), exist_ok=True)
        b = icerik.encode('utf-8') if isinstance(icerik, str) else icerik
        with open(tam, 'wb') as f:
            f.write(b)
        self.yazilan[tur] += 1
        self.bayt[tur] += len(b)

    @staticmethod
    def dosya_yolu(url_yolu):
        return 'index.html' if url_yolu == '/' else url_yolu.strip('/') + '/index.html'

    def sayfa(self, url_yolu, baslik, aciklama, govde, tur, noindex=False, kanonik=True, ek_bas='', betikler='',
              jsonld=None, harita=None, govde_sinifi='', dosya=None):
        assert 'resmî değildir' in baslik, baslik
        kb = ''
        if kanonik:
            kb = (f'<link rel="canonical" href="{h(self.mutlak(url_yolu))}">\n'
                  f'<meta property="og:url" content="{h(self.mutlak(url_yolu))}">\n')
        if jsonld:
            ek_bas += ('<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False, separators=(',', ':'))
                       .replace('</', '<\\/') + '</script>\n')
        metin = self.sablon.substitute(
            baslik=h(baslik), aciklama=h(aciklama), robots='<meta name="robots" content="noindex">\n' if noindex else '',
            kanonik_blok=kb, onek=self.onek, css_surum=self.css_surum, ek_bas=ek_bas, govde=govde, surum=self.surum,
            depo_url=h(self.depo), betikler=betikler, govde_sinifi=govde_sinifi, lisans_kisa=self.lisans_kisa())
        self.yaz(dosya or self.dosya_yolu(url_yolu), metin, tur)
        if noindex:
            self.noindex.add(url_yolu)
        elif harita:
            self.harita[harita].append(url_yolu)

    def yonlendirme(self, url_yolu, hedef, kanonik, baslik, aciklama, tur):
        assert 'resmî değildir' in baslik, baslik
        hd = h(self.u(hedef))
        metin = (f'<!doctype html>\n<html lang="tr">\n<head>\n<meta charset="utf-8">\n'
                 f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{h(baslik)}</title>\n'
                 f'<meta name="description" content="{h(aciklama)}">\n<link rel="canonical" href="{h(self.mutlak(kanonik))}">\n'
                 f'<meta property="og:type" content="website">\n<meta property="og:site_name" content="Gayriresmî Gazete">\n'
                 f'<meta property="og:locale" content="tr_TR">\n<meta property="og:title" content="{h(baslik)}">\n'
                 f'<meta property="og:description" content="{h(aciklama)}">\n<meta property="og:url" content="{h(self.mutlak(url_yolu))}">\n'
                 f'<meta http-equiv="refresh" content="0; url={hd}">\n</head>\n<body>\n'
                 f'<p><a href="{hd}">{h(baslik)}</a></p>\n</body>\n</html>\n')
        self.yaz(self.dosya_yolu(url_yolu), metin, tur)

    def sablon_govde(self, ad, **deg):
        with open(os.path.join(SABLON, ad), encoding='utf-8') as f:
            return string.Template(f.read()).substitute(onek=self.onek, depo_url=h(self.depo), **deg)

    # ------------------------------------------------------------ ortak parçalar
    def kirinti(self, iso, son_ad=None):
        y, m = int(iso[:4]), int(iso[5:7])
        p = (f'<nav class="kirinti" aria-label="Konum"><a href="{self.u("/yil/")}">Yıllar</a> › '
             f'<a href="{self.u(f"/yil/{y}/")}">{y}</a> › <a href="{self.u(f"/yil/{y}/#{O.AY_SLUG[m - 1]}")}">{O.AY[m - 1]}</a>')
        return p + (f' › <span aria-current="page">{h(son_ad)}</span>' if son_ad else '') + '</nav>'

    def resmi_baglanti(self, y):
        if y.anahtar:
            ad = 'Resmî PDF' + (' · günümüz harfleriyle çeviri yazı' if y.anahtar.endswith('T') else '')
        else:
            ad = 'Resmî sayfa (HTML)'
        p = f'<p class="resmi"><a href="{h(y.url)}">{ad} ↗</a> <span class="kucuk">(resmigazete.gov.tr)</span>'
        if y.anahtar and y.anahtar in self.dosya:
            s, b = self.dosya[y.anahtar]
            p += f'<span class="dosya">{O.bicim_sayi(s)} sayfa · {O.boyut(b)}</span>'
        return p + '</p>'

    def atif_blogu(self, y):
        kalici = self.mutlak(f'/sayi/{y.sayi}/') + (f'#{y.capa}' if y.muk else '')
        satirlar = []
        for kod, ad, metin, ipucu in self.v.atiflar(y, self.kural, kalici):
            satirlar.append(f'<div data-bicim="{kod}"><dt>{ad}</dt><dd class="satir"><code>{h(metin)}</code>'
                            f'<button type="button" class="kopyala" hidden>Kopyala</button></dd>'
                            + (f'<dd class="ipucu">{h(ipucu)}</dd>' if ipucu else '') + '</div>')
        return (f'<details class="atif" data-dipnot="{h(DIPNOT)}"><summary>Atıf kopyala</summary>'
                f'<dl class="atif-liste">{"".join(satirlar)}</dl><p class="atif-dipnot">{h(DIPNOT)}</p></details>')

    # ------------------------------------------------------------ /sayi/{n}/
    def sayi_sayfasi(self, n):
        v = self.v
        aile = v.aile(n)
        a = aile[0]
        t = a.tarih
        y4, ay = int(t[:4]), int(t[5:7])
        muk = len(aile) - 1
        ad = yayin_kisa(a)
        baslik = f'{n} sayılı {ad} · {O.tarih_gunlu(t)}' + UNLEM
        aciklama = (f'{O.tarih_gunlu(t)} tarihli {n} sayılı {ad}: asıl sayı' + (f' ve {muk} mükerrer' if muk else '')
                    + ", resmî bağlantılar ve atıf biçimleri. Resmî değildir; bağlayıcı metin resmigazete.gov.tr'dedir.")
        g = [self.kirinti(t, f'Sayı {n}'), '<div class="ust-blok">',
             f'<h1>Sayı <span class="num">{n}</span></h1>',
             f'<p class="tarih-satiri"><span>{O.tarih_gunlu(t)}</span> · <span class="nokta">{O.tarih_nokta(t)}</span></p>',
             f'<p class="ikincil">Yayın adı: {h(a.yayin_adi)}</p></div>']
        if muk:
            g.append(f'<p class="bilgi">Bu numaranın {muk} mükerreri var — aradığınız metin bir mükerrerde olabilir.</p>')
        satir = []
        for y in aile:
            e = v.sozluk_girdisi(y)
            ad_y = v.mukerrer_etiketi(y, self.kural)
            p = [self.resmi_baglanti(y)]
            if y.tarih != t:
                p.append(f'<p><span class="etiket">Tarih:</span> {O.tarih_gunlu(y.tarih)} · {O.tarih_nokta(y.tarih)} '
                         f'(asıl sayınınkinden farklı)</p>')
            cip = f' <span class="cip">{h(e["cip"])}</span>' if e.get('cip') else ''
            p.append(f'<p class="yontem"><span class="etiket">Tarih nasıl belirlendi?</span> {h(e["cumle"])}{cip}</p>')
            notlar = y.not_parcalari()
            if notlar:
                p.append('<div class="liste-notu"><span class="etiket">Listedeki not:</span><ul>'
                         + ''.join(f'<li><span class="veri">{h(x)}</span></li>' for x in notlar) + '</ul></div>')
            p.append(self.atif_blogu(y))
            sinif = ' class="muk"' if y.muk else ''
            satir.append(f'<tbody id="{y.capa}"{sinif}><tr><th scope="rowgroup"><a href="#{y.capa}">{ad_y}</a></th></tr>'
                         f'<tr><td>{"".join(p)}</td></tr></tbody>')
        g.append(f'<table class="aile"><caption>{n} numarasıyla yayımlananlar</caption>{"".join(satir)}</table>')
        bag = [f'<a href="{self.u(f"/yil/{y4}/#{O.AY_SLUG[ay - 1]}")}">{O.AY[ay - 1]} {y4} listesinde gör</a>']
        if t >= v.gunluk_baslangic:
            bag.append(f'<a href="{h(RESMI_ANA + "fihrist?tarih=" + t)}">Günün resmî fihristi ↗</a>')
        g.append('<p>' + ' · '.join(bag) + '</p>')
        sinir = []
        if t < v.gunluk_baslangic:
            sinir.append(f'{O.tarih_uzun(v.gunluk_baslangic)} öncesinde arşive hiç yüklenmemiş bir mükerrer varsa listede görünmez.')
        sinir += ['Yayımlandığı saat listede kayıtlı değildir.', 'Resmî bağlantı açılmazsa daha sonra yeniden deneyin.',
                  f'Hata mı gördünüz? <a href="{h(self.depo)}/issues">Bildirin ↗</a>']
        g.append('<section class="sinirlar kucuk" aria-label="Bilinmesi gerekenler"><ul>'
                 + ''.join(f'<li>{x}</li>' for x in sinir) + '</ul></section>')
        g.append(self.gezinti(n))
        jsonld = {'@context': 'https://schema.org', '@type': 'WebPage', 'name': baslik, 'url': self.mutlak(f'/sayi/{n}/'),
                  'inLanguage': 'tr', 'description': aciklama,
                  'isPartOf': {'@type': 'WebSite', 'name': 'Gayriresmî Gazete', 'url': self.mutlak('/')},
                  'about': {'@type': 'PublicationIssue', 'issueNumber': str(n), 'datePublished': t, 'url': a.url,
                            'isPartOf': {'@type': 'Periodical', 'name': a.yayin_adi}}}
        self.sayfa(f'/sayi/{n}/', baslik, aciklama, '\n'.join(g), 'sayi', jsonld=jsonld, harita=f'{y4 // 10 * 10}s',
                   betikler=f'<script src="{self.u("/assets/kopyala.js")}" defer></script>\n')
        for y in aile[1:]:
            ad_y = v.mukerrer_etiketi(y, self.kural)
            b = f'{n} sayılı {ad} {ad_y} · {O.tarih_gunlu(y.tarih)}' + UNLEM
            self.yonlendirme(f'/sayi/{n}-m{y.muk}/', f'/sayi/{n}/#m{y.muk}', f'/sayi/{n}/', b,
                             f'{O.tarih_gunlu(y.tarih)} tarihli {n} sayılı {ad}, {ad_y}. Resmî değildir.', 'mukerrer_kisayol')

    def gezinti(self, n):
        v = self.v
        o, s = v.asil_sayi(n - 1), v.asil_sayi(n + 1)
        a = v.asil_sayi(n)
        y4 = a.tarih[:4]
        ol = (f'<a class="onceki" rel="prev" href="{self.u(f"/sayi/{o.sayi}/")}">‹ {o.sayi} · {O.tarih_kisa(o.tarih, o.tarih[:4] != y4)}</a>'
              if o else '<span class="bos"></span>')
        sl = (f'<a class="sonraki" rel="next" href="{self.u(f"/sayi/{s.sayi}/")}">{s.sayi} · {O.tarih_kisa(s.tarih, s.tarih[:4] != y4)} ›</a>'
              if s else f'<a class="sonraki" href="{self.u("/son/")}">Listedeki son sayı</a>')
        return (f'<nav class="gezinti" aria-label="Önceki ve sonraki sayı">{ol}'
                f'<a class="orta" href="{self.u(f"/yil/{y4}/")}">{y4}</a>{sl}</nav>')

    # ------------------------------------------------------------ /tarih/{yyyy-mm-dd}/
    def tarih_sayfasi(self, iso):
        v = self.v
        nd = v.yayimsiz_neden(iso)
        baslik = f'{O.tarih_gunlu(iso)}: Resmî Gazete yayımlanmadı' + UNLEM
        o, s = v.onceki_asil(iso), v.sonraki_asil(iso)
        aciklama = f'{O.tarih_gunlu(iso)} tarihinde Resmî Gazete yayımlanmadı. ' + (nd['neden'] or 'Nedeni kayıtlı değil.') + ' Resmî değildir.'
        g = [self.kirinti(iso), '<div class="ust-blok">', f'<h1>{O.tarih_gunlu(iso)}</h1>',
             f'<p class="tarih-satiri">{O.tarih_nokta(iso)} · Bu tarihte Resmî Gazete yayımlanmadı.</p></div>', '<div class="metin">']
        g.append(f'<p><span class="etiket">Neden:</span> {h(nd["neden"]) if nd["neden"] else "Nedeni kayıtlı değil."}</p>')
        if nd['not']:
            g.append(f'<p class="kucuk">{h(nd["not"])}</p>')
        sd = v.site_duzeltmeleri.get(iso)
        if sd and sd.get('n') is None:
            g.append(f'<p class="bilgi"><span class="etiket">Resmî sitedeki kayıt:</span> <span class="veri">{h(sd["note"])}</span></p>')
        if O.gun(iso) >= self.duzenli_bas:
            toplam, cikan = v.ayni_gun_gecmisi(iso, self.duzenli_bas.isoformat())
            d = O.gun(iso)
            gunad = f'{d.day} {O.AY[d.month - 1]}'
            ara = f'{O.tarih_uzun(self.duzenli_bas.isoformat())} – {O.tarih_uzun(v.son_tarih)} arasındaki diğer {toplam} yılda {gunad}'
            if not cikan:
                g.append(f'<p>{ara} günü hiç sayı çıkmadı.</p>')
            elif len(cikan) <= 6:
                g.append(f'<p>{ara} günü yalnız {len(cikan)} kez sayı çıktı ({", ".join(map(str, cikan))}).</p>')
            else:
                g.append(f'<p>{ara} günü {len(cikan)} kez sayı çıktı.</p>')
        if o and s:
            g.append(f'<p>Numara atlanmadı: {O.ek_sayi(o.sayi, "den")} sonraki sayı {s.sayi}.</p>')
        g.append('</div><nav class="komsular" aria-label="Önceki ve sonraki sayı">')
        if o:
            g.append(f'<a class="onceki" href="{self.u(f"/sayi/{o.sayi}/")}">‹ Önceki: {o.sayi}<span>{O.tarih_gunlu(o.tarih)}</span></a>')
        if s:
            g.append(f'<a class="sonraki" href="{self.u(f"/sayi/{s.sayi}/")}">Sonraki: {s.sayi} ›<span>{O.tarih_gunlu(s.tarih)}</span></a>')
        g.append('</nav><ul class="kucuk">')
        if iso < v.gunluk_baslangic:
            g.append(f'<li>{O.tarih_uzun(v.gunluk_baslangic)} öncesinde arşive hiç yüklenmemiş bir mükerrer olsaydı listede görünmezdi.</li>')
        else:
            g.append(f'<li><a href="{h(RESMI_ANA + "fihrist?tarih=" + iso)}">Resmî sitede bu günün sayfası ↗</a></li>')
        g.append(f'<li>Hata mı gördünüz? <a href="{h(self.depo)}/issues">Bildirin ↗</a></li></ul>')
        self.sayfa(f'/tarih/{iso}/', baslik, aciklama, '\n'.join(g), 'tarih', noindex=nd['noindex'],
                   harita=f'{int(iso[:4]) // 10 * 10}s')

    # ------------------------------------------------------------ /yil/{yyyy}/
    def yil_sayfasi(self, yil, oz):
        v = self.v
        e = oz[yil]
        yillar = list(oz)
        onceki = yil - 1 if yil - 1 in oz else None
        sonraki = yil + 1 if yil + 1 in oz else None
        baslik = f'{yil} yılı Resmî Gazete sayıları' + UNLEM
        g = ['<nav class="kirinti" aria-label="Konum"><a href="' + self.u('/yil/') + '">Yıllar</a> › <span aria-current="page">'
             + str(yil) + '</span></nav>', '<div class="yil-bas">',
             (f'<a rel="prev" href="{self.u(f"/yil/{onceki}/")}">‹ {onceki}</a>' if onceki else '<span></span>'),
             f'<h1 class="num">{yil}</h1>',
             (f'<a rel="next" href="{self.u(f"/yil/{sonraki}/")}">{sonraki} ›</a>' if sonraki else '<span></span>'), '</div>']
        yil_satirlari = [y for y in v.satirlar if y.tarih[:4] == str(yil)]
        adlar = sorted({y.yayin_adi for y in yil_satirlari}, key=lambda a: min(y.sayi for y in yil_satirlari if y.yayin_adi == a))
        if e['asil']:
            ozet = f'{O.bicim_sayi(e["asil"])} asıl sayı ({e["ilk"]}–{e["son"]}) · {O.bicim_sayi(e["muk"])} mükerrer'
        else:
            ozet = 'Bu yıl hiç sayı çıkmadı'
        ozet += f' · {O.bicim_sayi(e["yayimsiz"])} gün yayım yok'
        g.append(f'<p class="ikincil">{ozet}</p>')
        if adlar:
            g.append(f'<p class="ikincil">Yayın adı: {h(" → ".join(adlar))}</p>')
        if not e['asil']:
            o = v.onceki_asil(f'{yil}-01-01')
            s = v.sonraki_asil(f'{yil}-12-31')
            if o and s:
                g.append(f'<p class="bilgi">{o.sayi} numaralı sayı {O.tarih_uzun(o.tarih)} tarihinde, {s.sayi} numaralı sayı '
                         f'{O.tarih_uzun(s.tarih)} tarihinde çıktı; arada gazete yayımlanmadı.</p>')
        if yil == int(v.son_tarih[:4]):
            g.append(f'<p class="bilgi">Kısmî yıl: liste {O.tarih_nokta(v.son_tarih)} tarihine kadar. Daha yeni sayılar için '
                     f'<a href="{RESMI_ANA}">resmigazete.gov.tr</a>.</p>')
        aylar = collections.OrderedDict((m, []) for m in range(1, 13))
        d = datetime.date(yil, 1, 1)
        ilk, son = O.gun(v.ilk_tarih), O.gun(v.son_tarih)
        while d.year == yil:
            if ilk <= d <= son:
                aylar[d.month].append(d.isoformat())
            d += datetime.timedelta(days=1)
        nav = []
        for m, gunler in aylar.items():
            say = sum(1 for x in gunler for y in v.gunler.get(x, ()) if y.muk == 0)
            if gunler:
                nav.append(f'<a href="#{O.AY_SLUG[m - 1]}">{O.AY_KISA[m - 1]}<span class="gizli"> {O.AY[m - 1]}</span>&nbsp;·&nbsp;{say}</a>')
            else:
                nav.append(f'<span>{O.AY_KISA[m - 1]}</span>')
        g.append('<nav class="aylar" aria-label="Aylar">' + ''.join(nav) + '</nav>')
        for m, gunler in aylar.items():
            if not gunler:
                continue
            asil = sum(1 for x in gunler for y in v.gunler.get(x, ()) if y.muk == 0)
            mk = sum(1 for x in gunler for y in v.gunler.get(x, ()) if y.muk)
            sl = O.AY_SLUG[m - 1]
            rows = []
            for x in gunler:
                dd = O.gun(x)
                tcell = f'<td class="t">{dd.day:02d}.{dd.month:02d} {O.GUN_KISA[dd.weekday()]}</td>'
                ys = v.gunler.get(x)
                if not ys:
                    nd = v.yayimsiz_neden(x)
                    k = next((k['kisa'] for k in v.kurallar if k['kod'] == nd['kural']), None) if nd['kural'] else None
                    if nd['kademe'] == 1:
                        k = 'resmî bildirim'
                    rows.append(f'<tr class="yok">{tcell}<td class="s">–</td><td class="i"><a href="{self.u(f"/tarih/{x}/")}">'
                                f'yayım yok</a>{" · " + h(k) if k else ""}</td></tr>')
                    continue
                for y in ys:
                    e2 = v.sozluk_girdisi(y)
                    isaret = h(e2['cip']) if e2.get('cip') else ''
                    if y.muk:
                        ad_y = v.mukerrer_etiketi(y, self.kural)
                        ilk_satir = y is ys[0]
                        rows.append(f'<tr class="muk">{tcell if ilk_satir else "<td></td>"}<td class="s"><a href="{self.u(f"/sayi/{y.sayi}/#m{y.muk}")}">'
                                    f'↳ {ad_y}</a>{" (" + str(y.sayi) + ")" if ilk_satir else ""}</td><td class="i">{isaret}</td></tr>')
                    else:
                        rows.append(f'<tr>{tcell}<td class="s"><a href="{self.u(f"/sayi/{y.sayi}/")}">{y.sayi}</a></td>'
                                    f'<td class="i">{isaret}</td></tr>')
            bas = f'{O.AY[m - 1]} {yil} <span>· {asil} sayı' + (f' · {mk} mükerrer' if mk else '') + '</span>'
            g.append(f'<section class="ay" id="{sl}" aria-labelledby="h-{sl}"><h2 id="h-{sl}">{bas}</h2>'
                     f'<table class="kayit"><caption class="gizli">{O.AY[m - 1]} {yil}</caption><thead><tr>'
                     f'<th scope="col">Tarih</th><th scope="col">Sayı</th><th scope="col">İşaret</th></tr></thead>'
                     f'<tbody>{"".join(rows)}</tbody></table></section>')
        self.sayfa(f'/yil/{yil}/', baslik, f'{yil} yılında yayımlanan bütün Resmî Gazete sayıları ve mükerrerleri, '
                   f'ay ay; yayım olmayan günler ve nedenleri. Resmî değildir.', '\n'.join(g), 'yil', harita=f'{yil // 10 * 10}s')

    def yillar_sayfasi(self, oz):
        v = self.v
        enb = max(e['asil'] + e['muk'] for e in oz.values())
        ust = -(-enb // 100) * 100
        gen, yuk, sol, alt = 1060, 240, 50, 30
        bw = (gen - sol) / len(oz)
        parca = [f'<svg viewBox="0 0 {gen} {yuk + alt}" role="img" aria-labelledby="grafik-baslik">'
                 f'<title id="grafik-baslik">Yıllara göre asıl sayı ve mükerrer adedi; aynı bilgi aşağıdaki tabloda.</title>']
        for t in range(0, ust + 1, 100):
            yy = yuk - yuk * t / ust
            parca.append(f'<line class="eksen" x1="{sol}" x2="{gen}" y1="{yy:.1f}" y2="{yy:.1f}"/>'
                         f'<text x="{sol - 6}" y="{yy + 7:.1f}" text-anchor="end">{t}</text>')
        for i, (yil, e) in enumerate(oz.items()):
            x = sol + i * bw
            ha = yuk * e['asil'] / ust
            hm = yuk * e['muk'] / ust
            ipucu = f'{yil}: {e["asil"]} asıl sayı, {e["muk"]} mükerrer'
            parca.append(f'<a href="{self.u(f"/yil/{yil}/")}"><title>{ipucu}</title>'
                         f'<rect class="a" x="{x + 1:.1f}" y="{yuk - ha:.1f}" width="{bw - 2:.1f}" height="{ha:.1f}"/>'
                         f'<rect class="m" x="{x + 1:.1f}" y="{yuk - ha - hm:.1f}" width="{bw - 2:.1f}" height="{hm:.1f}"/></a>')
            if yil % 10 == 0:
                parca.append(f'<text x="{x + bw / 2:.1f}" y="{yuk + 24}" text-anchor="middle">{yil}</text>')
        parca.append('</svg>')
        satir = []
        for yil, e in oz.items():
            sayilar = f'{e["ilk"]}–{e["son"]}' if e['asil'] else '—'
            satir.append(f'<tr><th scope="row"><a href="{self.u(f"/yil/{yil}/")}">{yil}</a></th><td class="r">{O.bicim_sayi(e["asil"])}</td>'
                         f'<td class="r">{O.bicim_sayi(e["muk"])}</td><td>{sayilar}</td><td class="r">{O.bicim_sayi(e["yayimsiz"])}</td></tr>')
        ozet = O.ozet(v)
        g = ['<h1>Yıllar</h1>',
             f'<p class="ikincil">{O.tarih_uzun(v.ilk_tarih)} – {O.tarih_uzun(v.son_tarih)}: {O.bicim_sayi(ozet["asil_sayi"])} asıl sayı, '
             f'{O.bicim_sayi(ozet["mukerrer"])} mükerrer. Bir yılı seçerek o yılın bütün sayılarını ay ay açın.</p>',
             '<div class="kart grafik">', '<div class="lejant"><span><i style="background:var(--s1)"></i>Asıl sayı</span>'
             '<span><i style="background:var(--s2)"></i>Mükerrer</span></div>', ''.join(parca), '</div>',
             '<div class="tablo-kap" role="region" aria-label="Yıllık tablo" tabindex="0"><table class="yillar">'
             '<caption>Yıllara göre yayınlar</caption><thead><tr><th scope="col">Yıl</th><th scope="col" class="r">Asıl sayı</th>'
             '<th scope="col" class="r">Mükerrer</th><th scope="col">Sayılar</th><th scope="col" class="r">Yayım olmayan gün</th></tr></thead>'
             f'<tbody>{"".join(satir)}</tbody></table></div>']
        self.sayfa('/yil/', f'Yıllar: {oz and min(oz)}–{max(oz)} Resmî Gazete sayıları' + UNLEM,
                   'Resmî Gazete sayılarının yıllara göre dökümü: asıl sayı, mükerrer ve yayım olmayan günler. Resmî değildir.',
                   '\n'.join(g), 'yil', harita='genel')

    # ------------------------------------------------------------ ana sayfa, ara, 404, son, hakkında
    def rg_veri(self):
        return self.v.arama_verisi(self.kural, self.onek)   # scripts/atif.py da aynı veriyi kullanır

    def veri_betigi(self, denetim=False):
        """Çözümleyici verisi ve bul.js; denetim=True ise ardından /denetle/ çıkarıcısı denetle.js (yalnızca /denetle/ sayfası)."""
        js = json.dumps(self.rg_veri(), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
        return (f'<script id="rg-veri" type="application/json">{js}</script>\n'
                f'<script src="{self.u("/assets/bul.js")}" defer></script>\n' +
                (f'<script src="{self.u("/assets/denetle.js")}" defer></script>\n' if denetim else ''))

    def ornekler(self):
        v = self.v
        gb = v.gunluk_baslangic
        once = [a for a in v.aileler.values() if a[0].tarih < gb and len(a) == 2]
        sonra = [a for a in v.aileler.values() if a[0].tarih >= gb and len(a) >= 3]
        enb = max(len(a) for a in v.aileler.values())
        en_cok = [a for a in v.aileler.values() if len(a) == enb]
        rumi_ofs = rumi_sinirlari()[2]
        r = v.asil[1]
        d = O.gun(r.tarih)
        out = []
        if once:
            out.append(str(once[-1][0].sayi))
        if en_cok:
            out.append(O.tarih_uzun(en_cok[-1][0].tarih))
        if sonra:
            out.append(f'{sonra[-1][0].sayi} M2')
        out.append(f'RG {O.tarih_nokta(v.asil[-2].tarih)}/{v.asil[-2].sayi}')
        out.append(f'{d.day} {O.AY[d.month - 1]} {d.year - rumi_ofs}')
        return out

    def ana_sayfa(self):
        v = self.v
        orn = self.ornekler()
        orn_html = ' · '.join(f'<a href="{self.u("/ara/")}?q={h(_q(x))}">{h(x)}</a>' for x in orn)
        son_gunler = sorted(v.gunler)[-5:][::-1]
        son = []
        for x in son_gunler:
            ys = v.gunler[x]
            a = next((y for y in ys if y.muk == 0), ys[0])
            mk = sum(1 for y in ys if y.muk)
            son.append(f'<li><span>{O.tarih_nokta(x)} {O.GUN_KISA[O.gun(x).weekday()]}</span><span><a href="{self.u(f"/sayi/{a.sayi}/")}">'
                       f'{a.sayi}</a>{f" + {mk} mükerrer" if mk else ""}</span></li>')
        r = v.rapor
        temiz = not r.get('eksik_sayi_numarasi') and not r.get('tarih_sirasi_ihlali')
        nasil = []
        if temiz:
            nasil.append(f'<p>{v.asil[0].sayi} ile {v.son_sayi} arasında hiçbir numara eksik değil; tarih sırası hiçbir yerde geriye gitmiyor. '
                         f'{O.tarih_uzun(v.gunluk_baslangic)} öncesinde arşive hiç yüklenmemiş bir mükerrer olsaydı listede görünmezdi.</p>')
        nasil.append('<p>Her sayının sayfasında o sayının tarihinin nasıl belirlendiği yazılıdır (resmî günlük sayfa, künyenin OCR ile '
                     'okunması, görsel okuma ya da çıkarım).</p>')
        nasil.append(f'<p><a href="{h(self.depo)}/blob/main/README.md">Yöntem ↗</a> · <a href="{h(self.depo)}/blob/main/EKSIKLER.md">'
                     f'Bilinen eksikler ↗</a> · <a href="{self.u("/hakkinda/")}">Hakkında</a></p>')
        ozet = O.ozet(v)
        durum = (f'Liste {O.tarih_nokta(v.son_tarih)} tarihli {v.son_sayi} numaralı sayıya kadar · '
                 f'{O.bicim_sayi(ozet["toplam_yayin"])} yayın ({O.bicim_sayi(ozet["asil_sayi"])} asıl sayı + '
                 f'{O.bicim_sayi(ozet["mukerrer"])} mükerrer) · son güncelleme {O.tarih_nokta(v.olusturma)}')
        govde = self.sablon_govde('ana.html', kapsam=f'{O.tarih_uzun(v.ilk_tarih)} – {O.tarih_uzun(v.son_tarih)}',
                                  ornekler=orn_html, durum=durum, son_liste=''.join(son), son_yil=v.son_tarih[:4], nasil='\n'.join(nasil))
        jsonld = {'@context': 'https://schema.org', '@type': 'WebSite', 'name': 'Gayriresmî Gazete', 'url': self.mutlak('/'),
                  'inLanguage': 'tr', 'description': "Resmî Gazete'nin sayı ve tarih dizini. Resmî değildir."}
        if (self.ayar.get('lisans') or {}).get('url'):
            jsonld['license'] = self.ayar['lisans']['url']
        self.sayfa('/', 'Gayriresmî Gazete (resmî değildir): Resmî Gazete sayı ve tarih dizini',
                   f"Resmî Gazete'nin {O.tarih_uzun(v.ilk_tarih)} – {O.tarih_uzun(v.son_tarih)} arasındaki her sayısı ve mükerreri: "
                   "tarih, sayı, resmî bağlantı ve atıf. Resmî değildir.", govde, 'diger', betikler=self.veri_betigi(),
                   jsonld=jsonld, harita='genel', govde_sinifi='ana')

    def ara_sayfasi(self):
        orn = self.ornekler()
        govde = self.sablon_govde('ara.html', ornekler=' · '.join(h(x) for x in orn),
                                  ornek_adres=h(self.u(f'/sayi/{self.v.asil[len(self.v.asil) // 2].sayi}/')))
        self.sayfa('/ara/', 'Ara' + UNLEM, 'Sayı, tarih ya da atıfla Resmî Gazete araması. Resmî değildir.', govde, 'diger',
                   noindex=True, kanonik=False, betikler=self.veri_betigi(), govde_sinifi='ana')

    def denetle_bicimleri(self):
        """/denetle/ sayfasında, metinde atıf bulunamazsa gösterilen tanınan biçimler (listeden gerçek bir sayıyla)."""
        v = self.v
        a = v.asil[-2]
        t, n = O.tarih_nokta(a.tarih), a.sayi
        return [f'{t} tarihli ve {n} sayılı Resmî Gazete', f"Resmî Gazete'nin {t} tarihli ve {n} sayılı nüshası", f'RG {t}/{n}',
                f'RG: {t}, S. {n}', f'R.G. {t} - {n}', f'Resmî Gazete Tarihi: {t} Sayısı: {n}', f'RG {t}/{n} M1',
                f'RG {t}/{n} Mük.', f'R.Gazete : Tarih : {t} Sayı : {n}', f'{t} tarihli ve {n} sayılı Mükerrer Resmî Gazete', f'RG {t[:6]}{t[-2:]}/{n}',
                f'RG. {t}/{n}', f'{t} gün ve {n} sayılı Resmî Gazete', f'{n} sayılı ve {t} tarihli Resmî Gazete', f'RG {n} / {t}',
                f'Resmî Gazete, Sayı: {n}, Tarih: {t}', f'{t} tarihli Resmî Gazete', f"Resmî Gazete'nin {t} tarihli sayısı",
                # ay Roma rakamıyla ve yıl önce (#43)
                f"RG {int(t[:2])}.{'I II III IV V VI VII VIII IX X XI XII'.split()[int(t[3:5]) - 1]}.{t[6:]}, S. {n}",
                f'RG {t[6:]}.{t[3:5]}.{t[:2]}/{n}']

    def denetle_sayfasi(self):
        govde = self.sablon_govde('denetle.html', dipnot=h(DIPNOT),
                                  bicimler=''.join(f'<li><code>{h(x)}</code></li>' for x in self.denetle_bicimleri()))
        self.sayfa('/denetle/', 'Metindeki atıfları denetle' + UNLEM,
                   "Bir metindeki bütün Resmî Gazete atıflarının tarihini ve sayısını listeyle karşılaştırır; metin tarayıcıdan çıkmaz. "
                   "Resmî değildir.", govde, 'diger', harita='genel', govde_sinifi='ana',
                   betikler=self.veri_betigi(denetim=True) + f'<script src="{self.u("/assets/kopyala.js")}" defer></script>\n')

    def bulunamadi_sayfasi(self):
        govde = self.sablon_govde('404.html')
        self.sayfa('/404/', 'Sayfa bulunamadı' + UNLEM, 'Bu adreste bir sayfa yok. Resmî değildir.', govde, 'diger',
                   noindex=True, kanonik=False, betikler=self.veri_betigi(), govde_sinifi='ana', dosya='404.html')

    def son_sayfasi(self):
        v = self.v
        a = v.son
        mk = len(v.aile(a.sayi)) - 1
        g = ['<div class="ust-blok"><h1>Listedeki son sayı</h1>',
             f'<p class="tarih-satiri">Sayı <a href="{self.u(f"/sayi/{a.sayi}/")}"><b class="num">{a.sayi}</b></a> · '
             f'{O.tarih_gunlu(a.tarih)}{f" · {mk} mükerrer" if mk else ""}</p></div>',
             f'<p>Liste {O.tarih_nokta(v.son_tarih)} tarihine kadar; son güncelleme {O.tarih_nokta(v.olusturma)}. '
             f'{guncelleme_cumlesi(self.ayar)}</p>',
             '<p id="tazelik" class="tazelik" hidden></p>',
             f'<p class="kucuk">Bu sayfa her güncellemede değişir. Kalıcı bağlantı: <a href="{self.u(f"/sayi/{a.sayi}/")}">'
             f'{h(self.mutlak(f"/sayi/{a.sayi}/"))}</a></p>',
             f'<div class="dugmeler"><a class="dugme ana" href="{self.u(f"/sayi/{a.sayi}/")}">Sayı {a.sayi} sayfasını aç</a>'
             f'<a class="dugme" href="{self.u(f"/yil/{a.tarih[:4]}/")}">{a.tarih[:4]} yılı</a></div>']
        self.sayfa('/son/', f'Listedeki son sayı: {a.sayi} · {O.tarih_uzun(a.tarih)}' + UNLEM,
                   f'Listedeki son Resmî Gazete sayısı: {a.sayi}, {O.tarih_gunlu(a.tarih)}. Resmî değildir.', '\n'.join(g), 'diger',
                   kanonik=False, ek_bas=f'<link rel="canonical" href="{h(self.mutlak(f"/sayi/{a.sayi}/"))}">\n',
                   betikler=self.veri_betigi())

    def hakkinda_sayfasi(self):
        v = self.v
        lisans = self.lisans_metni()
        bakim = bakim_metni(self.ayar, v.olusturma, v.son_sayi, v.son_tarih)
        govde = self.sablon_govde('hakkinda.html', kapsam=f'{O.tarih_uzun(v.ilk_tarih)} – {O.tarih_uzun(v.son_tarih)} arasında',
                                  yurutucu='Proje tek kişi tarafından, gönüllü olarak yürütülür.', bakim=bakim, lisans=lisans,
                                  gunluk_bas=O.tarih_nokta(v.gunluk_baslangic))
        self.sayfa('/hakkinda/', 'Hakkında' + UNLEM, 'Gayriresmî Gazete nedir, kim yürütür, nasıl güncellenir. Resmî değildir.',
                   govde, 'diger', harita='genel')

    def lisans_adi(self):
        lis = self.ayar.get('lisans') or {}
        if not lis:
            return ''
        return lis['veri'] if lis.get('veri') == lis.get('kod') else f'veri {lis.get("veri", "")} · kod {lis.get("kod", "")}'

    def lisans_kisa(self):
        """Alt bilgideki lisans parçası (lisans belirlenmemişse boş)."""
        lis = self.ayar.get('lisans') or {}
        if not lis:
            return ''
        ad = h(self.lisans_adi())
        return ' · Lisans: ' + (f'<a href="{h(lis["url"])}">{ad}</a>' if lis.get('url') else ad)

    def lisans_metni(self):
        lis = self.ayar.get('lisans') or {}
        if not lis:
            return '<p>Lisans henüz belirlenmedi.</p>'
        ad = h(self.lisans_adi())
        kamu = lis.get('veri') == lis.get('kod') and str(lis.get('veri', '')).startswith('CC0')
        p = [f'<p>Liste, sitenin metinleri ve kod: <b>{ad}</b>' + (f' (<a href="{h(lis["url"])}">lisans metni</a>)' if lis.get('url') else '') + '.']
        if kamu:
            p[0] += (' Bakımcı bu çalışmadaki kendi haklarından vazgeçmiştir: herkes her amaçla, izin almadan kopyalayabilir, '
                     'değiştirebilir ve dağıtabilir. Kaynak göstermek zorunlu değildir; gösterirseniz sayı sayfalarındaki '
                     '«Bu kayıt» biçimini kullanabilirsiniz.')
        p[0] += '</p>'
        p.append('<p class="kucuk">Lisans yalnızca bakımcının kendi haklarını kapsar. Başka kaynaklardan alınan içerik (gazete '
                 'sayfalarının OCR metni, TBMM ve Lexpera kayıtlarından gelen bilgiler) kendi hukuki durumunu korur; Resmî Gazete '
                 'metninin kendisi için resmigazete.gov.tr esastır.</p>')
        return '\n  '.join(p)

    # ------------------------------------------------------------ harita, robots, varlıklar
    def haritalar(self):
        dosyalar = []
        for ad in sorted(self.harita):
            urls = sorted(set(self.harita[ad]))
            g = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
            g += [f'<url><loc>{h(self.mutlak(p))}</loc></url>' for p in urls]
            g.append('</urlset>')
            self.yaz(f'sitemaps/{ad}.xml', '\n'.join(g) + '\n', 'harita')
            dosyalar.append(ad)
        g = ['<?xml version="1.0" encoding="UTF-8"?>', '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
        g += [f'<sitemap><loc>{h(self.mutlak(f"/sitemaps/{ad}.xml"))}</loc></sitemap>' for ad in dosyalar]
        g.append('</sitemapindex>')
        self.yaz('sitemap.xml', '\n'.join(g) + '\n', 'harita')
        self.yaz('robots.txt', f'User-agent: *\nDisallow: {self.onek}/ara/\n\nSitemap: {self.mutlak("/sitemap.xml")}\n', 'harita')

    def varliklar(self):
        for ad in ('site.css', 'bul.js', 'denetle.js', 'kopyala.js', 'simge.svg'):
            with open(os.path.join(VARLIK, ad), 'rb') as f:
                self.yaz(f'assets/{ad}', f.read(), 'varlik')
        self.yaz('.nojekyll', '', 'varlik')

    # ------------------------------------------------------------ hepsi
    def uret(self):
        v = self.v
        if os.path.isdir(self.cikti):
            shutil.rmtree(self.cikti)
        os.makedirs(self.cikti)
        oz = v.yil_ozeti()
        yillar = [self.yil] if self.yil else list(oz)
        self.varliklar()
        self.ana_sayfa()
        self.ara_sayfasi()
        self.denetle_sayfasi()
        self.bulunamadi_sayfasi()
        self.son_sayfasi()
        self.hakkinda_sayfasi()
        self.yillar_sayfasi(oz)
        for y in yillar:
            self.yil_sayfasi(y, oz)
        for n, aile in v.aileler.items():
            if self.yil and int(aile[0].tarih[:4]) != self.yil:
                continue
            self.sayi_sayfasi(n)
        for g in v.yayimsiz_gunler():
            if self.yil and int(g[:4]) != self.yil:
                continue
            self.tarih_sayfasi(g)
        for g, liste in v.cozumleyici()['x'].items():
            if self.yil and int(g[:4]) != self.yil:
                continue
            n, k = liste[0]
            y = next(x for x in v.aile(n) if x.muk == k)
            b = f'{O.tarih_gunlu(g)}: {n} sayılı {yayin_kisa(y)} {v.mukerrer_etiketi(y, self.kural)}' + UNLEM
            self.yonlendirme(f'/tarih/{g}/', f'/sayi/{n}/#m{k}', f'/sayi/{n}/', b,
                             f'{O.tarih_gunlu(g)} tarihinde yalnız {n} numaralı sayının mükerreri yayımlandı. Resmî değildir.', 'tarih_kisayol')
        if not self.yil:   # veri uçları yalnızca tam derlemede (önizleme listenin bir yılını gösterir)
            for yol, b in veri_uclari(v, self.ayar).items():
                self.yaz(f'{VERI_DIZINI}/{yol}', b, 'veri')
        self.haritalar()


def _q(s):
    from urllib.parse import quote
    return quote(s, safe='')


# ============================================================================ veri uçları (/veri/v1/)
# Şema site/YAYIN.md «Veri uçları» bölümündedir. v1 yalnızca isteğe bağlı yeni alanlar kazanır; kırıcı bir değişiklik
# (alan silmek, adını ya da türünü değiştirmek, yol değiştirmek) /veri/v2/'ye gider.
VERI_SURUMU = 1
VERI_DIZINI = f'veri/v{VERI_SURUMU}'
YIL_DOSYASI = re.compile(r'yil/(\d{4})\.json')


def _json_bayt(nesne, girinti=None):
    """UTF-8 JSON (ensure_ascii=False), sonunda satır sonu. Girintisizse boşluksuz ayırıcılar."""
    ayirici = None if girinti is not None else (',', ':')
    return (json.dumps(nesne, ensure_ascii=False, indent=girinti, separators=ayirici) + '\n').encode('utf-8')


def veri_kaydi(v, y):
    """Bir yayının kaydı: data/resmi_gazete_sayilari.json'daki biçimin aynısı (aynı alanlar, aynı sıra; tarih_kaynagi kısa
    kodla, boş not null)."""
    return {'sira': y.sira, 'tarih': y.tarih, 'sayi': y.sayi, 'mukerrer': y.muk, 'yayin_adi': y.yayin_adi, 'url': y.url,
            'tarih_kaynagi': v.sozluk[y.kaynak]['kod'], 'not': y.not_ or None}


def veri_uclari(v, ayar):
    """/veri/v1/ dosyaları: {VERI_DIZINI'ne göreli yol: bayt}. Yalnızca listeden ve ayarlardan üretilir (saat okunmaz); aynı
    veriden iki üretim bayt bayt aynıdır. Rakamlar scripts/olgular.py'den gelir."""
    yillar = collections.defaultdict(list)
    for y in v.satirlar:
        yillar[int(y.tarih[:4])].append(y)
    yo = v.yil_ozeti()
    oz = O.ozet(v)
    ortak = {'surum': VERI_SURUMU, 'olusturma': v.olusturma, 'veri_surumu': O.surum(v.olusturma)}
    dosyalar, yil_listesi = {}, []
    for yil in sorted(yillar):
        yol = f'yil/{yil}.json'
        kayitlar = [veri_kaydi(v, y) for y in yillar[yil]]
        dosyalar[yol] = _json_bayt({'surum': VERI_SURUMU, 'yil': yil, 'kayitlar': kayitlar})
        yil_listesi.append({'yil': yil, 'yol': yol, 'kayit': len(kayitlar), 'asil_sayi': yo[yil]['asil'], 'mukerrer': yo[yil]['muk']})
    lis = ayar.get('lisans') or {}
    dosyalar['ozet.json'] = _json_bayt({
        **ortak,
        'lisans': {'ad': lis.get('veri'), 'url': lis.get('url')} if lis else None,
        'dipnot': DIPNOT,
        'kaynak': RESMI_ANA,
        'sayim': {'toplam_yayin': oz['toplam_yayin'], 'asil_sayi': oz['asil_sayi'], 'mukerrer': oz['mukerrer']},
        'ilk': {'sayi': v.asil[0].sayi, 'tarih': v.asil[0].tarih},
        'son': {'sayi': v.son_sayi, 'tarih': v.son.tarih},
        'tarih_araligi': {'ilk': v.ilk_tarih, 'son': v.son_tarih},
        'yillar': yil_listesi,
    }, 1)
    kayit = {e['yol']: e['kayit'] for e in yil_listesi}
    dosyalar['manifest.json'] = _json_bayt({
        **ortak,
        'dosyalar': [{'yol': yol, 'bayt': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'kayit': kayit.get(yol, 0)}
                     for yol, b in sorted(dosyalar.items())],
    }, 1)
    return dosyalar


def veri_denetimi(kok, v, ayar):
    """/veri/v1/ derleme kapıları: [(ad, geçti_mi, ayrıntı)]. Diskteki uçları manifestle, listeyle
    (data/resmi_gazete_sayilari.json) ve scripts/olgular.py'nin rakamlarıyla karşılaştırır. Yalnızca uçlarla liste
    arasındaki tutarlılığı sınar: mevcut kapılardan geçen her listede tutmalıdır."""
    dizin = os.path.join(kok, *VERI_DIZINI.split('/'))
    on = f'veri uçları (/{VERI_DIZINI}/)'

    def oku(yol):
        with open(os.path.join(dizin, *yol.split('/')), 'rb') as f:
            return f.read()

    try:
        man = json.loads(oku('manifest.json').decode('utf-8'))
        girdiler = man['dosyalar']
        ok = man.get('surum') == VERI_SURUMU and isinstance(girdiler, list) and all(isinstance(g, dict) for g in girdiler)
        ayrinti = '' if ok else f'surum={man.get("surum")!r}, dosyalar bir nesne listesi değil'
    except (OSError, ValueError, KeyError, TypeError) as e:
        ok, ayrinti = False, f'{type(e).__name__}: {e}'
    sonuc = [(f'{on}: manifest.json okunuyor (şema v{VERI_SURUMU})', ok, ayrinti)]
    if not ok:
        return sonuc
    # 1. manifest ↔ diskteki dosyalar
    kotu, listede, baytlar = [], {}, {}
    for g in girdiler:
        yol = g.get('yol')
        if (not isinstance(yol, str) or not yol or yol in listede or yol == 'manifest.json' or yol.startswith('/')
                or '\\' in yol or any(p in ('', '.', '..') for p in yol.split('/'))):
            kotu.append(f'{yol!r}: geçersiz ya da yinelenen yol')
            continue
        listede[yol] = g
        try:
            b = oku(yol)
        except OSError:
            kotu.append(f'{yol}: dosya yok')
            continue
        baytlar[yol] = b
        if len(b) != g.get('bayt'):
            kotu.append(f'{yol}: {len(b)} bayt, manifestte {g.get("bayt")}')
        elif hashlib.sha256(b).hexdigest() != g.get('sha256'):
            kotu.append(f'{yol}: SHA-256 manifesttekiyle tutmuyor')
    sonuc.append((f'{on}: manifestteki her dosya var, boyutu ve SHA-256\'sı tutuyor ({len(listede)} dosya)', not kotu,
                  '; '.join(kotu[:5])))
    disarida = []
    for d, _, fs in os.walk(dizin):
        for f in fs:
            yol = os.path.relpath(os.path.join(d, f), dizin).replace(os.sep, '/')
            if yol != 'manifest.json' and yol not in listede:
                disarida.append(yol)
    sonuc.append((f'{on}: manifestte olmayan dosya yok', not disarida, ', '.join(sorted(disarida)[:5])))
    # 2. yıl dosyaları ↔ liste
    kotu, birlesik, yil_kayit = [], [], {}
    for yol in sorted(y for y in listede if YIL_DOSYASI.fullmatch(y)):
        yil = int(YIL_DOSYASI.fullmatch(yol).group(1))
        try:
            d = json.loads(baytlar[yol].decode('utf-8'))
            kayitlar = d['kayitlar']
            assert isinstance(kayitlar, list) and all(isinstance(k, dict) for k in kayitlar)
        except (KeyError, ValueError, TypeError, AssertionError) as e:
            kotu.append(f'{yol}: okunamadı ({type(e).__name__})' if yol in baytlar else f'{yol}: dosya yok')
            continue
        if d.get('surum') != VERI_SURUMU or d.get('yil') != yil:
            kotu.append(f'{yol}: surum={d.get("surum")!r}, yil={d.get("yil")!r}')
        if len(kayitlar) != listede[yol].get('kayit'):
            kotu.append(f'{yol}: {len(kayitlar)} kayıt, manifestte {listede[yol].get("kayit")}')
        baska = [k.get('tarih') for k in kayitlar if str(k.get('tarih', ''))[:4] != str(yil)]
        if baska:
            kotu.append(f'{yol}: başka yılın tarihi {baska[:3]}')
        yil_kayit[yol] = len(kayitlar)
        birlesik += kayitlar
    sonuc.append((f'{on}: yıl dosyaları okunuyor; kayıt adetleri ve yılları manifestle tutuyor ({len(yil_kayit)} yıl)', not kotu,
                  '; '.join(kotu[:5])))
    manifest_toplam = sum(g['kayit'] for y, g in listede.items() if YIL_DOSYASI.fullmatch(y) and isinstance(g.get('kayit'), int))
    sonuc.append((f'{on}: yıl dosyalarındaki kayıtların toplamı liste toplamına eşit',
                  len(birlesik) == manifest_toplam == len(v.satirlar), f'{len(birlesik)} / manifest {manifest_toplam} / liste {len(v.satirlar)}'))
    with open(os.path.join(v.repo, 'data', 'resmi_gazete_sayilari.json'), encoding='utf-8') as f:
        liste = json.load(f)
    fark = next((i for i, (a, b) in enumerate(zip(birlesik, liste)) if a != b), None)
    if fark is None and len(birlesik) != len(liste):
        fark = min(len(birlesik), len(liste))
    ayrinti = '' if fark is None else (f'{fark + 1}. kayıtta ayrılıyor: uçta {birlesik[fark] if fark < len(birlesik) else "yok"}, '
                                       f'listede {liste[fark] if fark < len(liste) else "yok"}')
    sonuc.append((f'{on}: yıl dosyaları yıl sırasıyla birleşince data/resmi_gazete_sayilari.json\'un kendisi', fark is None, ayrinti[:300]))
    # 3. ozet.json ↔ scripts/olgular.py
    try:
        oz = json.loads(baytlar['ozet.json'].decode('utf-8'))
        assert isinstance(oz, dict)
    except (KeyError, ValueError, AssertionError) as e:
        sonuc.append((f'{on}: ozet.json okunuyor', False, f'{type(e).__name__}: {e}'))
        return sonuc
    o = O.ozet(v)
    bek = {'surum': VERI_SURUMU, 'olusturma': v.olusturma,
           'sayim': {'toplam_yayin': o['toplam_yayin'], 'asil_sayi': o['asil_sayi'], 'mukerrer': o['mukerrer']},
           'son': {'sayi': v.son_sayi, 'tarih': v.son.tarih}, 'tarih_araligi': {'ilk': v.ilk_tarih, 'son': v.son_tarih}}
    kotu = [f'{k}: {oz.get(k)!r}, beklenen {b!r}' for k, b in bek.items() if oz.get(k) != b]
    sonuc.append((f'{on}: ozet.json sayımları ve son sayı scripts/olgular.py ile aynı', not kotu, '; '.join(kotu)[:300]))
    lis = ayar.get('lisans') or {}
    bek_lis = {'ad': lis.get('veri'), 'url': lis.get('url')} if lis else None
    eksik = []
    if oz.get('lisans') != bek_lis:
        eksik.append(f'lisans {oz.get("lisans")!r}, beklenen {bek_lis!r}')
    if 'resmî değildir' not in str(oz.get('dipnot', '')):
        eksik.append('dipnotta «resmî değildir» yok')
    sonuc.append((f'{on}: ozet.json\'da lisans ve «resmî değildir» notu var', not eksik, '; '.join(eksik)))
    yo = v.yil_ozeti()
    bek_yillar = []
    for yol, n in sorted(yil_kayit.items()):
        yil = int(YIL_DOSYASI.fullmatch(yol).group(1))
        e = yo.get(yil, {})
        bek_yillar.append({'yil': yil, 'yol': yol, 'kayit': n, 'asil_sayi': e.get('asil'), 'mukerrer': e.get('muk')})
    gercek = oz.get('yillar') if isinstance(oz.get('yillar'), list) else []
    fazla = [e for e in gercek if e not in bek_yillar] + [e for e in bek_yillar if e not in gercek]
    sonuc.append((f'{on}: ozet.json yıl listesi yıl dosyalarıyla ve yıllık özetle aynı', gercek == bek_yillar,
                  '' if gercek == bek_yillar else str(fazla[:3])[:300]))
    return sonuc


# ============================================================================ derleme kapıları
def _gz(b):
    return len(gzip.compress(b, 9))


def _metin(tam):
    with open(tam, encoding='utf-8') as f:
        return f.read()


def denetle(site, tam_derleme):
    v = site.v
    sonuc = [(ad, ok, ay) for ad, ok, ay in v.denetimler()]
    sonuc.append(('ayar: mükerrer atıf kuralı geçerli', site.kural in O.MUKERRER_KURALLARI, site.kural))
    # şablonlarda elle yazılmış rakam yok (yer tutucular, etiketler ve stil dışında)
    rakamli = []
    for ad in sorted(os.listdir(SABLON)):
        if not ad.endswith('.html'):
            continue
        s = _metin(os.path.join(SABLON, ad))
        s = re.sub(r'<(script|style)\b.*?</\1>', ' ', s, flags=re.S)
        s = re.sub(r'<[^>]+>', ' ', s)
        s = re.sub(r'\$\w+', ' ', s)
        rakamli += [f'{ad}: {m}' for m in re.findall(r'\d{2,}', s)]
    sonuc.append(('şablonlarda elle yazılmış rakam yok', not rakamli, str(rakamli[:5])))
    # yazım kuralları: şablonlar, betikler, sözlüğün arayüz alanları, kural metinleri
    kaynaklar = {}
    for kok in (SABLON, VARLIK):
        for ad in os.listdir(kok):
            if ad.endswith(('.html', '.js')):
                kaynaklar[os.path.join(os.path.basename(kok), ad)] = _metin(os.path.join(kok, ad))
    for e in v.sozluk.values():
        kaynaklar[f'sozluk:{e["kod"]}'] = ' '.join(str(e.get(a) or '') for a in ('kisa', 'cumle', 'cip'))
    for k in v.kurallar:
        kaynaklar[f'kural:{k["kod"]}'] = k['metin'] + ' ' + str(k.get('kisa') or '')
    yasak = [(ad, m.group(0)) for ad, s in kaynaklar.items() for r in YASAK_SOZLER for m in re.finditer(r, s, re.I)]
    sonuc.append(('yazım kuralları: kaynak metinlerde «bugün», «tahmin», «kesin», «doğrulanmış» yok', not yasak, str(yasak[:5])))
    # katlama vektörleri (Python)
    with open(os.path.join(SINAMA, 'katlama.json'), encoding='utf-8') as f:
        vek = json.load(f)
    kotu = [(a, katla(a), b) for a, b in vek if katla(a) != b]
    sonuc.append(('katlama vektörleri (Python)', not kotu, str(kotu[:3])))
    sonuc += js_sinamalari(site, vek)
    sonuc += cikti_denetimi(site, tam_derleme)
    if tam_derleme:
        sonuc += veri_denetimi(site.cikti, v, site.ayar)
    return sonuc


def js_sinamalari(site, vek):
    node = shutil.which('node')
    if not node:
        return [('ayrıştırıcı örnekleri ve katlama (JavaScript): node bulunamadı, ATLANDI', True, '')]
    with open(os.path.join(SINAMA, 'bul_ornekleri.json'), encoding='utf-8') as f:
        ornek = json.load(f)
    with open(os.path.join(SINAMA, 'metin_ornekleri.json'), encoding='utf-8') as f:
        metinler = json.load(f)
    with tempfile.TemporaryDirectory() as td:
        vy = os.path.join(td, 'veri.json')
        with open(vy, 'w', encoding='utf-8') as f:
            json.dump(site.rg_veri(), f, ensure_ascii=False)
        oy = os.path.join(td, 'ornek.json')
        with open(oy, 'w', encoding='utf-8') as f:
            json.dump({'ornek': [o['q'] for o in ornek], 'katla': [a for a, _ in vek], 'metin': [o['metin'] for o in metinler]}, f,
                      ensure_ascii=False)
        # /denetle/ işlevleri (denetle(), isaretle(), denetimCsv()) denetle.js'tedir: bul.js'in çözümleyicisine eklenir
        betik = ("const fs=require('fs');const kur=require(process.argv[1]);const V=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));"
                 "const O=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));const R=require(process.argv[4])(kur(V));"
                 "const out=O.ornek.map(q=>{const k=R.yanitlar(q);return {n:k.length,href:k.length?k[0].href:null,html:k.map(x=>x.html).join('')};});"
                 "const ds=O.metin.map(m=>R.denetle(m));"
                 "const den=ds.map(x=>x.map(d=>({atif:d.atif,sonuc:d.sonuc,metin:d.metin,html:d.kart.html})));"
                 "const isa=O.metin.map((m,i)=>R.isaretle(m,ds[i]));const csv=O.metin.concat(['']).map(m=>R.denetimCsv(R.denetle(m),'https://ornek.org'));"
                 "process.stdout.write(JSON.stringify({out:out,katla:O.katla.map(R.katla),denetle:den,isaretle:isa,csv:csv}));")
        r = subprocess.run([node, '-e', betik, os.path.join(VARLIK, 'bul.js'), vy, oy, os.path.join(VARLIK, 'denetle.js')],
                           capture_output=True, text=True)
    if r.returncode:
        return [('ayrıştırıcı örnekleri (JavaScript) çalıştı', False, r.stderr[-400:])]
    js = json.loads(r.stdout)
    kotu_k = [(a, b, c) for (a, b), c in zip(vek, js['katla']) if b != c]
    kotu = []
    for o, s in zip(ornek, js['out']):
        bek = dict(o)
        q = bek.pop('q')
        if 'ilk_baglanti' in bek:
            hedef = bek['ilk_baglanti'].replace('{son}', str(site.v.son_sayi))
            if s['href'] != (hedef if hedef.startswith('https://') else site.u(hedef)):
                kotu.append((q, 'bağlantı', s['href'], hedef))
        if 'kart_sayisi' in bek and s['n'] != bek['kart_sayisi']:
            kotu.append((q, 'kart', s['n'], bek['kart_sayisi']))
        for parca in bek.get('icerir', []):
            if parca not in s['html']:
                kotu.append((q, 'içermiyor', parca))
        for parca in bek.get('icermez', []):
            if parca in s['html']:
                kotu.append((q, 'içeriyor', parca))
        if 'sinif' in bek and f'yanit {bek["sinif"]}' not in s['html']:
            kotu.append((q, 'sınıf', bek['sinif']))
    kotu_m = []
    for o, ds in zip(metinler, js['denetle']):
        atiflar, siniflar, h_ = [d['atif'] for d in ds], [d['sonuc'] for d in ds], ''.join(d['html'] for d in ds)
        if atiflar != o['atif']:
            kotu_m.append((o['metin'][:40], 'atıflar', atiflar, o['atif']))
        elif 'sinif' in o and siniflar != o['sinif']:
            kotu_m.append((o['metin'][:40], 'sınıf', siniflar, o['sinif']))
        kotu_m += [(o['metin'][:40], 'içermiyor', p) for p in o.get('icerir', []) if p not in h_]
        kotu_m += [(o['metin'][:40], 'içeriyor', p) for p in o.get('icermez', []) if p in h_]
        if 'alinti' in o and [d['metin'] for d in ds] != o['alinti']:
            kotu_m.append((o['metin'][:40], 'alıntı', [d['metin'] for d in ds], o['alinti']))
        if 'undefined' in h_:
            kotu_m.append((o['metin'][:40], 'undefined'))
    kotu_i = [(o['metin'][:40], h) for o, ds, i in zip(metinler, js['denetle'], js['isaretle']) for h in isaret_denetimi(o['metin'], ds, i)]
    kotu_c = [(o['metin'][:40], x) for o, c in zip(metinler + [{'metin': '', 'atif': []}], js['csv']) for x in csv_denetimi(c, o['atif'])]
    kartlar = [(o['q'], s['html']) for o, s in zip(ornek, js['out'])] + [(o['metin'][:40], d['html']) for o, ds in zip(metinler, js['denetle'])
                                                                       for d in ds]
    kotu_e = [(ad, x) for ad, h_ in kartlar for x in kart_denetimi(h_)]
    return [('katlama vektörleri (JavaScript)', not kotu_k, str(kotu_k[:3])),
            (f'ayrıştırıcı örnekleri (JavaScript, {len(ornek)} örnek)', not kotu, str(kotu[:4])),
            (f'metin örnekleri (JavaScript, {len(metinler)} metin, {sum(len(o["atif"]) for o in metinler)} atıf)', not kotu_m, str(kotu_m[:4])),
            (f'işaretli metin (JavaScript isaretle(), {len(metinler)} metin)', not kotu_i, str(kotu_i[:4])),
            (f'denetim CSV\'si (JavaScript denetimCsv(), {len(metinler) + 1} metin)', not kotu_c, str(kotu_c[:4])),
            (f'yanıt kartları erişilebilir: adlandırılmış grup, simgeler aria-hidden (JavaScript, {len(kartlar)} yanıt)', not kotu_e,
             str(kotu_e[:4]))]


CSV_BASLIK = ['sira', 'alinti', 'atif', 'sonuc', 'atif_onerisi', 'baglanti']
CSV_SONUCLAR = ('uyuşuyor', 'uyuşmuyor', 'yalnız tarih', 'çözülemedi')


def csv_denetimi(c, atiflar):
    """/denetle/ «CSV olarak indir» dosyası (denetle.js denetimCsv(); BOM'u indirme ekler): csv modülüyle okunur, ilk satır başlık,
    atıf başına bir satır (sırası ve atfı metindeki gibi), her satırda altı hücre, sonuç dört sonuç adından biri; «\\n» ile biter.
    Sorunları döndürür."""
    if not c.endswith('\n') or c.startswith('\ufeff'):
        return [('satır sonu ya da BOM', c[:20], c[-20:])]
    try:
        satirlar = list(csv.reader(io.StringIO(c, newline=''), strict=True))
    except csv.Error as e:
        return [('okunamadı', str(e))]
    if not satirlar or satirlar[0] != CSV_BASLIK:
        return [('başlık', satirlar[:1])]
    govde, sorun = satirlar[1:], []
    if [x[2] if len(x) > 2 else None for x in govde] != list(atiflar):
        sorun.append(('satırlar', len(govde), len(atiflar)))
    for n, x in enumerate(govde, 1):
        if len(x) != len(CSV_BASLIK) or x[0] != str(n) or x[3] not in CSV_SONUCLAR:
            sorun.append(('satır', n, x))
    return sorun


KART_AC = re.compile(r'<div class="yanit[ "][^>]*>')
GIZLI_SIMGE = re.compile(r'<span aria-hidden="true">[^<]*</span>')
SONUC_SIMGELERI = '✓✕'


def kart_denetimi(h):
    """bul.js yanıt kartlarının (yanitlar(); /denetle/ de aynı kartları gösterir) erişilebilirliği: her kart bir grup
    (role="group"; sayfada adını başlık paragraflarından alır, bul.js adlandir()) ve en az bir başlık paragrafı taşır; sonuç
    simgeleri (✓ ✕) yalnızca aria-hidden="true" bir span içinde durur: ekran okuyucu «onay işareti» demez, sonucu sözcükler
    söyler. Sorunları döndürür."""
    sorun = []
    aciklar = [m.start() for m in KART_AC.finditer(h)]
    for i, bas in enumerate(aciklar):
        parca = h[bas:aciklar[i + 1] if i + 1 < len(aciklar) else len(h)]
        ac = KART_AC.match(parca).group(0)
        if 'role="group"' not in ac:
            sorun.append(('grup değil', ac))
        if 'class="baslik"' not in parca:
            sorun.append(('başlıksız kart', parca[:80]))
    cip = [c for c in GIZLI_SIMGE.sub('', h) if c in SONUC_SIMGELERI]
    if cip:
        sorun.append(('aria-hidden dışında simge', ''.join(cip)))
    return sorun


CANLI = re.compile(r'<([a-zA-Z][\w-]*)\b[^>]*?\s(?:aria-live="(?:polite|assertive)"|role="(?:status|alert|log)")[^>]*>')
ETIKET = re.compile(r'<(/?)([a-zA-Z][\w-]*)\b[^>]*?(/?)>')
BOS_ETIKETLER = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


def canli_bolge_denetimi(s):
    """Bir HTML sayfasında en çok bir canlı bölge (aria-live ya da role="status|alert|log") olur ve canlı bölgede bağlantı ya da
    düğme durmaz: ekran okuyucu bölgeye yazılan her şeyi okur; kartlar oraya değil, kısa özetler oraya yazılır (bul.js duyur()).
    <script> içi sayılmaz. Sorunları döndürür."""
    s = re.sub(r'<(script|style)\b.*?</\1>', ' ', s, flags=re.S)
    bolgeler = list(CANLI.finditer(s))
    sorun = [f'{len(bolgeler)} canlı bölge'] if len(bolgeler) > 1 else []
    for m in bolgeler:
        ad, derinlik = m.group(1).lower(), 1
        for e in ETIKET.finditer(s, m.end()):
            kapa, ic = e.group(1), e.group(2).lower()
            if ic == ad and not e.group(3) and ad not in BOS_ETIKETLER:
                derinlik += -1 if kapa else 1
                if not derinlik:
                    break
            elif not kapa and ic in ('a', 'button'):
                sorun.append(f'canlı bölgede <{ic}>: {m.group(0)}')
                break
    return sorun


ISARET = re.compile(r'<a class="isaret ([a-z]+)" id="isaret-(\d+)" href="#atif-(\d+)">(.*?)'
                    r'<span class="isaret-simge" aria-hidden="true">([^<]*)</span><span class="gizli">([^<]*)</span></a>', re.S)
ISARET_SIMGE = {'uyusur': ('✓', 'uyuşuyor'), 'uyusmaz': ('✕', 'uyuşmuyor'), 'tarih': ('→', 'yalnız tarih'), 'cozulemedi': ('?', 'çözülemedi')}


def isaret_denetimi(metin, ds, h):
    """/denetle/ işaretli metni (denetle.js isaretle()): her atıf için sırasıyla bir işaret (sınıfı satırın sonucu, kimliği ve
    bağlantısı satır numarası, içi alıntının kendisi, sonucu simge ve yazıyla); işaretler çıkarılınca geriye özgün metnin
    kaçırılmış hâli kalır: metinden gelen hiçbir «<» ya da «>» HTML olarak yorumlanmaz. Sorunları döndürür."""
    sorun, isaretler = [], ISARET.findall(h)
    if len(isaretler) != len(ds):
        return [f'{len(isaretler)} işaret, {len(ds)} atıf']
    for n, ((sinif, i, j, ic, simge, yazi), d) in enumerate(zip(isaretler, ds), 1):
        if sinif != d['sonuc'] or i != j or int(i) != n:
            sorun.append(('işaret', n, sinif, i, j))
        if html.unescape(ic) != d['metin'] or '<' in ic or '>' in ic:
            sorun.append(('işaret içi', n, ic))
        if (simge, yazi) != (ISARET_SIMGE[sinif][0], f' ({n}. atıf: {ISARET_SIMGE[sinif][1]})'):
            sorun.append(('sonuç yazısı', n, simge, yazi))
    duz = ISARET.sub(lambda m: m[4], h)
    if '<' in duz or '>' in duz:
        sorun.append(('kaçırılmamış', duz[:60]))
    elif html.unescape(duz) != metin:
        sorun.append(('metin değişti', duz[:60]))
    return sorun


DENETLE_JS = re.compile(r'<script src="[^"]*/assets/denetle\.js"')
BUL_JS = re.compile(r'<script src="[^"]*/assets/bul\.js"')
# bul.js'te tanımlanmaması gereken /denetle/ işlevleri: tanım (function ad) ya da dışa verme (ad: ad)
CIKARICI = re.compile(r'\bfunction (ayikla|sorgulu|denetle|isaretle|denetimCsv|harfKatla)\b|\b(?:ayikla|sorgulu|denetle|isaretle|denetimCsv): ')


def denetle_js_denetimi(denetimli):
    """/denetle/ çıkarıcısı (denetle.js) yalnızca /denetle/ sayfasından ve bul.js'ten sonra yüklenir (ikisi de defer; denetle.js
    bul.js'in koyduğu çözümleyiciyi kullanır). denetimli: denetle.js'e başvuran sayfalar, (göreli yol, HTML)."""
    if [y for y, _ in denetimli] != [os.path.join('denetle', 'index.html')]:
        return False
    s = denetimli[0][1]
    b, d = BUL_JS.search(s), DENETLE_JS.search(s)
    return bool(b and d and b.start() < d.start() and len(DENETLE_JS.findall(s)) == 1)


ATTR = re.compile(r'(?:href|src)="([^"]*)"')
ID = re.compile(r'\bid="([^"]+)"')


def cikti_denetimi(site, tam):
    v, kok = site.v, site.cikti
    sonuc = []
    htmller = []
    for d, _, fs in os.walk(kok):
        for f in fs:
            if f.endswith('.html'):
                htmller.append(os.path.join(d, f))
    basliksiz, og_kotu, yasak, dipnotsuz, canli, denetimli = [], [], [], [], [], []
    baglantilar = collections.defaultdict(set)
    for tam_yol in htmller:
        s = _metin(tam_yol)
        m = re.search(r'<title>(.*?)</title>', s, re.S)
        bas = html.unescape(m.group(1)) if m else ''
        if 'resmî değildir' not in bas:
            basliksiz.append(tam_yol)
        og = re.search(r'<meta property="og:title" content="([^"]*)"', s)
        if og and html.unescape(og.group(1)) != bas:
            og_kotu.append(tam_yol)
        if 'class="atif"' in s and 'resmî değildir' not in html.unescape(re.search(r'data-dipnot="([^"]*)"', s).group(1)):
            dipnotsuz.append(tam_yol)
        if DENETLE_JS.search(s):
            denetimli.append((os.path.relpath(tam_yol, kok), s))
        temiz = re.sub(r'<span class="veri">.*?</span>', ' ', s, flags=re.S)
        temiz = re.sub(r'<script\b.*?</script>', ' ', temiz, flags=re.S)
        canli += [(os.path.relpath(tam_yol, kok), x) for x in canli_bolge_denetimi(temiz)]
        for r in YASAK_SOZLER:
            mm = re.search(r, temiz, re.I)
            if mm:
                yasak.append((os.path.relpath(tam_yol, kok), mm.group(0)))
                break
        if tam:
            for href in ATTR.findall(s):
                href = html.unescape(href)
                if href.startswith(site.onek + '/') and not href.startswith('//'):
                    baglantilar[href].add(os.path.relpath(tam_yol, kok))
    sonuc.append((f'her sayfanın başlığında «resmî değildir» ({len(htmller)} HTML)', not basliksiz, str(basliksiz[:3])))
    sonuc.append(('og:title başlıkla aynı', not og_kotu, str(og_kotu[:3])))
    sonuc.append(('her atıf dipnotunda «resmî değildir»', not dipnotsuz, str(dipnotsuz[:3])))
    sonuc.append(('yazım kuralları: çıktıda «bugün», «tahmin», «kesin», «doğrulanmış» yok', not yasak, str(yasak[:5])))
    sonuc.append(('erişilebilirlik: sayfa başına en çok bir canlı bölge, içinde bağlantı ya da düğme yok', not canli, str(canli[:3])))
    sonuc.append(('denetle.js yalnızca /denetle/ sayfasında, bul.js\'ten sonra', denetle_js_denetimi(denetimli),
                  str([y for y, _ in denetimli][:5])))
    bul_kaynak = _metin(os.path.join(kok, 'assets', 'bul.js'))
    cikarici = sorted(set(CIKARICI.findall(bul_kaynak)))
    sonuc.append(('bul.js\'te /denetle/ çıkarıcısı yok (ayikla, sorgulu, denetle, isaretle, denetimCsv: denetle.js)', not cikarici, str(cikarici)))
    if tam:
        kirik, capasiz = [], []
        idler = {}
        for href, kaynaklar in baglantilar.items():
            yol_, _, capa = href[len(site.onek):].partition('#')
            yol_ = yol_.split('?')[0]
            hedef = os.path.join(kok, yol_.lstrip('/'))
            if yol_.endswith('/'):
                hedef = os.path.join(hedef, 'index.html')
            if not os.path.isfile(hedef):
                kirik.append((href, sorted(kaynaklar)[:2]))
                continue
            if capa:
                if hedef not in idler:
                    idler[hedef] = set(ID.findall(_metin(hedef)))
                if capa not in idler[hedef]:
                    capasiz.append((href, sorted(kaynaklar)[:2]))
        sonuc.append((f'iç bağlantılar ({len(baglantilar)} farklı hedef)', not kirik, str(kirik[:5])))
        sonuc.append(('iç bağlantıların çapaları', not capasiz, str(capasiz[:5])))
        # sayfa adetleri
        n_sayi = len([d for d in os.listdir(os.path.join(kok, 'sayi')) if '-m' not in d])
        n_kisa = len([d for d in os.listdir(os.path.join(kok, 'sayi')) if '-m' in d])
        n_tarih = len(os.listdir(os.path.join(kok, 'tarih')))
        oz = O.ozet(v)
        sonuc.append(('sayı sayfası adedi = asıl sayı adedi', n_sayi == oz['asil_sayi'], f'{n_sayi} / {oz["asil_sayi"]}'))
        sonuc.append(('mükerrer kısayolu adedi = mükerrer adedi', n_kisa == oz['mukerrer'], f'{n_kisa} / {oz["mukerrer"]}'))
        sonuc.append(('tarih sayfası adedi = yayımsız gün + istisna günü', n_tarih == oz['yayimsiz_gun'] + len(v.cozumleyici()['x']),
                      f'{n_tarih}'))
        # site haritaları
        kotu_h = []
        for ad in os.listdir(os.path.join(kok, 'sitemaps')):
            s = _metin(os.path.join(kok, 'sitemaps', ad))
            locs = re.findall(r'<loc>(.*?)</loc>', s)
            if len(locs) >= 50000:
                kotu_h.append((ad, len(locs)))
            for loc in locs:
                p = html.unescape(loc)[len(site.kok):]
                if p in site.noindex or not os.path.isfile(os.path.join(kok, Site.dosya_yolu(p))):
                    kotu_h.append((ad, p))
        sonuc.append(('site haritaları: her adres var, noindex değil, dosya başına < 50.000', not kotu_h, str(kotu_h[:3])))
    # boyut bütçeleri (gzip; yazı tipi yok)
    css = _gz(open(os.path.join(kok, 'assets', 'site.css'), 'rb').read())
    bul = _gz(open(os.path.join(kok, 'assets', 'bul.js'), 'rb').read())
    den = _gz(open(os.path.join(kok, 'assets', 'denetle.js'), 'rb').read())
    kop = _gz(open(os.path.join(kok, 'assets', 'kopyala.js'), 'rb').read())
    ana = _gz(open(os.path.join(kok, 'index.html'), 'rb').read()) + css + bul
    # arama sayfaları (ana sayfa, /ara/, 404) bul.js'i, /denetle/ ayrıca denetle.js'i yükler (issue #41)
    sonuc.append((f'bütçe: arama sayfalarının JavaScript\'i (bul.js + kopyala.js) ≤ 14 KB gzip ({(bul + kop) / 1024:.1f} KB)',
                  bul + kop <= 14 * 1024, ''))
    sonuc.append((f'bütçe: /denetle/ JavaScript\'i (bul.js + denetle.js + kopyala.js) ≤ 24 KB gzip ({(bul + den + kop) / 1024:.1f} KB)',
                  bul + den + kop <= 24 * 1024, ''))
    sonuc.append((f'bütçe: ana sayfa ≤ 30 KB gzip ({ana / 1024:.1f} KB)', ana <= 30 * 1024, ''))
    enb_sayi, enb_yol = 0, ''
    for d in os.listdir(os.path.join(kok, 'sayi')):
        if '-m' in d:
            continue
        p = os.path.join(kok, 'sayi', d, 'index.html')
        b = os.path.getsize(p)
        if b > enb_sayi * 0.9:
            g_ = _gz(open(p, 'rb').read())
            if g_ > enb_sayi:
                enb_sayi, enb_yol = g_, d
    sonuc.append((f'bütçe: sayı sayfası ≤ 15 KB gzip (en büyüğü {enb_yol}: {(enb_sayi + css + kop) / 1024:.1f} KB)',
                  enb_sayi + css + kop <= 15 * 1024, ''))
    enb_yil = max(_gz(open(os.path.join(kok, 'yil', d, 'index.html'), 'rb').read()) for d in os.listdir(os.path.join(kok, 'yil'))
                  if os.path.isdir(os.path.join(kok, 'yil', d)))
    sonuc.append((f'bütçe: yıl sayfası ≤ 40 KB gzip (en büyüğü {(enb_yil + css) / 1024:.1f} KB)', enb_yil + css <= 40 * 1024, ''))
    return sonuc


# ============================================================================ rapor ve önizleme
def git_farki(v):
    """HEAD'deki listeyle çalışma kopyasındaki liste arasındaki fark: (yeni satır, değişen satır, silinen satır)."""
    try:
        r = subprocess.run(['git', '-C', REPO, 'show', 'HEAD:data/resmi_gazete_sayilari.csv'], capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    import csv, io
    eski = {(r_['sayi'], r_['mukerrer']): r_ for r_ in csv.DictReader(io.StringIO(r.stdout))}
    with open(os.path.join(REPO, 'data', 'resmi_gazete_sayilari.csv'), encoding='utf-8', newline='') as f:
        yeni = {(r_['sayi'], r_['mukerrer']): r_ for r_ in csv.DictReader(f)}
    alanlar = ('tarih', 'url', 'tarih_kaynagi', 'not', 'yayin_adi')
    eklenen = sorted(set(yeni) - set(eski), key=lambda k: (int(k[0]), int(k[1])))
    degisen = [k for k in set(yeni) & set(eski) if any(yeni[k][a] != eski[k][a] for a in alanlar)]
    return eklenen, degisen, sorted(set(eski) - set(yeni))


def onizle(cikti, port):
    class Isleyici(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=cikti, **kw)

        def send_error(self, code, message=None, explain=None):
            yol = os.path.join(cikti, '404.html')
            if code == 404 and os.path.exists(yol):
                with open(yol, 'rb') as f:
                    b = f.read()
                self.send_response(404)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(b)))
                self.end_headers()
                if self.command != 'HEAD':
                    self.wfile.write(b)
                return
            super().send_error(code, message, explain)

    srv = http.server.ThreadingHTTPServer(('127.0.0.1', port), Isleyici)
    print(f'önizleme: http://localhost:{port}/  (durdurmak için Ctrl+C)')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def main():
    ap = argparse.ArgumentParser(description='Gayriresmî Gazete durağan sitesini üretir.')
    ap.add_argument('--cikti', default=os.path.join(REPO, '_site'))
    ap.add_argument('--kok-url', default=None)
    ap.add_argument('--yil', type=int, default=None, help='yalnızca bu yılın sayfalarını üret (önizleme)')
    ap.add_argument('--denetle', action='store_true', help='derleme kapılarını çalıştır; geçmeyen olursa çıkış kodu 1')
    ap.add_argument('--onizle', nargs='?', const=8000, type=int, default=None, help='üretmeden, var olan çıktıyı yerelde sun')
    a = ap.parse_args()
    if a.onizle is not None:
        onizle(os.path.abspath(a.cikti), a.onizle)
        return
    with open(os.path.join(SITE, 'ayarlar.json'), encoding='utf-8') as f:
        ayar = json.load(f)
    try:
        guncelleme_bicimi(ayar)
        bakim_durumu(ayar)
    except ValueError as e:
        sys.exit(f'site_uret.py: {e}')
    kok = a.kok_url or ayar.get('kok_url')
    uyarilar = []
    if not kok:
        kok = YEREL_KOK
        uyarilar.append(f'kök adres belirlenmedi (alan adı kararı bekliyor): kanonik bağlantılar {YEREL_KOK} gösteriyor')
    if not ayar.get('lisans'):
        uyarilar.append('lisans belirlenmedi: yayından önce site/ayarlar.json «lisans» doldurulmalı')
    uyarilar.append(f'mükerrer atıf kuralı: {ayar["mukerrer_atif_kurali"]} (sahibinin onayını bekliyor)')
    t0 = time.time()
    v = O.Veri()
    site = Site(v, ayar, os.path.abspath(a.cikti), kok, a.yil)
    site.uret()
    t1 = time.time()
    toplam_dosya = sum(site.yazilan.values())
    toplam_bayt = sum(site.bayt.values())
    print(f'Gayriresmî Gazete · site üretildi: {site.cikti}  ({t1 - t0:.1f} sn)')
    print(f'  liste: {len(v.satirlar)} satır · son sayı {v.son_sayi} ({v.son_tarih}) · veri sürümü {site.surum}')
    fark = git_farki(v)
    if fark is not None:
        eklenen, degisen, silinen = fark
        print(f'  HEAD\'e göre: {len(eklenen)} yeni satır' + (f' ({eklenen[0][0]}…{eklenen[-1][0]})' if eklenen else '')
              + f', {len(degisen)} değişen geçmiş satır, {len(silinen)} silinen satır')
    print(f'  {toplam_dosya} dosya, {toplam_bayt / 1e6:.1f} MB: ' + ', '.join(f'{k} {n}' for k, n in sorted(site.yazilan.items())))
    print(f'  arama motorlarına kapalı (noindex): {len(site.noindex)} sayfa · site haritasında: {sum(len(x) for x in site.harita.values())} adres')
    for u_ in uyarilar:
        print(f'  UYARI: {u_}')
    if a.denetle:
        sonuc = denetle(site, tam_derleme=a.yil is None)
        gecmeyen = [s for s in sonuc if not s[1]]
        print(f'derleme kapıları ({time.time() - t1:.1f} sn): {len(sonuc) - len(gecmeyen)}/{len(sonuc)} geçti')
        for ad, ok, ay in sonuc:
            print(f'  {"✓" if ok else "✗"} {ad}' + ('' if ok else f'\n      {ay}'))
        if gecmeyen:
            sys.exit(1)


if __name__ == '__main__':
    main()
