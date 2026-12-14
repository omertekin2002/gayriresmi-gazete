"""scripts/atif.py: arama kutusunun (site/varliklar/bul.js) Python karşılığı.

1. Python yanitlar() site/sinama/bul_ornekleri.json örneklerinin beklentilerini karşılar (ilk_baglanti, kart_sayisi, sinif,
   icerir, icermez); katla() site/sinama/katlama.json vektörlerini geçer. Bunlar node istemez.
2. Aynı örnekler ve aşağıdaki ek girdiler için Python ile bul.js birebir aynı sonucu verir: cozumle() aynı sözlüğü, yanitlar()
   aynı sayıda kartı aynı sırayla (sınıf, paragraf metinleri, düğme etiketleri ve bağlantıları); ayikla(), denetle() ve
   denetim_csv() /denetle/ çıkarıcısıyla (site/varliklar/denetle.js, bul.js'in çözümleyicisine eklenir) aynı. bul.js, gerçek listenin
   çözümleyici verisiyle (olgular.Veri.arama_verisi(), sitedeki rg-veri) `node` ile çalıştırılır. `node` yoksa bu kısım
   yerelde atlanır, CI'da (CI ortam değişkeni varsa) hata verir; tests/test_bul.py ile aynı kural.
3. Komut satırı: --json çıktısı ve okunur çıktı (ağ kilidi altında bir alt süreçte).
Depoya hiçbir şey yazılmaz: geçici dosyalar geçici bir dizinde kalır."""
import csv, html, io, json, os, re, shutil, subprocess, sys, tempfile, unittest

import ortak
import olgular as O
import atif as A

SINAMA = os.path.join(ortak.DEPO, 'site', 'sinama')
BUL_JS = os.path.join(ortak.DEPO, 'site', 'varliklar', 'bul.js')
DENETLE_JS = os.path.join(ortak.DEPO, 'site', 'varliklar', 'denetle.js')   # /denetle/ çıkarıcısı (issue #41)
ATIF = os.path.join(ortak.BETIKLER, 'atif.py')

