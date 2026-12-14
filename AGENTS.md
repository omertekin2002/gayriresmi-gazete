# AGENTS.md · Gayriresmî Gazete

Bu dosya, depoda çalışan kodlama ajanları (Claude Code, Codex ve benzerleri) içindir. `CLAUDE.md` bu dosyayı içeri alır;
ajan talimatları yalnızca burada tutulur. Depodaki kullanıcıya dönük her şey Türkçedir (belgeler, `not` kolonu, commit
iletileri); öyle kalmalı.

## Proje

T.C. Resmî Gazete'nin 1921'den bugüne yayımlanmış bütün sayılarının resmî olmayan, kronolojik dizini.

- **Liste:** `data/resmi_gazete_sayilari.csv` (aynı liste JSON olarak da). Her satırın tarihi bir künyeden ya da resmî
  günlük sayfadan gelir; dayandığı ham kayıtlar `kanit/` altındadır.
- **Site:** `scripts/site_uret.py` listeden durağan bir site üretir (`_site/`, git'e girmez). `main`'e push edilince
  `.github/workflows/site.yml` siteyi üretir, derleme kapılarını çalıştırır ve GitHub Pages'e yayımlar:
  <https://omertekin2002.github.io/gayriresmi-gazete/>.
- **Kaynak:** resmigazete.gov.tr. Site yurt dışından ve bulut sunucularından gelen bağlantıların çoğunu engeller; yeni
  sayılar yalnızca Türkiye'deki bir bilgisayardan eklenebilir.
- **Lisans:** CC0 1.0 (`LICENSE`).

## Önce okuyun

| Belge | Ne için |
|---|---|
| `README.md` | Listenin anlatımı, yöntem, betik tablosu («Yeniden üretme»). **Üretilir**, elle düzenlenmez |
| `EKSIKLER.md` §4 | Listeyi güncel tutma: komutlar, otomatik karar ve görsel okuma kuralları |
| `EKSIKLER.md` §5 | Elle yapılan bakım için adım adım hazır istem; elle bakımda ona uyun |
| `scripts/yerel_tamamla.py` belge dizesi | Bütün alt komutlar ve `yerel/gorsel.json` biçimi |
| `scripts/guncelle.sh`, `scripts/zamanla.sh` başlık yorumları | Günlük rutin ve zamanlayıcı |
| `site/YAYIN.md` | Site üretimi, yayın iş akışı, site kararları, dondurulan adres şeması, veri uçlarının (`/veri/v1/`) şeması |
| `kanit/README.md` | Her kanıt dosyasının içeriği |

## Dizinler

| Yol | İçerik | Kim yazar |
|---|---|---|
| `data/` | Liste (CSV, JSON), yıllık özet, doğrulama raporu, sözlük, yayımsız gün kuralları, atıf tabloları | `scripts/yerel_tamamla.py` |
| `kanit/` | Sıkıştırılmış ham kanıtlar: künye okumaları, günlük sayfa kayıtları, mükerrer yoklamaları, TBMM ve Lexpera kayıtları | `scripts/yerel_tamamla.py`; ilk derlemeden kalanlar değişmez |
| `README.md` | Depo tanıtımı | `scripts/render_readme.py` (`scripts/README.template.md` + `data/` + `kanit/`); `yerel_tamamla.py` listeyi her yazışında yeniden üretir |
| `EKSIKLER.md` | Açık sorular, kapatılanlar, bakım rehberi | Elle; durum satırı ve sayımlar yazıldığı günün durumunu gösterir |
| `scripts/` | Bütün araçlar | Elle |
| `tests/` | Günlük iş için çevrimdışı sınamalar (`unittest`; deponun geçici kopyasında, sahte günlük sayfalarla çalışır) ve arama kutusunun (`bul.js`) örnek sınaması | Elle |
| `site/` | Şablonlar (`sablon/`), stil ve betikler (`varliklar/`), ayarlar (`ayarlar.json`), sınama örnekleri (`sinama/`), tek sayfalık HTML görünümünün parçaları (`head.html`, `body.html`, `app.js`) | Elle |
| `yerel/` | Makineye özgü çalışma dosyaları, günlük, kilit, uyarı ayarı | Git'e girmez |
| `_site/` | Üretilen site | Git'e girmez |

## Kurallar

- `data/` ve `kanit/` elle düzenlenmez; yalnızca betikler yazar. Tek istisna `EKSIKLER.md` §4.1 ve §5'te anlatılan yoldur:
  bakımcı istediğinde CSV'de yalnızca `tarih`, `url`, `tarih_kaynagi` ve `not` kolonları düzeltilir, ardından
  `python3 scripts/yerel_tamamla.py yeniden_yaz` çalıştırılır.
- `README.md` elle düzenlenmez: kalıcı metin `scripts/README.template.md`'dedir, rakamlar veriden gelir.
- Site ve README rakamlarının tek kaynağı `scripts/olgular.py`'dir; şablonlara rakam yazılmaz. Sitenin kaynak metinlerinde
  «bugün», «tahmin», «kesin», «doğrulanmış» sözcükleri kullanılmaz. İkisini de derleme kapıları sınar.
- Derleme kapıları (`scripts/site_uret.py --denetle`) zayıflatılmaz, atlanmaz, devre dışı bırakılmaz. Bir kapı geçmiyorsa
  nedeni bulunur ve bakımcıya söylenir.
- Satır uydurulmaz. Siteye istekler sırayla ve arada en az 1 saniye beklenerek gönderilir; paralellik eklenmez, aynı anda
  iki kopya çalıştırılmaz. Siteye erişilemiyorsa proxy, VPN ya da ayna site kullanılmaz: durulur ve bakımcıya söylenir.
- Künyesi beklenenden farklı çıkan bir dosya (başka bir sayı numarası, «Mükerrer» ibaresi olmayan bir mükerrer) için hiçbir
  şey değiştirilmez: kanıt bakımcıya gösterilir ve kararı beklenir.
- Günlük işin kullandığı koda (`scripts/yerel_tamamla.py`, `scripts/rgdate.py`) yapılan her değişiklik `tests/` altında
  sınamasıyla birlikte gelir; sınamalar ağa çıkmaz ve depoda hiçbir dosyayı değiştirmez.
- `yerel/`, PDF'ler ve görüntü arşivleri commit edilmez.
- Commit'ler küçük ve mantıklı, iletileri Türkçe olur. Elle yapılan işlerde push etmeden önce bakımcıya sorulur (günlük
  otomatik iş bunun dışındadır; aşağıda).

