"""Köprüyü gerçek bir anki-connect-server'ın atılacak koleksiyonuna karşı dener.

    KOPRU_TEST_ANKI=http://127.0.0.1:18765/api python3 gecit/test_kopru.py

Koleksiyon boş değilse çalışmayı reddeder; gerçek destelere karşı koşturulamaz.
"""
import json
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ADRES = os.environ.get("KOPRU_TEST_ANKI", "")
gecici = tempfile.TemporaryDirectory()
os.environ.update(KOPRU_ANKI=ADRES, KOPRU_VERI=gecici.name + "/.gecit", KOPRU_ESITLE="0", KOPRU_SAKIN="0", KOPRU_NOT=gecici.name + "/not.md")
import kopru  # noqa: E402

BC = "<div class='tus-bc' style='x'>Gastro › Özefagus › Akalazya › Tedavi</div>"
EK = "<div class='tus-ek' style='x'>Ek <div>iç</div> bilgi</div><div class='tus-src'>Kitap s.5</div>"


def not_(deste, on, arka, etiket="onem::3 en_sik", model="Basic"):
    alan = {"Front": on, "Back": arka} if model == "Basic" else {"Text": on, "Back Extra": arka}
    return {"deckName": deste, "modelName": model, "fields": alan, "tags": etiket.split(), "options": {"allowDuplicate": True}}


