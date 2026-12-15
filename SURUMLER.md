# Finans23 · Sürüm Notları

Numaralandırma kuralı:
- **Büyük güncelleme** (yeni özellik, yeni sekme, çalışma şekli değişikliği) → yeni ana sürüm: Sürüm 2, Sürüm 3…
- **Küçük düzeltme** (hata düzeltme, yazı değişikliği) → ara numara: 1.1, 1.2…

Uygulamadaki sürüm, ekranın en üstünde "Finans23" yazısının yanında ve
**Rapor → Yedek & Ayarlar → Uygulama sürümü** kartında görünür.

---

## Sürüm 1.2 · 15.12.2026

- **Akşam kapanışı her zaman yeniden hesaplar:** Gün içinde girilen fiyat (ekran görüntüsü ya da elle), girişten sonra gelen otomatik çekimle (akşam kapanışı) değişir. Akşam çekiminden sonra girilen fiyat ise bir sonraki çekime kadar korunur.
- Elle girilen fiyatlar artık giriş saatiyle kaydediliyor.
- Saati bilinmeyen eski girişlerde de aynı günün çekimi kullanılıyor.

---

## Sürüm 1.1 · 15.12.2026

- **Yeni simge:** Kütükten büyüyen bir F (yapraklar F'nin kolları), para yığınından filizleniyor; daldan sarkan altın meyvenin üzerinde "23" yazıyor — 2'nin üstü Ö, 3'e sarılan filiz B gibi okunuyor.
- Sürüm etiketi başlığın yanına taşındı (telefonda kesilmiyordu).
- GitHub'a yüklenen yeni sürüm artık 10 dakika beklemeden ilk açılışta geliyor.

---

## Sürüm 1 (1.0) · 15.12.2026

İlk kararlı sürüm. İçindekiler:

**Ekranlar**
- Özet (açılış ekranı): portföy değeri, kâr/zarar, nakit, yapılacaklar, günün kısa yapay zekâ yorumu, yaklaşan takvim.
- Genel: aylık DCA planı, emirler, kontrol listesi, hisse tablosu.
- Portföy: varlıklar, ekran görüntüsünden aktarma, dağılım, işlem geçmişi, araçlar.
- Bütçe: aylık hesap, YAY geçiş hesabı, geçmiş.
- Takip: bugün, ekonomik takvim, hatırlatıcılar, görevler, strateji kuralları.
- Rapor: günlük rapor, yapay zekâ yorumu, kayıtlı raporlar, eşitleme, yedek ve ayarlar.

**Veri**
- GitHub Actions ile hafta içi akşam ve sabah otomatik fiyat + takvim çekimi (BIST, TEFAS, TCMB kurları, altın).
- Portföye eklenen yeni hisse/fon kodları Gist üzerinden otomatik çekim listesine girer.
- TCMB ve Fed faiz kararları ("sabit bıraktı" dahil), TÜİK/BLS enflasyon ve istihdam verileri otomatik okunur.
- Aynı gün içinde en son alınan fiyat kullanılır (ekran görüntüsü fiyatı → akşam kapanışı).

**Ekran görüntüsünden aktarma (Gemini)**
- Portföy, emir, alım ve vadesiz bakiye okuma; bir seferde en çok 5 görüntü.
- Kişisel bilgileri göndermeden önce karartma; her satır onayla kaydedilir.
- Hızlı okuma modu, geçen süre sayacı ve "Durdur" düğmesi.

**Güvenlik**
- Gist eşitlemesi, isteğe bağlı şifreleme, iki cihaz çakışma çözümü.
- Her riskli işlemden önce otomatik güvenlik kopyası; JSON yedek al/yükle.

**Bu sürümdeki son düzeltmeler**
- Vadesiz bakiye eksiye düşecekse soru sorar.
- Aynı kodla ikinci varlık eklenemez.
- Aynı güne ikinci aylık plan eklenmeden önce soru sorar.
- Uygulama önbelleği fiyat dosyalarıyla şişmez.
