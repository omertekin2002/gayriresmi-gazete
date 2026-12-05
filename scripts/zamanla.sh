#!/usr/bin/env bash
# Gayriresmî Gazete · günlük otomatik güncellemeyi zamanlar (Linux, systemd kullanıcı zamanlayıcısı; Ubuntu için yazıldı).
#
#   scripts/zamanla.sh kur [SS:DD]      # her gün SS:DD'de (İstanbul saatiyle; varsayılan 08:30) scripts/guncelle.sh --otomatik
#   scripts/zamanla.sh durum            # zamanlayıcı, son çalışma ve yerel/guncelle.log'un son satırları
#   scripts/zamanla.sh simdi            # işi hemen bir kez başlatır (arka planda; sonucu `durum` gösterir)
#   scripts/zamanla.sh kaldir           # zamanlayıcıyı kaldırır
#   scripts/zamanla.sh yazdir [SS:DD]   # kurmadan, yazılacak iki birim dosyasını ekrana basar
#
# Kurulum, bu klonun bulunduğu dizini kullanır: depoyu yalnızca bu iş için ayrı bir klon olarak tutun ve elle düzenlemeyin
# (iş her çalışmada önce `git pull --ff-only` yapar, sonra commit atıp push eder). Gerekenler: systemd, python3 ≥ 3.9, git,
# push için kayıtlı git kimlik bilgisi ve commit kimliği (git config user.name / user.email). Bilgisayar o saatte kapalıysa
# iş açılınca çalışır (Persistent=true). Oturum açılmasa da çalışsın diye `loginctl enable-linger` gerekir; kur bunu dener.
# Uyarı kanalı (GUNCELLE_UYARI) yerel/guncelle.ortam dosyasına yazılır; bkz. scripts/guncelle.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
KOK=$(pwd)
AD=gayriresmi-gazete-guncelle
BIRIM_DIZIN="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
SAAT_DILIMI=Europe/Istanbul

saat_al() {
  local s="${1:-08:30}"
  if ! [[ "$s" =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]]; then
    echo "Saat SS:DD biçiminde olmalı (ör. 08:30): $s" >&2
    exit 1
  fi
  printf '%s' "$s"
}

servis_metni() {
  cat <<EOF
[Unit]
Description=Gayriresmî Gazete günlük güncellemesi (scripts/guncelle.sh --otomatik)

[Service]
Type=oneshot
WorkingDirectory=$KOK
Environment=PYTHONUTF8=1
Environment=LANG=C.UTF-8
ExecStart=/bin/bash "$KOK/scripts/guncelle.sh" --otomatik
# 2: başka bir çalışma sürüyordu (hata sayılmaz)
SuccessExitStatus=2
TimeoutStartSec=3h
Nice=10
EOF
}

zamanlayici_metni() {
  cat <<EOF
[Unit]
Description=Gayriresmî Gazete günlük güncellemesi, her gün $1 ($SAAT_DILIMI)

[Timer]
OnCalendar=*-*-* $1:00 $SAAT_DILIMI
Persistent=true
RandomizedDelaySec=5min

[Install]
WantedBy=timers.target
EOF
}

systemd_var() {
  if ! command -v systemctl >/dev/null 2>&1 || ! systemctl --user show-environment >/dev/null 2>&1; then
    echo "systemd kullanıcı oturumuna ulaşılamadı. Bunun yerine cron kullanılabilir (crontab -e):" >&2
    echo "  CRON_TZ=$SAAT_DILIMI" >&2
    echo "  30 8 * * * cd '$KOK' && PYTHONUTF8=1 /bin/bash scripts/guncelle.sh --otomatik" >&2
    exit 1
  fi
}

on_kosullar() {
  local sorun=0
  if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
    echo "SORUN: python3 3.9 ya da daha yeni olmalı ($(python3 --version 2>&1 || echo 'python3 yok'))." >&2; sorun=1
  fi
  if ! git rev-parse --abbrev-ref --symbolic-full-name '@{u}' >/dev/null 2>&1; then
    echo "SORUN: bu dalın uzak izleme dalı yok (ör. git branch --set-upstream-to=origin/main)." >&2; sorun=1
  fi
  if [ -z "$(git config user.name || true)" ] || [ -z "$(git config user.email || true)" ]; then
    echo "SORUN: commit kimliği eksik: git config user.name \"…\" ve git config user.email \"…\"" >&2; sorun=1
  fi
  if [ -n "$(git status --porcelain -- data kanit README.md)" ]; then
    echo "SORUN: data/, kanit/ ya da README.md'de commit edilmemiş değişiklik var; iş bu durumda çalışmaz." >&2; sorun=1
  fi
  if ! command -v node >/dev/null 2>&1; then
    echo "Not: node yok; site denetimindeki JavaScript sınamaları atlanacak (isteğe bağlı: sudo apt install nodejs)."
  fi
  if [ ! -f yerel/guncelle.ortam ] || ! grep -q '^[[:space:]]*GUNCELLE_UYARI=' yerel/guncelle.ortam; then
    echo "Not: uyarı kanalı tanımlı değil (yerel/guncelle.ortam → GUNCELLE_UYARI); iş durursa yalnızca günlüğe yazılır."
  fi
  return $sorun
}

komut="${1:-}"
case "$komut" in
  yazdir)
    s=$(saat_al "${2:-}")
    echo "# $BIRIM_DIZIN/$AD.service"; servis_metni
    echo; echo "# $BIRIM_DIZIN/$AD.timer"; zamanlayici_metni "$s"
    ;;
  kur)
    s=$(saat_al "${2:-}")
    systemd_var
    on_kosullar || { echo "Önce yukarıdaki sorunları giderin; hiçbir şey kurulmadı." >&2; exit 1; }
    mkdir -p "$BIRIM_DIZIN" yerel
    servis_metni > "$BIRIM_DIZIN/$AD.service"
    zamanlayici_metni "$s" > "$BIRIM_DIZIN/$AD.timer"
    systemctl --user daemon-reload
    systemctl --user enable --now "$AD.timer"
    if [ "$(loginctl show-user "$USER" -p Linger --value 2>/dev/null || echo no)" != yes ]; then
      if ! loginctl enable-linger "$USER" 2>/dev/null; then
        echo "UYARI: oturum açık değilken de çalışması için bir kez şunu çalıştırın: sudo loginctl enable-linger $USER" >&2
      fi
    fi
    echo "Kuruldu: her gün $s ($SAAT_DILIMI) → $KOK/scripts/guncelle.sh --otomatik"
    systemctl --user list-timers "$AD.timer" --no-pager || true
    ;;
  durum)
    systemd_var
    systemctl --user list-timers "$AD.timer" --no-pager || true
    systemctl --user status "$AD.service" --no-pager -n 0 || true
    echo "Linger: $(loginctl show-user "$USER" -p Linger --value 2>/dev/null || echo bilinmiyor)"
    echo "--- yerel/guncelle.log (son 25 satır)"
    tail -n 25 yerel/guncelle.log 2>/dev/null || echo "(henüz günlük yok)"
    ;;
  simdi)
    systemd_var
    systemctl --user start --no-block "$AD.service"
    echo "Başlatıldı; birkaç dakika sonra: scripts/zamanla.sh durum"
    ;;
  kaldir)
    systemd_var
    systemctl --user disable --now "$AD.timer" 2>/dev/null || true
    rm -f "$BIRIM_DIZIN/$AD.service" "$BIRIM_DIZIN/$AD.timer"
    systemctl --user daemon-reload
    echo "Kaldırıldı."
    ;;
  *)
    sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac
