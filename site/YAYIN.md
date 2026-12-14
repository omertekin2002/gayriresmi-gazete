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
3. ~~Adres şeması özel alan adı kararından sonra dondurulur~~ **donduruldu (06.12.2026):** aşağıdaki «Adres şeması»
   bölümü; alan adı kararından bağımsızdır.
4. Erişim en az üç Türk servis sağlayıcısında (Türk Telekom, Turkcell, Vodafone TR ya da TurkNet) denenir.
5. Yayına hazırlık listesi: lisans var; başlık, og:title ve kopyalanan atıflarda «resmî değildir» var (derleme kapısı denetliyor);
   adres şeması donduruldu; deneme yayını ölçüldü; tazelik damgası ve 7 günlük uyarı çalışıyor; «bugün» yok (derleme kapısı);
   renk düzeltmeleri yapıldı; `/hakkinda/` var.

## Adres şeması (donduruldu)

Aşağıdaki yollar kalıcıdır: değiştirilmez, kaldırılmaz, başka bir anlama verilmez. Kökün önündeki kısım (proje yolu
`/gayriresmi-gazete` ya da ileride bir özel alan adı) bu sözün dışındadır; yollar o kökün altında aynı kalır.

| Yol | İçerik |
|---|---|
| `/sayi/{n}/` | `n` numaralı asıl sayı ve mükerrerleri (mükerrer çapası `#m{k}`) |
| `/sayi/{n}-m{k}/` | `n` numaralı sayının `k`. mükerrerine kısayol |
| `/tarih/{yyyy-aa-gg}/` | yayım olmayan gün ya da yalnız mükerrer çıkan gün |
| `/yil/{yyyy}/` | yılın sayıları |
| `/veri/v1/ozet.json`, `/veri/v1/manifest.json`, `/veri/v1/yil/{yyyy}.json` | veri uçları (aşağıda) |

## Veri uçları (`/veri/v1/`)

Liste, sitenin içinde durağan JSON dosyaları olarak da yayımlanır. Dosyaları `scripts/site_uret.py` (`veri_uclari()`) her
tam derlemede listeden üretir; `--yil` önizlemesi üretmez. Günlük iş siteyi her gün yeniden yayımladığı için dosyalar
listeyle birlikte güncellenir. Hepsi UTF-8 JSON'dur (Türkçe harfler kaçışsız yazılır) ve aynı veriden iki üretim bayt bayt
aynıdır: dosyalarda yalnızca listenin kendi tarihleri vardır, üretim saati yoktur.

**Sürüm sözü:** `v1` dosyalarına yalnızca isteğe bağlı yeni alanlar eklenebilir. Bir alanı silmek, adını, türünü ya da
anlamını değiştirmek, bir yolu değiştirmek kırıcı değişikliktir ve `/veri/v2/`'ye gider. Okuyan program tanımadığı
alanları yok saymalıdır.

**`ozet.json`**