@unittest.skipUnless(ADRES, "KOPRU_TEST_ANKI verilmedi")
class KopruTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if kopru.anki("findCards", query="deck:*"):
            sys.exit("Koleksiyon boş değil, test çalıştırılmadı.")
        for d in ("TUS A", "TUS B", "Baska"):
            kopru.anki("createDeck", deck=d)
        s = lambda i: BC + f"<div class='tus-q'>Soru <i>{i}</i>?</div><div>★★★</div>"
        c = lambda i: f"<div class='tus-a'><b>Cevap {i}</b><ul><li>x</li></ul></div>" + EK
        cls.a = [kopru.anki("addNote", note=not_("TUS A", s(i), c(i))) for i in range(3)]
        cls.b = [kopru.anki("addNote", note=not_("TUS B", s(i), c(i))) for i in range(3, 6)]
        cls.cloze = kopru.anki("addNote", note=not_("TUS B", BC + "<div class='tus-q'>{{c1::Reflü}} ve {{c2::egzersiz}} vardır.</div>", EK, model="Cloze"))
        kopru.anki("addNote", note=not_("TUS B", s(90) + '<img src="x.png">', c(90)))
        kopru.anki("addNote", note=not_("TUS B", s(91), c(91), etiket="onem::1"))
        kopru.anki("addNote", note=not_("Baska", s(92), c(92)))

    def paket(self):
        return kopru.oku("kartlar.json")

    def kart(self, n):
        return kopru.anki("findCards", query=f"nid:{n}")[0]

    def cevap(self, *liste):
        (kopru.VERI / "cevaplar.json").write_text(json.dumps({"cevaplar": [dict(zip(("no", "kart", "tekrar", "sonuc"), c)) for c in liste]}))

    def bilgi(self, k):
        return kopru.anki("cardsInfo", cards=[k])[0]

    def test_1_paket(self):
        g = lambda n: (date.today() + timedelta(days=n)).isoformat()
        Path(os.environ["KOPRU_NOT"]).write_text(f"# Not\n- [ ] {g(9)} Sonraki\n- [ ] {g(2)}: Sınav\n- [x] {g(3)} Biten\n- [ ] {g(-1)} Geçen\n- [ ] 2026-99-99 Bozuk\n- [ ] {g(60)} Uzak\n")
        kopru.main()
        p = self.paket()
        self.assertEqual({k["id"] for k in p["kartlar"]}, {self.kart(n) for n in self.a + self.b + [self.cloze]})
        k = next(k for k in p["kartlar"] if k["id"] == self.kart(self.a[0]))
        self.assertEqual(k, {"id": k["id"], "tekrar": 0, "yol": "Gastro › Akalazya", "soru": "Soru <i>0</i>?", "cevap": "<b>Cevap 0</b><ul><li>x</li></ul>", "ek": "Ek <div>iç</div> bilgi", "tam": False})
        c = next(k for k in p["kartlar"] if k["tam"])
        self.assertIn("<mark>[...]</mark> ve", c["soru"])
        self.assertIn("<mark>Reflü</mark> ve", c["cevap"])
        self.assertNotIn("Reflü", c["soru"].replace("data-cloze", ""))
        self.assertEqual([y["metin"] for y in p["yaklasan"]], ["Sınav", "Sonraki"])

    def test_2_cevap_islenir_ve_tekrar_islenmez(self):
        iyi, kotu = self.kart(self.b[0]), self.kart(self.b[1])
        self.cevap((100, iyi, 0, 3), (101, kotu, 0, 1))
        kopru.main()
        self.assertEqual([self.bilgi(iyi)["reps"], self.bilgi(kotu)["reps"], self.paket()["uygulanan"]], [1, 1, 101])
        self.assertNotIn((iyi, 0), {(k["id"], k["tekrar"]) for k in self.paket()["kartlar"]})
        self.assertEqual(self.paket()["gunler"].get(date.today().isoformat()), 2)
        kopru.main()
        # Köprünün kaydı kaybolsa bile aynı cevap ikinci kez puanlanmaz.
        (kopru.VERI / "kartlar.json").unlink()
        kopru.main()
        self.assertEqual([self.bilgi(iyi)["reps"], self.bilgi(kotu)["reps"]], [1, 1])
        # Son çalışılan deste öne geçer.
        yeniler = [k for k in self.paket()["kartlar"] if k["tekrar"] == 0]
        self.assertEqual(self.bilgi(yeniler[0]["id"])["deckName"], "TUS B")

    def test_3_uygunsuz_cevaplar_atlanir_sonrakiler_islenir(self):
        baska = kopru.anki("findCards", query='deck:"Baska"')[0]
        telefonda, saglam = self.kart(self.a[0]), self.kart(self.a[1])
        kopru.anki("answerCards", answers=[{"cardId": telefonda, "ease": 3}])
        self.cevap((200, telefonda, 0, 1), (201, 999, 0, 3), (202, baska, 0, 3), (203, saglam, 0, 3))
        kopru.main()
        self.assertEqual([self.bilgi(k)["reps"] for k in (telefonda, baska, saglam)], [1, 0, 1])
        self.assertEqual(self.paket()["uygulanan"], 203)

    def test_4_bozuk_dosya_ve_kapali_anki_kuyrugu_korur(self):
        onceki = (kopru.VERI / "kartlar.json").read_bytes()
        (kopru.VERI / "cevaplar.json").write_text('{"cevaplar": [')
        self.assertRaises(ValueError, kopru.main)
        k = self.kart(self.a[2])
        self.cevap((300, k, 0, 3))
        adres, kopru.ANKI = kopru.ANKI, "http://127.0.0.1:9/api"
        try:
            self.assertRaises(OSError, kopru.main)
        finally:
            kopru.ANKI = adres
        self.assertEqual((kopru.VERI / "kartlar.json").read_bytes(), onceki)
        kopru.main()
        self.assertEqual(self.bilgi(k)["reps"], 1)

    def test_5_degisiklik_yoksa_dosya_yazilmaz(self):
        kopru.main()
        once = (kopru.VERI / "kartlar.json").stat().st_mtime_ns
        kopru.main()
        self.assertEqual((kopru.VERI / "kartlar.json").stat().st_mtime_ns, once)

    def test_6_tam_esitleme_istenirse_durur(self):
        self.cevap((400, self.kart(self.a[2]), 1, 3))
        cagrilar, asil = [], kopru.anki

        def sahte(eylem, **p):
            cagrilar.append(eylem)
            return {"required": 2} if eylem == "syncStatus" else asil(eylem, **p)
        os.environ["KOPRU_ESITLE"], kopru.anki = "1", sahte
        try:
            self.assertRaises(SystemExit, kopru.main)
        finally:
            os.environ["KOPRU_ESITLE"], kopru.anki = "0", asil
        self.assertEqual(cagrilar, ["syncStatus"])


if __name__ == "__main__":
    unittest.main()
