"""python3 -m unittest discover gecit"""
import http.client
import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import sunucu

SAHIP = "11111111-2222-3333-4444-555555555555"
CEREZ = "ory_kratos_session=sahip"


class Sahte:
    """Kratos, GeekDers, GeekMovie ve kota panelini tek adreste taklit eder."""

    def __init__(self):
        self.istekler, self.bozuk, self.kaydir = [], set(), 0
        dis = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *_): pass

            def do_GET(self):
                yol = urlsplit(self.path).path
                dis.istekler.append((yol, dict(self.headers)))
                durum, v = dis.cevap(yol, self.path, self.headers)
                govde = v if isinstance(v, bytes) else json.dumps(v).encode()
                self.send_response(durum)
                self.send_header("Content-Length", str(len(govde)))
                self.end_headers()
                self.wfile.write(govde)

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.http.serve_forever, args=(.02,), daemon=True).start()
        self.adres = f"http://127.0.0.1:{self.http.server_port}"

    def cevap(self, yol, tam, baslik):
        if yol in self.bozuk:
            return 500, b"<html>"
        if yol == "/sessions/whoami":
            c = baslik.get("Cookie", "")
            oturum = {"active": True, "expires_at": "2099-01-01T00:00:00Z", "identity": {"id": SAHIP, "state": "active"}}
            if c == CEREZ: return 200, oturum
            if c.endswith("=baska"): return 200, oturum | {"identity": {"id": "baska", "state": "active"}}
            if c.endswith("=pasif"): return 200, oturum | {"active": False}
            if c.endswith("=kapali"): return 200, oturum | {"identity": {"id": SAHIP, "state": "inactive"}}
            if c.endswith("=yarim"): return 403, {"error": {"id": "session_aal2_required"}}
            return 401, {"error": {"code": 401}}
        bugun = datetime.now(sunucu.ZoneInfo("Europe/Istanbul"))
        if yol == "/api/study/overview":
            return 200, {"streak": {"current": 0}, "continue_items": [
                {"video_id": 41, "title": "Özefagus <Hastalıkları>", "duration_seconds": 3000, "position_seconds": 1200, "set_name": "Dahiliye", "topic_name": None},
                {"video_id": 42, "title": "Süresiz", "duration_seconds": 0, "position_seconds": 0},
                {"video_id": 43, "title": "Üçüncü", "duration_seconds": 10, "position_seconds": 1}],
                "recent_days": [{"date": bugun.date().isoformat(), "watch_seconds": 1800.4}, {"date": "2020-01-01", "watch_seconds": 99}]}
        if yol == "/api/user/continue-watching":
            return 200, {"items": [
                {"media_id": "tmdb:serie:1", "media_type": "serie", "season": 2, "episode": 3, "progress_percent": 40.5, "completed": False, "title": "Dizi"},
                {"media_id": "tmdb:anime:2", "media_type": "anime", "season": 1, "episode": 9, "completed": True, "next_season": 2, "next_episode": 1, "title": "Biten bölüm"},
                {"media_id": "tmdb:movie:3", "media_type": "movie", "season": 0, "episode": 0, "duration_seconds": 7200, "position_seconds": 1800, "completed": False, "title": "Film"},
                {"media_id": "tmdb:movie:4", "media_type": "movie", "season": 0, "episode": 0, "duration_seconds": 0, "position_seconds": 0, "completed": False, "title": "Süresiz"},
                {"media_id": "tmdb:serie:5", "media_type": "serie", "season": 0, "episode": 2, "progress_percent": 10, "completed": False, "title": "Özel bölüm"}][self.kaydir:]}
        if yol == "/api/user/lists/watched/items":
            return 200, {"items": [{"added_at": bugun.astimezone(timezone.utc).isoformat()}, {"added_at": "2020-01-01T00:00:00Z"}, {"added_at": None}]}
        if yol == "/api/providers":
            return 200, {"providers": [{"id": "a", "name": "A"}, {"id": "b", "name": "B"}]} if baslik.get("X-Quota-Request") == "1" else {}
        if yol == "/api/quota":
            if parse_qs(urlsplit(tam).query)["provider"] == ["b"]: return 500, {}
            return 200, {"data": {"windows": [{"label": "5 saatlik", "remainingPercent": 88, "resetsAt": None}], "pool": {"accounts": [{"label": "gizli-hesap"}]}}}
        return 404, {}