# Örnek dosyasında olmayan, yalnızca iki uygulamanın aynı yanıtı verdiğini sınayan girdiler (beklenen yanıt yazılmaz).
EK_GIRDILER = [
    '', '   ', 'RG', 'son sayı', 'En Son', 'güncel', 'İSTANBUL 1982', '09/11/1982', '11/09/1982', '03/03/1990',
    '9.11.1982 Salı 17863', '9 Kas 1982', '9 kasım, 1982', '09 . 11 . 1982', '1982-11-9', '2026-02-29', '2024-02-29',
    '00.00.2000', '01.01.0099', '28.02.1337 Pazartesi', '1 Mart 1340', 'Mart 1340', 'Şubat 2001', '13.1990', '0.1990',
    '1982 yıl', '1921', '2099', '2026', '17863/1', '17863/12', '30473 m 4', '30473-m9', "30473'ün 3'üncü mükerreri",
    '30473 3 üncü mükerrer', '30473 mükerreri', '1 2 3', '0', '1000000', '33452 33453', 'Kanun 5237 ve 7034',
    'KHK 375', 'cbk 1', 'RG 9.11.1982 / 17863 / M1', '09.11.1982 tarihli ve 17863 (2. Mükerrer) sayılı',
    '01.01.0999', 'RG 01.01.0999/5', '0999-01-01', '31.12.0100 Cuma', '01.01.0100/1', '5/3/0999', 'Mart 0999',
    'RG 01.05.1927/588 M2', '01.05.1927/588 mükerrer', 'RG 01.05.1927 / 588 (Mükerrer)', '28.04.1927 tarihli 588 sayılı',
    '28.04.1927 tarihli ve 588 (Mükerrer)', '588', '588 M2', '07.02.1921', '06.02.1921', '07.02.1921/1', '1920-10-07/1',
    '29.10.2002/24921', '29.10.2002/24921 M1', '09.07.2018/30473 M3', '09.07.2018/30473 M9', '30473 m1 m2',
    'RG 09.11.1982/17863', 'RG 09.11.1982 /17863', 'Resmî  Gazete’nin 9 Kasım 1982 tarihli',
    'RG 17863 sayılı 09.11.1982 tarihli', '5/3/1990/20452', '1/13/1990', '13/1/1990', '31/12/1999', '12/31/1999',
    # issue #23: mevzuat numaraları
    '375 sayılı Kanun Hükmünde Kararname', '1 sayılı Cumhurbaşkanlığı Kararnamesi', '2004/7 sayılı Genelge', '5237 SAYILI TÜRK CEZA KANUNU',
    '1 Ekim 2004 tarihli ve 5237 sayılı Kanunla', '5237 sayılı Kanun 17863', '5237 sayılı Kanun ve 7034 sayılı Kanun', '5237 sayılı 2. Mükerrer',
    '5237 sayılı Kanun 31.02.2001', '5237 sayılı Kanun RG 09.07.2018/30473 M2', '5237 sayılı Kanun 1982', 'son 5237 sayılı Kanun',
    '5237 sayılı Mükerrer Resmî Gazete', '2019/12 sayılı Cumhurbaşkanlığı Genelgesi', 'RG 12.10.2004/25611 sayılı Kanun',
    '12/10/2004 tarihli ve 25611 sayılı Resmî Gazete ile 5237 sayılı Kanun',
    # issue #29: iki haneli yıllar
    '09/11/82', '11/09/82', '1/13/82', '13/1/82', '31.02.82', '31.02.82/17863', '29.02.24', '29.02.24/1', '00.01.01', '01.01.00/22512',
    '1.1.21', '1.1.21/1', '7.2.21/1', '7.2.21', '12.10.04 Salı', '12.10.04 Pazartesi 25611', '12.10.04/25611 M1', '12.10.04/25611 mükerrer',
    '17863/1/12', '1.2.3', '1.2.33', '12.10.04.2005', 'RG 12.10.04/25611 sayılı Kanun', '26/9/04 tarihli ve 5237 sayılı Kanun', '5/3/21',
    '5/3/21/31411', '5/3/21/99999', '15.07.21/99999', '15.07.21 M1', '01.05.27 588 M1', '30473/3 12.10.04', '9 - 11 - 82 / 17863', '1.5.27',
    'RG 9.11.82 / 17863 / M1', '12.10.04/12', '33452 15.07.21',
    # issue #33: binlik ayırıcılı sayı numaraları
    '25.611/1', '25 611 2. Mükerrer', '9.11.1982 17.863', 'RG 09.11.82/17.863', '12.10.04 123', '15.07.21 123', 'RG 12.10.004/25611',
    '1.12.345', 's.25.611', 'S.25.611', '12 345 678', '1 234 567', '25 611 000', '25.611 000', '00.000', '05.611', '12.100',
    '33452 33.453', '25611 25.611', 'RG 12.10.2004/25.611 M1', '12.10.2004/25.611/1', '5.237 sayılı Kanun 17.863',
    '26/9/2004 tarihli ve 5.237 sayılı Türk Ceza Kanunu', 'Kanun Numarası : 5.237 Yayımlandığı R.Gazete : Tarih : 12/10/2004 Sayı : 25.611',
    '1.5.1927/588', '25,611', '25.6111', '2.5.611', 'RG 12.10.2004 25 611', '25  611', '25\u2009611', '1 25.611',
    'RG 01/05/27 588 M1', 'RG 01-05-27 588 M1', '01 / 05 / 27 588', '2004-10-12 345', '12/10/04 25 611', 'RG 12-10-04 25 611', '12/10 345',
    '09 . 11 . 82 / 17.863', 'RG 9/11/82/17.863', '1/5/27/588', 'RG 12/10/04/25.611', '12/10/2004/25.611',
    '12-10-2004-25.611', '1.5.27.588', '2004-10-12/25.611', '01/05/27 25.611', 'RG 25.611-12-10-2004', '5.237 sayılı Kanun; RG 5237',
    '12.10.2004 tarihli ve 01/05/27 588', '25.611 12.10.2004', '5 237 sayılı Kanun', 'Kanun Numarası : 5 237',
    'RG 19.09.1923/25\t611', 'RG 19.09.1923/25 5237 sayılı Kanun 611. madde', 'RG 12.10.2004/25611; 25.611', 'RG 12.10.2004/25.611; 25611',
    '25\u00a0\u00a0611', '5\u00a0237 sayılı Kanun', '1.5.27\u00a0588', '25.611\u00a0000', '25\u202f611\u202f000', 'x25.611', 'İ25.611',
    # #34 incelemesi: sayfa numarası, kanun numarası sanılan grup, boşluklu tarih, denetim karakterleri
    'RG 19.09.1923/25 102. sayfa', 'RG 12.10.2004/25.611 sayılı Kanun', 'RG 01/05/ 27 588 sayılı Kanun', '25\x01611', '25\x02611',
    '5\x01237 sayılı Kanun', 'RG 12.10.2004/25\x01611', '\x0125.611', '25.611\x01', 'Kanun No: 5\x01237',
    # #34 incelemesi (5.): etiketli kanun numarasının ilk grubu, 0 ile başlayan grup, «yıl/numara» biçimli karar numarası
    'Kanun Numarası : 5.237 - 12.10.2004 tarihli RG', 'Kanun No: 5.237/1', 'Karar Sayısı: 1.234/1', 'Karar Sayısı: 2.004/7',
    '5.237/1 sayılı Kanun', '2.004/7 sayılı Genelge', '25.611/1 sayılı Kanun', '01.234', '0.611', '00.611', 'RG 12.10.2004/0.611',
    'RG 12.10.2004/25611.1', 'RG 12.10.2004/25611.2. madde', 'RG 12.10.2004/2.004/7',
    # issue #37: yıl/sayı atfı, listede olmayan mükerrer, «Mük.»
    '2004/12', '1982/2004', '13/2004', '2004/00', '2004/7', '2004 / 25611', 'RG 2004/25611/3', '10.2004/25611', 'RG 1.982/25611',
    '25.611/2004', '25611/1982', '588/1927 M1', 'RG 2004 / 25611 (2. Mükerrer)', 'RG 2004/25611 Mükerrer', 'RG 1920/1', 'RG 1921/1',
    'RG 2026/99999', 'RG 2025/99999', '2004/25611 2005/1', 'RG 1800/25611', '2004/25611 sayılı Kanun', 'Karar Sayısı: 2004/25611',
    '30473 2. Mük', '30473 Mük.', 'RG 09.07.2018/30473 Mük', 'RG 2018/30473 2. Mük', 'RG 2018/30473 M9', 'RG 1927/588 Mükerrer',
    'RG 09.11.1982/17863 Mükerrer', 'RG 09.11.1982/17863 2. Mükerrer Pazartesi', '09.11.82/17863 M3', 'RG 12.10.2004/25.611 M2',
    # issue #43: Roma rakamıyla ay, yıl önce noktalı ya da eğik çizgili tarih
    '8.xii.2001', '8.Xii.2001', '8 XII 2001 Cumartesi', '8 XII 2001 Pazartesi 24607', '8.XII.1337', '28.II.1337', '31.II.2001', '8.XIII.2001',
    '8.IIII.2001', '8.XII 2001', '8.XII-2001', '8XII2001', '123.XII.2001', '8.XII.20011', 'RG 08.XII.2001/24607 M1', 'RG 8.XII.2001/24.607',
    '09.XI.82 M1', '15.VII.21', '15.VII.21/31542', '15.VII.21/123', '1.I.21/1', 'RG 9.XI.1982 / 17863 / M1', '12.X.2004 Salı', 'XII 2001',
    'Aralık XII 2001', 'V. 5 2001', 'MCMXCIX', 'Kabul Tarihi: 22.XI.2001 RG 8.XII.2001/24607', 'Karar Sayısı: 12.XI.2004',
    '22.XI.2001 tarihli ve 4721 sayılı Kanun RG 8.XII.2001/24607', '2001.11.22/24607', '2001.11.22 Perşembe', '2001.13.22', '2001.02.30',
    '2001.1.5', '1337.12.08', '2001.11.223', '12.10.2004/11/22', 'RG 07.02.1921/1/2', '1921/1/2', 'RG 2004/12/25611', '2004/12/3 M1',
    'x2001.11.22', '2001.11.22.05', '22.11.2001 2001/11/22', '3 X 28', '2 x 50', '8 XII 01', '8 XII 20011', '8.XII.01', '3 X 28 ve 8 XII 2001',
]
# Metin denetimi (ayikla, denetle) için ek girdiler: Unicode boşluklar, satır sonları, İ/ı, ekler, ayrık yazılmış işaretler,
# astral karakterler (JavaScript yerleri UTF-16 birimiyle sayar: onlarda yalnızca alıntılar karşılaştırılır).
EK_METINLER = [
    '', '   ', 'RG', 'Resmî Gazete', 'RG 09.11.1982 / 17863', 'RG\n09.11.1982\n/\n17863',
    "9 KASIM 1982 TARİHLİ VE 17863 SAYILI RESMÎ GAZETE'NİN", 'resmı gazete 09.11.1982/17863', 'Resmî Gazete 09.11.1982/17863',
    'RG’de 09.11.1982/17863', "R.G.'de: 9.11.1982, Sayı: 17863", '1982-11-09 tarihli ve 17863 sayılı RG',
    '09.11.1982 tarihli ve 17863 sayılı ve 13.10.1994 tarihli ve 22079 sayılı Resmî Gazete', 'RG 09.11.1982/17863/M1',
    'RG 09.11.1982 17863 3 üncü Mükerrer', 'RG 09.11.1982/17863 sayısında yayımlanan', 'RG 12.10.2004/25611 2. Mükerrer', 'RG 09.07.2018/30473 (3’üncü Mükerrer)', 'ﬁ RG 09.11.1982/17863', 'Rg 31.02.2001/123',
    'RG 5/3/1990/20452', 'RG 01.01.0999/5', 'Ǆ İı RG 07.02.1921/1', 'RG 09.11.1982 - 17863 sayılı Kanun', 'RG 12.10.2004\n2. madde',
    'Resmî Gazete Tarih ve Sayısı: 12.10.2004 - 25611', 'RG 9 Kasım 1982, 17863', 'RG 9 Kas 1982 17863', 'RG 112.10.2004/25611',
    '12.10.2004 tarihli ve 25611 sayılı T.C. Resmî Gazete', '12.10.2004 tarihinde 25611 sayılı Resmî Gazete', 'RG 2004-10-12/25611 M9',
    '😀 RG 09.11.1982/17863 😀 ve 12/10/2004 tarihli ve 25611 sayılı Resmî Gazete', '𝐑𝐆 09.11.1982/17863',
    # issue #18: «RG: tarih, S. sayı», «T:», ibare önce gelen düzyazı, ayraç içinde tarih-sayı, «Mük.»
    'RG:\n12.10.2004,\nS.\n25611', 'RG\u00a0T.\u00a012.10.2004\u00a0S.\u00a025611', 'Resmî\u00a0Gazete\u00a0(12.10.2004,\u00a025611)',
    "RESMİ GAZETE'NİN 12.10.2004 TARİHLİ VE 25611 SAYILI NÜSHASINDA", 'resmı gazete 12.10.2004 tarih ve 25611 sayı',
    "Resmî Gazete'nin\n1 Temmuz 2012 tarihli\nve 28340 sayılı\nnüshasında", "Resmî Gazete'de 12.10.2004 tarihli ve 25611 sayı'da yayımlanan",
    'RG 12.10.2004, s. 25611', 'RG 12.10.2004 / ş. 25611', 'RG 12.10.2004, İ. 25611', 'RG T. 12.10.2004 S. 25611 madde 3',
    "Resmî Gazete'de 12.10.2004 tarihli ve 5237 sayılı Sayıştay Kanunu", "Resmî Gazete'de 12.10.2004 tarihinde 5237 sayılı Kanun ile",
    "Resmî Gazete'de 12.10.2004 tarihli ve 5237 sayılı, ", 'Resmî Gazete (12.10.2004 / 25611 sayılı Kanun)',
    'Resmî Gazete 12.10.2004 tarihli ve 25611 sayılı Mükerrer Resmî Gazete', "Resmî Gazete'nin 12.10.2004 tarihli ve 25611 sayılı Resmî Gazete'de",
    'RG 01.05.1927/588 Mük.', 'RG 09.07.2018/30473 2. Mük', 'RG 12.10.2004/25611 Mükellef', 'ﬁ RG: 12.10.2004, S. 25611',
    'Resmi Gazete (12.10.2004, 25611) ve (RG: 09.11.1982, S. 17863) ile Resmî Gazete\'de 26/9/2004 tarihli ve 5237 sayılı Kanun.',
    # issue #21: ayraç açan atıf kapanış ayracını da alır; atıftan önce açılan ayraç alınmaz
    'Resmî Gazete (12.10.2004, 25611 (Mükerrer))', 'Resmî Gazete ( 12.10.2004 , 25611 \n)', 'RG (12.10.2004, 25611 M1) )',
    'RG (12.10.2004/25611', 'RG 12.10.2004/25611)', 'Resmî Gazete (( 12.10.2004, 25611))', '😀 Resmî Gazete (12.10.2004, 25611)',
    # issue #29: iki haneli yıllar
    'RG 12-10-04-25611', 'Resmî Gazete (12.10.04, 25611)', "Resmî Gazete'nin 12.10.04 tarihli ve 25611 sayılı nüshasında", 'RG 15.07.21/31542',
    'RG 01.01.21/1', 'RG 31.02.82/1', 'RG 12.10.04, s. 3', '12.10.04 tarihli ve 25611 sayılı', 'RG 15.07.21/99999', 'RG 15.07.21/123 M1',
    'RG 01.05.27/588 M1', 'RG 9.11.82 - 17863 sayılı Kanun', '12/10/04 tarihli ve 25611 (Mükerrer) sayılı Resmî Gazete', 'RG 12.10.004/25611',
    'RG T: 12.10.04 S: 25611', '(RG: 12.10.04, S. 25611)',
    # issue #33: binlik ayırıcılı sayı numaraları
    'RG 12.10.2004/25.611 M1', 'RG 12.10.2004 / 25 611', 'RG 12.10.2004/25  611', 'RG 12.10.2004/25.6111', 'RG 12.10.2004/25.611.0',
    'RG 12.10.2004/25.611 000', 'RG 12.10.2004 25 611 2. Mükerrer', 'RG: 12.10.2004, 25.611 sayılı Kanun', 'RG 15.07.21/31.542',
    "Resmî Gazete'nin 12.10.2004 tarihli ve 25.611 sayılı nüshasında", '12/10/2004 tarihli ve 25.611 (Mükerrer) sayılı Resmî Gazete',
    'RG 12.10.2004/25\u202f611', 'RG T: 12.10.2004 S: 25.611', 'RG 12.10.2004/99.999', 'RG 01/05/27 588 M1', 'RG 01-05-27 588 M1', 'RG 09.11.82/17.863',
    'RG 19.09.1923/25\n611 kişi', 'RG 19.09.1923/25\t611', 'RG 19.09.1923/25\r\n611', 'RG 12.10.2004/25\u2009611', 'RG\t12.10.2004\t25611',
    'Resmî Gazete\n\n12.10.2004\n25611', 'RG 12.10.2004/25\u00a0\u00a0611',
    # #34 incelemesi
    'RG 19.09.1923/25 102. sayfa', 'RG: 19.09.1923, 25 611 sayılı Kanun', 'RG: 19.09.1923, 25.611 sayılı Kanun',
    'RG 12.10.2004/25.611 sayılı Kanun', 'RG 01/05/ 27 588 sayılı Kanun', 'RG 12.10.2004/25\x01611', 'RG 12.10.2004/25\x02611',
    # issue #35: noktalı ibare, gün adı, sayı önce
    'RG. 12.10.2004, S. 25611', 'RG.: 12.10.2004/25611', 'Rg.\n12.10.2004\n25611', 'RG. Tarih: 12.10.2004 Sayı: 25611', 'Bu sayılı RG.',
    '12.10.2004 gün ve 25611 sayılı Resmî Gazete', "Resmî Gazete'nin 12 Ekim 2004 Salı günlü ve 25611 sayılı nüshasında",
    'RG. 12 Ekim 2004 PAZARTESİ tarihli ve 25611 sayılı', '12.10.2004, Salı, tarihli ve 25611 (Mükerrer) sayılı Resmî Gazete',
    '12.10.04 Pazartesi tarihli ve 25611 sayılı RG', '1 Mayıs 1927 Cuma tarihli ve 588 sayılı Mükerrer Resmî Gazete',
    'RG 30473 M2 / 09.07.2018', 'RG 30473 (2. Mükerrer), 09.07.2018', 'Resmî Gazete Sayısı: 30473 Tarihi: 09.07.2018 2. Mükerrer',
    'RG 25611/12.10.2004 M1', 'RG 25.611/12.10.04', 'RG 25 611/12.10.2004', 'RG No: 76, 11.10.1340', 'RG 76, 11.10.1340', 'RG 3, 12.10.2004',
    'RG. 2004 yılında, 12.10.2004', 'RG 2004/25611', 'RG 25611 12.10.2004', 'RG 25611 T. 12.10.2004', 'RG 25611, 26.9.2004 tarihli ve 5237 sayılı Kanun',
    '30473 (2. Mükerrer) sayılı ve 09.07.2018 tarihli Resmî Gazete', '25611 sayılı ve 12 Ekim 2004 Salı günlü RG', '25.611 sayılı ve 12.10.04 tarihli RG',
    '5237 sayılı ve 26.9.2004 tarihli Kanun', '(RG 25611/12.10.2004)', 'Resmî Gazete (25611 / 12.10.2004 (Mükerrer))', '😀 RG 25611/12.10.2004',
    # #35 incelemesi: numara başka bir numaranın parçası, tarihten sonra tarih sözü, uzun boşluk dizileri
    '2004/7831 sayılı ve 12.10.2004 tarihli Resmî Gazete', 'Esas: 2004-7831 sayılı ve 12.10.2004 tarihli RG', 'No.7831 sayılı ve 12.10.2004 tarihli RG',
    'RG 25611, 26.9.2004 gün ve 5237 sayılı Kanun', 'RG 25611, 26.9.2004 Pazar, tarihli ve 5237 sayılı Kanun', 'RG 25611 / 12.10.2004 günü yayımlandı',
    'RG 25611 / 12.10.2004 Salı', 'RG Sayı . : 25611 Tarih . : 12.10.2004', 'RG' + ' ' * 300 + '12.10.2004' + ' ' * 300 + 'x',
    '25611 sayılı' + ' ' * 300 + 've' + ' ' * 300 + '12.10.2004' + ' ' * 300 + 'x', 'RG ' + '25611,' + ' ' * 300 + '12.10.2004' + ' ' * 300 + 'tarihx',
    # issue #37: yıl/sayı atfı
    'RG (2004/25611)', 'RG: 2004/25611, M2', 'R.G. 25.611/2004', 'RG 2004/25611 sayılı Kanun', 'RG 2004/25611-12', 'RG 25611/2004-10-12',
    '2004/25611 sayılı RG (Mükerrer)', 'RG 2004/12 madde 3', 'RG 2004/12', 'RG 2004/25611 (2. Mükerrer)', 'Resmî Gazete 2004/25.611',
    "RG'de 2004/25611", 'x.2004/25611 sayılı Resmî Gazete', 'RG 2004 / 25611 Mük.', 'RG 2004/25611 numaralı', 'RG 1921/1 ve RG 1920/1',
    'RG' + ' ' * 300 + '2004/' + ' ' * 300 + 'x', '2004/' + ' ' * 300 + '25611 sayılı' + ' ' * 300 + 'x',
    # issue #43: Roma rakamıyla ay, yıl önce tarih
    'RG\n8.XII.2001,\nS.\n24607', 'RG 8\u00a0XII\u00a02001 / 24607', "Resmî Gazete'nin 8 XII 2001 tarihli ve 24607 sayılı nüshasında",
    '24607 sayılı ve 8.XII.2001 tarihli Resmî Gazete', 'RG 24607 / 8.XII.2001', 'RG 8.XII.2001 (24607 (Mükerrer))', 'RG 09.XI.82/17863 M1',
    'RG 15.VII.21/123', 'RG 15.VII.21', 'RG 8.XII.1337', 'RG 31.II.2001', 'RG 2001.11.22', 'RG 2001/11/22 tarihli Yönetmelik', '2001.11.22 tarihli Resmî Gazete',
    'RG 2004/12/25611', 'RG 2004/12/3', 'RG 12.10.2004/11/22', 'Kabul Tarihi: 22.XI.2001', 'RG 8.XII.2001 tarihli ve 4721 sayılı Kanun',
    'Cilt XI, s. 22 (RG 8.XII.2001/24607)', 'RG C. XI 2001', 'RG 5/I/2001', 'RG 5 I 2001 tarihinde', 'RG 3 X 28', 'RG 3 X 28/17863', 'RG 8 XII 01/24607',
    'RG' + ' ' * 300 + '8' + ' ' * 300 + 'xii' + ' ' * 300 + '2001' + ' ' * 300 + 'x', 'RG 8 ' + ' ' * 600 + 'XII 2001',
]
# issue #27: denetim_csv()/denetimCsv() için elle kurulmuş denetim sonuçları. ayikla() bunları üretemez (alıntı hep bir tarih ya da
# ibareyle başlar; «"», satır sonu ya da formül işareti taşımaz); tırnaklama ve formül koruması yine de iki dilde aynı sınanır.
CSV_KOK = 'https://ornek.org/gg'
CSV_ELLE = [
    {'metin': '=HYPERLINK("http://kotu")', 'atif': '+1', 'sonuc': 'uyusur', 'kopya': '-2', 'kart': {'href': '@sayi'}},
    {'metin': '  a,\tb "c"\r\nd  ', 'atif': '\tx', 'sonuc': 'uyusmaz', 'kopya': None, 'kart': {'href': '/sayi/1/#m1'}},
    {'metin': 'düz', 'atif': '\ry', 'sonuc': 'cozulemedi', 'kopya': 'a"b', 'kart': {'href': None}},
    {'metin': "'zaten", 'atif': 'x=1', 'sonuc': 'uyusur', 'kopya': 'k\nl', 'kart': {'href': 'https://www.mevzuat.gov.tr/'}},
]
CSV_ELLE_BEKLENEN = ('sira,alinti,atif,sonuc,atif_onerisi,baglanti\n'
                     '1,"\'=HYPERLINK(""http://kotu"")",\'+1,uyuşuyor,\'-2,\'@sayi\n'
                     '2,"a, b ""c"" d",\'\tx,uyuşmuyor,,https://ornek.org/gg/sayi/1/#m1\n'
                     '3,düz,"\'\ry",çözülemedi,"a""b",\n'
                     '4,\'zaten,x=1,uyuşuyor,"k\nl",https://www.mevzuat.gov.tr/\n')
