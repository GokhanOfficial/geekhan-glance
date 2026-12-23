// Geçidi WebGL ile çizer: dönen sembol halkası, kilitler, açılış patlaması ve su yüzeyi.
// Kart ve sunucu bilmez; gecit.js yalnız `hedef` değerlerini değiştirir.
window.GecitCizim = (() => {
  const TAU = Math.PI * 2;
  const PAY = 1.3; // Tuval, geçidin çapından bu kadar geniştir (ışıma ve patlama taşsın diye).
  // Dizideki sırayla kapanan kilitler. Alttaki iki kilit (4, 5) kullanılmaz, yedincisi tepededir.
  const KILIT_SIRASI = [1, 2, 3, 6, 7, 8, 0];
  const FAZ = {
    gece:   { gok: [.25, .27, .33], isik: [.80, .83, .90] },
    safak:  { gok: [.62, .46, .50], isik: [1.0, .78, .58] },
    gunduz: { gok: [.46, .62, .82], isik: [1.0, .97, .88] },
    aksam:  { gok: [.58, .38, .42], isik: [1.0, .68, .42] },
  };

  const KOSE = "attribute vec2 k; void main(){ gl_Position = vec4(k, 0., 1.); }";
  const PARCA = `
precision highp float;
uniform vec2 u_boy;
uniform float u_zaman, u_donus, u_ust, u_acik, u_pat, u_sayi;
uniform float u_kilit[9];
uniform vec3 u_isikYon, u_isik, u_gok;
uniform sampler2D u_sembol;
const float TAU = 6.28318531;
const float IC = .70;

float karma(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float gurultu(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(karma(i), karma(i + vec2(1, 0)), f.x), mix(karma(i + vec2(0, 1)), karma(i + vec2(1, 1)), f.x), f.y);
}
float katman(vec2 p){ return gurultu(p) * .55 + gurultu(p * 2.03 + 7.1) * .29 + gurultu(p * 4.1 + 3.7) * .16; }
float bant(float r, float a, float b, float y){ return smoothstep(a, a + y, r) * (1. - smoothstep(b - y, b, r)); }

// En yakın kilidin sırası ve o kilide göre yerel konum (x teğet, y merkezden uzaklık).
vec3 kilitYeri(vec2 p, float r, float aci){
  float s = floor(aci / (TAU / 9.) + .5);
  float d = aci - s * TAU / 9.;
  float sira = mod(s, 9.);
  float y = r * cos(d) + (sira < .5 ? u_ust * .026 : 0.);
  return vec3(r * sin(d), y, sira);
}
float govde(vec2 q){
  float en = mix(.034, .098, clamp((q.y - .842) / .213, 0., 1.));
  return min(min((en - abs(q.x)) * .95, q.y - .842), 1.055 - q.y);
}
float kristal(vec2 q){
  float en = mix(.016, .049, clamp((q.y - .895) / .13, 0., 1.));
  return min(min((en - abs(q.x)) * .95, q.y - .895), 1.025 - q.y);
}
float sembol(float r, float aci){
  float v = (r - .748) / .104;
  if (v < 0. || v > 1.) return 0.;
  return texture2D(u_sembol, vec2((aci + u_donus) / TAU, v)).r;
}
float yukseklik(vec2 p){
  float r = length(p), aci = atan(p.x, p.y);
  float h = bant(r, IC - .004, 1., .016) * .040;
  h -= bant(r, .736, .864, .006) * .016;
  float dilim = fract((aci + u_donus) / TAU * u_sayi);
  h -= bant(r, .738, .862, .004) * (1. - smoothstep(0., .035, min(dilim, 1. - dilim))) * .010;
  h += sembol(r, aci) * .011;
  // Dış bant: iki ince oluk ve kilitler arasında kertikler.
  h -= bant(r, .884, .893, .003) * .010 + bant(r, .968, .975, .003) * .010;
  float kertik = abs(fract(aci / TAU * 54. + .5) - .5);
  h += bant(r, .905, .957, .005) * smoothstep(.10, .16, kertik) * .008;
  vec3 k = kilitYeri(p, r, aci);
  h += smoothstep(0., .014, govde(k.xy)) * .034;
  h -= smoothstep(-.003, .005, kristal(k.xy)) * .012;
  return h;
}

vec3 su(vec2 q, float t){
  float R = length(q);
  float a = katman(q * 2.1 + vec2(t * .16, -t * .11));
  float b = katman(q * 2.9 + vec2(-t * .13, t * .19) + a * 1.7);
  float damar = 1. - abs(2. * katman(q * 2.4 + vec2(b, a) * 1.1 + t * .09) - 1.);
  float ince = 1. - abs(2. * katman(q * 5.2 + vec2(a, b) * 2.2 - t * .06) - 1.);
  float halka = .5 + .5 * sin(R * 24. - t * 2.6 + b * 6.);
  vec3 c = mix(vec3(.015, .11, .30), vec3(.12, .42, .80), smoothstep(.25, .8, b));
  c += vec3(.42, .72, 1.) * pow(damar, 3.5) * .42 * smoothstep(.0, .8, R);
  c += vec3(.75, .90, 1.) * pow(ince, 6.) * .45 * smoothstep(.15, .95, R);
  c += vec3(.30, .60, .95) * halka * halka * .24 * smoothstep(1.02, .35, R);
  c += vec3(.55, .82, 1.) * pow(R, 9.) * .75;
  return c * mix(.50, 1., smoothstep(.30, .85, R)); // Ortası yazı için sakin kalır.
}

void main(){
  vec2 p = (gl_FragCoord.xy / u_boy * 2. - 1.) * ${PAY.toFixed(1)};
  float px = ${(PAY * 2).toFixed(1)} / u_boy.x;
  float r = length(p), aci = atan(p.x, p.y);
  vec2 dis = p / max(r, 1e-4);
  vec4 c = vec4(0.);

  // Su yüzeyi
  if (u_acik > .001 && r < IC + .02) {
    float a = smoothstep(IC * u_acik + .012, IC * u_acik - .012, r);
    c = vec4(su(p / IC, u_zaman), 1.) * a;
  }

  vec3 k = kilitYeri(p, r, aci);
  float gv = govde(k.xy);
  float halkaMaske = smoothstep(IC - px, IC + px, r) * (1. - smoothstep(1. - px, 1. + px, r));
  float maske = max(halkaMaske, smoothstep(-px, px, gv));
  float yanan = 0.;
  for (int i = 0; i < 9; i++) if (abs(float(i) - k.z) < .5) yanan = u_kilit[i];

  if (maske > .001) {
    float e = max(px, .0022);
    float h = yukseklik(p);
    vec3 n = normalize(vec3((h - yukseklik(p + vec2(e, 0.))) / e, (h - yukseklik(p + vec2(0., e))) / e, .85));
    vec3 L = normalize(u_isikYon);
    float band = bant(r, .738, .862, .003);
    float firca = gurultu(vec2(aci * 60., r * 9.)) * .5 + gurultu(p * 9. + 4.) * .5;
    vec3 metal = mix(vec3(.40, .43, .49), vec3(.25, .275, .33), band) * (.80 + .40 * firca);
    float sem = sembol(r, aci);
    metal = mix(metal, vec3(.80, .83, .87), sem * .75);
    float gv1 = smoothstep(0., .01, gv);
    metal = mix(metal, vec3(.33, .345, .39) * (.85 + .3 * firca), gv1);

    float yay = max(dot(n, L), 0.);
    float parlak = pow(max(dot(reflect(-L, n), vec3(0., 0., 1.)), 0.), 18.);
    vec3 ortam = mix(u_gok * .30 + .03, u_gok * .95 + .10, n.y * .5 + .5);
    vec3 renk = metal * (ortam + u_isik * yay * .95) + u_isik * parlak * .20;

    // Su yüzeyinden iç kenarlara vuran mavi ışık
    float yakin = exp(-(r - IC) * 11.) * max(dot(n.xy, -dis) + .42, 0.);
    renk += vec3(.28, .62, 1.) * yakin * u_acik * (.85 + .15 * sin(u_zaman * 3.1 + aci * 3.));

    // Kristal: sönükken koyu bakır, kilitlenince kehribar
    float kr = kristal(k.xy);
    float ic = smoothstep(-.002, .004, kr);
    vec3 sonuk = vec3(.20, .085, .055) * (ortam + yay * .7) + parlak * .12;
    vec3 yanik = mix(vec3(.96, .36, .07), vec3(1., .82, .46), smoothstep(.0, .026, kr));
    renk = mix(renk, mix(sonuk, yanik, yanan), ic);
    renk += vec3(1., .46, .12) * yanan * (1. - ic) * exp(max(-kr, 0.) * -34.) * .55;
    // Tepedeki kilit kapanırken altındaki sembol yanar.
    renk += vec3(1., .55, .18) * sem * u_ust * step(abs(aci), TAU / u_sayi * .5) * 1.1;

    c = mix(c, vec4(renk, 1.), maske);
  } else {
    // Geçidin gölgesi ve yanan kilitlerin havadaki ışıması
    float uzak = max(r - 1., 0.) + max(IC - r, 0.);
    float golge = exp(-uzak * 24.) * .30 * (1. - u_acik * step(r, IC));
    c += vec4(0., 0., 0., golge) * (1. - c.a);
    c.rgb += vec3(1., .46, .14) * yanan * exp(gv * 26.) * .40;
  }
  c.rgb += vec3(.22, .52, .95) * u_acik * exp(-max(r - .98, 0.) * 9.) * step(.98, r) * .30 * smoothstep(1.3, 1.12, r);

  // Açılış patlaması: taşan, sonra yüzeye çekilen su
  if (u_pat >= 0. && u_pat < 1.7) {
    float ac = smoothstep(0., .28, u_pat), cek = smoothstep(.62, 1.35, u_pat);
    float R = mix(mix(.04, 1.03, ac * ac * (3. - 2. * ac)), IC, cek);
    float ucusan = katman(vec2(aci * 2.6 + 9., u_pat * 5.)) + .55 * katman(dis * 6. - u_pat * 4.);
    R += (ucusan - .75) * .30 * ac * (1. - cek);
    float d = clamp(r / max(R, .01), 0., 1.);
    float kopuk = katman(p * 7. - dis * u_pat * 6.) * .6 + katman(p * 15. + u_pat * 3.) * .4;
    // Kenar tek çizgi değil, seyrelen köpüktür.
    float a = smoothstep(R + .04, R - .20 * ac * (1. - cek) - .02, r + (kopuk - .5) * .34 * (1. - cek)) * (1. - smoothstep(1.05, 1.6, u_pat));
    vec3 b = mix(vec3(.95, .99, 1.), vec3(.42, .74, 1.), smoothstep(.30, 1., d + (kopuk - .5) * .9));
    b = mix(b, vec3(.90, .97, 1.), smoothstep(.62, .8, kopuk + d * .22));
    c = mix(c, vec4(b, 1.), a);
    c.rgb += vec3(.45, .75, 1.) * exp(-max(r - R, 0.) * 7.) * (1. - a) * ac * (1. - cek) * .55 * smoothstep(1.3, 1.1, r);
  }
  gl_FragColor = c;
}`;

  function derle(gl, tur, kaynak) {
    const s = gl.createShader(tur);
    gl.shaderSource(s, kaynak);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || "gölgelendirici derlenmedi");
    return s;
  }

  // Bütün semboller yan yana tek şerit: R kanalı kabartma.
  function serit(semboller, genis) {
    const t = document.createElement("canvas");
    t.width = genis; t.height = genis / 32;
    const c = t.getContext("2d"), hucre = t.width / semboller.length, b = t.height;
    c.fillStyle = "#000"; c.fillRect(0, 0, t.width, b);
    c.strokeStyle = c.fillStyle = "#fff"; c.lineCap = "round"; c.lineWidth = b * .06;
    // Halkada bir hücre yaklaşık 1,78 kat enlidir; şeritte daha dar durduğu için yatayda telafi edilir.
    const sy = b * .42, sx = sy * (hucre / b) / (TAU * .8 / semboller.length / .104);
    semboller.forEach(([, yildizlar, cizgiler], i) => {
      const yer = ([x, y]) => [(i + .5) * hucre + x * sx, b / 2 + y * sy];
      for (const [a, z] of cizgiler) { c.beginPath(); c.moveTo(...yer(yildizlar[a])); c.lineTo(...yer(yildizlar[z])); c.stroke(); }
      for (const y of yildizlar) { const [x, z] = yer(y); c.beginPath(); c.ellipse(x, z, b * .075 * sx / sy, b * .075, 0, 0, TAU); c.fill(); }
    });
    return t;
  }

  return class {
    constructor(tuval, semboller, { sakin = false } = {}) {
      this.tuval = tuval; this.semboller = semboller; this.sakin = sakin;
      this.donus = 0; this.zaman = 0; this.ust = 0; this.acik = 0; this.pat = -1; this.kilit = new Float32Array(9);
      this.hiz = .05; this.kuyruk = []; this.is = null; this.yon = 1;
      this.oran = 1; this.yavas = 0; this.gorunur = true; this.son = 0; this.isaret = [0, 0];
      this.gl = tuval.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: "low-power" });
      if (!this.gl) throw new Error("WebGL yok");
      this.kur();
      tuval.addEventListener("webglcontextlost", o => { o.preventDefault(); this.kayip = true; });
      tuval.addEventListener("webglcontextrestored", () => { this.kayip = false; this.kur(); this.uyan(); });
      new ResizeObserver(() => { this.boyutla(); this.uyan(); }).observe(tuval);
      new IntersectionObserver(([k]) => { this.gorunur = k.isIntersecting; this.uyan(); }).observe(tuval);
      document.addEventListener("visibilitychange", () => this.uyan());
      this.boyutla();
      this.uyan();
    }

    kur() {
      const gl = this.gl, p = gl.createProgram();
      gl.attachShader(p, derle(gl, gl.VERTEX_SHADER, KOSE));
      gl.attachShader(p, derle(gl, gl.FRAGMENT_SHADER, PARCA));
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || "program bağlanmadı");
      gl.useProgram(p);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0); gl.bindAttribLocation(p, 0, "k");
      gl.vertexAttribPointer(gl.getAttribLocation(p, "k"), 2, gl.FLOAT, false, 0, 0);
      gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      const genis = Math.min(gl.getParameter(gl.MAX_TEXTURE_SIZE), 4096);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, serit(this.semboller, genis));
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      this.yer = Object.fromEntries(["boy", "zaman", "donus", "ust", "acik", "pat", "sayi", "kilit", "isikYon", "isik", "gok"].map(a => [a, gl.getUniformLocation(p, "u_" + a)]));
      gl.uniform1f(this.yer.sayi, this.semboller.length);
    }

    boyutla() {
      const css = this.tuval.clientWidth;
      if (!css) return;
      const px = Math.round(Math.min(css * Math.min(devicePixelRatio || 1, 2), 1400) * this.oran);
      if (Math.abs(px - this.tuval.width) > 2) this.tuval.width = this.tuval.height = px;
    }

    uyan() {
      if (this.istek || this.kayip || !this.gorunur || document.hidden) return;
      this.son = 0;
      this.istek = requestAnimationFrame(t => this.kare(t));
    }

    kare(t) {
      this.istek = 0;
      if (this.kayip || !this.gorunur || document.hidden || !this.tuval.isConnected) return;
      const mesgul = this.is || this.kuyruk.length || (this.pat >= 0 && this.pat < 1.7);
      // Boşta 30 kare yeter; telefonun pilini yemesin.
      if (this.son && !mesgul && t - this.son < 30) { this.istek = requestAnimationFrame(z => this.kare(z)); return; }
      const ham = this.son ? t - this.son : 16;
      this.son = t;
      const dt = Math.min(ham / 1000, .05);
      this.ilerle(dt);
      this.ciz();
      // Cihaz yetişemiyorsa çözünürlüğü düşürür.
      this.yavas = mesgul && ham > 34 ? this.yavas + 1 : Math.max(0, this.yavas - .25);
      if (this.yavas > 12 && this.oran > .5) { this.oran -= .17; this.yavas = 0; this.boyutla(); }
      if (!this.sakin || this.is || this.kuyruk.length) this.istek = requestAnimationFrame(z => this.kare(z));
    }

    ilerle(dt) {
      this.zaman += dt;
      if (this.pat >= 0) this.pat += dt;
      if (!this.is && this.kuyruk.length) this.is = this.kuyruk.shift()();
      if (this.is) { if (this.is(dt * (this.kuyruk.length ? 2.5 : 1))) this.is = null; }
      else if (!this.sakin) this.donus += this.hiz * dt;
    }

    // Halkayı sembol tepeye gelene kadar çevirir, tepedeki kilidi indirir, sıradaki kilidi yakar.
    kilitle(sira, sembol) {
      const lamba = KILIT_SIRASI[sira];
      return new Promise(bitti => {
        this.kuyruk.push(() => {
          const hedef = TAU * (sembol + .5) / this.semboller.length, bas = this.donus, yon = this.yon *= -1;
          let yol = ((hedef - bas) * yon % TAU + TAU) % TAU;
          if (yol < 1.7) yol += TAU;
          const sure = this.sakin ? 0 : .55 + yol * .20;
          let g = 0;
          return dt => {
            g += dt;
            const o = sure ? Math.min(g / sure, 1) : 1, y = o < .5 ? 4 * o ** 3 : 1 - (2 - 2 * o) ** 3 / 2;
            this.donus = bas + yon * yol * y;
            if (o < 1) return false;
            const s = this.sakin ? 1 : g - sure;
            this.ust = this.sakin ? 0 : s < .1 ? s / .1 : s < .3 ? 1 : Math.max(0, 1 - (s - .3) / .22);
            this.kilit[lamba] = Math.max(this.kilit[lamba], Math.min(1, s / .12));
            if (s > .1 && bitti) { bitti(); bitti = null; }
            return s >= .52;
          };
        });
        this.uyan();
      });
    }

    ac() {
      return new Promise(bitti => {
        this.kuyruk.push(() => {
          if (!this.sakin) this.pat = 0;
          let g = 0;
          return dt => {
            g += dt;
            this.acik = this.sakin ? 1 : Math.min(1, g / .45);
            if (g >= .9 || this.sakin) { bitti(); return true; }
            return false;
          };
        });
        this.uyan();
      });
    }

    kapat() {
      this.kuyruk.push(() => dt => {
        const d = this.sakin ? 1 : dt * 2.4;
        this.acik = Math.max(0, this.acik - d);
        for (let i = 0; i < 9; i++) this.kilit[i] = Math.max(0, this.kilit[i] - d);
        return !this.acik && this.kilit.every(k => !k);
      });
      this.uyan();
    }

    // Sayfa açılışında kayıtlı durumu animasyonsuz kurar.
    kurulu(kilitSayisi, acik) {
      KILIT_SIRASI.forEach((k, i) => { this.kilit[k] = i < kilitSayisi ? 1 : 0; });
      this.acik = acik ? 1 : 0;
      this.uyan();
    }

    ortam(faz, x, y) { this.faz = faz; this.cisim = [x, y]; this.uyan(); }

    ciz() {
      const gl = this.gl, y = this.yer, f = FAZ[this.faz] || FAZ.gece, [cx, cy] = this.cisim || [.4, .6];
      gl.viewport(0, 0, this.tuval.width, this.tuval.height);
      gl.uniform2f(y.boy, this.tuval.width, this.tuval.height);
      gl.uniform1f(y.zaman, this.zaman % 1000);
      gl.uniform1f(y.donus, this.donus % TAU);
      gl.uniform1f(y.ust, this.ust);
      gl.uniform1f(y.acik, this.acik);
      gl.uniform1f(y.pat, this.pat);
      gl.uniform1fv(y.kilit, this.kilit);
      gl.uniform3f(y.isikYon, cx + this.isaret[0] * .5, cy + this.isaret[1] * .4, .85);
      gl.uniform3fv(y.isik, f.isik);
      gl.uniform3fv(y.gok, f.gok);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
  };
})();
