#!/usr/bin/env python3
"""home.geekhan.com'un kişisel veri servisi. Yalnız standart kütüphane kullanır.

Kendi parolası, anahtarı veya yönetici hesabı yoktur. Tarayıcının Kratos oturum
çerezini doğrular, yalnız GECIT_SAHIP kimliğini içeri alır ve veriyi sahibin kendi
oturumuyla ister. Kratos cevap vermezse kimse giremez.

  GET  /gecit/saglik       konteyner sağlık kontrolü
  GET  /gecit/dogrula      Traefik forwardAuth
  GET  /gecit/api/ders     GeekDers: yarım kalanlar, son 14 gün
  GET  /gecit/api/izleme   GeekMovie: yarım kalanlar, son 14 gün
  GET  /gecit/api/kota     Kota paneli: kalan yüzdeler
  GET  /gecit/api/kart     Anki: son 14 gün, yaklaşan işler
  GET  /gecit/api/kartlar  Sıradaki kartlar ve bugünkü cevap sayısı
  POST /gecit/api/cevap    Bir kartın cevabı
"""
import hashlib
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html import escape
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit
from zoneinfo import ZoneInfo

TUR = 7
GUN_SAYISI = 14
SONUCLAR = {"bilemedim": 1, "bildim": 3}  # Anki'de Tekrar ve İyi
EN_COK_BAYT = 8 * 1024 * 1024


class Ayar:
    def __init__(self, ortam=os.environ):
        al = lambda ad, varsayilan: ortam.get(ad, "").strip().rstrip("/") or varsayilan
        self.sahip = al("GECIT_SAHIP", "")
        self.kratos = al("GECIT_KRATOS", "http://ory-kratos:4433")
        self.ders = al("GECIT_DERS", "http://geektus-arsivi:8000")
        self.izleme = al("GECIT_IZLEME", "http://geekmovie-arsivi-app-1:8080")
        self.kota = al("GECIT_KOTA", "")
        self.giris = al("GECIT_GIRIS", "https://auth.geekhan.com/login")
        self.ana = al("GECIT_ANA", "https://home.geekhan.com")
        self.ders_adres = al("GECIT_DERS_ADRES", "https://ders.geekhan.com")
        self.izleme_adres = al("GECIT_IZLEME_ADRES", "https://movie.geekhan.com")
        self.veri = Path(al("GECIT_VERI", "/veri"))
        self.bolge = ZoneInfo(al("TZ", "Europe/Istanbul"))


class KaynakHatasi(Exception):
    """Bir kaynaktan veri alınamadı. Metni kullanıcıya gösterilir, sır içermez."""


class Yonlendirme(urllib.request.HTTPRedirectHandler):
    """Oturum çerezi başka adrese taşınmasın diye yönlendirmeler izlenmez."""

    def redirect_request(self, *_):
        return None


ACICI = urllib.request.build_opener(urllib.request.ProxyHandler({}), Yonlendirme)


def getir(adres, basliklar, sure):
    """(durum, gövde) döner. Ulaşılamazsa KaynakHatasi."""
    istek = urllib.request.Request(adres, headers={"Accept": "application/json", **basliklar})
    try:
        with ACICI.open(istek, timeout=sure) as y:
            durum, ham = y.status, y.read(EN_COK_BAYT + 1)
    except urllib.error.HTTPError as h:
        with h:
            durum, ham = h.code, h.read(EN_COK_BAYT + 1)
    except (OSError, ValueError) as h:
        raise KaynakHatasi("ulaşılamadı") from h
    if len(ham) > EN_COK_BAYT:
        raise KaynakHatasi("yanıt çok büyük")
    try:
        return durum, json.loads(ham)
    except ValueError:
        return durum, None


# ------------------------------------------------------------------ kimlik

def oturum_cerezi(baslik):
    """Yalnız Kratos oturum çerezi; istekteki diğer çerezler hiçbir yere gitmez."""
    parcalar = (p.strip() for p in (baslik or "").split(";"))
    return "; ".join(p for p in parcalar if p.startswith("ory_kratos_session=") and len(p) > 19)


