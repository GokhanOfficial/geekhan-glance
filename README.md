# geekhan ana sayfası

[Glance](https://github.com/glanceapp/glance) için Türkçe ana sayfa. Üç sayfa var: Ana Sayfa, Keşfet, Sunucular.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `config/glance.yml` | Tema, fontlar, sayfa listesi |
| `config/home.yml`, `discover.yml`, `homelab.yml` | Sayfalar |
| `config/widgets/sahne.yml` | Sivas göğü, geçit, saat ve hava durumu |
| `config/widgets/kisisel.yml` | Kaldığın yer, son 14 gün, kotalar |
| `config/widgets/piyasalar.yml` | Döviz, altın, borsa |
| `config/widgets/servisler.yml` | Siteler ve durumları |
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

## Kurulum

```bash
git clone https://github.com/GokhanOfficial/geekhan-glance.git
cd geekhan-glance
cp .env.example .env   # sonra doldur
docker compose up -d
```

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

## Beszel

Beszel panelindeki UUID biçimli "universal token" yalnızca agent kaydı içindir, API'de çalışmaz. Widget bu yüzden e-posta ve parolayla oturum açar. Beszel'de salt okunur bir kullanıcı oluşturup sistemleri onunla paylaşman yeterli. Widget yalnızca `BESZEL_SYSTEMS` içindeki ID'leri gösterir; değer boşsa (`BESZEL_SYSTEMS=`) hepsini listeler.

Beszel sürümün parola ile girişi kapatıyorsa (`DISABLE_PASSWORD_AUTH`) widget çalışmaz.

## Veri kaynakları

- Döviz ve endeksler: Yahoo Finance, gecikmeli olabilir. Dövizde günlük değişim önceki kapanıştan hesaplanır.
- Altın: Gramhane satış fiyatı (alış için satırın üzerine gel). Grafik yaklaşıktır: ons × dolar kuru.
- Hava: Open-Meteo.
- Fontlar: Google Fonts (geekhan.com ile aynı aile).

`assets` içindeki bir `.js` dosyası değişirse `glance.yml` içindeki `?v=` sayısını artır, yoksa tarayıcı eskisini gösterebilir.
