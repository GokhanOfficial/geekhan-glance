<img src="docs/images/icon.svg" alt="" width="72" height="72">

# geekhan ana sayfası

[Glance](https://github.com/glanceapp/glance) üzerine kurulu, Türkçe, kişisel bir başlangıç sayfası: Anki kartı soran animasyonlu bir geçit, yarım kalan dersler ve diziler, piyasalar, haber akışları ve kendi sunucularının durumu.

<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/images/ana-sayfa-acik.webp">
  <img src="docs/images/ana-sayfa-koyu.webp" alt="Ana sayfa: Sivas göğü önünde yedi kilidinden üçü yanan geçit, solda saat ve yaklaşan sınavlar, sağda hava durumu">
</picture>

## Neler var

Üç sayfa var: Ana Sayfa, Keşfet, Sunucular.

- **Geçit:** her cevaplanan Anki kartı bir kilidi kapatır; yedincisi geçidi açar ve yarım kalan derse götürür.
- **Kişisel paneller:** kaldığın ders, dizi ve film, son 14 gün, yapay zekâ kotaları.
- **Günlük bilgiler:** Sivas göğü ve hava durumu, döviz, altın, borsa, yemekhane menüsü.
- **Keşfet:** Türkçe bilim, yazılım ve teknoloji akışları, YouTube videoları.
- **Sunucular:** Beszel ölçümleri, sitelerin erişilebilirliği (giriş servisi dahil), yeni sürümler.

Sayfa tek bir kişiye göre yapıldı: Kratos oturumu ister ve alan adları `geekhan.com` üzerinedir. Ayrıntı [Kurulum](#kurulum) bölümünde.

## Ekran görüntüleri

Görüntülerdeki kartlar, dersler, filmler, kotalar, siteler, sunucular ve haberler uydurma demo verisidir.

| Kart cevabı | Paneller |
|:---:|:---:|
| <img src="docs/images/gecit-kart.webp" alt="Geçidin ortasında bir demo tıp kartının cevabı, altında Bilemedim ve Bildim düğmeleri"> | <img src="docs/images/paneller.webp" alt="Piyasalar, yemekhane, kaldığın yer, son 14 gün, kotalar, sunucular, siteler ve kısayollar panelleri"> |
| Soru geçidin içinde açılır, cevap oradan verilir. | Geçidin altındaki bölüm. |

| Keşfet | Sunucular |
|:---:|:---:|
| <img src="docs/images/kesfet.webp" alt="Keşfet sayfası: bilim, yazılım ve teknoloji yazıları sütunlar hâlinde"> | <img src="docs/images/sunucular.webp" alt="Sunucular sayfası: beş sunucunun işlemci, bellek ve disk çubukları, yeni sürümler, site durumları ve yönetim bağlantıları"> |
| Akışlar `config/akislar` altında. | Sunucu ölçümleri Beszel'den gelir. |

<p align="center">
  <img src="docs/images/telefon.webp" alt="Telefon görünümü: saat, yaklaşan sınavlar, geçit ve kilit sembolleri tek sütunda" width="300">
  <br>Telefonda
</p>

## Kurulum

```bash
git clone https://github.com/GokhanOfficial/geekhan-glance.git
cd geekhan-glance
cp .env.example .env   # sonra doldur
docker compose up -d
```

`docker-compose.yml` dışarıya port açmaz ve `traefik-proxy` adlı hazır bir Docker ağı bekler; sayfaya Traefik üzerinden erişilir. Kendi alan adında çalıştırmak için `config/` içindeki adresleri, `gecit/traefik-home.yml` dosyasını ve `gecit/sunucu.py` içindeki varsayılan adresleri (`GECIT_GIRIS`, `GECIT_ANA`, `GECIT_DERS_ADRES`, `GECIT_IZLEME_ADRES`) değiştirmen gerekir.

`.env` içindeki `BESZEL_`, `HUZURSUZ_BEYIN_URL` ve `_ADRES` değişkenlerinden biri tanımlı değilse Glance hiç açılmaz. `docker compose restart` yeni `.env` değerlerini okumaz; `docker compose up -d` gerekir.

Widget'lar Glance 0.8 ve sonrasını gerektirir.

## Otomatik güncelleme

`guncelle.sh` repodaki son hâli çeker. `config`, `assets`, `gecit`, `.env` veya `docker-compose.yml` değiştiyse ayarı doğrular ve servisleri yeniden başlatır. Ayar hatalıysa çalışan Glance'a dokunmaz.

`crontab -e` ile ekle (yolu kendine göre düzelt):

```cron
*/15 * * * * /opt/geekhan-glance/guncelle.sh >> /opt/geekhan-glance/guncelle.log 2>&1
37 4 * * * /opt/geekhan-glance/guncelle.sh --zorla >> /opt/geekhan-glance/guncelle.log 2>&1
```

İlk satır değişiklikleri 15 dakikada bir uygular, ikincisi her gece koşulsuz yeniden başlatır. Crontab, klasörün sahibi olan ve `docker` komutunu çalıştırabilen kullanıcıya ait olmalı.

Sunucuda yalnızca `.env` dosyasını düzenle; öteki dosyaları elle değiştirirsen `git pull` çakışabilir.

## Sürüm güncelleme

`docker-compose.yml` içindeki iki imaj da `etiket@sha256:özet` biçiminde sabittir. Bu yüzden etiket izleyen bir güncelleyici (ör. Watchtower) bunları kendiliğinden yenilemez.

1. Dependabot (`.github/dependabot.yml`) yeni sürüm ya da özet için çekme isteği açar.
2. GitHub Actions geçit testlerini ve Glance ayar doğrulamasını yeni imajlarla koşar.
3. İstek birleştirilince sunucudaki `guncelle.sh` imajı çeker ve servisleri yeniden oluşturur.

Elle güncellerken etiketi ve özeti birlikte değiştir. Özeti `docker buildx imagetools inspect <imaj>:<etiket>` gösterir.

## Geçit

Ana sayfadaki geçit Anki kartı sorar. Her cevap bir kilidi kapatır, yedincisi geçidi açar ve yarım kalan derse götürür. Sayılan şey cevaptır, doğru cevap değil. Gün 04.00'te döner.

```
tarayıcı ── Traefik ──┬─ sayfa ──────── gecit/dogrula ── glance
                      └─ /gecit/api/ ── gecit ──┬─ Kratos: bu oturum sahibin mi?
                                                ├─ GeekDers, GeekMovie: sahibin çereziyle
                                                ├─ kota paneli
                                                └─ kartlar.json, cevaplar.json
                                                        │ Syncthing
                                                   kopru.py ── Anki ── AnkiWeb
```

- Servis parola, anahtar veya yönetici hesabı tutmaz. Sayfayı açan tarayıcının Kratos oturumunu kullanır, yalnız `GECIT_SAHIP` kimliğini kabul eder. Kratos cevap vermezse kimse giremez.
- AnkiConnect'in şifresi yoktur ve deste silebilir, bu yüzden ağa açılmaz. Köprü Anki'nin yanında çalışır, iki taraf yalnız iki dosya üzerinden konuşur. Her dosyayı tek taraf yazar.
- Kart arada telefonda çalışıldıysa cevap uygulanmaz. AnkiWeb tam eşitleme isterse köprü durur ve cevapları bekletir.

Kurulum:

1. `.env` içine `GECIT_SAHIP`, `GECIT_KOTA`, `GECIT_VERI` yaz. `GECIT_VERI` klasörünü önceden aç ve 1500 kullanıcısına ver.
2. Kratos'ta `selfservice.allowed_return_urls` listesine sayfanın adresini ekle.
3. `docker compose up -d`, sonra `gecit/traefik-home.yml` dosyasını Traefik'in dinamik klasörüne kopyala.
4. Anki'nin çalıştığı makinede `gecit/kopru-kur.sh` çalıştır.

Testler:

```bash
python3 -m unittest discover -s gecit -p test_sunucu.py
KOPRU_TEST_ANKI=http://127.0.0.1:18765/api python3 gecit/test_kopru.py   # boş bir koleksiyon ister
```

`main` dalına gönderimlerde ve çekme isteklerinde `.github/workflows/ci.yml` geçit testlerini ve Glance ayar doğrulamasını koşar. Köprü testi Anki istediği için orada atlanır.

## Beszel

Beszel panelindeki UUID biçimli "universal token" yalnızca agent kaydı içindir, API'de çalışmaz. Widget bu yüzden e-posta ve parolayla oturum açar. Beszel'de salt okunur bir kullanıcı oluşturup sistemleri onunla paylaşman yeterli. Widget yalnızca `BESZEL_SYSTEMS` içindeki ID'leri gösterir; değer boşsa (`BESZEL_SYSTEMS=`) hepsini listeler.

Beszel sürümün parola ile girişi kapatıyorsa (`DISABLE_PASSWORD_AUTH`) widget çalışmaz.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `config/glance.yml` | Tema, fontlar, sayfa listesi |
| `config/home.yml`, `discover.yml`, `homelab.yml` | Sayfalar |
| `config/widgets/sahne.yml` | Sivas göğü, geçit, saat ve hava durumu |
| `config/widgets/kisisel.yml` | Kaldığın yer, son 14 gün, kotalar |
| `config/widgets/piyasalar.yml` | Döviz, altın, borsa |
| `config/widgets/servisler.yml` | Siteler ve durumları; giriş servisi `auth.geekhan.com/healthz` ile izlenir |
| `config/widgets/yemekhane.yml` | Hastane ve KYK menüsü (SivasYemek) |
| `config/akislar/*.yml` | RSS kaynakları (Keşfet sayfası) |
| `config/widgets/beszel.yml` | Sunucu durumları |
| `assets/user.css` | Görünüm |
| `assets/geekhan.js` | Glance'ın sabit İngilizce metinlerinin çevirisi, saat, gökyüzü |
| `assets/gecit.js`, `gecit-cizim.js`, `panel.js` | Geçidin kart akışı, WebGL çizimi ve kişisel paneller |
| `assets/takimyildizlar.js` | Halkadaki semboller; `araclar/takimyildizlar.py` üretir |
| `gecit/sunucu.py` | Kişisel veri servisi ve giriş denetimi |
| `gecit/kopru.py` | Anki ile geçit arasındaki köprü |
| `guncelle.sh` | Repodan güncelleme ve yeniden başlatma (cron için) |
| `.env` | Gizli değerler; repoda yok, örneği `.env.example` |

## Veri kaynakları

- Döviz ve endeksler: Yahoo Finance, gecikmeli olabilir. Dövizde günlük değişim önceki kapanıştan hesaplanır.
- Altın: Gramhane satış fiyatı (alış için satırın üzerine gel). Grafik yaklaşıktır: ons × dolar kuru.
- Hava: Open-Meteo.
- Fontlar: Google Fonts (geekhan.com ile aynı aile).

`assets` içindeki bir `.js` dosyası değişirse `glance.yml` içindeki `?v=` sayısını artır, yoksa tarayıcı eskisini gösterebilir.
