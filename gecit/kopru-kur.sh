#!/usr/bin/env bash
# Köprüyü Anki'nin çalıştığı makineye, o anki kullanıcı için kurar. Root istemez, port açmaz.
# Yeniden çalıştırmak günceller. Kaldırmak: systemctl --user disable --now gecit-kopru.{path,timer}
set -euo pipefail
cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"

ortam=~/.config/gecit-kopru.env
if [[ ! -f $ortam ]]; then
  install -Dm600 /dev/stdin "$ortam" <<'ORNEK'
# Geçit servisiyle paylaşılan klasör (Syncthing ile taşınan bir yer)
KOPRU_VERI=
# Yaklaşan işlerin okunacağı not: `- [ ] 2026-12-31 Metin` satırları. Boş kalabilir.
KOPRU_NOT=
ORNEK
  echo "$ortam oluşturuldu. KOPRU_VERI'yi doldurup yeniden çalıştır."
  exit 1
fi
veri=$(sed -n 's/^KOPRU_VERI=//p' "$ortam" | tr -d '"')
[[ $veri == /* ]] || { echo "HATA: $ortam içinde KOPRU_VERI tam yol olmalı." >&2; exit 1; }

birim=~/.config/systemd/user
install -Dm755 kopru.py ~/.local/lib/gecit/kopru.py
install -Dm644 gecit-kopru.service "$birim/gecit-kopru.service"
install -Dm644 gecit-kopru.timer "$birim/gecit-kopru.timer"
sed "s|@VERI@|${veri//|/\\|}|" gecit-kopru.path | install -Dm644 /dev/stdin "$birim/gecit-kopru.path"
systemctl --user daemon-reload
systemctl --user enable --now gecit-kopru.path gecit-kopru.timer
systemctl --user start gecit-kopru.service
systemctl --user --no-pager status gecit-kopru.service | head -5
