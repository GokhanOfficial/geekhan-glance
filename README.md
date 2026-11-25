# geekhan ana sayfası

[Glance](https://github.com/glanceapp/glance) için Türkçe ana sayfa. Üç sayfa var: Ana Sayfa, Keşfet, Sunucular.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `config/glance.yml` | Tema, fontlar, sayfa listesi |
| `config/home.yml`, `discover.yml`, `homelab.yml` | Sayfalar |
| `config/widgets/gokyuzu.yml` | Saat, tarih ve Sivas hava durumu |
| `config/widgets/piyasalar.yml` | Döviz, altın, borsa |
| `config/widgets/servisler.yml` | Durumu izlenen servisler |
| `config/akislar/*.yml` | RSS kaynakları (Ana Sayfa ve Keşfet ortak kullanır) |
| `config/widgets/beszel.yml` | Sunucu durumları |
| `assets/user.css` | Görünüm |
| `assets/geekhan.js` | Glance'ın sabit İngilizce metinlerinin çevirisi, saat, gökyüzü |
| `guncelle.sh` | Repodan güncelleme ve yeniden başlatma (cron için) |
| `.env` | Gizli değerler; repoda yok, örneği `.env.example` |

## Kurulum

```bash
git clone https://github.com/GokhanOfficial/geekhan-glance.git
cd geekhan-glance
cp .env.example .env   # sonra doldur
docker compose up -d
```

`.env` içindeki beş değişkenden biri tanımlı değilse Glance hiç açılmaz. `docker compose restart` yeni `.env` değerlerini okumaz; `docker compose up -d` gerekir.

Widget'lar Glance 0.8 ve sonrasını gerektirir.

## Otomatik güncelleme

`guncelle.sh` repodaki son hâli çeker. `config`, `assets`, `.env` veya `docker-compose.yml` değiştiyse ayarı doğrular ve Glance'ı yeniden başlatır. Ayar hatalıysa çalışan Glance'a dokunmaz.

`crontab -e` ile ekle (yolu kendine göre düzelt):

```cron
*/15 * * * * /opt/geekhan-glance/guncelle.sh >> /opt/geekhan-glance/guncelle.log 2>&1
37 4 * * * /opt/geekhan-glance/guncelle.sh --zorla >> /opt/geekhan-glance/guncelle.log 2>&1
```

İlk satır değişiklikleri 15 dakikada bir uygular, ikincisi her gece koşulsuz yeniden başlatır. Crontab, klasörün sahibi olan ve `docker` komutunu çalıştırabilen kullanıcıya ait olmalı.

Sunucuda yalnızca `.env` dosyasını düzenle; öteki dosyaları elle değiştirirsen `git pull` çakışabilir.

## Beszel

Beszel panelindeki UUID biçimli "universal token" yalnızca agent kaydı içindir, API'de çalışmaz. Widget bu yüzden e-posta ve parolayla oturum açar. Beszel'de salt okunur bir kullanıcı oluşturup sistemleri onunla paylaşman yeterli. Widget yalnızca `BESZEL_SYSTEMS` içindeki ID'leri gösterir; değer boşsa (`BESZEL_SYSTEMS=`) hepsini listeler.

Beszel sürümün parola ile girişi kapatıyorsa (`DISABLE_PASSWORD_AUTH`) widget çalışmaz.

## Veri kaynakları

- Döviz ve endeksler: Yahoo Finance, gecikmeli olabilir. Dövizde günlük değişim önceki kapanıştan hesaplanır.
- Altın: Gramhane satış fiyatı (alış için satırın üzerine gel). Grafik yaklaşıktır: ons × dolar kuru.
- Hava: Open-Meteo.
- Fontlar: Google Fonts (geekhan.com ile aynı aile).

`geekhan.js` değişirse `glance.yml` içindeki `?v=` sayısını artır, yoksa tarayıcı eskisini gösterebilir.