## Sık kullanılan komutlar

Depo kökünden:

```bash
python3 scripts/yerel_tamamla.py baglanti        # siteye erişim ve PDF araçları; «TAMAM» demeli (yalnızca Türkiye'den)
python3 scripts/yerel_tamamla.py yeni --kuru     # neyin ekleneceğini gösterir, hiçbir şey yazmaz
python3 scripts/olgular.py son                   # listedeki son asıl sayı ve tarihi
python3 scripts/site_uret.py --denetle           # bütün site + derleme kapıları (çıkış kodu 1 = bir kapı geçmedi)
python3 scripts/site_uret.py --yil 1982          # tek yıllık hızlı önizleme
python3 scripts/atif_dogrula.py                  # atıf karşılaştırmasını kanıtlardan yeniden hesaplar, hiçbir şey yazmaz
python3 scripts/atif.py "RG 09.11.1982/17863"    # bir atfı arama kutusuyla aynı biçimde çözer (--json); hiçbir şey yazmaz
python3 scripts/atif.py --metin karar.txt        # bir metindeki bütün atıfları /denetle/ sayfası gibi denetler («-»: stdin; --json, --csv)
python3 -B -m unittest discover -s tests -v      # sınamalar (ağa çıkmaz, depoya yazmaz; CI: .github/workflows/sinama.yml)
scripts/guncelle.sh                              # elle günlük rutin: yeni sayılar → site denetimi → commit → onaylı push
```

`site_uret.py --denetle` bütün siteyi üretir (yaklaşık 40.000 dosya, 270 MB, bir dakika kadar); ağır bir iştir, aynı anda
başka ağır bir işle çalıştırmayın. JavaScript sınamaları `node` ister; `node` yoksa atlanır ve rapor bunu söyler.
Arama kutusunun örnekleri (`site/sinama/`) siteyi üretmeden `tests/test_bul.py` ile de çalışır; `node` yoksa bu sınama
yerelde atlanır, CI'da hata verir. `scripts/atif.py` arama kutusunun (`site/varliklar/bul.js`) Python karşılığıdır:
`tests/test_atif.py` aynı örneklerle ikisinin birebir aynı yanıtı verdiğini sınar (aynı `node` kuralı). `bul.js`'te yapılan
her davranış değişikliği `atif.py`'ye de aynı biçimde yapılır. Bu, metindeki atıfları çıkaran `ayikla()` ve `denetle()` için
de geçerlidir; ortak örnekleri `site/sinama/metin_ornekleri.json`'dadır. Bu çıkarıcı (`ayikla()`, `denetle()`, `isaretle()`,
`denetimCsv()`) `site/varliklar/denetle.js`'tedir: yalnızca `/denetle/` sayfası yükler, `bul.js`'ten sonra, ve `bul.js`'in
çözümleyicisine eklenir. Arama sayfaları yalnız `bul.js` yükler; ikisinin ayrı boyut bütçesi vardır (`site/YAYIN.md`).