class Kimlik:
    SAHIP, YOK, IKINCI_ADIM, BASKASI, HATA = "sahip", "yok", "ikinci_adim", "baskasi", "hata"
    SURE = 30

    def __init__(self, ayar):
        self.ayar, self.kilit, self.gecerli = ayar, threading.Lock(), {}

    def bak(self, cerez):
        if not self.ayar.sahip:
            return self.HATA
        if not cerez:
            return self.YOK
        anahtar = hashlib.sha256(cerez.encode("utf-8", "surrogateescape")).digest()
        with self.kilit:
            if self.gecerli.get(anahtar, 0) > time.time():
                return self.SAHIP
        try:
            durum, v = getir(self.ayar.kratos + "/sessions/whoami", {"Cookie": cerez}, 5)
        except KaynakHatasi:
            return self.HATA
        if durum == 403 and isinstance(v, dict) and (v.get("error") or {}).get("id") == "session_aal2_required":
            return self.IKINCI_ADIM
        if durum in (401, 403):
            return self.YOK
        if durum != 200 or not isinstance(v, dict):
            return self.HATA
        kimlik = v.get("identity") or {}
        if v.get("active") is not True or kimlik.get("state", "active") != "active":
            return self.YOK
        if kimlik.get("id") != self.ayar.sahip:
            return self.BASKASI
        biter = time.time() + self.SURE
        if (an := zaman(v.get("expires_at"))) is not None:
            biter = min(biter, an.timestamp())
        with self.kilit:
            self.gecerli = {a: b for a, b in self.gecerli.items() if b > time.time()}
            self.gecerli[anahtar] = biter
        return self.SAHIP


# ------------------------------------------------------------------ yardımcılar

def zaman(metin):
    try:
        t = datetime.fromisoformat(metin)
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def son_gunler(sayilar, bugun):
    gunler = [bugun - timedelta(days=n) for n in range(GUN_SAYISI - 1, -1, -1)]
    return [{"gun": g.isoformat(), "deger": sayilar.get(g.isoformat(), 0)} for g in gunler]


def kalan_sure(saniye):
    dk = max(1, round(saniye / 60))
    return f"{dk // 60} sa {dk % 60} dk kaldı" if dk >= 60 and dk % 60 else f"{dk // 60} sa kaldı" if dk >= 60 else f"{dk} dk kaldı"


