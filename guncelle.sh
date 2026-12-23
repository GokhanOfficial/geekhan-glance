#!/usr/bin/env bash
# Repodaki son hâli çeker. config, assets, gecit, .env veya docker-compose.yml değiştiyse
# ayarı doğrular ve Glance ile geçit servisini yeniden başlatır. Değişiklik yoksa sessizce çıkar.
#
#   ./guncelle.sh           yalnızca değişiklik varsa yeniden başlatır
#   ./guncelle.sh --zorla   değişiklik olmasa da yeniden başlatır
#
# Ayar hatalıysa çalışan Glance'a dokunmaz. Hatada çıkış kodu 1'dir.
set -euo pipefail

SERVIS=glance
DURUM=.guncelle.durum
KILIT=.guncelle.kilit

# cron çok kısa bir PATH verir, git de parola sorup beklememeli.
export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:${PATH:-}"
export GIT_TERMINAL_PROMPT=0

yaz() { printf '%s  %s\n' "$(date '+%F %T')" "$*"; }
konteyner() { docker compose ps -a -q | LC_ALL=C sort; }
parmak_izi() {
  find config assets gecit docker-compose.yml .env -type f -print0 |
    LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -d' ' -f1
}

# Bütün iş bir fonksiyonda: git pull bu dosyayı değiştirse de çalışan sürüm bozulmaz.
main() {
  local zorla=0 hata=0 cikti yeni eski='' once sonra
  case "${1:-}" in
    '') ;;
    --zorla) zorla=1 ;;
    *) echo "Kullanım: $0 [--zorla]" >&2; return 2 ;;
  esac

  cd -- "$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"

  exec 9>"$KILIT"
  flock -n 9 || { yaz "Önceki çalıştırma sürüyor, atlandı."; return 0; }

  [[ -f .env ]] || { yaz "HATA: .env yok. .env.example dosyasını kopyalayıp doldur."; return 1; }

  # Çekme başarısız olsa da devam eder: yerel değişiklikler (ör. .env) yine uygulanır.
  if ! cikti=$(timeout 120 git pull --ff-only --quiet 2>&1); then
    hata=1
    yaz "HATA: git pull başarısız, eldeki dosyalarla devam ediliyor: $cikti"
  fi

  yeni=$(parmak_izi)
  [[ -f $DURUM ]] && eski=$(<"$DURUM")
  if [[ $yeni == "$eski" && $zorla -eq 0 ]]; then
    return "$hata"
  fi

  if ! cikti=$(docker compose --progress quiet run --rm --no-deps -T "$SERVIS" config:validate </dev/null 2>&1); then
    yaz "HATA: ayar geçersiz, Glance yeniden başlatılmadı: $cikti"
    return 1
  fi

  # up, .env veya docker-compose.yml değiştiyse container'ı yeniden oluşturur.
  # Oluşturmadıysa restart yeter.
  once=$(konteyner)
  if ! cikti=$(docker compose up -d 2>&1); then
    yaz "HATA: docker compose up başarısız: $cikti"
    return 1
  fi
  sonra=$(konteyner)
  if [[ $once == "$sonra" ]] && ! cikti=$(docker compose restart 2>&1); then
    yaz "HATA: docker compose restart başarısız: $cikti"
    return 1
  fi

  printf '%s\n' "$yeni" >"$DURUM"
  yaz "Glance yeniden başlatıldı ($(git rev-parse --short HEAD 2>/dev/null || echo 'git yok'))."
  return "$hata"
}

main "$@"; exit $?
