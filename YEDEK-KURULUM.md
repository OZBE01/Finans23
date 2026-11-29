# Finans23 · Yedekleme ve Güvenlik Kurulumu

Bu rehberdeki adımları **sen** yaparsın; uygulama veya bu depo senin adına token oluşturmaz, Gist açmaz, secret girmez.

## 1. Günlük yedek (uygulama açıkken)

**Rapor → Günlük Otomatik Yedek** kutusunu işaretle.

- Uygulama açıldığında ve tekrar öne geldiğinde, o gün yedek alınmamışsa Gist'teki `finans23-gunluk-yedek.json` dosyasına zaman damgalı bir yedek yazılır.
- Aynı gün ikinci kez yazılmaz. Önceki günler Gist'in **Revisions** geçmişinde kalır.
- **Uygulama kapalıyken çalışmaz.** Başarısız olursa nedeni gösterilir ve **Tekrar dene** butonu çıkar.

## 2. Zamanlanmış yedek arşivi (uygulama kapalıyken, isteğe bağlı)

Bu iş akışı GitHub Actions ile her gün Gist'teki son yedeği okur ve **özel bir depoya** tarihli dosya olarak kaydeder.

### Neden ayrı ve özel bir depo?

Finans23 deposu herkese açık (Pages için). Yedekler oraya yazılsaydı herkes görebilirdi. Bu yüzden yedekler senin açacağın **private** bir depoda tutulur. İş akışı kayıtları (log) da orada özel kalır.

### Adımlar

1. **Özel depo aç:** github.com → **New repository** → ad: `finans23-yedek` → **Private** → Create.
2. **Dosyaları ekle:** Bu depodaki iki dosyayı yeni depoya koy:
   - `yedek-arsivi/archive_backup.py` → yeni depoda kök dizine `archive_backup.py` olarak yükle.
   - `yedek-arsivi/backup.yml` → **Add file → Create new file** ile `.github/workflows/backup.yml` adıyla oluştur ve içeriği yapıştır. Web yükleme gizli klasörleri kabul etmediği için bu yol gerekli.
3. **Okuma token'ı oluştur** (eşitleme token'ından ayrı olması önerilir):
   - GitHub → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**.
   - **Account permissions → Gists: Read-only.** Başka hiçbir izin verme.
   - Bir süre sınırı koy.
4. **Secret'ları gir:** `finans23-yedek` deposu → **Settings → Secrets and variables → Actions → New repository secret**:
   - `GIST_TOKEN` = 3. adımdaki token
   - `GIST_ID` = uygulamadaki Gist ID
5. **Dene:** **Actions → Finans23 yedek arşivi → Run workflow**. Başarılıysa `archive/` klasöründe `finans23-YYYY-MM-DD_SSDD-gunluk.json` gibi bir dosya oluşur.

### Saklama ve geri yükleme

- `backup.yml` içindeki `MAX_BACKUPS: "90"` en fazla 90 dosya tutar. Daha eskileri klasörden kaldırılır ama **git geçmişinde kalır**; depo geçmişinden geri alınabilir. `0` yazarsan hiçbir dosya silinmez.
- Son arşivle aynı içerik yeniden yazılmaz.
- **Geri yükleme:** Arşiv dosyasını indir → uygulamada **Yedek Yükle**. Şifreli dosyalar için önce **Parolayı gir**.

### Bilinen sınırlar

- GitHub zamanlanmış işleri **gecikebilir veya atlayabilir**; bu yüzden "her gün kesin çalışır" garantisi yok.
- Herkese açık depolarda uzun süre etkinlik yoksa GitHub zamanlanmış işleri devre dışı bırakabilir. Özel depoda bu kural farklı olabilir; yine de Actions sekmesini ara sıra kontrol et.
- Özel depolarda Actions süresi GitHub'ın ücretsiz kotasından düşer. Bu iş günde birkaç saniye sürer, ama kota ve fiyatlar GitHub'ın kararıdır; ücretsiz kalacağını garanti edemem.
- Uygulamada şifreleme **kapalıysa** arşiv dosyaları düz JSON'dur. Gizlilik, deponun özel kalmasına ve GitHub hesabının güvenliğine bağlıdır. Şifreleme **açıksa** arşiv de şifrelidir ve parolasız açılamaz.

## 3. Gizlilik sınırları (özet)

- **Secret Gist özel değildir:** Bağlantıyı bilen herkes içeriği görebilir. Şifreli bir kasa değildir.
- **İstemci tarafı şifreleme (isteğe bağlı):** Rapor → **Bulut Verisini Şifreleme**.
  - AES-GCM 256 + PBKDF2-SHA256 (310.000 tur) kullanılır.
  - Parola hiçbir yere kaydedilmez; unutursan buluttaki şifreli veri kurtarılamaz.
  - Şifrelemeyi sonradan açarsan eski şifresiz sürümler Gist **Revisions** geçmişinde kalır. Tamamen temizlemek için yeni Gist oluştur ve eskisini sil.
- **Token:**
  - Fine-grained token, yalnızca **Gists: Read and write** izni ve süre sınırı öner.
  - Token tarayıcının LocalStorage'ında durur; o cihazdaki kod erişebilir.
  - **Token'ı bu cihazdan kaldır** butonu cihazdaki kopyayı siler. GitHub'daki token'ı ayrıca iptal edebilirsin.
- **LocalStorage cihaza özeldir:** Safari verileri temizlenirse veya ana ekran uygulaması silinirse kaybolabilir. Düzenli JSON yedeği al.
