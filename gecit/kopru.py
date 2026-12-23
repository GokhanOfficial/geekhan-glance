#!/usr/bin/env python3
"""Anki ile geçit arasındaki köprü. Anki'nin çalıştığı makinede koşar, dışarıya port açmaz.

Geçitten gelen cevapları (cevaplar.json) Anki'ye uygular, sonra sıradaki kartları
(kartlar.json) yazar. Dosyaları Syncthing taşır.

Bir cevap ancak kartın tekrar sayısı soru sorulduğu andakiyle aynıysa uygulanır:
arada telefonda çalışılmış kart ikinci kez puanlanmaz, yarıda kesilen çalışma da
aynı cevabı iki kez işlemez.
"""
import json
import os
import re
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ANKI = os.environ.get("KOPRU_ANKI", "http://127.0.0.1:8765/api")
VERI = Path(os.environ["KOPRU_VERI"])
NOT = os.environ.get("KOPRU_NOT", "")
DESTE = os.environ.get("KOPRU_DESTE", 'deck:"TUS*"')
YENI = os.environ.get("KOPRU_YENI", "tag:*onem*3* tag:*en_sik*")
PAKET = 60
SAKIN = int(os.environ.get("KOPRU_SAKIN", "40"))  # Son cevaptan bu kadar saniye sonra işler.
CALISIR = "-is:suspended -is:buried"


class AnkiHatasi(Exception):
    pass


