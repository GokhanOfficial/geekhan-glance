// Kişisel paneller: kaldığın yer, son 14 gün, kotalar. Veri /gecit/api altından gelir.
(() => {
  const el = (ad, ozellik = {}, ...cocuklar) => {
    const e = Object.assign(document.createElement(ad), ozellik);
    e.append(...cocuklar.filter(c => c != null));
    return e;
  };
  const SAAT = new Intl.DateTimeFormat("tr-TR", { timeZone: "Europe/Istanbul", hour: "2-digit", minute: "2-digit" });
  const GUN = new Intl.DateTimeFormat("tr-TR", { timeZone: "Europe/Istanbul", weekday: "long" });
  const gunAdi = t => GUN.format(t).toLocaleLowerCase("tr");
  const TARIH = new Intl.DateTimeFormat("tr-TR", { timeZone: "UTC", day: "numeric", month: "long", weekday: "long" });

  const sure = sn => { const dk = Math.round(sn / 60), s = Math.floor(dk / 60); return s ? (dk % 60 ? `${s} sa ${dk % 60} dk` : `${s} sa`) : `${dk} dk`; };
  const bugun = () => new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Istanbul" }).format(new Date());
  const gunFarki = (a, b) => Math.round((Date.parse(a) - Date.parse(b)) / 864e5);

  // Aynı kaynağı birden çok panel ister, istek bir kez gider.
  const kaynaklar = new Map();
  function kaynak(ad) {
    if (!kaynaklar.has(ad))
      kaynaklar.set(ad, fetch("/gecit/api/" + ad, { headers: { "X-Gecit": "1" }, cache: "no-store" }).then(async y => {
        if (!y.ok) throw new Error((await y.json().catch(() => ({}))).hata || `HTTP ${y.status}`);
        return y.json();
      }));
    return kaynaklar.get(ad);
  }
  const uyari = (ad, h) => el("p", { className: "k-uyari", textContent: `${ad} verisi alınamadı.`, title: h.message });

  function satir(tur, { baslik, alt, adres, oran }) {
    const cubuk = el("span", { className: "k-ilerleme" }, el("i"));
    cubuk.firstChild.style.width = Math.max(2, Math.min(100, oran)) + "%";
    return el("li", {}, el("a", { href: adres }, el("span", { className: "k-tur", textContent: tur }), el("b", { textContent: baslik }), el("span", { className: "k-alt", textContent: alt }), cubuk));
  }

  async function devam(kok) {
    const liste = el("ul", { className: "k-devam" }), hatalar = el("div");
    kok.replaceChildren(liste, hatalar);
    const [ders, izleme] = await Promise.allSettled([kaynak("ders"), kaynak("izleme")]);
    const gecit = () => window.geekhan.gecit;
    if (ders.status === "fulfilled") {
      for (const d of ders.value.devam) liste.append(satir("Ders", d));
      const ilk = ders.value.devam[0];
      if (ilk) gecit()?.hedefVer("ders", { baslik: ilk.baslik, adres: ilk.adres, alt: ilk.kalan, eylem: "Derse dön" });
    } else hatalar.append(uyari("Ders", ders.reason));
    if (izleme.status === "fulfilled") {
      for (const d of izleme.value.devam) liste.append(satir(d.tur, d));
      const ilk = izleme.value.devam[0];
      if (ilk) gecit()?.hedefVer("izleme", { baslik: ilk.baslik, adres: ilk.adres, eylem: ilk.baslik });
    } else hatalar.append(uyari("Dizi ve film", izleme.reason));
    if (!liste.children.length && !hatalar.children.length) hatalar.append(el("p", { className: "k-bos", textContent: "Yarım kalan bir şey yok." }));
  }

  // Üç satır, ortak gün ekseni. Her satırın ölçeği kendine göredir ve toplamı yazılır.
  function gunler(ad, birim, seri) {
    const enCok = Math.max(...seri.map(g => g.deger), 1), hafta = seri.slice(-7).reduce((t, g) => t + g.deger, 0);
    const ipucu = el("span", { className: "k-ipucu" });
    const cubuklar = el("div", { className: "k-cubuklar", tabIndex: 0 });
    cubuklar.setAttribute("role", "img");
    cubuklar.setAttribute("aria-label", `${ad}, son 14 gün: ` + seri.map(g => `${TARIH.format(new Date(g.gun))} ${birim(g.deger)}`).join(", "));
    const yaz = i => { ipucu.textContent = i == null ? `Bu hafta ${birim(hafta)}` : `${TARIH.format(new Date(seri[i].gun))}: ${birim(seri[i].deger)}`; };
    cubuklar.append(...seri.map((g, i) => {
      const c = el("span", { className: g.deger ? "" : "yok" }, el("i"));
      c.firstChild.style.height = g.deger ? Math.max(8, g.deger / enCok * 100) + "%" : "";
      c.addEventListener("pointerenter", () => yaz(i));
      return c;
    }));
    cubuklar.addEventListener("pointerleave", () => yaz(null));
    let sec = null;
    cubuklar.addEventListener("keydown", o => {
      const y = { ArrowLeft: -1, ArrowRight: 1 }[o.key];
      if (!y) return;
      o.preventDefault();
      sec = Math.min(seri.length - 1, Math.max(0, (sec ?? seri.length) + y));
      yaz(sec);
    });
    cubuklar.addEventListener("blur", () => { sec = null; yaz(null); });
    yaz(null);
    return el("div", { className: "k-gun" }, el("b", { textContent: ad }), ipucu, cubuklar);
  }

  async function sayilar(kok) {
    const adet = b => n => `${n} ${b}`;
    const isler = [["Ders", "ders", sure], ["Kart", "kart", adet("kart")], ["Film ve dizi", "izleme", adet("izlendi")]];
    kok.replaceChildren(...await Promise.all(isler.map(async ([ad, k, birim]) => {
      try { return gunler(ad, birim, (await kaynak(k)).gunler); } catch (h) { return uyari(ad, h); }
    })));
    const geciken = (await kaynak("kart").catch(() => ({}))).geciken_saat;
    if (geciken) kok.append(el("p", { className: "k-uyari", textContent: `Cevapların ${geciken} saattir Anki’ye işlenmedi. Anki köprüsü durmuş olabilir.` }));
  }

  function yenilenme(iso) {
    const t = new Date(iso ?? 0);
    if (t <= new Date()) return "";
    const fark = gunFarki(new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Istanbul" }).format(t), bugun());
    return "Yenilenme: " + (fark <= 0 ? SAAT.format(t) : fark === 1 ? `yarın ${SAAT.format(t)}` : fark < 7 ? gunAdi(t) : `${fark} gün sonra`);
  }

  async function kota(kok) {
    let v;
    try { v = await kaynak("kota"); } catch (h) { return kok.replaceChildren(uyari("Kota", h)); }
    kok.replaceChildren(...v.hizmetler.map(h => el("section", { className: "k-kota" },
      el("h3", { textContent: h.ad }),
      ...(h.pencereler.length ? h.pencereler.map(p => {
        const cubuk = el("span", { className: "k-ilerleme" + (p.kalan < 20 ? " az" : "") }, el("i"));
        cubuk.firstChild.style.width = p.kalan + "%";
        return el("div", { className: "k-pencere" }, el("span", { textContent: p.ad }), el("b", { textContent: `%${Math.round(p.kalan)} kaldı` }), cubuk, el("span", { className: "k-alt", textContent: yenilenme(p.yenilenme) }));
      }) : [el("p", { className: "k-bos", textContent: "Okunamadı." })]))));
  }

  async function yaklasan(kok) {
    let v;
    try { v = await kaynak("kart"); } catch { return; }
    kok.replaceChildren(...v.yaklasan.map(y => {
      const fark = gunFarki(y.gun, bugun());
      const ne = fark === 0 ? "bugün" : fark === 1 ? "yarın" : fark < 7 ? gunAdi(new Date(y.gun + "T12:00:00Z")) : `${fark} gün sonra`;
      return el("li", {}, el("b", { textContent: y.metin }), ", " + ne);
    }));
  }

  const PANELLER = { devam, sayilar, kota, yaklasan };
  window.geekhan.her("[data-panel]", kok => PANELLER[kok.dataset.panel]?.(kok));

  // Sekme uzun süre açık kaldıysa dönüldüğünde veriler tazelenir.
  let son = Date.now();
  document.addEventListener("visibilitychange", () => {
    if (document.hidden || Date.now() - son < 5 * 60e3) return;
    son = Date.now();
    kaynaklar.clear();
    document.querySelectorAll("[data-panel]").forEach(k => PANELLER[k.dataset.panel]?.(k));
    const g = window.geekhan.gecit;
    if (g && ["bekliyor", "hata", "acik"].includes(g.durum)) g.yukle();
  });
})();
