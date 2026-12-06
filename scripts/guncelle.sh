#!/usr/bin/env bash
# Gayriresmî Gazete · bakımcının güncelleme rutini (araştırma raporu §7).
#
#   scripts/guncelle.sh [--bitis YYYY-AA-GG]   # elle: yeni sayılar → site denetimi → commit → onaylı push
#   scripts/guncelle.sh --otomatik             # gözetimsiz (zamanlanmış) çalışma; Ubuntu'da kurulumu: scripts/zamanla.sh kur
#   scripts/guncelle.sh --yeni-atla            # ağa çıkmadan: yalnızca site denetimi
#
# Adımlar:
#   0. kilit alınır; (--otomatik) git pull --ff-only yapılır
#   1. python3 scripts/yerel_tamamla.py yeni …  (resmigazete.gov.tr'ye Türkiye'den erişim gerekir; data/, kanit/ ve README.md yazılır)
#   2. python3 scripts/site_uret.py --denetle  (bütün site _site/'a üretilir, derleme kapıları çalışır; geçmezse durur)
#   3. git add data kanit README.md && git commit -m "Yeni sayılar: A–B" -- data kanit README.md
#   4. git push (elle: yalnızca «e» yanıtıyla; --otomatik: sorusuz)
# data/, kanit/ ya da README.md'de commit edilmemiş değişiklik varsa hiçbir şey yapmadan durur: önceki bir çalışma yarıda
# kalmış ya da bir derleme kapısı geçmemiş olabilir; elle inceleyip commit edin ya da geri alın.
#
# --otomatik:
#   - Bütün çıktı yerel/guncelle.log'a eklenir (yerel/ git'e girmez).
#   - Önceki bir çalışmanın commit'i gönderilememişse (push başarısız), yeni sayı olmasa da bu çalışmada gönderilir.
#   - Başarısız olursa (SIGTERM ile kesilmesi dahil) GUNCELLE_UYARI'daki kabuk komutu çalıştırılır; hata iletisi komuta $1
#     olarak verilir. Ekranı olmayan bir bilgisayarda asıl uyarı kanalı budur (ör. e-posta ya da telefon bildirimi). Masaüstü
#     varsa ayrıca bildirim gösterilir (macOS: osascript, Linux: notify-send; GUNCELLE_BILDIRIM=0 kapatır).
#   - Ayarlar yerel/guncelle.ortam dosyasına (kabuk sözdizimi, git'e girmez) yazılabilir; varsa her çalışmada okunur. Örnek:
#       GUNCELLE_UYARI='printf "%s\n" "$1" | mail -s "Gayriresmî Gazete güncellemesi durdu" ben@ornek.org'
#   - Çıkış kodları: 0 başarı ya da yeni sayı yok · 2 başka bir çalışma sürüyor (uyarı gitmez) · başka her kod hata (uyarı
#     gider; 2 ile biten bir komut 1'e çevrilir, çünkü zamanla.sh'nin kurduğu birim 2'yi başarı sayar).
set -euo pipefail
cd "$(dirname "$0")/.."
KOK=$(pwd)
IZLENEN=(data kanit README.md)

OTOMATIK=0
YENI=1
ARGS=()
for a in "$@"; do
  case "$a" in
    --otomatik) OTOMATIK=1 ;;
    --yeni-atla) YENI=0 ;;
    *) ARGS+=("$a") ;;
  esac
done

mkdir -p yerel
GUNLUK="$KOK/yerel/guncelle.log"

uyar() {   # $1: hata iletisi
  echo "HATA: $1" >&2
  [ "$OTOMATIK" = 1 ] || return 0
  if [ "${GUNCELLE_BILDIRIM:-1}" != 0 ]; then
    local kisa
    kisa=$(printf '%s' "$1" | tr '"\\' "''" | cut -c1-220)
    if command -v osascript >/dev/null 2>&1; then
      osascript -e "display notification \"$kisa\" with title \"Gayriresmî Gazete güncellemesi durdu\"" >/dev/null 2>&1 || true
    elif command -v notify-send >/dev/null 2>&1; then
      notify-send "Gayriresmî Gazete güncellemesi durdu" "$kisa" >/dev/null 2>&1 || true
    fi
  fi
  if [ -n "${GUNCELLE_UYARI:-}" ]; then
    sh -c "$GUNCELLE_UYARI" guncelle "$1" || echo "UYARI: GUNCELLE_UYARI komutu başarısız oldu" >&2
  fi
}

MESGUL=0   # 1: başka bir çalışma sürüyor; bu çalışma hiçbir şey yapmadan 2 ile çıkar