class Temizleyici(HTMLParser):
    """Kart metnini izinli etiketlere indirir; bütün öznitelikler düşer."""
    IZINLI = {"b", "strong", "i", "em", "u", "sub", "sup", "mark", "ul", "ol", "li", "p", "div", "table", "tbody", "thead", "tr", "td", "th"}
    ATLA = {"script", "style", "template", "iframe", "object", "svg", "math", "textarea", "title", "noscript"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cikti, self.acik, self.atlanan = [], [], 0

    def handle_starttag(self, ad, _):
        if ad in self.ATLA:
            self.atlanan += 1
        elif not self.atlanan and ad == "br":
            self.cikti.append("<br>")
        elif not self.atlanan and ad in self.IZINLI:
            self.cikti.append(f"<{ad}>")
            self.acik.append(ad)

    def handle_startendtag(self, ad, oz):
        if ad == "br":
            self.handle_starttag(ad, oz)

    def handle_endtag(self, ad):
        if ad in self.ATLA:
            self.atlanan = max(0, self.atlanan - 1)
        elif not self.atlanan and ad in self.acik:
            while (son := self.acik.pop()) != ad:
                self.cikti.append(f"</{son}>")
            self.cikti.append(f"</{ad}>")

    def handle_data(self, metin):
        if not self.atlanan:
            self.cikti.append(escape(metin, quote=False))


def temizle(html):
    t = Temizleyici()
    t.feed(str(html or ""))
    t.close()
    return "".join(t.cikti + [f"</{ad}>" for ad in reversed(t.acik)]).strip()


# ------------------------------------------------------------------ kaynaklar

class Kaynaklar:
    def __init__(self, ayar):
        self.ayar = ayar
        self.onbellek, self.kilitler = {}, {ad: threading.Lock() for ad in ("ders", "izleme", "kota")}
        self.havuz = ThreadPoolExecutor(6)

    def bugun(self):
        return datetime.now(self.ayar.bolge).date()

    def al(self, ad, cerez):
        """Kaynak başına kısa önbellek. Aynı anda gelen istekler tek çağrıyı paylaşır."""
        sure = {"ders": 60, "izleme": 180, "kota": 120}[ad]
        with self.kilitler[ad]:
            biter, veri = self.onbellek.get(ad, (0, None))
            if biter < time.monotonic():
                veri = getattr(self, ad)(cerez)
                self.onbellek[ad] = (time.monotonic() + sure, veri)
        return veri

    def _site(self, adres, cerez, sure=15):
        durum, v = getir(adres, {"Cookie": cerez, "X-UI-Language": "tr", "Accept-Language": "tr"}, sure)
        if durum != 200 or not isinstance(v, dict):
            raise KaynakHatasi(f"HTTP {durum}")
        return v

    def ders(self, cerez):
        v = self._site(self.ayar.ders + "/api/study/overview", cerez)
        devam = []
        for d in v.get("continue_items") or []:
            toplam, yer = d.get("duration_seconds") or 0, d.get("position_seconds") or 0
            devam.append({
                "baslik": d["title"],
                "alt": ", ".join(filter(None, (d.get("set_name"), d.get("topic_name")))),
                "adres": f"{self.ayar.ders_adres}/player/{int(d['video_id'])}",
                "oran": round(yer / toplam * 100, 1) if toplam else 0,
                "kalan": kalan_sure(toplam - yer) if toplam > yer else "",
            })
        sayilar = {g["date"]: round(g.get("watch_seconds") or 0) for g in v.get("recent_days") or []}
        return {"devam": devam[:2], "gunler": son_gunler(sayilar, self.bugun())}

    def izleme(self, cerez):
        kok = self.ayar.izleme + "/api/user"
        suren = self.havuz.submit(self._site, kok + "/continue-watching?limit=3", cerez)
        izlenen = self._site(kok + "/lists/watched/items", cerez)
        devam = []
        for d in suren.result().get("items") or []:
            # GeekMovie'nin kendi "izlemeye devam et" bağlantısıyla aynı kurulur (progressHref):
            # tür yazılmazsa site başlığı bulamaz.
            sezon, bolum = d.get("season") or 0, d.get("episode") or 0
            if d.get("completed") and d.get("next_season") and d.get("next_episode"):
                sezon, bolum = d["next_season"], d["next_episode"]
            soru = {"type": d["media_type"]} | ({"season": sezon, "ep": bolum} if bolum > 0 else {})  # sezon 0: özel bölümler
            kalan = (d.get("duration_seconds") or 0) - (d.get("position_seconds") or 0)
            devam.append({
                "tur": {"movie": "Film", "anime": "Anime"}.get(d["media_type"], "Dizi"),
                "baslik": d.get("title") or "Adsız",
                "alt": (f"{sezon}. sezon {bolum}. bölüm" if sezon else f"Özel bölüm {bolum}") if "ep" in soru else kalan_sure(kalan) if kalan > 0 else "",
                "adres": f"{self.ayar.izleme_adres}/media/{quote(str(d['media_id']), safe=':')}?{urlencode(soru)}",
                "oran": 0 if d.get("completed") else d.get("progress_percent") or 0,
            })
        sayilar = {}
        for d in izlenen.get("items") or []:
            if t := zaman(d.get("added_at")):
                g = t.astimezone(self.ayar.bolge).date().isoformat()
                sayilar[g] = sayilar.get(g, 0) + 1
        return {"devam": devam[:2], "gunler": son_gunler(sayilar, self.bugun())}

    def kota(self, _):
        if not self.ayar.kota:
            raise KaynakHatasi("GECIT_KOTA tanımlı değil")
        baslik = {"X-Quota-Request": "1"}
        durum, v = getir(self.ayar.kota + "/api/providers", baslik, 10)
        if durum != 200 or not isinstance(v, dict):
            raise KaynakHatasi(f"HTTP {durum}")

        def biri(s):
            try:
                # Panel taze değilse sağlayıcıya sorar; bu yarım dakika sürebilir.
                durum, k = getir(f"{self.ayar.kota}/api/quota?{urlencode({'provider': s['id']})}", baslik, 60)
            except KaynakHatasi:
                durum, k = 0, None
            pencereler = ((k or {}).get("data") or {}).get("windows") or [] if durum == 200 else []
            return {"ad": s["name"], "pencereler": [
                {"ad": p["label"], "kalan": max(0, min(100, float(p["remainingPercent"]))), "yenilenme": p.get("resetsAt")}
                for p in pencereler if p.get("remainingPercent") is not None]}

        return {"hizmetler": list(self.havuz.map(biri, v.get("providers") or []))}


# ------------------------------------------------------------------ kartlar

class Kartlar:
    """Anki köprüsüyle iki dosya üzerinden konuşur; her dosyayı tek taraf yazar.

    kartlar.json   köprü yazar: sıradaki kartlar, sayılar, işlenen son cevap (uygulanan)
    cevaplar.json  bu servis yazar: bekleyen cevaplar ve bugün cevaplananlar
    """

    def __init__(self, ayar):
        self.ayar, self.kilit = ayar, threading.Lock()

    def _oku(self, ad, bos):
        try:
            v = json.loads((self.ayar.veri / ad).read_text("utf-8"))
        except FileNotFoundError:
            return bos
        except (OSError, ValueError) as h:
            raise KaynakHatasi(f"{ad} okunamadı") from h
        if not isinstance(v, dict):
            raise KaynakHatasi(f"{ad} bozuk")
        return v

    def _durum(self):
        paket = self._oku("kartlar.json", {})
        c = self._oku("cevaplar.json", {})
        # Gün, Anki'deki gibi 04.00'te döner.
        gun = (datetime.now(self.ayar.bolge) - timedelta(hours=4)).date().isoformat()
        bugun = c.get("bugun") or [] if c.get("gun") == gun else []
        uygulanan = paket.get("uygulanan") or 0
        bekleyen = [x for x in c.get("cevaplar") or [] if x["no"] > uygulanan]
        return paket, gun, bugun, bekleyen, max([uygulanan, *(x["no"] for x in c.get("cevaplar") or [])])

    def siradaki(self):
        with self.kilit:
            paket, gun, bugun, bekleyen, _ = self._durum()
        cevaplanan = {*bugun, *(f"{x['kart']}:{x['tekrar']}" for x in bekleyen)}
        sira = [k for k in paket.get("kartlar") or [] if f"{k['id']}:{k['tekrar']}" not in cevaplanan]
        return {"gun": gun, "sayi": len(bugun), "kartlar": [
            {"id": k["id"], "tekrar": k["tekrar"], "yol": k["yol"], "tam": bool(k.get("tam")),
             "soru": temizle(k["soru"]), "cevap": temizle(k["cevap"]), "ek": temizle(k.get("ek"))}
            for k in sira[:TUR - len(bugun) % TUR]]}

    def cevapla(self, kart, tekrar, sonuc):
        with self.kilit:
            _, gun, bugun, bekleyen, son_no = self._durum()
            anahtar = f"{kart}:{tekrar}"
            if anahtar not in bugun:
                bugun = [*bugun, anahtar]
                simdi = datetime.now(timezone.utc)
                # Milisaniye: dosya kaybolsa bile numara köprünün gördüğünden küçük kalmaz.
                bekleyen.append({"no": max(son_no + 1, int(simdi.timestamp() * 1000)), "kart": kart, "tekrar": tekrar,
                                 "sonuc": SONUCLAR[sonuc], "zaman": simdi.isoformat(timespec="seconds")})
                hedef = self.ayar.veri / "cevaplar.json"
                gecici = hedef.with_name(".cevaplar.yeni")
                with open(gecici, "w", encoding="utf-8") as d:
                    json.dump({"gun": gun, "bugun": bugun, "cevaplar": bekleyen}, d, ensure_ascii=False)
                    d.flush()
                    os.fsync(d.fileno())
                os.replace(gecici, hedef)
            return {"sayi": len(bugun)}

    def ozet(self, bugun):
        paket = self._oku("kartlar.json", None)
        if paket is None:
            raise KaynakHatasi("kart köprüsü henüz veri göndermedi")
        with self.kilit:
            bekleyen = self._durum()[3]
        # Köprü durduysa cevaplar burada birikir; sessiz kalmasın.
        yas = datetime.now(timezone.utc) - zaman(bekleyen[0]["zaman"]) if bekleyen else timedelta()
        return {"gunler": son_gunler(paket.get("gunler") or {}, bugun),
                "geciken_saat": int(yas.total_seconds() // 3600) if yas >= timedelta(hours=2) else 0,
                "yaklasan": [y for y in paket.get("yaklasan") or [] if y["gun"] >= bugun.isoformat()][:3]}


# ------------------------------------------------------------------ HTTP

def isleyici(ayar):
    kimlik, kaynaklar, kartlar = Kimlik(ayar), Kaynaklar(ayar), Kartlar(ayar)

    class Isleyici(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version, sys_version = "gecit", ""
        timeout = 75

        def log_message(self, *_):
            pass  # Erişim kaydını Traefik tutar.

        def gonder(self, durum, govde=b"", tur="application/json; charset=utf-8", **basliklar):
            if not isinstance(govde, bytes):
                govde = json.dumps(govde, ensure_ascii=False).encode()
            self.send_response(durum)
            for ad, deger in {"Content-Type": tur, "Content-Length": str(len(govde)), "Cache-Control": "no-store",
                              "X-Content-Type-Options": "nosniff", "Cross-Origin-Resource-Policy": "same-origin", **basliklar}.items():
                self.send_header(ad, deger)
            self.end_headers()
            self.wfile.write(govde)

        def cerez(self):
            return oturum_cerezi("; ".join(self.headers.get_all("Cookie") or []))

        def do_GET(self):
            yol = urlsplit(self.path).path
            if yol == "/gecit/saglik":
                return self.gonder(200, {"durum": "iyi"})
            if yol == "/gecit/dogrula":
                return self.dogrula()
            ad = yol.removeprefix("/gecit/api/")
            if ad == yol or ad not in ("ders", "izleme", "kota", "kart", "kartlar"):
                return self.gonder(404, {"hata": "yok"})
            if self.izinli():
                self.calistir({"kart": lambda: kartlar.ozet(kaynaklar.bugun()), "kartlar": kartlar.siradaki}.get(ad)
                              or (lambda: kaynaklar.al(ad, self.cerez())))

        def do_POST(self):
            # Gövde her durumda okunur; yoksa bağlantıdaki sonraki istek bozulur.
            try:
                boy = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                boy = -1
            if not 0 <= boy <= 1024:
                self.close_connection = True
                return self.gonder(413, {"hata": "gövde çok büyük"}, Connection="close")
            ham = self.rfile.read(boy)
            if urlsplit(self.path).path != "/gecit/api/cevap":
                return self.gonder(404, {"hata": "yok"})
            if not self.izinli():
                return
            try:
                v = json.loads(ham)
                kart, tekrar, sonuc = v["kart"], v["tekrar"], v["sonuc"]
                if type(kart) is not int or type(tekrar) is not int or kart <= 0 or tekrar < 0 or sonuc not in SONUCLAR:
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                return self.gonder(400, {"hata": "geçersiz cevap"})
            self.calistir(lambda: kartlar.cevapla(kart, tekrar, sonuc))

        def izinli(self):
            # Özel başlığı başka bir site ancak CORS izniyle gönderebilir, o izin hiç verilmez.
            if self.headers.get("X-Gecit") != "1":
                self.gonder(403, {"hata": "başlık eksik"})
                return False
            kim = kimlik.bak(self.cerez())
            if kim != Kimlik.SAHIP:
                self.gonder({Kimlik.HATA: 503, Kimlik.BASKASI: 403}.get(kim, 401), {"hata": kim})
                return False
            return True

        def calistir(self, is_):
            try:
                self.gonder(200, is_())
            except KaynakHatasi as h:
                print(f"KAYNAK {urlsplit(self.path).path}: {h}", file=sys.stderr, flush=True)
                self.gonder(502, {"hata": str(h)})
            except (BrokenPipeError, ConnectionResetError):
                raise
            except Exception as h:  # Beklenmeyen veri tek paneli bozar, servisi değil.
                print(f"HATA {urlsplit(self.path).path}: {type(h).__name__}", file=sys.stderr, flush=True)
                self.gonder(502, {"hata": "beklenmeyen yanıt"})

        def dogrula(self):
            kim = kimlik.bak(self.cerez())
            if kim == Kimlik.SAHIP:
                return self.gonder(200)
            if kim == Kimlik.HATA:
                return self.sayfa(503, "Oturum denetlenemiyor", "Giriş sunucusuna ulaşılamadı. Birazdan yeniden dene.")
            if kim == Kimlik.BASKASI:
                return self.sayfa(403, "Bu sayfa kişisel", "Giriş yaptığın hesabın bu sayfaya izni yok.")
            sayfa_mi = self.headers.get("X-Forwarded-Method", "GET") == "GET" and (
                self.headers.get("Sec-Fetch-Mode") == "navigate" or
                "Sec-Fetch-Mode" not in self.headers and "text/html" in self.headers.get("Accept", ""))
            if not sayfa_mi:
                return self.gonder(401, {"hata": kim})
            yol = self.headers.get("X-Forwarded-Uri", "/")
            # "//baska.site" ana adrese eklenince de aynı sitede kalır, yine de elenir.
            yol = yol if yol.startswith("/") and not yol.startswith("//") else "/"
            soru = {"return_to": ayar.ana + yol} | ({"aal": "aal2"} if kim == Kimlik.IKINCI_ADIM else {})
            self.gonder(302, Location=f"{ayar.giris}?{urlencode(soru)}")

        def sayfa(self, durum, baslik, metin):
            self.gonder(durum, f"""<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{baslik}</title><style>:root{{color-scheme:light dark}}body{{font:16px/1.5 system-ui;display:grid;place-content:center;min-height:90vh;margin:0 24px}}</style>
<h1>{baslik}</h1><p>{metin}</p></html>""".encode(), "text/html; charset=utf-8")

    return Isleyici


class Sunucu(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, *_):
        if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            super().handle_error(*_)


if __name__ == "__main__":
    ayar = Ayar()
    if not ayar.sahip:
        print("UYARI: GECIT_SAHIP boş, kimse giremez.", file=sys.stderr, flush=True)
    Sunucu(("", 8080), isleyici(ayar)).serve_forever()