def anki(eylem, **parametre):
    istek = urllib.request.Request(ANKI, json.dumps({"action": eylem, "version": 6, "params": parametre}).encode(),
                                   {"Content-Type": "application/json"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(istek, timeout=180) as y:
        v = json.load(y)
    if v.get("error"):
        raise AnkiHatasi(f"{eylem}: {v['error']}")
    return v["result"]


def oku(ad):
    try:
        return json.loads((VERI / ad).read_text("utf-8"))
    except FileNotFoundError:
        return {}


def esitle():
    """AnkiWeb ile eşitler. Tam eşitleme gerekiyorsa dokunmaz: o yol bir tarafı siler."""
    if os.environ.get("KOPRU_ESITLE", "1") != "1":
        return True
    gerekli = anki("syncStatus").get("required", 0)
    if gerekli not in (0, 1):  # 0 değişiklik yok, 1 olağan eşitleme
        raise SystemExit("AnkiWeb tam eşitleme istiyor. Elle çözülmeli; cevaplar bekletiliyor.")
    if gerekli:
        anki("sync")
    return True


def uygula(cevaplar):
    """Cevapları sırayla işler, (uygulanan sayısı, son numara) döner."""
    adet = son = 0
    for c in sorted(cevaplar, key=lambda c: c["no"]):
        son = c["no"]
        uygun = anki("findCards", query=f"cid:{int(c['kart'])} {DESTE} {CALISIR}")
        if not uygun or anki("cardsInfo", cards=uygun)[0]["reps"] != c["tekrar"]:
            print(f"Atlandı: {c['kart']} (kart değişmiş ya da yok)", flush=True)
            continue
        if anki("answerCards", answers=[{"cardId": c["kart"], "ease": c["sonuc"]}]) != [True]:
            raise AnkiHatasi(f"cevap işlenmedi: {c['kart']}")
        adet += 1
    return adet, son


# ------------------------------------------------------------------ kart metni

def kutu(html, sinif):
    """Verilen sınıftaki ilk div'in iç HTML'i."""
    bas = re.search(rf"""<div[^>]*class=["']?{sinif}\b[^>]*>""", html)
    if not bas:
        return ""
    derinlik = 1
    for m in re.finditer(r"<(/?)div\b[^>]*>", html[bas.end():]):
        derinlik += -1 if m[1] else 1
        if not derinlik:
            return html[bas.end():bas.end() + m.start()].strip()
    return html[bas.end():].strip()


def isaretle(html):
    return re.sub(r"""<span class=["']?cloze["']?(?: [^>]*)?>(.*?)</span>""", r"<mark>\1</mark>", html, flags=re.S)


def kart_yaz(k):
    """Anki kartını geçidin göstereceği parçalara ayırır. Görselli ve sesli kartlar atlanır (None)."""
    on, arka = (re.sub(r"<style.*?</style>", "", k[a], flags=re.S) for a in ("question", "answer"))
    if re.search(r"<img|\[sound:|\[anki:play", on + arka):
        return None
    yol = [p.strip() for p in re.sub(r"<[^>]+>", "", kutu(on, "tus-bc")).split("›") if p.strip()]
    cevap = kutu(arka, "tus-a")
    v = {
        "id": k["cardId"], "tekrar": k["reps"],
        "yol": " › ".join(dict.fromkeys([yol[0], yol[-2] if len(yol) > 2 else yol[-1]])) if yol else k["deckName"].split("::")[-1],
        "soru": isaretle(kutu(on, "tus-q") or on),
        "cevap": cevap or isaretle(kutu(arka, "tus-q") or re.split(r"<hr[^>]*id=[\"']?answer[^>]*>", arka)[-1]),
        "ek": kutu(arka, "tus-ek"), "tam": not cevap and "<mark>" in isaretle(arka),
    }
    return v if v["soru"] and v["cevap"] else None


def siradakiler():
    """Önce zamanı gelen kartlar, sonra en son çalışılan destelerden başlayarak yüksek öncelikli yeniler."""
    idler = anki("findCards", query=f"{DESTE} is:due {CALISIR}")[:PAKET]
    son_kartlar = anki("cardsInfo", cards=anki("findCards", query=f"{DESTE} rated:60"))
    desteler = dict.fromkeys(k["deckName"] for k in sorted(son_kartlar, key=lambda k: -k["mod"]))
    sorgular = [f'deck:"{d}"' for d in desteler] + [DESTE]
    for s in sorgular:
        if len(idler) >= PAKET * 2:
            break
        # Kart numarası oluşturma sırasıdır, o da kitabın sırası.
        idler += sorted(anki("findCards", query=f"{s} {YENI} is:new {CALISIR}"))[:PAKET * 2]
    bilgi = {k["cardId"]: k for k in anki("cardsInfo", cards=list(dict.fromkeys(idler))[:PAKET * 3])}
    kartlar, notlar = [], set()
    for i in dict.fromkeys(idler):
        k = bilgi.get(i)
        if k and k["note"] not in notlar and (v := kart_yaz(k)):
            notlar.add(k["note"])  # Aynı notun kardeş kartı cevabı ele verir.
            kartlar.append(v)
        if len(kartlar) == PAKET:
            break
    return kartlar


def yaklasanlar(bugun):
    """Kasadaki nottan `- [ ] 2026-12-31 Metin` satırları; önümüzdeki üç hafta."""
    try:
        metin = Path(NOT).read_text("utf-8") if NOT else ""
    except FileNotFoundError:
        return []
    v = []
    for gun, is_ in re.findall(r"^\s*- \[ \] (\d{4}-\d\d-\d\d)[:,]?\s+(.+?)\s*$", metin, re.M):
        try:
            g = date.fromisoformat(gun)
        except ValueError:
            continue
        if bugun <= g <= bugun + timedelta(days=21):
            v.append({"gun": gun, "metin": is_[:80]})
    return sorted(v, key=lambda y: y["gun"])


def yaz(paket):
    """Yalnız içerik değiştiyse yazar; Syncthing boşuna dosya taşımasın."""
    eski = oku("kartlar.json") if (VERI / "kartlar.json").exists() else {}
    if {**eski, "zaman": 0} == {**paket, "zaman": 0}:
        return False
    gecici = VERI / ".kartlar.yeni"
    gecici.write_text(json.dumps(paket, ensure_ascii=False), "utf-8")
    os.replace(gecici, VERI / "kartlar.json")
    return True


def tur():
    uygulanan = oku("kartlar.json").get("uygulanan", 0)
    bekleyen = [c for c in oku("cevaplar.json").get("cevaplar", []) if c["no"] > uygulanan]
    esitle()
    adet, son = uygula(bekleyen)
    if adet:
        esitle()
    bugun = date.today()
    sinir = (bugun - timedelta(days=20)).isoformat()
    yaz({
        "zaman": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "uygulanan": max(uygulanan, son),
        "kartlar": siradakiler(),
        "gunler": {g: n for g, n in anki("getNumCardsReviewedByDay") if g >= sinir},
        "yaklasan": yaklasanlar(bugun),
    })
    if bekleyen:
        print(f"{adet}/{len(bekleyen)} cevap Anki'ye işlendi.", flush=True)


def main():
    VERI.mkdir(mode=0o700, exist_ok=True)
    cevap = VERI / "cevaplar.json"
    while True:
        # Peş peşe cevaplar tek seferde işlensin; AnkiWeb'e kart başına bağlanılmaz.
        while cevap.exists() and time.time() - cevap.stat().st_mtime < SAKIN:
            time.sleep(2)
        onceki = cevap.stat().st_mtime_ns if cevap.exists() else 0
        tur()
        if (cevap.stat().st_mtime_ns if cevap.exists() else 0) == onceki:
            return


if __name__ == "__main__":
    main()
