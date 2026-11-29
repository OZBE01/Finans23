# Finans23 · Kişisel Yatırım & Analiz Merkezi

Tek dosyalık, bağımlılıksız kişisel yatırım takip uygulaması (PWA). GitHub Pages üzerinde ücretsiz çalışır.

| Dosya | Görev |
|---|---|
| `index.html`, `manifest.json`, `sw.js`, ikonlar | Uygulama (Pages) |
| `fetch_prices.py`, `fetch_calendar.py`, `.github/workflows/prices.yml` | Günlük son kapanış verisi (TEFAS, TCMB, Yahoo) ve resmî ekonomik takvim (TÜİK, TCMB, BEA, Fed, BLS) |
| `prices.json`, `takvim.ics` | İş akışının ürettiği dosyalar (elle yüklenmez; GitHub günceller) |
| `YEDEK-KURULUM.md` | Günlük yedek, zamanlanmış arşiv ve gizlilik rehberi |
| `yedek-arsivi/` | **Özel** yedek deposuna kopyalanacak şablonlar (bu depoda çalışmaz) |

- **Veri:** Cihazda LocalStorage (şema 2, sürümlü ve kayıpsız geçiş) ve isteğe bağlı GitHub Gist eşitlemesi.
- **Gist eşitlemesi:**
  - Şifresiz biçim geriye uyumludur.
  - İsteğe bağlı olarak istemci tarafında AES-GCM ile şifrelenebilir.
  - Çakışmada sessizce üzerine yazılmaz.
- **Token:** Yalnızca cihazın tarayıcısında saklanır. Gist'e, yedeğe, rapora veya loglara yazılmaz.
- **Secret Gist özel değildir:** Bağlantıyı bilen herkes görebilir.
- **Yapay zekâ yorumu (isteğe bağlı):** Gemini API anahtarı yalnızca cihazda saklanır; yorum telefonda/tarayıcıda oluşur, isimsiz portföy rakamları gönderilir, herkese açık repoya yazılmaz.
- **Fiyatlar:** Canlı değildir; "son kapanış" olarak kaynağı ve tarihiyle gösterilir. Doğrulanamayan her değer "Veri yok" olarak görünür.

Yatırım tavsiyesi değildir.
