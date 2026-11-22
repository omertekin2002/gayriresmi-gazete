#!/usr/bin/env bash
# Gayriresmî Gazete · bakımcının tek komutluk güncelleme rutini (araştırma raporu §7).
#
#   scripts/guncelle.sh [--bitis YYYY-AA-GG]     # yeni sayıları ekler, siteyi denetler, commit atar, onay alıp gönderir
#   scripts/guncelle.sh --yeni-atla              # ağa çıkmadan: yalnızca site denetimi + (değişiklik varsa) commit
#
# Adımlar:
#   1. python3 scripts/yerel_tamamla.py yeni …   (resmigazete.gov.tr'ye Türkiye'den erişim gerekir; data/ ve README.md yazılır)
#   2. python3 scripts/site_uret.py --denetle     (bütün site _site/'a üretilir, derleme kapıları çalışır; geçmezse durur)
#   3. git add data README.md && git commit -m "Yeni sayılar: A–B"
#   4. git push (yalnızca «e» yanıtıyla)
# Çalışma ağacında data/ ya da README.md'de commit edilmemiş değişiklik varsa hiçbir şey yapmadan durur.
set -euo pipefail
cd "$(dirname "$0")/.."

YENI=1
ARGS=()
for a in "$@"; do
  case "$a" in
    --yeni-atla) YENI=0 ;;
    *) ARGS+=("$a") ;;
  esac
done

if [ -n "$(git status --porcelain -- data README.md)" ]; then
  echo "data/ ya da README.md'de commit edilmemiş değişiklik var; önce onları ele alın:" >&2
  git status --short -- data README.md >&2
  exit 1
fi

ONCE=$(python3 scripts/olgular.py son | cut -d' ' -f1)
if [ "$YENI" = 1 ]; then
  python3 scripts/yerel_tamamla.py yeni ${ARGS[@]+"${ARGS[@]}"}
fi
SONRA=$(python3 scripts/olgular.py son | cut -d' ' -f1)

python3 scripts/site_uret.py --denetle

if [ -z "$(git status --porcelain -- data README.md)" ]; then
  echo "Listede değişiklik yok (son sayı $SONRA); commit atılmadı."
  exit 0
fi

if [ "$SONRA" != "$ONCE" ]; then
  MESAJ="Yeni sayılar: $((ONCE + 1))–$SONRA"
  [ "$((ONCE + 1))" = "$SONRA" ] && MESAJ="Yeni sayı: $SONRA"
else
  MESAJ="Listeyi güncelle (son sayı $SONRA)"
fi
git add data README.md
git commit -m "$MESAJ"
echo "Commit atıldı: $MESAJ"

read -r -p "Gönderilsin mi (git push)? [e/H] " YANIT
case "$YANIT" in
  e|E|evet|Evet) git push ;;
  *) echo "Gönderilmedi. Hazır olunca: git push" ;;
esac