## Günlük otomatik güncelleme

Liste 06.12.2026'dan beri her gün kendiliğinden güncellenir.
Sitenin bunu söyleyen metni (`/hakkinda/`, `/son/`) `site/ayarlar.json`'daki `guncelleme` ayarından (`gunluk_otomatik`)
üretilir; iş kalıcı olarak durursa ya da biçimi değişirse metin elle değil o ayarla (gerekirse `bakim_durumu: "sinirli"`)
değiştirilir.

- **Nerede:** bakımcının Türkiye'deki, sürekli açık Ubuntu bilgisayarında, yalnızca bu iş için tutulan ayrı bir klonda:
  `~/gayriresmi-gazete-otomatik`. Bu klon elle düzenlenmez; orada commit atılmaz, dal değiştirilmez.
- **Ne zaman:** her gün 08:30'da (Europe/Istanbul), 5 dakikaya kadar rastgele gecikmeyle. İşi systemd kullanıcı
  zamanlayıcısı `gayriresmi-gazete-guncelle.timer` başlatır; birim dosyalarını
  (`~/.config/systemd/user/gayriresmi-gazete-guncelle.{service,timer}`) `scripts/zamanla.sh kur 08:30` yazdı. Bilgisayar o
  saatte kapalıysa iş açılınca çalışır; kimse oturum açmasa da çalışır (linger açık).
- **Ne yapar** (`scripts/guncelle.sh --otomatik`):
  1. `data/`, `kanit/` ya da `README.md`'de commit edilmemiş değişiklik varsa hiçbir şey yapmadan durur.
  2. `git pull --ff-only` yapar.
  3. `python3 scripts/yerel_tamamla.py yeni` çalıştırır: önce listedeki son günün sayfasını yeniden okuyarak kendini sınar,
     sonra yeni sayıları ve son 10 sayının sonradan yayımlanmış mükerrerlerini ekler.
  4. Listede değişiklik yoksa «Listede değişiklik yok» yazar, önceki bir çalışmadan gönderilememiş commit varsa onu push
     eder ve 0 ile çıkar.
  5. Değişiklik varsa `python3 scripts/site_uret.py --denetle` çalıştırır; bir kapı geçmezse durur.
  6. `data/`, `kanit/` ve `README.md`'yi commit eder («Yeni sayı: N», «Yeni sayılar: A–B» ya da «Listeyi güncelle (son
     sayı N)») ve sormadan push eder. Push `site.yml` iş akışını tetikler, site yeniden yayımlanır.
- **Yapmadıkları:** `EKSIKLER.md`'nin durum satırını ve sayımlarını, `site/body.html`'deki elle yazılmış rakamları ve tek
  sayfalık HTML görünümünü güncellemez. Bunlar elle bakımda yapılır (`EKSIKLER.md` §5, 4. ve 5. adım).
- **Çıkış kodları:** 0 başarı ya da yeni sayı yok · 2 başka bir çalışma sürüyordu (uyarı gitmez, systemd bunu başarı
  sayar) · başka her kod hata (uyarı gider). 2 ile biten bir komut 1'e çevrilir. SIGTERM ile kesilen çalışma
  (`TimeoutStartSec=3h`, kapanış) 143 ile biter ve uyarı gönderir. Uyarı ayarı (`yerel/guncelle.ortam`'daki
  `GUNCELLE_UYARI`) okunmadan önce oluşan bir hata (ör. günlük dosyası açılamazsa ya da `guncelle.ortam` o satırdan önce
  bozuksa) e-posta göndermez; iz `journalctl` kaydında ya da günlüktedir.
- **Günlük:** bütün çıktı klondaki `yerel/guncelle.log` dosyasına eklenir. systemd kaydı:
  `journalctl --user -u gayriresmi-gazete-guncelle.service`.