KATLA_EK = ['İstanbul', 'ÂÎÛ âîû', 'Ǆ', 'ﬁ', 'a҃b', 'x   y', '﻿abc﻿', 'Ö', "Ankara’da 'nin"]


def js_kartlari(h):
    """bul.js kartının HTML'inden sınıf, «alt» işareti, paragraf metinleri (iç etiketler, ör. aria-hidden simge span'i,
    atılır; metni kalır) ve düğmeler (etiket, bağlantı)."""
    m = re.match(r'<div class="yanit (alt )?([^"]*)"[^>]*>', h)
    return {'alt': bool(m[1]), 'sinif': m[2].strip(),
            'satirlar': [html.unescape(re.sub(r'<[^>]+>', '', x)) for x in re.findall(r'<p[^>]*>(.*?)</p>', h)],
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
        with open(os.path.join(SINAMA, 'metin_ornekleri.json'), encoding='utf-8') as f:
            cls.metinler = json.load(f)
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
                # icermez: kartların metninde de bağlantılarında da geçmemeli
                tum = '\n'.join([metin] + [u for y in ys for _, u in y['baglantilar']])
                for parca in o.get('icermez', []):
                    self.assertNotIn(parca, tum)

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
        self.assertEqual(tur('7034 sayılı Kanun'), ['yardim'])
        self.assertEqual(tur('kanun 5237'), ['sayi', 'yardim'])   # «sayılı» ile bağlanmamış numara Resmî Gazete sayısı olarak kalır
        self.assertEqual(tur('zzz'), ['yardim'])
        self.assertEqual(self.R.yanitlar('RG 09.11.1982/17864')[0]['notlar'], ['Tek hane farklı: yazım hatası olabilir.'])
        self.assertEqual(self.R.yanitlar('9 Kasım 1982 Pazartesi')[0]['notlar'],
                         ['Yazdığınız gün adı (Pazartesi) bu tarihle uyuşmuyor.'])
        self.assertEqual(self.R.yanitlar('28 Şubat 1337')[0]['notlar'], ['Rumi 1337 yılı miladi 1921 olarak okundu.'])
        self.assertEqual(self.R.yanitlar('kanun 5237')[-1]['href'], 'https://www.mevzuat.gov.tr/')
        self.assertEqual(self.R.yanitlar('   '), [])
        y = self.R.yanitlar('RG 01.01.0999/5')[0]   # 0100–0999 yılları: noktalı biçimde dört hane (JavaScript ile aynı)
        self.assertEqual((y['sinif'], y['satirlar'][-1]), ('uyusmaz', '01.01.0999 listenin kapsamı dışında.'))

    def test_cozumle(self):
        self.assertEqual(self.R.cozumle('RG 09.11.1982/17863 Salı'),
                         {'ham': 'RG 09.11.1982/17863 Salı', 'tarih': '1982-11-09', 'gun': 1, 'n': 17863})
        self.assertEqual(self.R.cozumle('5/3/1990'), {'ham': '5/3/1990', 'tarih': '1990-03-05', 'alt': '1990-05-03'})
        self.assertEqual(self.R.cozumle('Kasım 1338'), {'ham': 'Kasım 1338', 'ay': [1922, 11]})
        self.assertEqual(self.R.cozumle('01.01.0099'), {'ham': '01.01.0099', 'gecersiz': True})
        self.assertEqual(self.R.cozumle('01.01.0999/5'), {'ham': '01.01.0999/5', 'tarih': '0999-01-01', 'n': 5})
        self.assertEqual(self.R.cozumle('17863 mükerrer'), {'ham': '17863 mükerrer', 'k': 1, 'kSirasiz': True, 'n': 17863})

    def test_iki_haneli_yil(self):
        # issue #29: «gg.aa.yy» tarihi listenin kapsamındaki okumalara açılır; gün ya da ay sayı numarası sayılmaz
        c = self.R.cozumle
        self.assertEqual(c('RG 09.11.82/17863'), {'ham': 'RG 09.11.82/17863', 'kisa': '82', 'tarih': '1982-11-09', 'n': 17863})
        self.assertEqual(c('12.10.04'), {'ham': '12.10.04', 'kisa': '04', 'tarih': '2004-10-12'})
        self.assertEqual(c('15.07.21'), {'ham': '15.07.21', 'kisa': '21', 'tarih': '2021-07-15', 'adaylar': ['2021-07-15', '1921-07-15']})
        self.assertEqual(c('RG 15.07.21/31542')['tarih'], '2021-07-15')
        s = c('RG 15.07.21/123')   # ikisi de uyuşmuyor: 123'ün tarihine (1925) yakın olan
        self.assertEqual((s['tarih'], s.get('denendi')), ('1921-07-15', True))
        self.assertEqual(c('15.07.21/99999')['tarih'], '2021-07-15')   # numara listede yok: en geç okuma
        self.assertEqual(c('5/3/90'), {'ham': '5/3/90', 'kisa': '90', 'tarih': '1990-03-05', 'alt': '1990-05-03'})
        self.assertEqual(c('31.02.82'), {'ham': '31.02.82', 'kisa': '82', 'gecersiz': True})
        # iki haneli yıl dışındaki biçimler değişmez
        for q, n in (('30473/3', 30473), ('17863', 17863), ('RG 5237', 5237), ('588 M1', 588), ('17863/1/12', 17863)):
            with self.subTest(q=q):
                self.assertNotIn('kisa', c(q))
                self.assertEqual(c(q)['n'], n)
        self.assertEqual(c('11.1982'), {'ham': '11.1982', 'ay': [1982, 11]})
        # kartlar
        y = self.R.yanitlar('RG 09.11.82/17863')
        self.assertEqual((len(y), y[0]['sinif'], y[0]['href'], y[0]['notlar']), (1, 'uyusur', '/sayi/17863/', ['82 yılı 1982 olarak okundu.']))
        y = self.R.yanitlar('15.07.21')
        self.assertEqual([(x['tur'], x['tarih']) for x in y], [('tarih', '2021-07-15'), ('tarih', '1921-07-15')])
        self.assertEqual(y[1]['notlar'], ['21 yılı 1921 olarak okundu; 2021 olarak da okunabilir.'])
        y = self.R.yanitlar('RG 15.07.21/123')[0]
        self.assertEqual((y['sinif'], y['atif_tarihi']), ('uyusmaz', '1921-07-15'))
        self.assertIn('21 yılı 1921 ve 2021 olarak denendi; ikisi de 123 sayısıyla uyuşmuyor. '
                      'Sayının kendi tarihine yakın olan 1921 okumasıyla karşılaştırıldı.', y['notlar'])
        # metin: atıf, çözülen dört haneli yılla yazılır; iki okuma da uyuşmuyorsa yazıldığı gibi kalır
        self.assertEqual([x['atif'] for x in self.R.ayikla('RG 09.11.82/17863 ve RG 15.07.21/123, RG 15.07.21/31542 M1')],
                         ['09.11.1982/17863', '15.07.21/123', '15.07.2021/31542 M1'])
        self.assertEqual(self.R.ayikla('12.10.04 tarihli ve 25611 sayılı'), [])   # Resmî Gazete ibaresi yok

    def test_mevzuat_numarasi(self):
        # issue #23: «sayılı» + kanun/karar sözüyle etiketlenen numara (ve ona ait tarih) Resmî Gazete'nin sayısı ya da tarihi değildir
        c = self.R.cozumle
        self.assertEqual(c('5237 sayılı Kanun'), {'ham': '5237 sayılı Kanun', 'mevzuat': True, 'mevzuatNo': '5237'})
        self.assertEqual(c('26/9/2004 tarihli ve 5237 sayılı Türk Ceza Kanunu'),
                         {'ham': '26/9/2004 tarihli ve 5237 sayılı Türk Ceza Kanunu', 'mevzuat': True, 'mevzuatNo': '5237'})
        self.assertEqual(c('5237 sayılı Kanun, RG 12.10.2004/25611'),
                         {'ham': '5237 sayılı Kanun, RG 12.10.2004/25611', 'mevzuat': True, 'mevzuatNo': '5237', 'tarih': '2004-10-12', 'n': 25611})
        for q, no in (('1200 sayılı TBMM Kararı', '1200'), ('375 sayılı Kanun Hükmünde Kararname', '375'), ('1 sayılı Cumhurbaşkanlığı Kararnamesi', '1'),
                      ('703 sayılı KHK', '703'), ('2 sayılı CBK', '2'), ('2004/7 sayılı Genelge', '2004/7'), ('5 sayılı Tebliğ', '5'),
                      ('2012 / 3305 sayılı Bakanlar Kurulu Kararı', '2012/3305'), ('7 sayılı Yönetmeliği', '7'),
                      ('1 Ekim 2004 tarihli ve 5237 sayılı Kanunla', '5237'), ('5237 SAYILI TÜRK CEZA KANUNU', '5237')):
            with self.subTest(q=q):
                s = c(q)
                self.assertEqual(s.get('mevzuatNo'), no)
                self.assertNotIn('tarih', s)
                self.assertEqual([y['tur'] for y in self.R.yanitlar(q)], ['yardim'])
        # Resmî Gazete'nin numarası olarak kalanlar: kanun sözü yok, «sayılı»dan sonra Resmî Gazete gelir ya da numara «sayılı» ile bağlı değil
        for q in ('5237', 'RG 5237', '5237 sayılı', '5237 sayılı Resmî Gazete', "5237 sayılı Resmî Gazete'de yayımlanan Kanun",
                  '5237 sayılı Mükerrer Resmî Gazete', 'Kanun 5237', '5237 sayılı 2. Mükerrer'):
            with self.subTest(q=q):
                s = c(q)
                self.assertNotIn('mevzuatNo', s)
                self.assertEqual(s['n'], 5237)
        # tarihin yılı ya da «RG tarih/sayı» numarası mevzuat numarasının parçası sayılmaz
        y = self.R.yanitlar('RG 12.10.2004/25611 sayılı Kanun')
        self.assertEqual([(x['tur'], x['sinif'], x['href']) for x in y],
                         [('eslesme', 'uyusur', '/sayi/25611/'), ('yardim', '', 'https://www.mevzuat.gov.tr/')])
        self.assertEqual(c('2012/3305 sayılı BKK ile 7034 sayılı Kanun'),
                         {'ham': '2012/3305 sayılı BKK ile 7034 sayılı Kanun', 'mevzuat': True, 'mevzuatNo': '2012/3305'})
        y = self.R.yanitlar('5237 sayılı Kanun')[0]
        self.assertEqual((y['tur'], y['href'], y['satirlar'][0]),
                         ('yardim', 'https://www.mevzuat.gov.tr/', '5237 bir kanun ya da karar numarası gibi görünüyor, Resmî Gazete sayısı değil.'))
        y = self.R.yanitlar("26.09.2004 tarihli ve 5237 sayılı Türk Ceza Kanunu 12.10.2004 tarihli ve 25611 sayılı Resmî Gazete'de yayımlandı")
        self.assertEqual([(x['tur'], x['sinif'], x['href']) for x in y],
                         [('eslesme', 'uyusur', '/sayi/25611/'), ('yardim', '', 'https://www.mevzuat.gov.tr/')])

    def test_mevzuat_kunyesi(self):
        # issue #31: mevzuat.gov.tr künyesi. Etiketi önce gelen kanun/karar numarası, kabul tarihi, Düstur tertip/cilt numaraları
        # Resmî Gazete'nin değildir; «Yayımlandığı R.Gazete : Tarih : … Sayı : …» satırı atıftır
        c = self.R.cozumle
        kunye = ('Kanun Numarası : 5237 Kabul Tarihi : 26/9/2004 Yayımlandığı R.Gazete : Tarih : 12/10/2004 Sayı : 25611 '
                 'Yayımlandığı Düstur : Tertip : 5 Cilt : 43')
        # arama kutusu (input type=search) yapıştırılan satır sonlarını siler: «5237Kabul», «5Cilt»
        yapisik = kunye.replace(' Kabul', 'Kabul').replace(' Yayımlandığı', 'Yayımlandığı').replace(' Cilt', 'Cilt')
        for q in (kunye, yapisik):
            with self.subTest(q=q):
                s = c(q)
                self.assertEqual((s.get('mevzuatNo'), s.get('tarih'), s.get('n')), ('5237', '2004-10-12', 25611))
                y = self.R.yanitlar(q)
                self.assertEqual((y[0]['tur'], y[0]['sinif'], y[0]['href'], y[-1]['tur']), ('eslesme', 'uyusur', '/sayi/25611/', 'yardim'))
                self.assertNotIn('/sayi/5237/', [x['href'] for x in y])
        for q, no, n in (('Kanun Numarası : 7334 Kabul Tarihi : 20/7/2021 Yayımlandığı R.Gazete : Tarih : 28/7/2021 Sayı : 31551', '7334', 31551),
                         ('Cumhurbaşkanlığı Kararnamesi Numarası: 1 Yayımlandığı R.Gazete : Tarih : 10/7/2018 Sayı : 30474', '1', 30474)):
            with self.subTest(q=q):
                s = c(q)
                self.assertEqual((s.get('mevzuatNo'), s.get('n')), (no, n))
                self.assertEqual(self.R.yanitlar(q)[0]['sinif'], 'uyusur')
        for q, no in (('Kanun Numarası : 5237', '5237'), ('Kanun No: 5237', '5237'), ('KHK No: 375', '375'), ('Karar Sayısı : 2004/7', '2004/7'),
                      ('Kanun No.: 5237', '5237'), ('Yönetmelik No 12', '12'), ('Tebliğ Sayısı: 2019/3', '2019/3'),
                      ('Kanun Numarası : 5237 Kabul Tarihi : 26/9/2004', '5237')):
            with self.subTest(q=q):
                s = c(q)
                self.assertEqual(s.get('mevzuatNo'), no)
                self.assertNotIn('n', s)
                self.assertNotIn('tarih', s)
                self.assertEqual([y['tur'] for y in self.R.yanitlar(q)], ['yardim'])
        # etiket bir kanun ya da karar adı değilse numara Resmî Gazete'nindir; tarih biçimindeki «numara» alınmaz
        for q in ('Resmî Gazete Sayısı: 25611', 'Sayı : 25611', 'Sayı No: 25611', 'R.Gazete 12.10.2004/25611'):
            with self.subTest(q=q):
                s = c(q)
                self.assertNotIn('mevzuatNo', s)
                self.assertEqual(s['n'], 25611)
        self.assertEqual(c('Karar Sayısı: 12.10.2004').get('tarih'), '2004-10-12')
        self.assertEqual(c('Karar Sayısı: 7 Ekim 2004').get('tarih'), '2004-10-07')
        self.assertNotIn('mevzuatNo', c('Karar Sayısı: 7 Ekim 2004'))
        self.assertEqual(c('Yayımlandığı Düstur : Tertip : 5 Cilt : 43'), {'ham': 'Yayımlandığı Düstur : Tertip : 5 Cilt : 43', 'mevzuat': True})
        self.assertEqual(c('Kabul Tarihi : 26/9/2004'), {'ham': 'Kabul Tarihi : 26/9/2004', 'mevzuat': True})
        # metin: yalnızca Resmî Gazete satırı atıftır
        cok_satir = kunye.replace(' Kabul', '\nKabul').replace(' Yayımlandığı', '\nYayımlandığı')
        for metin in (kunye, cok_satir):
            with self.subTest(metin=metin):
                self.assertEqual([(a['atif'], a['metin']) for a in self.R.ayikla(metin)],
                                 [('12.10.2004/25611', 'R.Gazete : Tarih : 12/10/2004 Sayı : 25611')])
        # arka arkaya yapıştırılan iki künye: sonra gelen «Kanun Numarası» önceki atfı düşürmez
        self.assertEqual([a['atif'] for a in self.R.ayikla(cok_satir.replace('5237', '7334') + '\n' + cok_satir)],
                         ['12.10.2004/25611', '12.10.2004/25611'])
        self.assertEqual([a['atif'] for a in self.R.ayikla('RG 12.10.2004/25611 Kanun Numarası : 5237')], ['12.10.2004/25611'])
        self.assertEqual(self.R.ayikla('(RG: 12.10.2004, 5237 sayılı Kanun) RG 12.10.2004 5237 Kanun'), [])
        self.assertEqual([a['atif'] for a in self.R.ayikla("R. Gazete'de 9/7/2018 Sayı : 30473 (3. Mükerrer), R.Gazetenin 12.10.2004/25611")],
                         ['09.07.2018/30473 M3', '12.10.2004/25611'])

    def test_binlik_ayirici(self):
        # issue #33: «25.611» tek numaradır (1–2 hane, tek «.», tam üç hane); tarihin ya da daha uzun bir sayının parçası
        # birleştirilmez. Boşluk ayırıcı değildir (#34 incelemesi: «RG 19.09.1923/25 102. sayfa» 25102 okunmamalı)
        c = self.R.cozumle
        self.assertEqual(c('RG 12.10.2004/25.611'), {'ham': 'RG 12.10.2004/25.611', 'tarih': '2004-10-12', 'n': 25611, 'grup': '25.611'})
        for q in ('25.611', 'RG 25.611', 'S. 25.611', 's.25.611', '12.10.2004 tarihli ve 25.611 sayılı Resmî Gazete',
                  '12/10/2004 tarih ve 25.611 sayılı RG'):
            with self.subTest(q=q):
                self.assertEqual(c(q)['n'], 25611)
                self.assertEqual(c(q)['grup'], '25.611')
        # boşlukla ayrılmış sayılar birleşmez: bugünkü yanıt kalır
        for q in ('25 611', '25\u00a0611', '25\u202f611', '25 611 sayılı Resmî Gazete'):
            with self.subTest(q=q):
                self.assertEqual((c(q)['n'], c(q)['fazla'], 'grup' in c(q)), (25, [611], False))
        for q, n in (('RG 19.09.1923/25 102. sayfa', 25), ('RG 12.10.2004 25 611', 25)):
            with self.subTest(q=q):
                self.assertEqual((c(q)['n'], 'grup' in c(q)), (n, False))
        self.assertEqual(self.R.yanitlar('RG 19.09.1923/25 102. sayfa')[0]['sinif'], 'uyusur')
        self.assertEqual(c('RG 01/05/ 27 588 sayılı Kanun'), c('RG 01/05/27 588 sayılı Kanun') | {'ham': 'RG 01/05/ 27 588 sayılı Kanun'})
        # binlik grubunun ikinci yarısı kanun numarası sayılmaz: düz yazılmış numarayla aynı yanıt
        s = c('RG 12.10.2004/25.611 sayılı Kanun')
        self.assertEqual((s['tarih'], s['n'], s['grup'], 'mevzuatNo' in s), ('2004-10-12', 25611, '25.611', False))
        self.assertEqual([y['href'] for y in self.R.yanitlar('RG 12.10.2004/25.611 sayılı Kanun')],
                         [y['href'] for y in self.R.yanitlar('RG 12.10.2004/25611 sayılı Kanun')])
        # sorguda zaten bulunan denetim karakterleri (U+0001, U+0002) işaret sanılmaz
        for q in ('25\x01611', '25\x02611'):
            with self.subTest(q=q):
                self.assertEqual((c(q)['n'], 'grup' in c(q)), (25, False))
        self.assertEqual(c('5\x01237 sayılı Kanun')['mevzuatNo'], '237')
        self.assertEqual(c('RG 12.10.2004/25\x01611')['n'], 25)
        self.assertEqual(c('25.611 M1'), {'ham': '25.611 M1', 'k': 1, 'n': 25611, 'grup': '25.611'})
        self.assertEqual(c('25.611/1'), {'ham': '25.611/1', 'k': 1, 'n': 25611, 'grup': '25.611'})
        self.assertEqual(c('5.237 sayılı Kanun'), {'ham': '5.237 sayılı Kanun', 'mevzuat': True, 'mevzuatNo': '5237'})
        self.assertEqual(c('Kanun No: 5.237'), {'ham': 'Kanun No: 5.237', 'mevzuat': True, 'mevzuatNo': '5237'})
        # etiketli kanun numarasının ilk grubu tek başına alınmaz; «yıl/numara» biçimli karar numarası gruplu da yazılsa ayrılır:
        # düz yazılmış numarayla aynı okuma (#34 incelemesi)
        s = c('Kanun Numarası : 5.237 - 12.10.2004 tarihli RG')
        self.assertEqual((s['tarih'], s['n'], 'mevzuatNo' in s), ('2004-10-12', 5237, False))
        self.assertEqual(self.R.yanitlar('Kanun Numarası : 5.237 - 12.10.2004 tarihli RG')[0]['href'],
                         self.R.yanitlar('Kanun Numarası: 5237 - 12.10.2004 tarihli RG')[0]['href'])
        for q, no in (('Kanun No: 5.237/1', '5237/1'), ('Karar Sayısı: 1.234/1', '1234/1'), ('Karar Sayısı: 2.004/7', '2004/7'),
                      ('5.237/1 sayılı Kanun', '5237/1'), ('2.004/7 sayılı Genelge', '2004/7')):
            with self.subTest(q=q):
                s = c(q)
                self.assertEqual((s.get('mevzuatNo'), s.get('n')), (no, None))
                self.assertEqual(s.get('mevzuatNo'), c(q.replace('.', '', 1)).get('mevzuatNo'))
        # 0 ile başlayan grup binlik grubu değildir
        for q, n in (('01.234', 1), ('0.611', 611), ('00.611', 611)):
            with self.subTest(q=q):
                self.assertEqual((c(q)['n'], 'grup' in c(q)), (n, False))
        # birleştirilmeyenler: bugünkü yanıt kalır
        for q, n in (('12.10', 12), ('123.456', 123), ('25.611.000', 25), ('25 611 000', 25), ('12 345 678', 12), ('1.12.345', 1),
                     ('25.6111', 25), ('RG 09.11.82/17863', 17863), ('588/1', 588), ('30473 M2', 30473), ('25,611', 25)):
            with self.subTest(q=q):
                s = c(q)
                self.assertNotIn('grup', s)
                self.assertEqual(s.get('n'), n)
        self.assertEqual(c('12.10.2004'), {'ham': '12.10.2004', 'tarih': '2004-10-12'})
        self.assertEqual(c('1.2345'), {'ham': '1.2345', 'ay': [2345, 1]})
        self.assertEqual(c('RG 1.1.21/1')['n'], 1)
        # tarihin son parçası (iki haneli yıl, ISO günü) arkasındaki numarayla birleştirilmez
        for q, t, n in (('RG 01/05/27 588 M1', '1927-05-01', 588), ('RG 01-05-27 588 M1', '1927-05-01', 588), ('1.5.27 588', '1927-05-01', 588),
                        ('2004-10-12 345', '2004-10-12', 345), ('12.10.2004 tarihli ve 01/05/27 588', '2004-10-12', 1)):
            with self.subTest(q=q):
                s = c(q)
                self.assertNotIn('grup', s)
                self.assertEqual((s['tarih'], s['n']), (t, n))
        # tarih önce ayrılır, sonra kalan kısımdaki numara birleşir: birleşen numara tarih oluşturmaz
        for q, t, n in (('RG 12.10.2004/25.611', '2004-10-12', 25611), ('RG 12/10/2004/25.611', '2004-10-12', 25611),
                        ('RG 09.11.82/17.863', '1982-11-09', 17863), ('09 . 11 . 82 / 17.863', '1982-11-09', 17863),
                        ('RG 12/10/04/25.611', '2004-10-12', 25611), ('RG 9/11/82/17.863', '1982-11-09', 17863),
                        ('RG 25.611-12-10-2004', '2004-10-12', 25611)):
            with self.subTest(q=q):
                s = c(q)
                self.assertEqual((s['tarih'], s['n']), (t, n))
                self.assertIn('grup', s)
        # not yalnızca kullanılan numara gruplu yazılmışsa: kanun numarasının yazımı gazete sayısına geçmez
        self.assertEqual(c('5.237 sayılı Kanun; RG 5237'), {'ham': '5.237 sayılı Kanun; RG 5237', 'mevzuat': True, 'mevzuatNo': '5237', 'n': 5237})
        self.assertNotIn('numarası 5237 olarak okundu.', [x for y in self.R.yanitlar('5.237 sayılı Kanun; RG 5237') for x in y['satirlar']])
        self.assertNotIn('grup', c('RG 12.10.2004/25611; 25.611'))   # seçilen numara düz yazılmış: not yok
        self.assertEqual(c('RG 12.10.2004/25.611; 25611')['grup'], '25.611')
        # sekme, iki boşluk, ince boşluk, satır sonu ya da kaldırılan bir kanun ibaresinin bıraktığı boşluk binlik ayırıcı değildir
        for q in ('RG 19.09.1923/25\t611', 'RG 19.09.1923/25  611', 'RG 19.09.1923/25\u2009611', 'RG 19.09.1923/25\n611',
                  'RG 19.09.1923/25 5237 sayılı Kanun 611. madde'):
            with self.subTest(q=q):
                s = c(q)
                self.assertEqual((s['tarih'], s['n'], 'grup' in s), ('1923-09-19', 25, False))
                self.assertEqual(self.R.yanitlar(q)[0]['sinif'], 'uyusur')
        # kartlar: not kartın sonunda; listenin sonrasındaki numara için o numaranın yanıtı
        y = self.R.yanitlar('RG 12.10.2004/25.611')
        self.assertEqual([(x['sinif'], x['href'], x['notlar']) for x in y], [('uyusur', '/sayi/25611/', ['25.611 numarası 25611 olarak okundu.'])])
        y = self.R.yanitlar('25.611 M1')
        self.assertEqual([(x['href'], x['notlar']) for x in y],
                         [('/sayi/25611/', ['Bu numaranın mükerreri yok.', '25.611 numarası 25611 olarak okundu.'])])
        y = self.R.yanitlar('99.999')
        self.assertEqual(len(y), 1)
        self.assertEqual(y[0]['satirlar'][0], 'Sayı 99999 henüz listede yok.')
        self.assertEqual(y[0]['satirlar'][-1], '99.999 numarası 99999 olarak okundu.')
        y = self.R.yanitlar('RG 12.10.2004/12.345')[0]   # uyuşmayan atıfta da not
        self.assertEqual((y['sinif'], y['satirlar'][-1]), ('uyusmaz', '12.345 numarası 12345 olarak okundu.'))
        self.assertEqual([x['tur'] for x in self.R.yanitlar('1.982')], ['sayi'])   # yıl kartı yok
        self.assertEqual([x['tur'] for x in self.R.yanitlar('1982')], ['yil', 'sayi'])
        self.assertEqual([x['tur'] for x in self.R.yanitlar('5.237 sayılı Kanun')], ['yardim'])
        # metin: numara birleşik yazılır, alıntı bütün numarayı kapsar
        metin = 'RG 01.06.2005, S. 25.832 ve Kanun, 12.10.2004 tarihli ve 25.611 sayılı Resmî Gazete’de yayımlandı.'
        self.assertEqual([(a['atif'], a['metin']) for a in self.R.ayikla(metin)],
                         [('01.06.2005/25832', 'RG 01.06.2005, S. 25.832'), ('12.10.2004/25611', '12.10.2004 tarihli ve 25.611 sayılı Resmî Gazete’de')])
        self.assertEqual([d['sonuc'] for d in self.R.denetle(metin)], ['uyusur', 'uyusur'])
        # düz numaranın arkasındaki «.rakam» numarayı düşürmez (madde, fıkra); denetim kartı da numaranın nasıl okunduğunu söyler
        for metin in ('RG 12.10.2004/25611.1', 'RG 12.10.2004/25611.2. madde'):
            with self.subTest(metin=metin):
                self.assertEqual([(a['atif'], a['metin']) for a in self.R.ayikla(metin)], [('12.10.2004/25611', 'RG 12.10.2004/25611')])
        d = self.R.denetle('RG 01.06.2005, S. 25.832')[0]
        self.assertEqual((d['atif'], d['sonuc'], d['kart']['satirlar'][-1]), ('01.06.2005/25832', 'uyusur', '25.832 numarası 25832 olarak okundu.'))
        self.assertEqual(sorted(d), ['atif', 'bas', 'kart', 'kopya', 'metin', 'son', 'sonuc'])
        self.assertNotIn('numarası 25611 olarak okundu.', self.R.denetle('RG 12.10.2004/25611')[0]['kart']['satirlar'])
        # çözülemeyen ya da listenin sonrasındaki atıfın kartında da not var
        for metin, son in (('RG 12.10.2004/25.611 M1', '25.611 numarası 25611 olarak okundu.'), ('RG 15.12.2099/99.999', '99.999 numarası 99999 olarak okundu.')):
            with self.subTest(metin=metin):
                d = self.R.denetle(metin)[0]
                self.assertEqual((d['sonuc'], d['kart']['satirlar'][-1]), ('cozulemedi', son))
        for metin in ('RG 12.10.2004/25.611.000', 'RG: 12.10.2004, 5.237 sayılı Kanun', 'RG 12.10.2004/25.6111', 'RG 12.10.2004/0.611',
                      'RG 12.10.2004/00.611', 'Resmî Gazete 12.10.2004, 250.000 adet', 'RG 12.10.2004 - 100.000 TL', 'RG 12.10.2004; 150.000.000 TL',
                      'RG 12.10.2004/256.110', 'RG 12.10.2004/123.456.789', 'RG 12.10.2004/25611.000',
                      'RG: 19.09.1923, 25.611 sayılı Kanun', 'RG 12.10.2004/25.611 sayılı Kanun'):
            with self.subTest(metin=metin):
                self.assertEqual(self.R.ayikla(metin), [])
        # boşluk (her türlüsü) binlik ayırıcı değildir: metinde de bugünkü yanıt
        for metin in ('RG 19.09.1923/25\n611 kişi metni imzaladı.', 'RG 19.09.1923/25\t611', 'RG 19.09.1923/25\r\n611', 'RG 19.09.1923/25\u2028611',
                      'RG 19.09.1923/25\u00a0611', 'RG 19.09.1923/25\u202f611', 'RG 19.09.1923/25 611', 'RG 19.09.1923/25 102. sayfada',
                      'RG 19.09.1923/25\x01611', 'RG 19.09.1923/25\x02611'):
            with self.subTest(metin=metin):
                self.assertEqual([(a['atif'], a['metin']) for a in self.R.ayikla(metin)], [('19.09.1923/25', 'RG 19.09.1923/25')])
        # çok satırlı atıflar bulunur
        self.assertEqual([a['atif'] for a in self.R.ayikla('12/10/2004 tarihli\nve 25.611 sayılı\nRESMÎ GAZETE')], ['12.10.2004/25611'])
        csv_ = A.denetim_csv(self.R.denetle('RG 12.10.2004/25.611'), CSV_KOK)
        self.assertEqual(csv_.splitlines()[1],
                         '1,RG 12.10.2004/25.611,12.10.2004/25611,uyuşuyor,12.10.2004 tarihli ve 25611 sayılı Resmî Gazete,'
                         'https://ornek.org/gg/sayi/25611/')

    def test_metin_ornekleri(self):
        # site/sinama/metin_ornekleri.json: her metnin atıfları (sırasıyla) ve sonuçları (site_uret.js_sinamalari ile aynı)
        self.assertGreaterEqual(len(self.metinler), 15)
        for o in self.metinler:
            with self.subTest(metin=o['metin']):
                ds = self.R.denetle(o['metin'])
                self.assertEqual([d['atif'] for d in ds], o['atif'])
                if 'sinif' in o:
                    self.assertEqual([d['sonuc'] for d in ds], o['sinif'])
                metin = '\n'.join(x for d in ds for x in d['kart']['satirlar'] + [e for e, _ in d['kart']['baglantilar']])
                for parca in o.get('icerir', []):
                    self.assertIn(parca, metin)
                for parca in o.get('icermez', []):
                    self.assertNotIn(parca, metin)
                if 'alinti' in o:
                    self.assertEqual([d['metin'] for d in ds], o['alinti'])
                for d in ds:
                    self.assertEqual(o['metin'][d['bas']:d['son']], d['metin'])
                    if d['kopya']:
                        self.assertIn(d['sonuc'], ('uyusur', 'tarih'))

    def test_ayikla_uzun_bosluk(self):
        # #35 incelemesi: gün adı ve sayı önce desenleri uzun boşluk dizilerinde geri izlemeyle yavaşlamaz (« *,? *» yerine «(?: *,)? *»)
        import time
        b = ' ' * 1200
        # «RG <boşluk> 12.10.2004» sayısız bir atıftır (yalnız tarih, #39); yalnız tarih desenlerinin ardından gelen numara ve mükerrer
        # denetimleri de (#39 incelemesi) uzun boşluklarda yavaşlamaz
        for metin, bek in (('RG' + b + '12.10.2004' + b + 'x', ['12.10.2004']), ('25611 sayılı' + b + 've' + b + '12.10.2004' + b + 'x', []),
                           ('12.10.2004' + b + 'Salı' + b + 'x', []), ('RG 25611,' + b + '12.10.2004' + b + 'Salı' + b + 'tarihli', []),
                           ('RG 12.10.2004' + b + '-' + b + '1' + b + 'x', ['12.10.2004/1']),
                           ('12.10.2004 tarihli Resmî Gazete' + b + '(' + b + '1' + b + 'x', []),
                           ('12.10.2004 tarihli Resmî Gazete' + b + '1' + b + '.' + b + 'x', ['12.10.2004'])):
            with self.subTest(metin=metin[:20]):
                t = time.monotonic()
                self.assertEqual([a['atif'] for a in self.R.ayikla(metin)], bek)
                self.assertLess(time.monotonic() - t, 2.0)

    def test_ayikla(self):
        # issue #16: kanun atfı değil, yalnızca Resmî Gazete ibaresine bağlı tarih + sayı
        m = "26/9/2004 tarihli ve 5237 sayılı Türk Ceza Kanunu 12/10/2004 tarihli ve 25611 sayılı Resmî Gazete'de yayımlanmıştır."
        self.assertEqual(self.R.ayikla(m), [{'bas': 50, 'son': 100, 'metin': "12/10/2004 tarihli ve 25611 sayılı Resmî Gazete'de",
                                              'atif': '12.10.2004/25611'}])
        a = lambda m: [x['atif'] for x in self.R.ayikla(m)]  # noqa: E731
        self.assertEqual(a('RG 01.05.1927/588 (2. Mükerrer)'), ['01.05.1927/588 M2'])
        self.assertEqual(a('RG 01.05.1927/588 Mükerrer'), ['01.05.1927/588 mükerrer'])
        self.assertEqual(a('RG 09.07.2018/30473-M3'), ['09.07.2018/30473 M3'])
        self.assertEqual(a('RG 9 Kasım 1982, 17863'), ['09.11.1982/17863'])
        self.assertEqual(a('İSTANBUL RG 9/11/1982 17863'), ['09.11.1982/17863'])
        self.assertEqual(a('RG 09.11.1982/17863 sayılı Kanun'), [])
        self.assertEqual(a('RG 09.11.1982/17863 sayısında yayımlanan karar'), ['09.11.1982/17863'])
        self.assertEqual(a("Kanun, Resmî Gazete'de 12.10.2004 tarihinde yayımlandı; 5237 sayılı"), [])
        self.assertEqual(a('RG 01.01.0999/5'), ['01.01.0999/5'])
        d = self.R.denetle('RG 01.05.1927/588 M1 ve RG 09.07.2018/30473 M2')
        self.assertEqual([x['kopya'] for x in d], ['01.05.1927 tarihli ve 588 (Mükerrer) sayılı Resmî Gazete',
                                                  '09.07.2018 tarihli ve 30473 (2. Mükerrer) sayılı Resmî Gazete'])
        # listede olmayan mükerrer: toplu denetimde çözülemedi sayılır, kart nötrdür (arama kutusundaki gibi) ve kopya verilmez
        d = self.R.denetle('RG 09.07.2018/30473 M9 ve RG 12.10.2004/25611 mükerrer ve RG 01.05.1927/588 (Mükerrer)')
        self.assertEqual([(x['sonuc'], x['kart']['sinif'], x['kopya']) for x in d],
                         [('cozulemedi', '', None), ('cozulemedi', '', None),
                          ('uyusur', 'uyusur', '01.05.1927 tarihli ve 588 (Mükerrer) sayılı Resmî Gazete')])
        self.assertIn('9. mükerrer listede yok.', d[0]['kart']['notlar'][0])
        self.assertNotIn('✓', '\n'.join(d[0]['kart']['satirlar']))
        self.assertTrue(A.satir(d[0]['kart'], 'https://ornek.org').startswith('→ Sayı 30473 · 09.07.2018 · https://ornek.org/sayi/30473/\n'))
        d = self.R.denetle('RG 15.12.2099/99999')[0]
        self.assertEqual((d['sonuc'], d['kart']['satirlar'][0]), ('cozulemedi', 'Sayı 99999 henüz listede yok.'))

    def test_yalniz_tarih(self):
        # issue #39: sayısız, ibareye bitişik tarih bulunur ve kendi sonucunu alır; numaralı atfı bölmez, kanunun tarihini almaz
        metin = ("5237 sayılı Türk Ceza Kanunu 12.10.2004 tarihli Resmî Gazete'de yayımlanmıştır.\n31.12.2004 tarihli Resmi Gazete'de\n"
                 "1 Ekim 1924 tarihli Resmî Gazete\n26.09.2004 tarihli ve 5237 sayılı Türk Ceza Kanunu\nKabul Tarihi: 26.09.2004\n"
                 "15.12.2099 tarihli Resmî Gazete")
        ds = self.R.denetle(metin)
        self.assertEqual([(d['atif'], d['sonuc'], d['kopya'], d['kart']['href']) for d in ds], [
            ('12.10.2004', 'tarih', '12.10.2004 tarihli ve 25611 sayılı Resmî Gazete', '/sayi/25611/'),
            ('31.12.2004', 'tarih', None, '/sayi/25687/'),
            ('01.10.1924', 'uyusmaz', None, '/tarih/1924-10-01/'),
            ('15.12.2099', 'cozulemedi', None, 'https://www.resmigazete.gov.tr/fihrist?tarih=2099-12-15')])
        self.assertEqual([d['metin'] for d in ds][:2], ["12.10.2004 tarihli Resmî Gazete'de", "31.12.2004 tarihli Resmi Gazete'de"])
        # kart arama kutusununkidir: yalnız tarih atfı ✓ almaz; mükerrerli gün yayın sayısını söyler, yayım olmayan gün komşu sayıları
        self.assertEqual(ds[0]['kart'], self.R.yanitlar('12.10.2004')[0])
        self.assertEqual(ds[1]['kart']['satirlar'][1], 'Bu numarayla 4 yayın: asıl sayı + 3 mükerrer. Aradığınız metin bir mükerrerde olabilir.')
        self.assertIn('Bu tarihte Resmî Gazete yayımlanmadı.', ds[2]['kart']['satirlar'][1])
        self.assertTrue(all(d['kart']['sinif'] == '' for d in ds))
        self.assertEqual(sorted(ds[0]), ['atif', 'bas', 'kart', 'kopya', 'metin', 'son', 'sonuc'])
        self.assertEqual(sorted(self.R.ayikla(metin)[0]), ['atif', 'bas', 'metin', 'son'])
        # CSV: «yalnız tarih» sonucu; öneri yalnızca o gün tek yayın varsa
        satirlar = list(csv.reader(io.StringIO(A.denetim_csv(ds, 'https://k'), newline='')))
        self.assertEqual([x[3:5] for x in satirlar[1:]], [['yalnız tarih', '12.10.2004 tarihli ve 25611 sayılı Resmî Gazete'],
                                                          ['yalnız tarih', ''], ['uyuşmuyor', ''], ['çözülemedi', '']])
        # yalnız mükerrer yayımlanan gün: tek yayın, öneri mükerreri adlandırır; 1921 öncesi çözülemedi; geçersiz tarih uyuşmaz
        d = self.R.denetle('01.05.1927 tarihli Resmî Gazete; 1.1.1921 tarihli Resmî Gazete; RG 31.02.2004')
        self.assertEqual([(x['sonuc'], x['kopya']) for x in d], [('tarih', '01.05.1927 tarihli ve 588 (Mükerrer) sayılı Resmî Gazete'),
                                                                 ('cozulemedi', None), ('uyusmaz', None)])
        self.assertEqual(d[2]['kart']['satirlar'], ['Böyle bir tarih yok.'])
        # iki haneli yıl: tek okuma dört haneli yazılır; iki okuma farklı sonuç verirse çözülemedi ve yıl yazıldığı gibi kalır
        self.assertEqual([(x['atif'], x['sonuc'], x['kopya']) for x in self.R.denetle('RG 12.10.04; RG 12.10.24')],
                         [('12.10.2004', 'tarih', '12.10.2004 tarihli ve 25611 sayılı Resmî Gazete'), ('12.10.24', 'cozulemedi', None)])
        # numaralı atıf önce gelir: bölünmez, gölgelenmez; yanındaki yalnız tarih atfı ayrı bulunur
        for q, bek in (("12.10.2004 tarihli Resmî Gazete'de ve 13.10.2004 tarihli ve 25612 sayılı Resmî Gazete'de",
                        ['12.10.2004', '13.10.2004/25612']),
                       ('Resmî Gazete Tarihi: 12.10.2004 Sayısı: 25611', ['12.10.2004/25611']),
                       ("Resmî Gazete'nin 12.10.2004 tarihli ve 25611 sayılı nüshasında", ['12.10.2004/25611']),
                       ('Resmî Gazete (12.10.2004, 25611)', ['12.10.2004/25611']), ('RG 12.10.2004/25611 M1', ['12.10.2004/25611 M1']),
                       ('25611 sayılı ve 12.10.2004 tarihli Resmî Gazete', ['12.10.2004/25611']),
                       ('Resmî Gazete (12.10.2004)', ['12.10.2004'])):
            with self.subTest(q=q):
                self.assertEqual([x['atif'] for x in self.R.ayikla(q)], bek)
        self.assertEqual(self.R.ayikla('Resmî Gazete (12.10.2004)')[0]['metin'], 'Resmî Gazete (12.10.2004)')
        # mevzuatın tarihi, ardından numara ya da mükerrer gelen tarih, ibaresiz tarih alınmaz
        for q in ('26.09.2004 tarihli ve 5237 sayılı Türk Ceza Kanunu', 'Kabul Tarihi: 26.09.2004', "Resmî Gazete'de 26/9/2004 tarihli ve 5237 sayılı Kanun",
                  '(RG: 12.10.2004, 5237 sayılı Kanun)', 'RG 12.10.2004 Mükerrer', '12.10.2004 tarihli Resmî Gazete (Mükerrer)',
                  '12.10.2004 tarihli Mükerrer Resmî Gazete', '12.10.2004 tarihli Resmî Gazete 25611 sayısında',
                  "Resmî Gazete'nin 12.10.2004 tarihli sayısı 25611", 'RG 12.10.2004 tarihli Yönetmelik', '12.10.2004 tarihinde yürürlüğe girer',
                  'RG. 2004, 12.10.2004 tarihinde yürürlüğe girdi'):
            with self.subTest(q=q):
                self.assertEqual(self.R.ayikla(q), [])

    def test_yil_sayi(self):
        # issue #37: «yıl/sayı» atfında dört haneli, kapsamdaki numara yıldır; sonuç hiçbir zaman yıl numaralı sayı değildir
        c = self.R.cozumle
        self.assertEqual(c('RG 2004/25611'), {'ham': 'RG 2004/25611', 'yilAtif': 2004, 'n': 25611})
        self.assertEqual(c('RG 25611/2004'), {'ham': 'RG 25611/2004', 'yilAtif': 2004, 'n': 25611})
        self.assertEqual(c('RG 2017/30261 Mük.'), {'ham': 'RG 2017/30261 Mük.', 'k': 1, 'kSirasiz': True, 'yilAtif': 2017, 'n': 30261})
        self.assertEqual(c('RG 2004/25.611'), {'ham': 'RG 2004/25.611', 'yilAtif': 2004, 'n': 25611, 'grup': '25.611'})
        # yıl okunmayanlar: tek haneli mükerrer, ay/yıl, binlik ayırıcılı «yıl», kapsam dışı yıl, karar numarası, tam tarih
        self.assertEqual(c('30473/2'), {'ham': '30473/2', 'k': 2, 'n': 30473})
        self.assertEqual(c('2004/7'), {'ham': '2004/7', 'k': 7, 'n': 2004})
        self.assertEqual(c('12/2004'), {'ham': '12/2004', 'ay': [2004, 12]})
        for q in ('RG 1.982/25611', 'RG 1800/25611', '2004/7 sayılı BKK', 'RG 12.10.2004/25611', 'RG 2004', '1982'):
            with self.subTest(q=q):
                self.assertNotIn('yilAtif', c(q))
        y = self.R.yanitlar('RG 2004/25611')
        self.assertEqual([(x['tur'], x['sinif'], x['sayi'], x['tarih'], x['atif_yili'], x['href']) for x in y],
                         [('eslesme', '', 25611, '2004-10-12', 2004, '/sayi/25611/')])
        y = self.R.yanitlar('RG 2003/25611')[0]
        self.assertEqual((y['sinif'], y['href'], y['atif_yili'], y['sayi'], y['tarih']), ('uyusmaz', '/sayi/25611/', 2003, 25611, '2004-10-12'))
        self.assertEqual(y['baglantilar'][-1], ['2003 sayısını aç', '/sayi/2003/'])   # yıl numaralı sayı yalnızca ikincil
        self.assertTrue(A.satir(y, '').startswith('✕ Yıl ile sayı uyuşmuyor · /sayi/25611/\n'))
        y = self.R.yanitlar('RG 1927/588 M1')[0]   # mükerrer asıl sayısından başka bir günde: mükerrerin yılıyla karşılaştırılır
        self.assertEqual((y['sinif'], y['href'], y['mukerrer_adi']), ('', '/sayi/588/#m1', 'Mükerrer'))
        self.assertEqual(self.R.yanitlar('RG 2026/99999')[0]['satirlar'][0], 'Sayı 99999 henüz listede yok.')
        self.assertEqual(self.R.yanitlar('RG 2004/99999')[0]['sinif'], 'uyusmaz')
        # /denetle/: RG ibaresi şart; yalnız yıl uyuşan atıf çözülemedi, yılı tutmayan uyuşmuyor
        a = lambda m: [x['atif'] for x in self.R.ayikla(m)]  # noqa: E731
        self.assertEqual(a('RG 2004/25611, R.G. 2004/25611 M1, RG 25.611/2004, 2004/25611 sayılı Mükerrer Resmî Gazete'),
                         ['2004/25611', '2004/25611 M1', '2004/25611', '2004/25611 mükerrer'])
        for m in ('2004/7831 sayılı Bakanlar Kurulu Kararı', 'RG 2004/7831 sayılı Bakanlar Kurulu Kararı', '2004/25611', 'RG 1800/25611',
                  'RG 2004/7', 'RG 2004/25611/3', 'RG 2004/12 madde 3', 'x.2004/25611 sayılı Resmî Gazete'):
            self.assertEqual(a(m), [], m)
        d = self.R.denetle('RG 2004/25611 ve RG 2003/25611')
        self.assertEqual([(x['sonuc'], x['kopya'], x['kart']['href']) for x in d],
                         [('cozulemedi', None, '/sayi/25611/'), ('uyusmaz', None, '/sayi/25611/')])
        # listede olmayan mükerrer: tarih ile asıl sayı uyuşsa da kart nötrdür ve listenin mükerrer kapsamını söyler
        for q in ('RG 05.12.2017/30261 3. Mükerrer', 'RG 05.12.2017/30261 M1', 'RG 05.12.2017/30261 Mükerrer', 'RG 13.12.2017/30269 2. Mükerrer'):
            with self.subTest(q=q):
                y = self.R.yanitlar(q)
                self.assertEqual([(x['tur'], x['sinif']) for x in y], [('eslesme', '')])
                self.assertEqual(y[0]['satirlar'][0], 'Tarih ile asıl sayı uyuşuyor; atıftaki mükerrer listede yok')
                self.assertIn(self.R.muk_kapsam(), y[0]['notlar'])
                self.assertEqual(self.R.denetle(q)[0]['sonuc'], 'cozulemedi')
        self.assertEqual(self.R.yanitlar('09.11.1982 tarihli ve 17863 (Mükerrer) sayılı Resmî Gazete')[0]['sinif'], 'uyusur')

    def test_roma_rakamiyla_ay_ve_yil_once(self):
        # issue #43: «8.XII.2001» ve «2001.11.22» tarih olarak okunur; ay Roma rakamıyla yazıldıysa kart bunu söyler
        c = self.R.cozumle
        self.assertEqual(c('RG 8.XII.2001, S. 24607'), {'ham': 'RG 8.XII.2001, S. 24607', 'roma': 'XII', 'tarih': '2001-12-08', 'n': 24607})
        self.assertEqual(c('09.XI.82'), {'ham': '09.XI.82', 'roma': 'XI', 'kisa': '82', 'tarih': '1982-11-09'})
        self.assertEqual(c('15.VII.21'), {'ham': '15.VII.21', 'roma': 'VII', 'kisa': '21', 'tarih': '2021-07-15', 'adaylar': ['2021-07-15', '1921-07-15']})
        self.assertEqual(c('28.II.1337'), {'ham': '28.II.1337', 'roma': 'II', 'rumi': 1337, 'tarih': '1921-02-28'})
        self.assertEqual(c('31.II.2001'), {'ham': '31.II.2001', 'roma': 'II', 'gecersiz': True})
        self.assertEqual(c('8/XII/2001'), {'ham': '8/XII/2001', 'roma': 'XII', 'tarih': '2001-12-08'})   # ay/gün okuması yok
        self.assertEqual(c('RG 2001.11.22, S. 24607'), {'ham': 'RG 2001.11.22, S. 24607', 'tarih': '2001-11-22', 'n': 24607})
        self.assertEqual(c('2001/11/22'), {'ham': '2001/11/22', 'tarih': '2001-11-22'})
        self.assertEqual(c('2001.02.30'), {'ham': '2001.02.30', 'gecersiz': True})
        for q, beklenen in (('22 XI 2001', '2001-11-22'), ('8. XII. 2001', '2001-12-08'), ('8-XII-2001', '2001-12-08'), ('8.xii.2001', '2001-12-08'),
                            ('RG 2001/11/22/24607', '2001-11-22'), ('1337.12.08', '1921-12-08')):
            with self.subTest(q=q):
                self.assertEqual(c(q).get('tarih'), beklenen)
        # tarih sayılmayanlar: üçlü dışındaki Roma rakamı, karışık ayırıcı, geçersiz ay, yıldan önce ayırıcı; yıl/sayı atfı değişmez
        for q in ('Madde 5/I', 'fıkra II', 'Cilt XI, s. 22', 'XII. Dönem', 'Ek-I', 'C. XI 2001', '8.XII 2001', '8.XIII.2001', '8.IIII.2001',
                  '123.XII.2001', '2001.13.22', '2001.11.223', '3 X 28', '2 x 50', '54 X 600', '8 XII 01'):
            with self.subTest(q=q):
                self.assertNotIn('tarih', c(q))
                self.assertNotIn('roma', c(q))
        self.assertEqual(c('RG 2004/25611'), {'ham': 'RG 2004/25611', 'yilAtif': 2004, 'n': 25611})
        self.assertEqual(c('RG 25611/2004'), {'ham': 'RG 25611/2004', 'yilAtif': 2004, 'n': 25611})
        self.assertEqual(c('12.10.2004/11/22')['tarih'], '2004-10-12')   # yıldan önce ayırıcı: yıl önce tarih değil
        self.assertEqual(c('RG 07.02.1921/1/2')['tarih'], '1921-02-07')
        self.assertEqual(c('RG 2004/12/25611').get('tarih'), '2561-12-04')   # günün sonrası rakamla sürer: önceki okuma değişmez
        self.assertEqual(c('22.XI.2001 tarihli ve 4721 sayılı Türk Medeni Kanunu'),
                         {'ham': '22.XI.2001 tarihli ve 4721 sayılı Türk Medeni Kanunu', 'mevzuat': True, 'mevzuatNo': '4721'})
        # kartlar: not yalnız Roma rakamıyla yazılmış ayda
        not_ = 'Ay Roma rakamıyla yazılmış (XII → Aralık).'
        y = self.R.yanitlar('RG 8.XII.2001, S. 24607')
        self.assertEqual([(x['tur'], x['sinif'], x['sayi'], x['tarih'], x['notlar']) for x in y], [('eslesme', 'uyusur', 24607, '2001-12-08', [not_])])
        self.assertEqual(self.R.yanitlar('8 XII 2001')[0]['notlar'], [not_])
        y = self.R.yanitlar('22.XI.2001 tarihli ve 24607 sayılı Resmî Gazete')[0]
        self.assertEqual((y['sinif'], y['tarihteki_sayi'], y['notlar']), ('uyusmaz', 24591, ['Ay Roma rakamıyla yazılmış (XI → Kasım).']))
        self.assertEqual(self.R.yanitlar('09.XI.82')[0]['notlar'], ['Ay Roma rakamıyla yazılmış (XI → Kasım).', '82 yılı 1982 olarak okundu.'])
        self.assertEqual(self.R.yanitlar('8.12.2001')[0]['notlar'], [])
        self.assertEqual(self.R.yanitlar('2001.11.22')[0]['notlar'], [])
        self.assertEqual([x['tur'] for x in self.R.yanitlar('22.XI.2001 tarihli ve 4721 sayılı Türk Medeni Kanunu')], ['yardim'])
        # /denetle/: atıf gg.aa.yyyy biçiminde, kart arama kutusununki (Roma rakamı notuyla)
        m = ("4721 sayılı Kanun (RG 8.XII.2001, S. 24607); 22.XI.2001 tarihli ve 4721 sayılı Türk Medeni Kanunu; RG 2001.11.22/24607; "
             "8.XII.2001 tarihli ve 24607 sayılı Resmî Gazete; RG 22.XI.2001; Madde 5/I, fıkra II, Cilt XI, s. 22, XII. Dönem, Ek-I")
        ds = self.R.denetle(m)
        self.assertEqual([(d['metin'], d['atif'], d['sonuc']) for d in ds], [
            ('RG 8.XII.2001, S. 24607', '08.12.2001/24607', 'uyusur'), ('RG 2001.11.22/24607', '22.11.2001/24607', 'uyusmaz'),
            ('8.XII.2001 tarihli ve 24607 sayılı Resmî Gazete', '08.12.2001/24607', 'uyusur'), ('RG 22.XI.2001', '22.11.2001', 'tarih')])
        self.assertEqual(ds[0]['kart'], self.R.yanitlar('RG 8.XII.2001, S. 24607')[0])
        self.assertEqual(ds[0]['kopya'], '08.12.2001 tarihli ve 24607 sayılı Resmî Gazete')
        self.assertEqual(ds[3]['kart']['notlar'], ['Ay Roma rakamıyla yazılmış (XI → Kasım).'])
        self.assertEqual(ds[1]['kart']['notlar'], [])
        satirlar = list(csv.reader(io.StringIO(A.denetim_csv(ds, 'https://k'), newline='')))
        self.assertEqual(satirlar[1], ['1', 'RG 8.XII.2001, S. 24607', '08.12.2001/24607', 'uyuşuyor', '08.12.2001 tarihli ve 24607 sayılı Resmî Gazete',
                                       'https://k/sayi/24607/'])
        # iki haneli yıl Roma rakamıyla ayda da çözülen yıla yazılır
        self.assertEqual([x['atif'] for x in self.R.ayikla('RG 09.XI.82/17863; RG 15.VII.21/123; RG 15.VII.21/31542')],
                         ['09.11.1982/17863', '15.07.21/123', '15.07.2021/31542'])

    def test_ayikla_kisaltmalar_ve_ibare_once(self):
        # issue #18: «RG: tarih, S. sayı», ibare önce gelen düzyazı, ayraç içinde tarih-sayı, «Mük.»
        a = lambda m: [x['atif'] for x in self.R.ayikla(m)]  # noqa: E731
        self.assertEqual(a('(RG: 12.10.2004, S. 25611)'), ['12.10.2004/25611'])
        self.assertEqual(a('RG T: 12.10.2004 S: 25611'), ['12.10.2004/25611'])
        self.assertEqual(a('RG:\n12.10.2004,\nS.\n25611'), ['12.10.2004/25611'])
        self.assertEqual(a('RG: 12.10.2004/25611 Mük.'), ['12.10.2004/25611 mükerrer'])
        self.assertEqual(a('RG 09.07.2018/30473 2. Mük'), ['09.07.2018/30473 M2'])
        self.assertEqual(a("RESMİ GAZETE'NİN 12.10.2004 TARİHLİ VE 25611 SAYILI NÜSHASINDA"), ['12.10.2004/25611'])
        self.assertEqual(a("Resmî Gazete'de 12.10.2004 tarihli ve 25611 sayı'da yayımlanan"), ['12.10.2004/25611'])
        self.assertEqual(a('Resmî Gazete 12.10.2004 tarihli ve 25611 sayılı Mükerrer Resmî Gazete'), ['12.10.2004/25611 mükerrer'])
        # «s.» (küçük) sayfadır; «S.» yalnızca özgün metinde büyük S ise sayıdır
        for m in ('RG 12.10.2004, s. 3', 'RG 12.10.2004, s. 25611', 'RG 12.10.2004 / ş. 25611'):
            self.assertEqual(a(m), [], m)
        # ibare önce gelen düzyazıda sayıdan sonra bir kanun adı, başka bir söz ya da virgül gelirse atıf alınmaz
        for m in ("Resmî Gazete'de 26/9/2004 tarihli ve 5237 sayılı Kanun", "Resmî Gazete'de 12.10.2004 tarihli ve 5237 sayılı Sayıştay Kanunu",
                  "Resmî Gazete'de 12.10.2004 tarihinde 5237 sayılı Kanun ile", "Resmî Gazete'de 12.10.2004 tarihli ve 5237 sayılı, ",
                  'Resmî Gazete (12.10.2004 / 25611 sayılı Kanun)'):
            self.assertEqual(a(m), [], m)
        self.assertEqual(a('RG 12.10.2004/25611 Mükellef'), ['12.10.2004/25611'])   # «Mük» yalnızca ayrı bir söz olarak mükerrerdir
        m = '5237 sayılı Kanun, (RG: 12.10.2004, S. 25611) ile yayımlandı.'
        self.assertEqual(self.R.ayikla(m), [{'bas': 20, 'son': 44, 'metin': 'RG: 12.10.2004, S. 25611', 'atif': '12.10.2004/25611'}])

    def test_ayikla_kapanis_ayraci(self):
        # issue #21: atıf bir ayraç açtıysa alıntı (ve işaret) kapanış ayracıyla biter; atıftan önce açılmış ayraç alınmaz
        q = lambda m: [x['metin'] for x in self.R.ayikla(m)]  # noqa: E731
        self.assertEqual(q('Resmî Gazete (12.10.2004, 25611).'), ['Resmî Gazete (12.10.2004, 25611)'])
        self.assertEqual(q('Resmî Gazete ( 12.10.2004 , 25611\n) ile'), ['Resmî Gazete ( 12.10.2004 , 25611\n)'])
        self.assertEqual(q('Resmî Gazete (12.10.2004, 25611 (Mükerrer)) ile'), ['Resmî Gazete (12.10.2004, 25611 (Mükerrer))'])
        self.assertEqual(q('RG: 09.07.2018, 30473 (2. Mükerrer))'), ['RG: 09.07.2018, 30473 (2. Mükerrer)'])
        self.assertEqual(q('(bkz. RG 09.11.1982/17863)'), ['RG 09.11.1982/17863'])
        self.assertEqual(q('RG 12.10.2004/25611)'), ['RG 12.10.2004/25611'])
        self.assertEqual(q('RG (12.10.2004/25611 sonra)'), ['RG (12.10.2004/25611'])   # kapanış ayracı hemen gelmezse alınmaz
        # hangi atıfların bulunduğu ve nasıl çözüldüğü değişmez
        self.assertEqual([x['atif'] for x in self.R.ayikla('Resmî Gazete (12.10.2004, 25611 (Mükerrer))')], ['12.10.2004/25611 mükerrer'])

    def test_denetle_bicimleri(self):
        # /denetle/ sayfasının «tanınan biçimler» listesindeki her biçimden, listedeki tarih ve sayıyla tam olarak bir atıf çıkar
        import site_uret as S
        a = self.veri.asil[-2]
        with tempfile.TemporaryDirectory(prefix='gg-bicim-') as cikti:
            bicimler = S.Site(self.veri, A.ayarlar(), cikti, S.YEREL_KOK).denetle_bicimleri()
        self.assertTrue(any(f', S. {a.sayi}' in b for b in bicimler))
        self.assertIn(f'{O.tarih_nokta(a.tarih)} tarihli Resmî Gazete', bicimler)   # yalnız tarih (#39)
        for b in bicimler:
            with self.subTest(bicim=b):
                ds = self.R.ayikla(b)
                self.assertEqual(len(ds), 1)
                at = ds[0]['atif']
                self.assertTrue(at == O.tarih_nokta(a.tarih) or at.startswith(f'{O.tarih_nokta(a.tarih)}/{a.sayi}'), at)

    def test_denetim_csv(self):
        # issue #27: tırnaklama («"» ikilenir; virgül, CR, LF), formül koruması, boş ve dış bağlantı; boş sonuç yalnızca başlıktır
        self.assertEqual(A.denetim_csv(CSV_ELLE, CSV_KOK), CSV_ELLE_BEKLENEN)
        self.assertEqual(A.denetim_csv([], CSV_KOK), 'sira,alinti,atif,sonuc,atif_onerisi,baglanti\n')
        oku = lambda s: list(csv.reader(io.StringIO(s, newline='')))  # noqa: E731
        satirlar = oku(CSV_ELLE_BEKLENEN)
        self.assertEqual([len(x) for x in satirlar], [6] * 5)
        self.assertEqual(satirlar[1], ['1', "'=HYPERLINK(\"http://kotu\")", "'+1", 'uyuşuyor', "'-2", "'@sayi"])
        self.assertEqual(satirlar[2][1:3], ['a, b "c" d', "'\tx"])
        self.assertEqual(satirlar[3][2:5], ["'\ry", 'çözülemedi', 'a"b'])
        self.assertEqual(satirlar[4][4], 'k\nl')
        # gerçek bir denetim: atıf başına bir satır, metin sırasıyla; alıntının boşlukları tekleştirilir; öneri yalnızca uyuşan atıfta
        m = ("Bkz. Resmî Gazete (12.10.2004, 25611); 13.10.1994 tarih ve 22079\nsayılı Resmî Gazete; RG 15.12.2099/99999; "
             "Resmî Gazete 1.5.1927 sayı 588 M1")
        self.assertEqual(oku(A.denetim_csv(self.R.denetle(m), 'https://k')), [
            list(A.CSV_BASLIK),
            ['1', 'Resmî Gazete (12.10.2004, 25611)', '12.10.2004/25611', 'uyuşuyor', '12.10.2004 tarihli ve 25611 sayılı Resmî Gazete',
             'https://k/sayi/25611/'],
            ['2', '13.10.1994 tarih ve 22079 sayılı Resmî Gazete', '13.10.1994/22079', 'uyuşmuyor', '', 'https://k/sayi/22079/'],
            ['3', 'RG 15.12.2099/99999', '15.12.2099/99999', 'çözülemedi', '', f'https://k/sayi/{self.veri.son_sayi}/'],
            ['4', 'Resmî Gazete 1.5.1927 sayı 588 M1', '01.05.1927/588 M1', 'uyuşuyor',
             '01.05.1927 tarihli ve 588 (Mükerrer) sayılı Resmî Gazete', 'https://k/sayi/588/#m1']])
        # metin örnekleri: her biri csv modülüyle okunur, atıf başına bir satır, sonuç dört sonuç adından biri
        for o in self.metinler:
            with self.subTest(metin=o['metin']):
                satirlar = oku(A.denetim_csv(self.R.denetle(o['metin']), CSV_KOK))
                self.assertEqual(satirlar[0], list(A.CSV_BASLIK))
                self.assertEqual([x[2] for x in satirlar[1:]], o['atif'])
                self.assertTrue(all(x[3] in ('uyuşuyor', 'uyuşmuyor', 'yalnız tarih', 'çözülemedi') for x in satirlar[1:]))

    def test_csv_kapisi(self):
        # site_uret.csv_denetimi (--denetle kapısı): doğru dosyayı geçirir, bozuk olanları yakalar
        import site_uret as S
        ds = self.R.denetle('RG 09.11.1982/17863; Resmî Gazete (13.10.1994, 22079)')
        iyi, atiflar = A.denetim_csv(ds, CSV_KOK), ['09.11.1982/17863', '13.10.1994/22079']
        self.assertEqual(S.csv_denetimi(iyi, atiflar), [])
        self.assertEqual(S.csv_denetimi(A.denetim_csv([], CSV_KOK), []), [])
        for bozuk, at in ((iyi[:-1], atiflar), ('﻿' + iyi, atiflar), (iyi.replace('sira,', 'no,'), atiflar), (iyi, atiflar[:1]),
                          (iyi.replace('uyuşmuyor', 'yanlis'), atiflar), (iyi.replace('"Resmî', 'Resmî'), atiflar),
                          (iyi.replace('\n2,', '\n3,'), atiflar)):
            with self.subTest(bozuk=bozuk):
                self.assertTrue(S.csv_denetimi(bozuk, at))

    def test_kok_adres(self):
        self.assertEqual(A.kok_adres({'kok_url': None, 'depo_url': 'https://github.com/Ornek/depo-adi'}),
                         'https://ornek.github.io/depo-adi')
        self.assertEqual(A.kok_adres({'kok_url': 'https://alan.adi/', 'depo_url': 'https://github.com/a/b'}), 'https://alan.adi')
        self.assertEqual(A.mutlak('/sayi/1/', 'https://k'), 'https://k/sayi/1/')
        self.assertEqual(A.mutlak('https://www.mevzuat.gov.tr/', 'https://k'), 'https://www.mevzuat.gov.tr/')


class JavaScriptIleAyni(Ortak):
    """Python ile bul.js (ve /denetle/ işlevlerinde denetle.js) aynı girdilere birebir aynı sonucu verir."""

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
        cls.metin_girdileri = [o['metin'] for o in cls.metinler] + EK_METINLER + EK_GIRDILER
        cls.js = {onek: cls.calistir(node, onek) for onek in ('', '/gayriresmi-gazete')}

    @classmethod
    def calistir(cls, node, onek):
        with tempfile.TemporaryDirectory(prefix='gg-atif-') as td:
            vy, gy = os.path.join(td, 'veri.json'), os.path.join(td, 'girdi.json')
            with open(vy, 'w', encoding='utf-8') as f:
                json.dump(cls.veri.arama_verisi(cls.kural, onek), f, ensure_ascii=False)
            with open(gy, 'w', encoding='utf-8') as f:
                json.dump({'q': cls.girdiler, 'katla': cls.katlanacak, 'metin': cls.metin_girdileri, 'kok': CSV_KOK, 'elle': CSV_ELLE}, f,
                          ensure_ascii=False)
            betik = ("const fs=require('fs');"
                     "const R=require(process.argv[4])(require(process.argv[1])(JSON.parse(fs.readFileSync(process.argv[2],'utf8'))));"
                     "const G=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));"
                     "process.stdout.write(JSON.stringify({out:G.q.map(q=>({c:R.cozumle(q),k:R.yanitlar(q).map(k=>({html:k.html,href:k.href}))})),"
                     "katla:G.katla.map(R.katla),ayikla:G.metin.map(R.ayikla),"
                     "denetle:G.metin.map(m=>R.denetle(m).map(d=>({atif:d.atif,sonuc:d.sonuc,kopya:d.kopya,html:d.kart.html,href:d.kart.href}))),"
                     "csv:G.metin.map(m=>R.denetimCsv(R.denetle(m),G.kok)),csvElle:R.denetimCsv(G.elle,G.kok)}));")
            r = subprocess.run([node, '-e', betik, BUL_JS, vy, gy, DENETLE_JS], capture_output=True, text=True, timeout=120)
        if r.returncode:
            raise AssertionError(f'bul.js ya da denetle.js çalışmadı: {r.stderr[-400:]}')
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


    def test_ayikla(self):
        self.assertTrue(any(self.js['']['ayikla']), 'hiçbir metinde atıf bulunamadı')
        for m, j in zip(self.metin_girdileri, self.js['']['ayikla']):
            with self.subTest(metin=m):
                py = self.R.ayikla(m)
                if any(ord(c) > 0xFFFF for c in m):   # JavaScript yerleri UTF-16 birimiyle sayar
                    py, j = [(x['metin'], x['atif']) for x in py], [(x['metin'], x['atif']) for x in j]
                self.assertEqual(py, j)

    def test_denetle(self):
        for onek, js in self.js.items():
            R = A.Cozumleyici(self.veri.arama_verisi(self.kural, onek))
            for m, j in zip(self.metin_girdileri, js['denetle']):
                with self.subTest(onek=onek, metin=m):
                    ds = R.denetle(m)
                    self.assertEqual([(d['atif'], d['sonuc'], d['kopya'], d['kart']['href']) for d in ds],
                                     [(x['atif'], x['sonuc'], x['kopya'], x['href']) for x in j])
                    self.assertEqual([py_karti(d['kart']) for d in ds], [js_kartlari(x['html']) for x in j])

    def test_denetim_csv(self):
        # issue #27: «CSV olarak indir» (denetle.js denetimCsv) ile atif.py --metin --csv (denetim_csv) bayt bayt aynı
        self.assertEqual(self.js['']['csvElle'].encode('utf-8'), CSV_ELLE_BEKLENEN.encode('utf-8'))
        self.assertIn('', self.metin_girdileri)   # atıf bulunmayan metin: yalnızca başlık satırı
        for onek, js in self.js.items():
            R = A.Cozumleyici(self.veri.arama_verisi(self.kural, onek))
            for m, j in zip(self.metin_girdileri, js['csv']):
                with self.subTest(onek=onek, metin=m):
                    self.assertEqual(A.denetim_csv(R.denetle(m), CSV_KOK).encode('utf-8'), j.encode('utf-8'))

    def test_bozuk_metin_yok(self):
        # 0100–0999 yılları dahil hiçbir kartta «undefined» ya da «NaN» yok
        for q, j in zip(self.girdiler, self.js['']['out']):
            for k in j['k']:
                with self.subTest(q=q):
                    self.assertNotRegex(k['html'], r'undefined|NaN')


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

    def test_metin(self):
        metin = ("26/9/2004 tarihli ve 5237 sayılı Türk Ceza Kanunu 12/10/2004 tarihli ve 25611 sayılı Resmî Gazete'de yayımlanmıştır. "
                 "Bkz. 13.10.1994 tarih ve 22079 sayılı Resmî Gazete; RG 01.05.1927/588 M1.")
        r = subprocess.run([sys.executable, '-B', ATIF, '--kok-url', 'https://ornek.org', '--metin', '-'], input=metin,
                           capture_output=True, text=True, timeout=120, cwd=ortak.DEPO,
                           env={**os.environ, 'PYTHONPATH': ortak.ALT_SUREC_PYTHONPATH})
        self.assertEqual(r.returncode, 0, r.stderr)
        bloklar = r.stdout.strip().split('\n\n')
        self.assertEqual(len(bloklar), 4, r.stdout)   # üç atıf (metin sırasıyla) + özet
        self.assertTrue(bloklar[0].startswith("» «12/10/2004 tarihli ve 25611 sayılı Resmî Gazete'de» → 12.10.2004/25611 · uyuşuyor"))
        self.assertIn('✓ Sayı 25611 · 12.10.2004 · https://ornek.org/sayi/25611/', bloklar[0])
        self.assertIn('13.10.1994 tarihli sayı → 22080', bloklar[1])
        self.assertIn('✓ Sayı 588 · Mükerrer · 01.05.1927 · https://ornek.org/sayi/588/#m1', bloklar[2])
        self.assertEqual(bloklar[3], '3 atıf: 2 uyuşuyor, 1 uyuşmuyor, 0 çözülemedi.')
        with tempfile.TemporaryDirectory(prefix='gg-atif-') as td:
            yol = os.path.join(td, 'metin.txt')
            with open(yol, 'w', encoding='utf-8') as f:
                f.write(metin)
            out = json.loads(self.calistir('--metin', yol, '--json'))
            # CRLF satır sonları çevrilmez: bas/son özgün dosyadaki konumları gösterir
            crlf = "Birinci satır\r\n12/10/2004 tarihli\r\nve 25611 sayılı Resmî Gazete\r\nRG 09.11.1982/17863\r\n"
            yol_crlf = os.path.join(td, 'crlf.txt')
            with open(yol_crlf, 'wb') as f:
                f.write(crlf.encode('utf-8'))
            out_crlf = json.loads(self.calistir('--metin', yol_crlf, '--json'))
        self.assertEqual([(d['atif'], d['sonuc']) for d in out],
                         [('12.10.2004/25611', 'uyusur'), ('13.10.1994/22079', 'uyusmaz'), ('01.05.1927/588 M1', 'uyusur')])
        self.assertEqual(metin[out[0]['bas']:out[0]['son']], out[0]['metin'])
        self.assertTrue(out[2]['kart']['url'].endswith('/sayi/588/#m1'))
        self.assertEqual([d['atif'] for d in out_crlf], ['12.10.2004/25611', '09.11.1982/17863'])
        for d in out_crlf:
            self.assertEqual(crlf[d['bas']:d['son']], d['metin'])
        self.assertEqual(self.calistir('--metin', os.devnull).strip(), 'Metinde Resmî Gazete atfı bulunamadı.')
        # issue #39: yalnız tarih atfı; özet satırı yeni sonucu sayar, mükerrerli günde kartın yayın sayısı yazılır
        out = self.calistir_girdi("12.10.2004 tarihli Resmî Gazete'de\n31.12.2004 tarihli Resmi Gazete'de\n1 Ekim 1924 tarihli Resmî Gazete\n"
                                  "26.09.2004 tarihli ve 5237 sayılı Türk Ceza Kanunu\n").strip().split('\n\n')
        self.assertEqual(len(out), 4, out)
        self.assertTrue(out[0].startswith("» «12.10.2004 tarihli Resmî Gazete'de» → 12.10.2004 · yalnız tarih\n→ Sayı 25611 · 12.10.2004"), out[0])
        self.assertIn('    Atıf: 12.10.2004 tarihli ve 25611 sayılı Resmî Gazete', out[0])
        self.assertIn('    Bu numarayla 4 yayın: asıl sayı + 3 mükerrer.', out[1])
        self.assertTrue(out[2].startswith('» «1 Ekim 1924 tarihli Resmî Gazete» → 01.10.1924 · uyuşmuyor'), out[2])
        self.assertEqual(out[3], '3 atıf: 0 uyuşuyor, 1 uyuşmuyor, 2 yalnız tarih, 0 çözülemedi.')
        # issue #21: ayraçlı künyenin alıntısı kapanış ayracıyla biter
        self.assertTrue(self.calistir_girdi('Resmî Gazete (12.10.2004, 25612).\n').startswith(
            '» «Resmî Gazete (12.10.2004, 25612)» → 12.10.2004/25612 · uyuşmuyor'))

    def test_metin_csv(self):
        # issue #27: --metin --csv denetim_csv()'nin baytlarını yazar (BOM yok); --csv --json ile ya da --metin olmadan hatadır
        metin = ('Bkz. Resmî Gazete (12.10.2004, 25611); 13.10.1994 tarih ve 22079 sayılı Resmî Gazete; RG 15.12.2099/99999; '
                 'Resmî Gazete 1.5.1927 sayı 588 M1')
        env = {**os.environ, 'PYTHONPATH': ortak.ALT_SUREC_PYTHONPATH}
        r = subprocess.run([sys.executable, '-B', ATIF, '--kok-url', 'https://ornek.org/', '--metin', '-', '--csv'], input=metin.encode('utf-8'),
                           capture_output=True, timeout=120, cwd=ortak.DEPO, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, A.denetim_csv(A.varsayilan().denetle(metin), 'https://ornek.org').encode('utf-8'))
        self.assertFalse(r.stdout.startswith(b'\xef\xbb\xbf'))
        satirlar = list(csv.reader(io.StringIO(r.stdout.decode('utf-8'), newline='')))
        self.assertEqual(satirlar[0], list(A.CSV_BASLIK))
        self.assertEqual([x[3] for x in satirlar[1:]], ['uyuşuyor', 'uyuşmuyor', 'çözülemedi', 'uyuşuyor'])
        self.assertEqual(satirlar[1][1], 'Resmî Gazete (12.10.2004, 25611)')
        self.assertEqual(satirlar[4][5], 'https://ornek.org/sayi/588/#m1')
        self.assertEqual(self.calistir('--metin', os.devnull, '--csv'), 'sira,alinti,atif,sonuc,atif_onerisi,baglanti\n')
        for arg in (['--metin', os.devnull, '--csv', '--json'], ['--csv', 'RG 09.11.1982/17863']):
            with self.subTest(arg=arg):
                r = subprocess.run([sys.executable, '-B', ATIF, *arg], capture_output=True, text=True, timeout=120, cwd=ortak.DEPO, env=env)
                self.assertEqual(r.returncode, 2)
                self.assertIn('--csv', r.stderr)

    def calistir_girdi(self, metin):
        r = subprocess.run([sys.executable, '-B', ATIF, '--metin', '-'], input=metin, capture_output=True, text=True, timeout=120,
                           cwd=ortak.DEPO, env={**os.environ, 'PYTHONPATH': ortak.ALT_SUREC_PYTHONPATH})
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_ice_alma_veri_okumaz(self):
        # atif.py'yi içeri almak siteyi üretmez, listeyi okumaz, ağa çıkmaz
        kod = ("import sys, atif; assert 'site_uret' not in sys.modules; "
               "assert atif.varsayilan.cache_info().currsize == 0; print('tamam')")
        r = subprocess.run([sys.executable, '-B', '-c', kod], capture_output=True, text=True, timeout=60,
                           env={**os.environ, 'PYTHONPATH': os.pathsep.join([ortak.ALT_SUREC_PYTHONPATH, ortak.BETIKLER])})
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'tamam'), r.stderr)


if __name__ == '__main__':
    unittest.main()