class Temel(unittest.TestCase):
    def setUp(self):
        self.sahte = Sahte()
        self.addCleanup(self.sahte.http.server_close)
        self.addCleanup(self.sahte.http.shutdown)
        gecici = tempfile.TemporaryDirectory()
        self.addCleanup(gecici.cleanup)
        self.veri = Path(gecici.name)
        self.ac()

    def ac(self, **ek):
        a = self.sahte.adres
        ayar = sunucu.Ayar({"GECIT_SAHIP": SAHIP, "GECIT_KRATOS": a, "GECIT_DERS": a, "GECIT_IZLEME": a, "GECIT_KOTA": a, "GECIT_VERI": str(self.veri)} | ek)
        s = sunucu.Sunucu(("127.0.0.1", 0), sunucu.isleyici(ayar))
        threading.Thread(target=s.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.port = s.server_port

    def iste(self, yol, cerez=CEREZ, metot="GET", govde=None, baglanti=None, **baslik):
        b = baglanti or http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        basliklar = {"X-Gecit": "1"} | ({"Cookie": cerez} if cerez else {}) | {a.replace("_", "-"): d for a, d in baslik.items()}
        b.request(metot, yol, body=json.dumps(govde) if govde is not None else None, headers={a: d for a, d in basliklar.items() if d is not None})
        y = b.getresponse()
        ham = y.read()
        if not baglanti:
            b.close()
        try:
            return y.status, json.loads(ham), y.headers
        except ValueError:
            return y.status, ham.decode(), y.headers

    def cevapla(self, kart, sonuc="bildim", tekrar=0, **k):
        return self.iste("/gecit/api/cevap", metot="POST", govde={"kart": kart, "tekrar": tekrar, "sonuc": sonuc}, **k)

    def paket(self, adet=20, uygulanan=0, **ek):
        kart = lambda i: {"id": i, "tekrar": 0, "yol": "Yol", "soru": f"S{i}", "cevap": f"C{i}", "ek": "", "tam": False}
        (self.veri / "kartlar.json").write_text(json.dumps({"uygulanan": uygulanan, "kartlar": [kart(i) for i in range(1, adet + 1)]} | ek))


class KimlikTesti(Temel):
    def test_yalniz_sahip_girer(self):
        for deger, beklenen in {"sahip": 200, "baska": 403, "pasif": 401, "kapali": 401, "yarim": 401, "gecersiz": 401}.items():
            with self.subTest(deger):
                self.assertEqual(self.iste("/gecit/dogrula", f"ory_kratos_session={deger}")[0], beklenen)
                self.assertEqual(self.iste("/gecit/api/kartlar", f"ory_kratos_session={deger}")[0], beklenen)
        self.assertEqual(self.iste("/gecit/api/ders", None)[0], 401)

    def test_sayfa_istegi_girise_yonlenir_ve_ayni_yere_doner(self):
        durum, _, b = self.iste("/gecit/dogrula", None, Sec_Fetch_Mode="navigate", X_Forwarded_Uri="/homelab?a=1")
        self.assertEqual(durum, 302)
        adres = urlsplit(b["Location"])
        self.assertEqual((adres.netloc, adres.path), ("auth.geekhan.com", "/login"))
        self.assertEqual(parse_qs(adres.query), {"return_to": ["https://home.geekhan.com/homelab?a=1"]})

    def test_ikinci_adim_eksikse_aal2_istenir(self):
        b = self.iste("/gecit/dogrula", "ory_kratos_session=yarim", Accept="text/html")[2]
        self.assertEqual(parse_qs(urlsplit(b["Location"]).query)["aal"], ["aal2"])

    def test_donus_adresi_siteden_cikamaz(self):
        for yol in ("//kotu.site/x", "https://kotu.site", "@kotu.site"):
            b = self.iste("/gecit/dogrula", None, Accept="text/html", X_Forwarded_Uri=yol)[2]
            donus = parse_qs(urlsplit(b["Location"]).query)["return_to"][0]
            self.assertEqual(urlsplit(donus).netloc, "home.geekhan.com", yol)

    def test_kratos_cevap_vermezse_kimse_giremez(self):
        self.sahte.bozuk.add("/sessions/whoami")
        self.assertEqual(self.iste("/gecit/dogrula")[0], 503)
        self.assertEqual(self.iste("/gecit/api/kota")[0], 503)

    def test_sahip_tanimsizsa_kapali_kalir(self):
        self.ac(GECIT_SAHIP="")
        self.assertEqual(self.iste("/gecit/dogrula")[0], 503)
        self.assertEqual(self.sahte.istekler, [])

    def test_yalniz_oturum_cerezi_tasinir(self):
        self.assertEqual(self.iste("/gecit/api/ders", f"glance_auth=x; {CEREZ}; diger=1")[0], 200)
        self.assertEqual({b.get("Cookie") for _, b in self.sahte.istekler}, {CEREZ})
        self.sahte.istekler.clear()
        self.iste("/gecit/api/kota")
        self.assertTrue(all("Cookie" not in b for y, b in self.sahte.istekler if y != "/sessions/whoami"))

    def test_ozel_baslik_olmadan_api_kapali(self):
        self.assertEqual(self.iste("/gecit/api/kartlar", X_Gecit=None)[0], 403)
        self.assertEqual(self.cevapla(1, X_Gecit=None)[0], 403)


class KaynakTesti(Temel):
    def test_ders(self):
        v = self.iste("/gecit/api/ders")[1]
        self.assertEqual(len(v["devam"]), 2)
        self.assertEqual(v["devam"][0], {"baslik": "Özefagus <Hastalıkları>", "alt": "Dahiliye", "adres": "https://ders.geekhan.com/player/41", "oran": 40.0, "kalan": "30 dk kaldı"})
        self.assertEqual((len(v["gunler"]), v["gunler"][-1]["deger"], sum(g["deger"] for g in v["gunler"])), (14, 1800, 1800))

    def test_izleme(self):
        v = self.iste("/gecit/api/izleme")[1]
        kok = "https://movie.geekhan.com/media/"
        self.assertEqual([(d["tur"], d["alt"], d["adres"]) for d in v["devam"]], [
            ("Dizi", "2. sezon 3. bölüm", kok + "tmdb:serie:1?type=serie&season=2&ep=3"),
            ("Anime", "2. sezon 1. bölüm", kok + "tmdb:anime:2?type=anime&season=2&ep=1")])
        self.assertEqual(sum(g["deger"] for g in v["gunler"]), 1)

    def test_ozel_bolumun_baglantisi_bolumu_tasir(self):
        self.sahte.kaydir = 4
        d = self.iste("/gecit/api/izleme")[1]["devam"][0]
        self.assertEqual((d["alt"], d["adres"]), ("Özel bölüm 2", "https://movie.geekhan.com/media/tmdb:serie:5?type=serie&season=0&ep=2"))

    def test_film_baglantisi_bolumsuz_suresiz_filmde_kalan_yazilmaz(self):
        self.sahte.kaydir = 2
        self.assertEqual([(d["tur"], d["alt"], d["adres"]) for d in self.iste("/gecit/api/izleme")[1]["devam"]], [
            ("Film", "1 sa 30 dk kaldı", "https://movie.geekhan.com/media/tmdb:movie:3?type=movie"),
            ("Film", "", "https://movie.geekhan.com/media/tmdb:movie:4?type=movie")])

    def test_kota_hesap_adini_tasimaz_ve_bozuk_saglayici_digerini_bozmaz(self):
        durum, v, _ = self.iste("/gecit/api/kota")
        self.assertEqual((durum, v), (200, {"hizmetler": [{"ad": "A", "pencereler": [{"ad": "5 saatlik", "kalan": 88.0, "yenilenme": None}]}, {"ad": "B", "pencereler": []}]}))

    def test_bozuk_kaynak_yalniz_kendini_bozar_ve_onbellege_girmez(self):
        self.sahte.bozuk.add("/api/study/overview")
        self.assertEqual(self.iste("/gecit/api/ders")[0], 502)
        self.assertEqual(self.iste("/gecit/api/izleme")[0], 200)
        self.sahte.bozuk.clear()
        self.assertEqual(self.iste("/gecit/api/ders")[0], 200)
        self.iste("/gecit/api/ders")
        self.assertEqual(sum(y == "/api/study/overview" for y, _ in self.sahte.istekler), 2)


class KartTesti(Temel):
    def test_yedi_cevap_bir_tur(self):
        self.paket()
        self.assertEqual([k["id"] for k in self.iste("/gecit/api/kartlar")[1]["kartlar"]], [1, 2, 3, 4, 5, 6, 7])
        for i in range(1, 6):
            self.assertEqual(self.cevapla(i)[1], {"sayi": i})
        v = self.iste("/gecit/api/kartlar")[1]
        self.assertEqual((v["sayi"], [k["id"] for k in v["kartlar"]]), (5, [6, 7]))
        self.cevapla(6), self.cevapla(7)
        v = self.iste("/gecit/api/kartlar")[1]
        self.assertEqual((v["sayi"], len(v["kartlar"])), (7, 7))

    def test_ayni_cevap_iki_kez_sayilmaz(self):
        self.paket()
        self.assertEqual([self.cevapla(1)[1], self.cevapla(1, "bilemedim")[1]], [{"sayi": 1}] * 2)
        c = json.loads((self.veri / "cevaplar.json").read_text())["cevaplar"]
        self.assertEqual([(x["kart"], x["sonuc"]) for x in c], [(1, 3)])

    def test_es_zamanli_cevaplarin_hicbiri_kaybolmaz(self):
        self.paket(40)
        isler = [threading.Thread(target=self.cevapla, args=(i,)) for i in range(1, 31)]
        [i.start() for i in isler], [i.join() for i in isler]
        v = json.loads((self.veri / "cevaplar.json").read_text())
        self.assertEqual(({x["kart"] for x in v["cevaplar"]}, len({x["no"] for x in v["cevaplar"]}), len(v["bugun"])), ({*range(1, 31)}, 30, 30))

    def test_kopru_isleyince_kuyruk_bosalir_gun_sayisi_kalir(self):
        self.paket()
        self.cevapla(1), self.cevapla(2)
        no = json.loads((self.veri / "cevaplar.json").read_text())["cevaplar"][-1]["no"]
        self.paket(uygulanan=no)
        self.assertEqual(self.cevapla(3)[1], {"sayi": 3})
        c = json.loads((self.veri / "cevaplar.json").read_text())["cevaplar"]
        self.assertEqual([x["kart"] for x in c], [3])
        self.assertGreater(c[0]["no"], no)

    def test_dosya_kaybolursa_numara_kopruden_geri_kalmaz(self):
        self.paket()
        self.cevapla(1)
        no = json.loads((self.veri / "cevaplar.json").read_text())["cevaplar"][0]["no"]
        (self.veri / "cevaplar.json").unlink()
        self.paket(uygulanan=no + 10**6)
        self.cevapla(2)
        self.assertGreater(json.loads((self.veri / "cevaplar.json").read_text())["cevaplar"][0]["no"], no + 10**6)

    def test_yeni_gunde_kilitler_acilir_bekleyen_cevap_kalir(self):
        self.paket()
        self.cevapla(1)
        d = self.veri / "cevaplar.json"
        d.write_text(json.dumps(json.loads(d.read_text()) | {"gun": "2020-01-01"}))
        v = self.iste("/gecit/api/kartlar")[1]
        self.assertEqual((v["sayi"], v["kartlar"][0]["id"]), (0, 2))
        self.cevapla(2)
        self.assertEqual([x["kart"] for x in json.loads(d.read_text())["cevaplar"]], [1, 2])

    def test_paket_yoksa_bos_doner_bozuksa_hata(self):
        self.assertEqual(self.iste("/gecit/api/kartlar")[1]["kartlar"], [])
        self.assertEqual(self.iste("/gecit/api/kart")[0], 502)
        (self.veri / "kartlar.json").write_text('{"kartlar": [')
        self.assertEqual(self.iste("/gecit/api/kartlar")[0], 502)

    def test_gecersiz_govde_reddedilir_baglanti_saglam_kalir(self):
        self.paket()
        b = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        self.addCleanup(b.close)
        for g in ({}, [], {"kart": "1", "tekrar": 0, "sonuc": "bildim"}, {"kart": True, "tekrar": 0, "sonuc": "bildim"}, {"kart": 1, "tekrar": 0, "sonuc": "kolay"}, {"kart": 1, "tekrar": 0, "sonuc": []}):
            self.assertEqual(self.iste("/gecit/api/cevap", metot="POST", govde=g, baglanti=b)[0], 400, g)
        self.assertEqual(self.iste("/gecit/api/cevap", "ory_kratos_session=x", "POST", {"kart": 1}, b)[0], 401)
        self.assertEqual(self.cevapla(1, baglanti=b)[0], 200)
        self.assertEqual(self.iste("/gecit/api/cevap", metot="POST", govde="x" * 2000)[0], 413)

    def test_kopru_durursa_gecikme_bildirilir(self):
        self.paket()
        self.cevapla(1)
        self.assertEqual(self.iste("/gecit/api/kart")[1]["geciken_saat"], 0)
        d = self.veri / "cevaplar.json"
        v = json.loads(d.read_text())
        v["cevaplar"][0]["zaman"] = (datetime.now(timezone.utc) - timedelta(hours=5, minutes=5)).isoformat()
        d.write_text(json.dumps(v))
        self.assertEqual(self.iste("/gecit/api/kart")[1]["geciken_saat"], 5)

    def test_yaklasan_gecmisi_gostermez(self):
        g = lambda n: (datetime.now(sunucu.ZoneInfo("Europe/Istanbul")).date() + timedelta(days=n)).isoformat()
        self.paket(gunler={g(0): 5, g(-40): 9}, yaklasan=[{"gun": g(-1), "metin": "dün"}, {"gun": g(0), "metin": "bugün"}])
        v = self.iste("/gecit/api/kart")[1]
        self.assertEqual(([y["metin"] for y in v["yaklasan"]], sum(x["deger"] for x in v["gunler"])), (["bugün"], 5))


class TemizlikTesti(unittest.TestCase):
    def test_zararli_icerik(self):
        for ham, beklenen in {
            '<b onclick="x()">k</b>': "<b>k</b>",
            "<script>alert(1)</script>a<style>b</style>": "a",
            "<img src=x onerror=alert(1)>x": "x",
            '<a href="javascript:1">x</a>': "x",
            "&lt;img src=x&gt; a < b": "&lt;img src=x&gt; a &lt; b",
            "<svg><script>1</script></svg>s": "s",
            "<ul><li>a<li>b": "<ul><li>a<li>b</li></li></ul>",
            "</div>a<div>b": "a<div>b</div>",
            "a<br/>b<br>c": "a<br>b<br>c",
            "<mark>x</mark>": "<mark>x</mark>",
        }.items():
            with self.subTest(ham):
                self.assertEqual(sunucu.temizle(ham), beklenen)


if __name__ == "__main__":
    unittest.main()