- **Uyarı:** iş hata verirse `yerel/guncelle.ortam`'daki `GUNCELLE_UYARI` komutu çalışır; hata iletisi komuta `$1` olarak
  verilir. Bu makinede komut, iletiyi ve günlüğün son 40 satırını bakımcıya e-postayla gönderir (`yerel/uyari_gonder.py`).
  Ekranı kimse izlemediği için masaüstü bildirimi kapalıdır (`GUNCELLE_BILDIRIM=0`). E-posta adresleri ve anahtarlar depoya
  girmez; bu makinedeki ajanlar ayrıntıları makinenin genel ajan notlarında (`~/.config/agents/AGENTS.md`) bulur.
- **Push yetkisi:** makinedeki `gh` oturumu; git, HTTPS üzerinden `gh auth git-credential` ile kimlik doğrular. Commit
  kimliği, bakımcının elle attığı commit'lerdekiyle aynıdır.
- **Kurulumda yapılan denetimler (06.12.2026):** `baglanti` «TAMAM» dedi. Elle yapılan ilk çalışma da `zamanla.sh simdi`
  ile zamanlayıcı üzerinden yapılan çalışma da «Listede değişiklik yok (son sayı 33452)» yazıp 0 ile bitti. Deneme uyarısı
  e-postası bakımcıya ulaştı.

### Denetim ve bakım

```bash
cd ~/gayriresmi-gazete-otomatik
scripts/zamanla.sh durum      # sonraki çalışma, son sonuç, linger, günlüğün son 25 satırı
scripts/zamanla.sh simdi      # işi hemen bir kez başlatır (arka planda; sonucu `durum` gösterir)
scripts/zamanla.sh kur 09:00  # saati değiştirir (birim dosyalarını yeniden yazar)
scripts/zamanla.sh kaldir     # zamanlayıcıyı kaldırır
```

Bakımcı istemedikçe zamanlayıcıyı kapatmayın, kaldırmayın ve saatini değiştirmeyin.

### İş durursa

- Sorunun etrafından dolaşmayın: kapıyı atlamayın, `data/`'yı elle düzeltmeyin, betikleri otomatik klonda
  değiştirmeyin. İlgili günlük satırlarını (`yerel/guncelle.log`) bakımcıya gösterin ve kararını bekleyin. «elle inceleyin»
  diyen iletiler özellikle bakımcının kararını ister.
- Yarım kalan bir çalışma `data/`, `kanit/` ya da `README.md`'yi commit edilmemiş bırakırsa, bir insan bu değişiklikleri
  commit edene ya da `git restore --source=HEAD --staged --worktree -- data kanit README.md` ile geri alana kadar iş
  çalışmaz. Hangisinin yapılacağına bakımcı karar verir.
- Push başarısız olursa commit klonda kalır. `main` o arada ilerlemediyse sonraki çalışma, yeni sayı olmasa da onu
  gönderir. `main`'e o arada başka bir push geldiyse (ya da iş `pull` ile `push` arasındayken geldiyse) sonraki
  çalışmalar `git pull --ff-only`'de durup uyarı gönderir; bakımcı onaylarsa klonda `git pull --rebase && git push` ile
  düzelir.
- Kilit (`yerel/guncelle.flock`) bir `flock(2)` kilididir: çalışma bitince ya da süreç ölünce (bilgisayar kapansa bile)
  kendiliğinden bırakılır; elle silmek gerekmez. Eski sürümün bıraktığı bir `yerel/guncelle.kilit` dizini artık
  kullanılmaz.

## Bu depoda çalışan ajanlar için

- Otomatik iş her gün `main`'e push edebilir. Kendi çalışma kopyanızda işe başlamadan önce `git pull` yapın; push etmeden
  önce yeniden `git pull --rebase` gerekebilir.
- Siteye giden her iş (yeni sayı eklemek, mükerrer yoklaması, PDF okumak) Türkiye'deki bir bilgisayar ister. Bulutta ya da
  yurt dışındaki bir makinede bunları denemeyin. Ağa çıkmayan işler (site üretimi ve denetimi, atıf karşılaştırması,
  belgeler, site şablonları) her yerde yapılabilir.
- Betiklerde bir hata bulursanız (ör. Ubuntu'ya özgü bir sorun) önce bakımcıya anlatın. Düzeltme depoya olağan bir commit
  olarak girer; otomatik klonda yerinde yapılmaz.
- `yerel/guncelle.ortam` kabuk sözdizimidir ve her çalışmada okunur (`source`). Oraya yalnızca bakımcının istediği
  ayarları yazın; sır yazmayın.