bitir() {
  local kod=$?
  trap '' TERM INT HUP  # ikinci bir sinyal uyarıyı yarıda bırakmasın (yok sayma uyarı komutuna da geçer)
  exec 9>&-             # kilit bırakılır; uyarı komutunun başlattığı süreçler onu tutmasın
  if [ "$MESGUL" = 1 ]; then
    kod=2
  else
    if [ "$kod" -eq 2 ]; then kod=1; fi
    if [ "$kod" -ne 0 ] && [ "$OTOMATIK" = 1 ]; then
      local son
      son=$(grep -v '^[[:space:]]*$' "$GUNLUK" 2>/dev/null | tail -n 1 | cut -c1-300 || true)
      uyar "Çıkış kodu $kod. Son satır: $son — ayrıntı: $GUNLUK"
    fi
  fi
  if [ "$OTOMATIK" = 1 ]; then echo "=== $(date '+%Y-%m-%d %H:%M:%S %z') bitti (çıkış kodu $kod)"; fi
  exit "$kod"
}
trap bitir EXIT
# Sinyalle kesilen bir çalışma (systemd'nin TimeoutStartSec'i, kapanış) başarı gibi görünmesin: bitir sıfırdan farklı kod görür
trap 'exit 143' TERM
trap 'exit 130' INT
trap 'exit 129' HUP

if [ "$OTOMATIK" = 1 ]; then
  exec >>"$GUNLUK" 2>&1
  echo "=== $(date '+%Y-%m-%d %H:%M:%S %z') guncelle.sh --otomatik başladı"
  export GIT_TERMINAL_PROMPT=0   # git hiçbir zaman parola sorup beklemesin
fi

# yerel ayarlar (ör. GUNCELLE_UYARI); yalnızca bu bilgisayarın sahibi yazar
if [ -f yerel/guncelle.ortam ]; then
  # shellcheck disable=SC1091
  . yerel/guncelle.ortam
fi

# Aynı anda iki çalışma olmasın. Kilit, yerel/guncelle.flock üzerinde fd 9'un tuttuğu flock(2) kilididir (Python'un fcntl'i
# ile alınır; Linux'ta da macOS'ta da çalışır). fd 9 kapanınca, süreç ölse ya da bilgisayar kapansa bile, kendiliğinden
# bırakılır. git'in arka planda bıraktığı süreçler (ör. git gc --auto) kilidi tutmasın diye git'e fd 9 verilmez.
git() { command git "$@" 9>&-; }
exec 9>yerel/guncelle.flock
KILIT_KODU=0
command python3 -c 'import fcntl, sys
try:
    fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    sys.exit(75)' || KILIT_KODU=$?
if [ "$KILIT_KODU" = 75 ]; then
  echo "Başka bir guncelle.sh çalışması sürüyor; çıkılıyor."
  MESGUL=1
  exit 2
elif [ "$KILIT_KODU" != 0 ]; then
  echo "Kilit alınamadı (yerel/guncelle.flock, çıkış kodu $KILIT_KODU)."
  exit 1
fi

DEGISEN=$(git status --porcelain -- "${IZLENEN[@]}")
if [ -n "$DEGISEN" ]; then
  echo "data/, kanit/ ya da README.md'de commit edilmemiş değişiklik var; önce onları ele alın:"
  git status --short -- "${IZLENEN[@]}"
  exit 1
fi

if [ "$OTOMATIK" = 1 ]; then
  git pull --ff-only --quiet
fi

ONCE=$(python3 scripts/olgular.py son | cut -d' ' -f1)
if [ "$YENI" = 1 ]; then
  python3 scripts/yerel_tamamla.py yeni ${ARGS[@]+"${ARGS[@]}"}
fi
SONRA=$(python3 scripts/olgular.py son | cut -d' ' -f1)

DEGISEN=$(git status --porcelain -- "${IZLENEN[@]}")
if [ -z "$DEGISEN" ]; then
  if [ "$YENI" = 0 ]; then
    python3 scripts/site_uret.py --denetle
    echo "Listede değişiklik yok (son sayı $SONRA); commit atılmadı."
  else
    echo "Listede değişiklik yok (son sayı $SONRA); site denetimi ve commit atlandı."
  fi
  if [ "$OTOMATIK" = 1 ]; then
    BEKLEYEN=$(git rev-list --count '@{u}..HEAD')
    if [ "$BEKLEYEN" -gt 0 ]; then
      git push --quiet
      echo "Önceki bir çalışmadan gönderilmemiş $BEKLEYEN commit gönderildi (git push)."
    fi
  fi
  exit 0
fi

python3 scripts/site_uret.py --denetle

if [ "$SONRA" != "$ONCE" ]; then
  MESAJ="Yeni sayılar: $((ONCE + 1))–$SONRA"
  [ "$((ONCE + 1))" = "$SONRA" ] && MESAJ="Yeni sayı: $SONRA"
else
  MESAJ="Listeyi güncelle (son sayı $SONRA)"
fi
git add -- "${IZLENEN[@]}"
git commit --quiet -m "$MESAJ" -- "${IZLENEN[@]}"   # yalnızca bu yollar; başka hazırlanmış (staged) değişiklik commit'e girmez
echo "Commit atıldı: $MESAJ"

if [ "$OTOMATIK" = 1 ]; then
  git push --quiet
  echo "Gönderildi (git push)."
elif [ -t 0 ]; then
  read -r -p "Gönderilsin mi (git push)? [e/H] " YANIT || YANIT=
  case "$YANIT" in
    e|E|evet|Evet) git push ;;
    *) echo "Gönderilmedi. Hazır olunca: git push" ;;
  esac
else
  echo "Gönderilmedi (etkileşimsiz çalışma; --otomatik verilmedi). Hazır olunca: git push"
fi
