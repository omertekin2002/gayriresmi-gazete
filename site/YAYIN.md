# Sitenin yayımlanması (henüz yapılmadı)

Site `scripts/site_uret.py` ile `_site/` dizinine üretilir; bu dizin git'e girmez. Şu anda hiçbir yerde yayımlanmıyor ve
depoda yayımlayan bir Actions iş akışı yok. Aşağıdaki adımlar sahibinin kararlarından sonra, sırasıyla yapılacak.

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
| Hakkında sayfasındaki kimlik ve iletişim bilgisi | `site/sablon/hakkinda.html` | yalnızca «tek kişi, gönüllü» ve GitHub bağlantısı |

## Yayından önce (araştırma raporu §8 Aşama 0 ve §9)

1. Kararlar verilir, `site/ayarlar.json` doldurulur.
2. **Tam boyutlu deneme yayını:** gerçek Actions + Pages hattından yaklaşık 41.000 dosyalık bir deneme (ya da gerçek `_site/`)
   yayımlanır ve süresi ölçülür. GitHub Pages 10 dakikayı aşan yayınları keser. Derleme raporu dosya adedini ve boyutunu yazar (22.11.2026 itibarıyla yaklaşık 41 bin dosya, 250 MB).
3. Ölçüm uygunsa adres şeması (`/sayi/{n}/`, `/sayi/{n}-m{k}/`, `/tarih/{yyyy-aa-gg}/`, `/yil/{yyyy}/`) dondurulur.
4. Erişim en az üç Türk servis sağlayıcısında (Türk Telekom, Turkcell, Vodafone TR ya da TurkNet) denenir.
5. Yayına hazırlık listesi: lisans var; başlık, og:title ve kopyalanan atıflarda «resmî değildir» var (derleme kapısı denetliyor);
   adres şeması donduruldu; deneme yayını ölçüldü; tazelik damgası ve 7 günlük uyarı çalışıyor; «bugün» yok (derleme kapısı);
   renk düzeltmeleri yapıldı; `/hakkinda/` var.

Not: Site bir proje sayfası olarak (`kullanici.github.io/depo/`) yayımlanırsa `robots.txt` alan adının kökünde olmadığı için
dikkate alınmaz; özel alan adıyla bu sorun yok. `kok_url`'deki yol öneki bütün iç bağlantılara kendiliğinden eklenir.

## GitHub Pages iş akışı (taslak; sahibinin onayı olmadan depoya eklenmeyecek)

Onaydan sonra `.github/workflows/site.yml` olarak eklenir ve depo ayarlarında Pages kaynağı «GitHub Actions» seçilir.
Sürümler araştırma raporundaki (22.11.2026) en son sürümlerdir; eklemeden önce yeniden bakın.

```yaml
name: site
on:
  push:
    branches: [main]
    paths: ['data/**', 'kanit/**', 'site/**', 'scripts/site_uret.py', 'scripts/olgular.py', 'scripts/rgdate.py',
            '.github/workflows/site.yml']
  workflow_dispatch:
permissions: { contents: read, pages: write, id-token: write }
concurrency: { group: pages, cancel-in-progress: false }
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with: { python-version: '3.12' }
      - run: python3 scripts/site_uret.py --cikti _site --denetle
      - uses: actions/configure-pages@v6
      - uses: actions/upload-pages-artifact@v5
        with: { path: _site }
  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment: { name: github-pages, url: '${{ steps.d.outputs.page_url }}' }
    steps:
      - id: d
        uses: actions/deploy-pages@v5
```

Derleme kapılarından biri (JavaScript ayrıştırıcı örnekleri) `node` ister; GitHub'ın ubuntu çalıştırıcılarında var. `node`
bulunmayan bir makinede bu kapı atlanır ve rapor bunu söyler.
