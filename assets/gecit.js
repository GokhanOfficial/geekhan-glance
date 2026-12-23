// Geçit: her cevaplanan kart bir kilidi kapatır, yedincisi geçidi açar.
(() => {
  const ISTEK = { headers: { "X-Gecit": "1" }, cache: "no-store" };
  const TUR = 7;
  const SAKIN = matchMedia("(prefers-reduced-motion: reduce)");

  const el = (ad, ozellik = {}, ...cocuklar) => {
    const e = Object.assign(document.createElement(ad), ozellik);
    e.append(...cocuklar.filter(c => c != null));
    return e;
  };
  const bekle = ms => new Promise(r => setTimeout(r, ms));

  async function al(yol, secenek = {}) {
    const y = await fetch("/gecit/api/" + yol, { ...ISTEK, ...secenek, headers: { ...ISTEK.headers, ...secenek.headers } });
    if (y.status === 401) throw Object.assign(new Error("oturum"), { oturum: true });
    if (!y.ok) throw new Error("HTTP " + y.status);
    return y.json();
  }

  // Bir turun yedi sembolü güne ve tura bağlıdır: telefonda ve bilgisayarda aynı adres çıkar.
  function adres(gun, tur) {
    let t = 2166136261;
    for (const h of `${gun}/${tur}`) t = Math.imul(t ^ h.charCodeAt(0), 16777619);
    const sira = window.TAKIMYILDIZLAR.map((_, i) => i);
    for (let i = sira.length - 1; i > 0; i--) {
      t = Math.imul(t ^ (t >>> 15), 2246822519) ^ i;
      const j = (t >>> 0) % (i + 1);
      [sira[i], sira[j]] = [sira[j], sira[i]];
    }
    return sira.slice(0, TUR);
  }

  function sembolSvg(i) {
    const [, yildizlar, cizgiler] = window.TAKIMYILDIZLAR[i], AD = "http://www.w3.org/2000/svg";
    const s = document.createElementNS(AD, "svg");
    s.setAttribute("viewBox", "-1.5 -1.5 3 3");
    s.setAttribute("aria-hidden", "true");
    const p = document.createElementNS(AD, "path");
    p.setAttribute("d", cizgiler.map(([a, b]) => `M${yildizlar[a]}L${yildizlar[b]}`).join(""));
    s.append(p);
    for (const [x, y] of yildizlar) {
      const c = document.createElementNS(AD, "circle");
      c.setAttribute("cx", x); c.setAttribute("cy", y); c.setAttribute("r", ".17");
      s.append(c);
    }
    return s;
  }

  class Gecit {
    constructor(kok) {
      this.kok = kok; this.kartlar = []; this.kilit = 0; this.tur = 0; this.hedefler = [];
      this.tuval = el("canvas", { className: "gecit-tuval" });
      this.tuval.setAttribute("aria-hidden", "true");
      this.ic = el("div", { className: "gecit-ic" });
      this.ic.setAttribute("aria-live", "polite");
      this.adresler = el("ol", { className: "gecit-adres" });
      this.adresler.setAttribute("aria-label", "Kapanan kilitler");
      this.tuslar = el("div", { className: "gecit-tuslar" });
      this.not = el("p", { className: "gecit-not" });
      this.not.setAttribute("role", "status");
      this.sahne = el("div", { className: "gecit-sahne" }, this.tuval, this.ic);
      kok.replaceChildren(this.sahne, el("div", { className: "gecit-konsol" }, this.adresler, this.tuslar, this.not));
      try { this.cizim = new window.GecitCizim(this.tuval, window.TAKIMYILDIZLAR, { sakin: SAKIN.matches }); }
      catch (h) { console.warn("Geçit çizilemiyor:", h); kok.classList.add("gecit-duz"); }
      SAKIN.addEventListener("change", () => { if (this.cizim) { this.cizim.sakin = SAKIN.matches; this.cizim.uyan(); } });
      if (matchMedia("(hover: hover)").matches && this.cizim)
        kok.closest(".gok")?.addEventListener("pointermove", o => {
          const k = this.sahne.getBoundingClientRect();
          this.cizim.isaret = [(o.clientX - k.x - k.width / 2) / innerWidth * 2, -(o.clientY - k.y - k.height / 2) / innerHeight * 2];
        }, { passive: true });
      document.addEventListener("keydown", o => this.tusla(o));
      this.goster("yukleniyor");
      this.yukle();
    }

    ortam(faz, x, y) { this.cizim?.ortam(faz, x, y); }

    goster(durum) {
      this.durum = durum;
      this.kok.dataset.durum = durum;
      this.kok.closest(".gok")?.setAttribute("data-gecit", ["soru", "cevap"].includes(durum) ? "ceviriyor" : durum === "acik" ? "acik" : "bosta");
    }

    tus(yazi, sinif, is) {
      const t = el("button", { type: "button", className: "gecit-tus " + sinif, textContent: yazi });
      t.addEventListener("click", is);
      return t;
    }

    async yukle() {
      try {
        // Yoldaki cevap sayıya girsin; bağlantı yoksa sonsuza kadar beklenmez.
        await Promise.race([this.giden, bekle(4000)]);
        this.isle(await al("kartlar"));
      } catch (h) {
        this.goster("hata");
        this.ic.replaceChildren();
        this.adresCiz();
        if (h.oturum) {
          this.not.textContent = "Oturumun kapanmış.";
          this.tuslar.replaceChildren(el("a", { className: "gecit-tus gecit-ana", textContent: "Giriş yap", href: location.href }));
        } else {
          this.not.textContent = "Kartlara ulaşılamadı.";
          this.tuslar.replaceChildren(this.tus("Yeniden dene", "gecit-ana", () => this.yukle()));
        }
      }
    }

    isle(v) {
      this.gun = v.gun; this.kartlar = v.kartlar;
      this.tur = Math.floor(v.sayi / TUR); this.kilit = v.sayi % TUR;
      const acik = v.sayi > 0 && this.kilit === 0;
      if (acik) { this.tur--; this.kilit = TUR; }
      this.adresCiz();
      this.cizim?.kurulu(this.kilit, acik);
      if (acik) this.acildi(false);
      else this.hazir();
    }

    adresCiz(yeni = -1) {
      this.sira = this.gun ? adres(this.gun, this.tur) : [];
      this.adresler.replaceChildren(...Array.from({ length: TUR }, (_, i) => {
        const dolu = i < this.kilit, ad = dolu ? window.TAKIMYILDIZLAR[this.sira[i]][0] : null;
        const li = el("li", { className: dolu ? "dolu" : "", title: ad || "" }, dolu ? sembolSvg(this.sira[i]) : null, el("span", { className: "gecit-gizli", textContent: ad || "Açık" }));
        if (i === yeni) li.classList.add("yeni");
        return li;
      }));
    }

    hazir() {
      this.goster("bekliyor");
      this.ic.replaceChildren();
      if (!this.kartlar.length) {
        this.tuslar.replaceChildren();
        this.not.textContent = "Şu an sırada kart yok.";
        return;
      }
      const t = this.tus("", "gecit-kubbe", () => this.sor());
      t.setAttribute("aria-label", "Geçidi çevir");
      this.tuslar.replaceChildren(t);
      this.not.textContent = this.kilit ? "Kaldığın kilitten çevir" : "Geçidi çevir";
    }

    kartYaz(k, cevapli) {
      const kutu = el("div", { className: "gecit-kart" }, el("p", { className: "gecit-yol", textContent: k.yol }));
      // Metin sunucuda izinli etiketlere indirildi (gecit/sunucu.py, temizle).
      if (!cevapli) kutu.append(el("div", { className: "gecit-soru", innerHTML: k.soru }));
      else {
        if (!k.tam) kutu.append(el("div", { className: "gecit-soru gecit-eski", innerHTML: k.soru }));
        const c = el("div", { className: "gecit-cevap", innerHTML: k.cevap });
        if (c.textContent.trim().length < 46 && !c.querySelector("li, td")) c.classList.add("kisa");
        kutu.append(c);
        if (k.ek) kutu.append(el("div", { className: "gecit-ek", innerHTML: k.ek }));
      }
      kutu.classList.toggle("uzun", kutu.textContent.length > 260);
      this.ic.replaceChildren(kutu);
      this.ic.scrollTop = 0;
      this.tasmaBak();
    }

    // Sığmayan kartın altı solar; kaydırılınca açılır.
    tasmaBak() {
      this.ic.classList.remove("tasiyor");
      const bak = () => this.ic.classList.toggle("tasiyor", this.ic.scrollHeight - this.ic.clientHeight - this.ic.scrollTop > 8);
      this.ic.onscroll = bak;
      this.boyutGozcu ??= new ResizeObserver(() => this.ic.onscroll?.());
      this.boyutGozcu.observe(this.ic);
      bak();
    }

    sor() {
      const k = this.kartlar[0];
      if (!k) return this.yukle();
      this.goster("soru");
      this.kartYaz(k, false);
      const t = this.tus("Cevabı gör", "gecit-ana", () => this.cevapla());
      this.tuslar.replaceChildren(t);
      this.not.textContent = "";
      t.focus({ preventScroll: true });
    }

    cevapla() {
      this.goster("cevap");
      this.kartYaz(this.kartlar[0], true);
      const iyi = this.tus("Bildim", "gecit-ana", () => this.bitir("bildim"));
      this.tuslar.replaceChildren(this.tus("Bilemedim", "gecit-ikinci", () => this.bitir("bilemedim")), iyi);
      iyi.focus({ preventScroll: true });
    }

    async bitir(sonuc) {
      const k = this.kartlar.shift(), sira = this.kilit++, son = this.kilit === TUR, sembol = this.sira[sira];
      this.gonder(k, sonuc);
      const oturdu = (this.cizim?.kilitle(sira, sembol) ?? bekle(150)).then(() => {
        this.adresCiz(sira);
        if (!this.kaydedilmedi) this.not.textContent = `${window.TAKIMYILDIZLAR[sembol][0]} kilitlendi`;
        navigator.vibrate?.(son ? [20, 60, 40] : 15);
      });
      if (!son && this.kartlar.length) { this.sor(); return; }
      this.goster("bekliyor");
      this.ic.replaceChildren();
      this.tuslar.replaceChildren();
      await oturdu;
      if (son) { await (this.cizim?.ac() ?? bekle(200)); this.acildi(true); }
      else this.yukle();
    }

    // Cevap arka planda gider. Sunucu aynı kartın aynı cevabını iki kez saymaz, tekrar denemek güvenlidir.
    async gonder(k, sonuc) {
      const govde = JSON.stringify({ kart: k.id, tekrar: k.tekrar, sonuc });
      const onceki = this.giden ?? Promise.resolve();
      this.giden = onceki.then(async () => {
        for (let ara = 1000; ; ara = Math.min(ara * 2, 30000)) {
          try {
            await al("cevap", { method: "POST", body: govde, keepalive: true, headers: { "Content-Type": "application/json" } });
            if (this.kaydedilmedi) { this.kaydedilmedi = false; this.not.textContent = "Cevapların kaydedildi."; }
            return;
          } catch (h) {
            this.kaydedilmedi = true;
            this.not.textContent = h.oturum ? "Oturumun kapanmış, son cevap kaydedilmedi." : "Son cevap kaydedilemedi, yeniden deneniyor.";
            if (h.oturum) return;
            await bekle(ara);
          }
        }
      });
    }

    acildi(yeni) {
      this.goster("acik");
      if (!this.kaydedilmedi) this.not.textContent = "";
      this.hedefCiz();
      this.tuslar.replaceChildren(this.tus("Yeni tur", "gecit-ikinci", async () => {
        this.tur++; this.kilit = 0;
        this.adresCiz();
        this.cizim?.kapat();
        this.goster("bekliyor");
        this.ic.replaceChildren();
        this.tuslar.replaceChildren();
        await this.giden;
        try { this.kartlar = (await al("kartlar")).kartlar; } catch { return this.yukle(); }
        this.kartlar.length ? this.sor() : this.hazir();
      }));
      if (yeni) this.ic.querySelector("a")?.focus({ preventScroll: true });
    }

    // panel.js ders ve dizi verisini buraya bırakır.
    hedefVer(ad, hedef) { this.hedefler[ad] = hedef; if (this.durum === "acik") this.hedefCiz(); }

    hedefCiz() {
      const h = [this.hedefler.ders, this.hedefler.izleme].filter(Boolean);
      const [ilk, ...diger] = h;
      const kutu = el("div", { className: "gecit-hedef" });
      if (!ilk) kutu.append(el("strong", { textContent: "Geçit açık" }));
      else {
        kutu.append(el("strong", { textContent: ilk.baslik }), ilk.alt ? el("span", { textContent: ilk.alt }) : "", this.gec(ilk, "gecit-git"));
        for (const d of diger) kutu.append(this.gec(d, "gecit-git2"));
      }
      this.ic.replaceChildren(kutu);
    }

    gec(hedef, sinif) {
      const a = el("a", { className: sinif, href: hedef.adres, textContent: hedef.eylem });
      a.addEventListener("click", async o => {
        if (o.button || o.metaKey || o.ctrlKey || o.shiftKey || o.altKey || SAKIN.matches) return;
        o.preventDefault();
        this.kok.classList.add("geciyor");
        await bekle(520);
        location.assign(a.href);
        // Geri dönüldüğünde (bfcache) sahne eski hâlinde olsun.
        addEventListener("pageshow", () => this.kok.classList.remove("geciyor"), { once: true });
      });
      return a;
    }

    tusla(o) {
      if (o.target.closest("input, textarea, select, [contenteditable]") || o.metaKey || o.ctrlKey || o.altKey || this.durum !== "cevap") return;
      if (o.key === "1") this.bitir("bilemedim");
      else if (o.key === "2") this.bitir("bildim");
      else return;
      o.preventDefault();
    }
  }

  window.geekhan.her("[data-gecit-yeri]", kok => { kok.gecit = window.geekhan.gecit = new Gecit(kok); window.geekhan.gok(); });
})();