| Alan | Tür | Anlamı |
|---|---|---|
| `surum` | tamsayı | şema sürümü (`1`) |
| `olusturma` | dizgi (YYYY-AA-GG) | listenin oluşturulma tarihi (`data/dogrulama_raporu.json` → `olusturma_tarihi`) |
| `veri_surumu` | dizgi | aynı tarih noktalı (YYYY.AA.GG); sayfalardaki «veri sürümü» |
| `lisans` | nesne ya da `null` | `ad` (ör. «CC0 1.0») ve `url` (lisans metni); `site/ayarlar.json` → `lisans` |
| `dipnot` | dizgi | «resmî değildir» notu; esas olan resmigazete.gov.tr'deki resmî metindir |
| `kaynak` | dizgi | resmî sitenin adresi |
| `sayim` | nesne | `toplam_yayin`, `asil_sayi`, `mukerrer` (tamsayılar; `scripts/olgular.py`'den) |
| `ilk`, `son` | nesne | ilk ve son asıl sayı: `sayi` (tamsayı), `tarih` (YYYY-AA-GG) |
| `tarih_araligi` | nesne | listedeki ilk ve son yayın günü: `ilk`, `son` |
| `yillar` | dizi | yayını olan her yıl için `yil`, `yol` (`/veri/v1/`'e göreli), `kayit`, `asil_sayi`, `mukerrer` |

**`yil/{yyyy}.json`:** `{"surum": 1, "yil": yyyy, "kayitlar": [...]}`. `kayitlar`, o yılın bütün yayınlarıdır, liste
sırasıyla. Her kayıt `data/resmi_gazete_sayilari.json`'daki kaydın aynısıdır: `sira`, `tarih`, `sayi`, `mukerrer`
(tamsayı; `0` asıl sayı), `yayin_adi`, `url`, `tarih_kaynagi` (README'deki tablodaki kısa kod), `not` (dizgi ya da `null`).
Bir yayının kalıcı anahtarı `(sayi, mukerrer)` çiftidir; `sira` yeni satırlar eklendikçe kayabilir. Yıl dosyaları yıl
sırasıyla birleştirilince `data/resmi_gazete_sayilari.json`'un kendisi çıkar. Yalnızca yayını olan yıllar için dosya vardır;
hangi yılların olduğunu `ozet.json` → `yillar` söyler.

**`manifest.json`:** `surum`, `olusturma`, `veri_surumu` ve `dosyalar`: `/veri/v1/` altındaki her dosya için (kendisi
hariç) `yol` (göreli), `bayt`, `sha256` (onaltılık) ve `kayit` (dosyadaki liste kaydı sayısı; `ozet.json` için `0`).

**Derleme kapısı:** `site_uret.py --denetle` tam derlemede şunları sınar: manifestteki her dosya var, boyutu ve SHA-256'sı
tutuyor, manifestte olmayan dosya yok; yıl dosyalarının kayıt adetleri manifestle tutuyor ve toplamı liste toplamına eşit;
yıl dosyaları birleşince `data/resmi_gazete_sayilari.json` kayıt kayıt çıkıyor; `ozet.json`'un sayımları, son sayısı ve yıl
listesi `scripts/olgular.py` ile aynı, lisans ve «resmî değildir» notu var. Sınamaları: `tests/test_veri_uclari.py`.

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

## Metindeki atıfları denetle (`/denetle/`)

Yapıştırılan bir metindeki (karar, yönetmelik, tez bölümü) bütün Resmî Gazete atıflarını bulur ve her birinin tarihi ile
sayısını listeyle karşılaştırır. Yalnızca tarayıcıda çalışır: metin hiçbir yere gönderilmez, adrese, `localStorage`'a ya da
bir isteğe yazılmaz (sayfa bunu da söyler). Çıkarıcı `site/varliklar/denetle.js` `ayikla()`; Python karşılığı
`scripts/atif.py ayikla()` ve `atif.py --metin`. Bir tarih ile sayı yalnızca bir Resmî Gazete ibaresine («Resmî Gazete»,
«RG», «R.G.», «R.Gazete», «Ceride-i Resmiye»; ekli ya da eksiz) bağlıysa atıf sayılır: düzyazıda «<tarih> tarih(li) ve <sayı> sayılı
[Mükerrer] Resmî Gazete», künyede «RG[:,] [(] [Tarihi: | T.] <tarih> [/,-] [Sayısı: | S.] <sayı> [M<k> | (Mükerrer) | Mük.]»
(ör. «RG: 12.10.2004, S. 25611», «Resmî Gazete (12.10.2004, 25611)», mevzuat.gov.tr künyesindeki
«Yayımlandığı R.Gazete : Tarih : 12/10/2004 Sayı : 25611»), ibare önce gelen düzyazıda «Resmî Gazete'nin <tarih>
tarih(li) ve <sayı> sayı(lı) nüshasında». «S.» yalnızca büyük harfle «sayı» okunur; küçük «s.» sayfadır. İbare önce gelen
düzyazıda sayıdan sonra yalnızca «nüsha…», «sayısında», «ile», «'de yayımlanan», kapanış noktalaması, metnin sonu ya da başka
bir ibare gelebilir. Böylece «… tarihli ve 5237 sayılı Kanun» gibi kanun ve karar atıfları alınmaz. Issue #35 ile: künyede ve
ibare önce gelen düzyazıda ibare noktalı da olabilir («RG. 12.10.2004/25611», «Rg.12.10.2004/25611»; düzyazının sonundaki
«… sayılı RG.» noktası cümlenindir, alıntıya girmez); düzyazıda tarihten sonra gün adı («12 Ekim 2004 Salı tarihli») ve
«tarihli» yerine «gün», «günlü» gelebilir; sayı önce de yazılabilir: «<sayı> sayılı ve <tarih> tarihli Resmî Gazete» ve
künyede «RG <sayı> [/,-] <tarih>», «Resmî Gazete, Sayı: <sayı>, Tarih: <tarih>». Sayı önce gelen künyede etiketsiz numara en
az üç hanedir (ya da binlik ayırıcılıdır), sayı ile tarih arasında bir ayırıcı ya da «Tarih:» etiketi olmalıdır ve tarihten
sonra «tarihli ve <numara> sayılı …» gelirse tarih başka bir mevzuatındır, atıf alınmaz. Gün adı tarihe uymazsa atıf yine
uyuşur sayılır, ama kart (arama kutusundaki gibi) «Yazdığınız gün adı (…) bu tarihle uyuşmuyor.» notunu verir. Tarihin yılı iki
haneli de olabilir («RG 09.11.82/17863», issue #29): yıl, listenin kapsamındaki (ilk sayının yılından son sayının yılına)
okumalara açılır (82 → 1982, 04 → 2004; 21 → 1921 ya da 2021), numarayla uyuşan okuma seçilir ve atıf dört haneli yılla
yazılır; hiçbir okuma uyuşmazsa yıl yazıldığı gibi kalır. Arama kutusu (`cozumle()`) aynı kuralla okur: gün ya da ay hiçbir
zaman sayı numarası sayılmaz, kart yılın nasıl okunduğunu söyler, numara yoksa ve iki okuma da kapsamdaysa ikisini de
gösterir; hiçbir okuma uyuşmazsa numaranın kendi tarihine yakın okumayla karşılaştırır ve denenen okumaları yazar. Atıf bulunamazsa sayfa
tanınan biçimleri listedeki gerçek bir sayıyla gösterir (`site_uret.py` `denetle_bicimleri()`). Her satır ilk yanıt kartının sınıfını (✓ uyuşuyor, ✕ uyuşmuyor)
gösterir; ilk kartı nötr olan atıf «çözülemedi» sayılır: tarihi de sayısı da listenin sonrasında kalan, istediği mükerrer
listede bulunmayan ya da yalnızca yılı uyuşan yıl/sayı atfı. Issue #37 ile: tarih ile asıl sayı uyuşup atıftaki mükerrer listede
yoksa arama kutusunun kartı da ✓ değil nötrdür; asıl sayının sayfasını açar ve listenin mükerrer kapsamını tek cümlede söyler
(2000 öncesinde arşive yüklenmemiş bir mükerrer listede de yoktur, EKSIKLER.md §2), iki yüzey aynı sonucu verir. Yıl/sayı
atıfları («RG 2004/25611», «R.G. 2004/25611 M1», ters sırada «RG 25611/2004», sayı önce «2004/25611 sayılı Resmî Gazete»)
ibare varsa bulunur ve `yıl/sayı` biçiminde yazılır: dört haneli, binlik ayırıcısız ve listenin kapsamındaki numara yıldır,
öteki yan sayı numarasıdır (yıldan sonra en az iki, yıldan önce en az üç hane; «30473/2» mükerrer, «12/2004» ay olarak kalır).
Numaranın yayım yılı atıftaki yılsa kart nötrdür ve yılın uyuştuğunu söyler (gün ve ay olmadığından ✓ değildir); değilse ✕ kartı
numaranın gerçek tarihini ve atıftaki yılı verir, yılın bir sayı numarası olarak okunuşunu yalnızca ikincil bir satırda anar.
Sonuç hiçbir zaman yıl numaralı sayı değildir. Künyede numaradan sonra «sayılı», «numara», «kanun», «madde» gelirse numara
bir mevzuatındır: «2004/7831 sayılı Bakanlar Kurulu Kararı» (ibareli de ibaresiz de) alınmaz.
Yalnız tarihle yapılan atıflar (issue #39: «12.10.2004 tarihli Resmî Gazete'de», «6 Nisan 2011 tarihinde Resmi Gazete'de»,
«12.10.2004 günü Resmî Gazete'de», «Resmî Gazete'nin 12.10.2004 tarihli sayısında», «RG 12.10.2004», «Resmî Gazete'de 12.10.2004
tarihinde yayımlanan») tarih
ibareye bitişikse bulunur ve tarih olarak yazılır (`12.10.2004`; arama kutusunun okuduğu bütün tarih yazımları: ay adı, Rumi
yıl, iki haneli yıl). Numaralı atıf önce gelir: ona değen bir yalnız tarih eşleşmesi alınmaz, atıf bölünmez. Tarih bir
mevzuatınsa alınmaz: ibaresiz tarih («26.09.2004 tarihli ve 5237 sayılı Türk Ceza Kanunu», «Kabul Tarihi: 26.09.2004»),
ibareden sonra «tarihli ve 5237 sayılı Kanun» gelen tarih, «2004/7831 sayılı ve 12.10.2004 tarihli …» gibi bir numaraya «ve» ile
bağlanan tarih. Ardından mükerrer («Mükerrer», «M1») ya da bir numara gelen tarih de alınmaz; künyede her numara («RG
12.10.2004 (25999)», «… — 25999»), düzyazıda etiketli, ayraçlı ya da «sayılı» numara («Sayı: N», «(N)», «N sayılı», «N. sayısı»).
Numarası denetlenmeyen bir atfa «yalnız tarih» denmez; o atıf ya bir numaralı biçimin işidir ya da işaretlenmeden kalır.
«… sayısında», «… tarihinde yayımlanan» sözünün hemen ardından gelen «5237 sayılı Kanun» ise yayımlanan mevzuatındır, atfı
engellemez. Aynı ibareye iki tarih bağlanırsa ibare önce gelen eşleşme kazanır: «26.09.2004 tarihli, Resmî Gazete'de 12.10.2004
tarihinde yayımlanan» → 12.10.2004. Sonucu kendine özgüdür, çünkü tarihle karşılaştırılacak bir numara yoktur: o gün
yayın varsa «yalnız tarih» (→; nötr, ✓ değil), yayım yoksa «uyuşmuyor», tarih listenin sonundan sonra ya da 7 Şubat 1921'den
önceyse «çözülemedi», tarih geçersizse («31.02.2004») «uyuşmuyor». Kart arama kutusunun tarih kartıdır (o günün sayısı ve
mükerrerleri, yayım yoksa komşu sayılar). Atıf önerisi yalnızca o gün tek bir yayın varsa verilir (`12.10.2004 tarihli ve 25611
sayılı Resmî Gazete`; yalnız mükerrer yayımlanan günde mükerreriyle); mükerrer de yayımlanmışsa hangi yayının kastedildiği
belirsizdir, öneri boş kalır. İki haneli yılın iki okuması da kapsamdaysa ve sonuçları farklıysa sonuç «çözülemedi», yıl
yazıldığı gibi kalır.
Issue #43 ile iki tarih yazımı daha okunur; arama kutusu da, bütün atıf desenleri de (ortak tarih deseni `A_TARIH`) aynı
kuralla okur. Ay Roma rakamıyla yazılabilir: «RG 8.XII.2001, S. 24607», «22/XI/2001», «8-XII-2001», «8. XII. 2001», «09.XI.82»
(büyük ya da küçük harf). Roma rakamı yalnızca 1–2 haneli gün ile yıl arasında ve iki yanında aynı ayırıcıyla ay sayılır;
ayırıcı boşluksa («8 XII 2001») yıl dört hanedir: «3 X 28» bir çarpımdır. «Madde 5/I», «fıkra II», «Cilt XI, s. 22», «XII. Dönem»,
«Ek-I», «C. XI 2001» tarih değildir. Böyle bir tarih hiçbir zaman ay/gün okuması vermez; Rumi yıl, iki haneli yıl ve gün adı
sayısal tarihteki gibi okunur. Kart ayın nasıl okunduğunu söyler («Ay Roma rakamıyla yazılmış (XII → Aralık).»); atıf yine
`gg.aa.yyyy` biçiminde yazılır (`08.12.2001/24607`). Yıl önce de yazılabilir: «2001.11.22», «2001/11/22» (ISO «2001-11-22» gibi;
üç parça da olmalı, ay 1–12; yıldan önce rakam, «.», «/» ya da «-» olamaz, böylece «12.10.2004/11/22» gibi bir yazımdan yıl önce
tarih çıkmaz). «RG 2004/25611» ve «RG 25611/2004» yıl/sayı atfı olarak kalır.
Bir atıf ayraç açtıysa («Resmî Gazete (12.10.2004, 25611)») alıntı kapanış ayracını da alır; atıftan önce açılmış ayraç alınmaz.
Listenin üstünde yapıştırılan metnin kendisi gösterilir (`isaretle()`): bulunan her atıf, sonucuna göre işaretlenir (çizgi
biçimi düz / dalgalı / kesik / noktalı ve ✓ ✕ → ? simgesi; ekran okuyucuya sonuç yazıyla) ve listedeki satırına bağlanır (`#isaret-n` ↔
`#atif-n`; adrese yalnızca bu çapa girer). Metindeki her parça kaçırılır, metin HTML olarak yorumlanmaz; satır sonları ve
boşluklar korunur. Okur böylece işaretlenmemiş bir atfı görüp Ara sayfasında tek başına arayabilir. Örnekler
`site/sinama/metin_ornekleri.json` (isteğe bağlı `alinti`: beklenen alıntılar); derleme kapısı (`js_sinamalari`, işaretli
metin için `isaret_denetimi`) ve `tests/test_atif.py` ikisini de sınar. Sayfa site haritasındadır.

**Betik dosyaları** (issue #41): çıkarıcı ve denetim (`ayikla()`, `denetle()`, `isaretle()`, `denetimCsv()`, form ve CSV
indirme) `site/varliklar/denetle.js`'tedir. Onu yalnızca bu sayfa yükler, `bul.js`'ten sonra (ikisi de `defer`): `bul.js`
çözümleyiciyi `window.rgBul`'a koyar, `denetle.js` ona bu işlevleri ekler (node'da `require('denetle.js')(require('bul.js')(V))`).
Ana sayfa, Ara ve 404 yalnız `bul.js` yükler. Derleme kapıları: `denetle.js` yalnızca `/denetle/` sayfasında ve `bul.js`'ten
sonra yüklenir; `bul.js` çıkarıcıyı taşımaz; boyut bütçeleri (gzip) arama sayfaları için `bul.js` + `kopyala.js` ≤ 14 KB,
`/denetle/` için `bul.js` + `denetle.js` + `kopyala.js` ≤ 24 KB.

**CSV olarak indir** (issue #27): en az bir atıf bulunduysa sayım satırının yanında «CSV olarak indir» düğmesi çıkar. Dosya
(`atif-denetimi.csv`) tarayıcıda `denetle.js` `denetimCsv()` ile üretilir ve bir `Blob` olarak indirilir; hiçbir istek
gönderilmez, metin yine tarayıcıdan çıkmaz. Kolonlar: `sira`, `alinti` (boşlukları tekleştirilmiş alıntı), `atif`, `sonuc`
(uyuşuyor / uyuşmuyor / yalnız tarih / çözülemedi; «yalnız tarih» issue #39 ile eklendi, kolonlar aynı), `atif_onerisi`
(uyuşan atıfta; yalnız tarih atfında o gün tek yayın varsa), `baglanti` (kartın ilk bağlantısı, tam adres).
Virgülle ayrılır; virgül, «"», CR ya da LF içeren hücre tırnak içine alınır ve «"» ikilenir; satır sonları `\n`, sonda bir
satır sonu. «=», «+», «-», «@», sekme ya da CR ile başlayan hücrenin başına «'» eklenir (yapıştırılan metin tabloya formül
sokamaz). İndirilen dosya Excel Türkçe harfleri doğru göstersin diye UTF-8 BOM ile başlar; geri kalanı
`python3 scripts/atif.py --metin <dosya> --csv --kok-url <sitenin kökü>` çıktısıyla bayt bayt aynıdır (`denetim_csv()`,
BOM yok). `tests/test_atif.py` iki uygulamayı bütün metin örnekleriyle node üzerinden bayt bayt karşılaştırır; derleme
kapısı (`js_sinamalari`, `csv_denetimi`) JavaScript çıktısını csv modülüyle okur ve başlığı, atıf başına bir satırı ve sonuç
sözcüklerini sınar. İndirme `#duyuru`'ya «CSV indirildi» yazar.

**Ekran okuyucu ve klavye** (issue #25): her sayfada tek bir canlı bölge vardır, `site/sablon/sayfa.html`'deki görünmez
`#duyuru` (`role="status"`). Yanıt kartları canlı bölgede durmaz. Arama kutusunda yazmaya ara verilince (`bul.js`
`DUYURU_BEKLE`) yalnızca kısa bir özet okunur, ör. «1 yanıt: Tarih ile sayı uyuşuyor.», ve özet değişmedikçe yeniden yazılmaz.
/denetle/ sayım satırını, kopyalama düğmeleri «Kopyalandı»/«Kopyalanamadı» sonucunu aynı bölgeye yazar. Her kart
`role="group"` taşır; adını sayfaya yerleştirilirken kendi başlık paragraflarından alır (`adlandir()`, `aria-labelledby`).
Sonuç simgeleri (✓ ✕) `aria-hidden`'dır: sonucu başlığın sözcükleri söyler, renk tek başına taşımaz. Derleme kapıları
bunları sınar: `kart_denetimi` (bütün örneklerin kartları) ve `canli_bolge_denetimi` (her üretilen sayfada en çok bir canlı
bölge, içinde bağlantı ya da düğme yok). `tests/test_erisilebilirlik.py` aynı denetimleri şablonlardan üretilen sayfalarda ve
kasıtlı bozulmuş kartlarda çalıştırır. axe-core ile tarayıcı denetimi yerelde yapılır, CI'da değil.

Derleme kapılarından biri (JavaScript ayrıştırıcı örnekleri) `node` ister; GitHub'ın ubuntu çalıştırıcılarında var. `node`
bulunmayan bir makinede bu kapı atlanır ve rapor bunu söyler. Aynı örnekler (`site/sinama/`) her PR'da
`tests/test_bul.py` ile de sınanır (`.github/workflows/sinama.yml`); orada `node` yoksa sınama hata verir.
