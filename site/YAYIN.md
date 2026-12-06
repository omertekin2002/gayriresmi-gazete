# Sitenin yayımlanması

Site `scripts/site_uret.py` ile `_site/` dizinine üretilir; bu dizin git'e girmez. `main`'e her push'ta
`.github/workflows/site.yml` siteyi üretir, derleme kapılarını çalıştırır ve GitHub Pages'e yayımlar.

**Yayında:** <https://omertekin2002.github.io/gayriresmi-gazete/> (Pages 06.12.2026'da açıldı; özel alan adı yok).

## Yerelde

```bash
python3 scripts/site_uret.py --denetle        # bütün site + derleme kapıları (çıkış kodu 1 = bir kapı geçmedi)
python3 scripts/site_uret.py --yil 1982       # tek yıllık hızlı önizleme
python3 scripts/site_uret.py --onizle 8000    # _site/'ı http://localhost:8000/ adresinde sunar (404 sayfası dahil)
```

Günlük güncelleme rutini: `scripts/guncelle.sh` (yeni sayılar → site denetimi → commit → onaylı push).

## Kararlar (site/ayarlar.json)

| Karar | Ayar | Şu anki durum |
|---|---|---|
| Lisans | `lisans` | **karar verildi:** depodaki her şey CC0 1.0 (`LICENSE`); başka kaynaklardan alınan içerik kendi hukuki durumunu korur (README «Lisans» bölümü) |
| Alan adı | `kok_url` | boş: kanonik bağlantılar `http://localhost:8000` gösteriyor |
| Mükerrer atıf kuralı | `mukerrer_atif_kurali` | `baskiyi_izle` (araştırmanın önerisi); `hep_sira` da hazır |
| İngilizce katman | `ingilizce_katman` | kapalı |
| Listenin nasıl güncellendiği (`/hakkinda/` ve `/son/` metni) | `guncelleme` | `gunluk_otomatik`: her gün kendiliğinden (`scripts/guncelle.sh --otomatik`); `elle` eski «elle, düzensiz aralıklarla» ifadesini geri getirir. Başka bir değer derlemeyi durdurur |
| Bakım durumu | `bakim_durumu` | `etkin`; bakım durursa `sinirli` (sayfalar listenin tarihli bir başvuru olarak kaldığını söyler, `guncelleme` ne olursa olsun) |
| Hakkında sayfasındaki kimlik ve iletişim bilgisi | `site/sablon/hakkinda.html` | yalnızca «tek kişi, gönüllü» ve GitHub bağlantısı |

## Yayından önce (araştırma raporu §8 Aşama 0 ve §9)

1. Kararlar verilir, `site/ayarlar.json` doldurulur.
2. ~~**Tam boyutlu deneme yayını**~~ **ölçüldü (06.12.2026):** gerçek site, 40.770 dosya (≈274 MB; yüklenen sıkıştırılmış
   paket ≈13 MB). Bütün çalışma 1 dk 21 sn: üretim + derleme kapıları ≈1 dk, `deploy-pages` adımı 13 sn. GitHub Pages'in
   10 dakikalık sınırının çok altında; isteğe bağlı `/tarih/` kısayolları (yayın günleri için) eklenebilir.
3. Ölçüm uygun çıktı; özel alan adı kararından sonra adres şeması (`/sayi/{n}/`, `/sayi/{n}-m{k}/`, `/tarih/{yyyy-aa-gg}/`, `/yil/{yyyy}/`) dondurulur.
4. Erişim en az üç Türk servis sağlayıcısında (Türk Telekom, Turkcell, Vodafone TR ya da TurkNet) denenir.
5. Yayına hazırlık listesi: lisans var; başlık, og:title ve kopyalanan atıflarda «resmî değildir» var (derleme kapısı denetliyor);
   adres şeması donduruldu; deneme yayını ölçüldü; tazelik damgası ve 7 günlük uyarı çalışıyor; «bugün» yok (derleme kapısı);
   renk düzeltmeleri yapıldı; `/hakkinda/` var.

## GitHub Pages iş akışı (`.github/workflows/site.yml`)

- **Ne zaman çalışır:** `main`'e push'ta, `data/`, `kanit/`, `site/`, `scripts/site_uret.py`, `scripts/olgular.py`,
  `scripts/rgdate.py` ya da iş akışının kendisi değiştiyse; ayrıca Actions sekmesinden elle (Run workflow).
- **Ne yapar:** Python 3.12 ile `site_uret.py --denetle` çalışır; bir kapı geçmezse yayın olmaz. Pages açıksa `_site/`
  yüklenir ve yayımlanır; kapalıysa yalnızca üretim ve denetim yapılır, çalışma bir uyarı notuyla başarılı biter.
- **Kök adres:** Pages ayarından gelir (`actions/configure-pages` → `base_url`). Proje sayfasında
  `https://omertekin2002.github.io/gayriresmi-gazete`, özel alan adı tanımlanınca o adres; bütün iç bağlantılar bu yola göre
  üretilir. CI'da `site/ayarlar.json` içindeki `kok_url`'yi geçersiz kılar.
- **Pages:** açık (Settings → Pages → Source: «GitHub Actions»). Elle yeniden yayın: Actions → site → Run workflow.
  Özel alan adı Settings → Pages → Custom domain'den tanımlanır; sonraki çalışma bütün bağlantıları o adrese göre üretir.
- **Proje sayfasında bilinen sınır:** `robots.txt` alan adının kökünde olmadığı için dikkate alınmaz; sayfa başına `noindex`
  etiketleri yine çalışır. Özel alan adıyla bu sorun kalkar.

Derleme kapılarından biri (JavaScript ayrıştırıcı örnekleri) `node` ister; GitHub'ın ubuntu çalıştırıcılarında var. `node`
bulunmayan bir makinede bu kapı atlanır ve rapor bunu söyler. Aynı örnekler (`site/sinama/`) her PR'da
`tests/test_bul.py` ile de sınanır (`.github/workflows/sinama.yml`); orada `node` yoksa sınama hata verir.
