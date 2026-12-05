#!/usr/bin/env bash
# Gayriresmî Gazete · bakımcının güncelleme rutini (araştırma raporu §7).
#
#   scripts/guncelle.sh [--bitis YYYY-AA-GG]   # elle: yeni sayılar → site denetimi → commit → onaylı push
#   scripts/guncelle.sh --otomatik             # gözetimsiz (zamanlanmış) çalışma; Ubuntu'da kurulumu: scripts/zamanla.sh kur
#   scripts/guncelle.sh --yeni-atla            # ağa çıkmadan: yalnızca site denetimi (+ değişiklik varsa commit)
#
# Adımlar:
#   0. (--otomatik) kilit alınır, git pull --ff-only yapılır
#   1. python3 scripts/yerel_tamamla.py yeni …  (resmigazete.gov.tr'ye Türkiye'den erişim gerekir; data/, kanit/ ve README.md yazılır)
#   2. python3 scripts/site_uret.py --denetle  (bütün site _site/'a üretilir, derleme kapıları çalışır; geçmezse durur)
#   3. git add data kanit README.md && git commit -m "Yeni sayılar: A–B"
#   4. git push (elle: yalnızca «e» yanıtıyla; --otomatik: sorusuz)
# data/, kanit/ ya da README.md'de commit edilmemiş değişiklik varsa hiçbir şey yapmadan durur: önceki bir çalışma yarıda
# kalmış ya da bir derleme kapısı geçmemiş olabilir; elle inceleyip commit edin ya da geri alın.
#
# --otomatik:
#   - Bütün çıktı yerel/guncelle.log'a eklenir (yerel/ git'e girmez).
#   - Başarısız olursa GUNCELLE_UYARI'daki kabuk komutu çalıştırılır; hata iletisi komuta $1 olarak verilir. Ekranı olmayan
#     bir bilgisayarda asıl uyarı kanalı budur (ör. e-posta ya da telefon bildirimi). Masaüstü varsa ayrıca bildirim
#     gösterilir (macOS: osascript, Linux: notify-send; GUNCELLE_BILDIRIM=0 kapatır).
#   - Ayarlar yerel/guncelle.ortam dosyasına (kabuk sözdizimi, git'e girmez) yazılabilir; varsa her çalışmada okunur. Örnek:
#       GUNCELLE_UYARI='printf "%s\n" "$1" | mail -s "Gayriresmî Gazete güncellemesi durdu" ben@ornek.org'
#   - Çıkış kodları: 0 başarı ya da yeni sayı yok · 1 hata (uyarı gider) · 2 başka bir çalışma sürüyor (uyarı gitmez).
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
# yerel ayarlar (ör. GUNCELLE_UYARI); yalnızca bu bilgisayarın sahibi yazar
if [ -f yerel/guncelle.ortam ]; then
  # shellcheck disable=SC1091
  . yerel/guncelle.ortam
fi
GUNLUK="$KOK/yerel/guncelle.log"
if [ "$OTOMATIK" = 1 ]; then
  exec >>"$GUNLUK" 2>&1
  echo "=== $(date '+%Y-%m-%d %H:%M:%S %z') guncelle.sh --otomatik başladı"
fi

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

# Aynı anda iki çalışma olmasın. Kilit, sahibi olan süreç artık çalışmıyorsa (ör. bilgisayar kapandı) devralınır.
KILIT=yerel/guncelle.kilit
if ! mkdir "$KILIT" 2>/dev/null; then
  ESKI=$(cat "$KILIT/pid" 2>/dev/null || true)
  if [ -n "$ESKI" ] && kill -0 "$ESKI" 2>/dev/null; then
    echo "Başka bir guncelle.sh çalışması sürüyor (pid $ESKI); çıkılıyor."
    exit 2
  fi
  echo "Sahipsiz kilit bulundu (pid ${ESKI:-?} çalışmıyor); devralınıyor."
fi
echo $$ > "$KILIT/pid"

bitir() {
  local kod=$?
  rm -rf "$KILIT"
  if [ "$kod" -ne 0 ] && [ "$OTOMATIK" = 1 ]; then
    local son
    son=$(grep -v '^[[:space:]]*$' "$GUNLUK" | tail -n 1 | cut -c1-300)
    uyar "Çıkış kodu $kod. Son satır: $son — ayrıntı: $GUNLUK"
  fi
  [ "$OTOMATIK" = 1 ] && echo "=== $(date '+%Y-%m-%d %H:%M:%S %z') bitti (çıkış kodu $kod)"
  exit "$kod"
}
trap bitir EXIT

if [ -n "$(git status --porcelain -- "${IZLENEN[@]}")" ]; then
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

if [ -z "$(git status --porcelain -- "${IZLENEN[@]}")" ]; then
  echo "Listede değişiklik yok (son sayı $SONRA); site denetimi ve commit atlandı."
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
git commit --quiet -m "$MESAJ"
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
