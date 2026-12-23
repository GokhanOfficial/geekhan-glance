// Glance'ın sabit İngilizce metinlerini Türkçeleştirir, saati ve Sivas göğünü günceller.
(() => {
  const TZ = "Europe/Istanbul";
  const AYLAR = { January: "Ocak", February: "Şubat", March: "Mart", April: "Nisan", May: "Mayıs", June: "Haziran", July: "Temmuz", August: "Ağustos", September: "Eylül", October: "Ekim", November: "Kasım", December: "Aralık" };
  const GUNLER = { Mo: "Pt", Tu: "Sa", We: "Ça", Th: "Pe", Fr: "Cu", Sa: "Ct", Su: "Pz" };
  const METIN = { "Show more": "Daha fazla", "Show less": "Daha az", "Change theme": "Temayı değiştir", "Timed Out": "Zaman aşımı", "ERROR": "Hata", "OK": "Açık" };
  const IPUCU = { "Back to current month": "Bu aya dön", "Previous month": "Önceki ay", "Next month": "Sonraki ay", "Press [S] to focus the search input": "Aramaya geçmek için S'ye bas" };
  const BIRIM = { m: "dk", h: "sa", d: "gün", mo: "ay", y: "yıl" };

  function cevir(dugum) {
    const eb = dugum.parentElement;
    if (!eb) return;
    const t = dugum.nodeValue.trim();
    if (!t) return;
    let yeni;
    if (eb.dataset.dynamicRelativeTime !== undefined) {
      const e = t.match(/^(in )?(\d+)(mo|m|h|d|y)$/);
      if (e) yeni = `${e[2]} ${BIRIM[e[3]]} ${e[1] ? "sonra" : "önce"}`;
    } else if (eb.closest(".calendar")) {
      // Günler çevrilince "Sa" yeniden eşleşmesin diye işaretlenir.
      if (AYLAR[t]) yeni = AYLAR[t];
      else if (GUNLER[t] && !eb.dataset.tr) { eb.dataset.tr = "1"; yeni = GUNLER[t]; }
    } else if (eb.closest(".monitor-site .list-horizontal-text") && METIN[t]) {
      yeni = METIN[t];
    } else if (eb.matches(".expand-toggle-button, .theme-picker *, .widget-error-header *") && METIN[t]) {
      yeni = METIN[t];
    }
    if (yeni && yeni !== t) dugum.nodeValue = dugum.nodeValue.replace(t, yeni);
  }

  function tara(kok) {
    if (kok.nodeType === Node.TEXT_NODE) return cevir(kok);
    if (kok.nodeType !== Node.ELEMENT_NODE) return;
    const gezgin = document.createTreeWalker(kok, NodeFilter.SHOW_TEXT);
    while (gezgin.nextNode()) cevir(gezgin.currentNode);
    for (const e of [kok, ...kok.querySelectorAll("[title]")])
      if (IPUCU[e.title]) e.title = IPUCU[e.title];
  }

  function istanbul() {
    const p = Object.fromEntries(new Intl.DateTimeFormat("en-GB", { timeZone: TZ, hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date()).map(x => [x.type, x.value]));
    return { yazi: `${p.hour}:${p.minute}`, dk: +p.hour * 60 + +p.minute };
  }

  const dakika = iso => { const e = /T(\d+):(\d+)/.exec(iso || ""); return e ? +e[1] * 60 + +e[2] : null; };

  function gok() {
    const s = document.querySelector(".gok");
    if (!s) return;
    const { yazi, dk } = istanbul();
    const yaz = (secici, deger) => { const e = s.querySelector(secici); if (e && e.textContent !== deger) e.textContent = deger; };
    yaz("[data-saat]", yazi);
    yaz("[data-tarih]", new Intl.DateTimeFormat("tr-TR", { timeZone: TZ, day: "numeric", month: "long", weekday: "long" }).format(new Date()));

    // Hava ayrı widget'tır: gelmezse sahne varsayılan saatlerle çalışır, gelirse yerine taşınır.
    const hava = document.querySelector(".hava"), yer = s.querySelector("[data-hava-yeri]");
    if (hava && yer && hava.parentElement !== yer) {
      const eski = hava.closest(".widget");
      yer.replaceChildren(hava);
      eski?.remove();
    }
    if (hava) s.dataset.hava = hava.dataset.hava;
    const dogus = dakika(hava?.dataset.dogus) ?? 420, batis = dakika(hava?.dataset.batis) ?? 1080;
    const gunduz = dk >= dogus && dk <= batis;
    s.dataset.faz = Math.abs(dk - dogus) < 45 ? "safak" : Math.abs(dk - batis) < 45 ? "aksam" : gunduz ? "gunduz" : "gece";
    // Güneş ya da ay, doğuştan batışa kadar bir yay çizer.
    const gece = 1440 - (batis - dogus);
    const p = gunduz ? (dk - dogus) / (batis - dogus) : ((dk - batis + 1440) % 1440) / gece;
    s.style.setProperty("--x", (14 + 72 * p).toFixed(1) + "%");
    s.style.setProperty("--y", (46 - 38 * Math.sin(Math.PI * p)).toFixed(1) + "%");
    s.dataset.cisim = gunduz ? "gunes" : "ay";
    // Geçidin metali aynı güneşten ışık alır.
    s.querySelector("[data-gecit-yeri]")?.gecit?.ortam(s.dataset.faz, 1.5 * (p - .5), .25 + .55 * Math.sin(Math.PI * p));
  }

  // Glance içeriği sayfadan sonra yükler: seçiciye uyan her öğe için kur() bir kez çalışır.
  const kurallar = [], kurulan = new WeakSet();
  function kur() {
    for (const [secici, is] of kurallar)
      for (const e of document.querySelectorAll(secici)) if (!kurulan.has(e)) { kurulan.add(e); is(e); }
  }
  window.geekhan = { gok, her(secici, is) { kurallar.push([secici, is]); kur(); } };

  // Yüklenemeyen yazı görsellerini ve görsel yerine verilen site logolarını gizler.
  function gorsel(img) {
    if (!img.matches?.(".okuma img.thumbnail") || !img.complete) return;
    if (img.currentSrc && (img.naturalWidth < 300 || /logo/i.test(img.currentSrc.split("/").pop())))
      img.closest(".thumbnail-container").style.display = "none";
  }

  function basla() {
    document.addEventListener("load", o => gorsel(o.target), true);
    document.addEventListener("error", o => gorsel(o.target), true);
    document.querySelectorAll(".okuma img.thumbnail").forEach(gorsel);
    tara(document.body);
    gok();
    new MutationObserver(kayitlar => {
      let yeniIcerik = false;
      for (const k of kayitlar) {
        if (k.type === "characterData") cevir(k.target);
        for (const d of k.addedNodes) {
          tara(d);
          if (d.nodeType === 1) yeniIcerik = true;
        }
      }
      if (yeniIcerik) { kur(); gok(); }
    }).observe(document.body, { childList: true, subtree: true, characterData: true });
    setInterval(gok, 5000);
  }

  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", basla) : basla();
})();
