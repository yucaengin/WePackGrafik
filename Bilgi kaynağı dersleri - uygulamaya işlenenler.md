# Bilgi kaynağı dersleri: uygulamaya işlenenler

11.12.2026 · Kaynak: Desktop/ambalaj-grafik-tasarimi-bilgi-kaynagi.md (Engin, 10.12.2026)

Belgedeki kural: firma standardı genel bilgiden önce gelir. Uygulamada belgeyle çelişen yerler belgeye göre düzeltildi.

## Düzeltilenler (belgeyle çelişiyordu)
- **Yasal metin ve işaretler:** Claude artık PAP 21 işaretini kendiliğinden eklemiyor. Yasal metni ve işaretleri müşteri verdiyse kelimesi kelimesine kullanıyor, vermediyse uyarılara "müşteriden bekleniyor" yazıyor.
- **Uydurma bilgi:** Tam tasarımda Claude yalnız pazarlama metnini (slogan, başlık, fayda cümlesi) yazabiliyor. Miktar, içerik, besin değeri, üretici/adres, sertifika ve "%100 doğal" gibi iddiaları uydurmuyor; yerini boş bırakıp eksikleri listeliyor.
- **Flekso en küçük yazı ve çizgi:** yazı 8 pt → **10 pt**, çizgi 0,3 mm → **1 pt (0,35 mm)**. Claude kuralı ve otomatik kontrol birlikte değişti.

## Claude'a eklenen kurallar
- Bilinmeyen değeri tahmin etmeme; eksiği uyarıya yazma.
- Krome kartonun iç yüzü gri: iç baskıda Amerikan Bristol uyarısı.
- Esmer flekso levha (TL/MK/KL, kraft): koyu renkler, beyaz yok, barkod okunurluğu baskı sonrası denenmeli. Beyaz yüz BTL.
- Dikişli birleştirmede ek yeri şeridine önemli grafik konmaz.
- Kilit dili ve toz kanadına önemli bilgi konmaz; pencere kesimi içine içerik konmaz.
- Koli taşıma işareti: Claude çizmiyor, hazır klişe (80/50 mm) için yan yüzde yer ayırıyor.
- Flekso: düz renk alanları spot renkle, renk geçişi %5'te biter, ince detayda renkler birbirine tam oturmaz.
- Varak, lokal lak, gofre: pilyaj ve kesimden en az 3 mm içeride, barkodun üstünde değil, çizgi en az 1 pt, yazı en az 10 pt (zorunluysa 8 pt), az öğede.
- Taslamalı kutu: kıvırma payı zemin rengiyle dolu, kenara paralel çizgi ve çerçeve yok, kapak ve taban ayrı, yön kontrolü.
- Stant ve POSM: başlıkta kısa mesaj, raf arkasına ve birleşim yuvalarına bilgi konmaz, parçalarda aynı renk tanımı.

## Yeni otomatik kontroller
- Ek işlem öğesi kesim ya da pilyaja 3 mm'den yakınsa uyarı. Konum Illustrator'daki gerçek sınırdan ölçülür.
- Ek işlem barkodun üstüne geliyorsa uyarı.
- Ek işlem yazısı 8 pt'den küçük ya da çizgisi 1 pt'den inceyse uyarı.
- Aynı spot renk iki farklı adla tanımlıysa uyarı (ör. "PANTONE 293 C" / "Pantone 293C"); gereksiz ikinci kalıp çıkmasın diye.
- Bıçak açınımı kesim makinesine (100×140 cm) sığmıyorsa uyarı.
- Fleksoda daha önce baskıya çıkmış işte yeni sürüm yapılırsa uyarı: yeni klişe maliyeti doğar.

## Onay formunda tek açınım (11.12.2026, Engin onayladı)
- Montajlı bıçakta onay formu (PDF ve önizleme) yalnız bir üniteyi gösteriyor. Diğer üniteler beyaz maskeyle örtülüyor; künye ve ölçülü çizim o üniteye göre kuruluyor, ölçüler de o ünitenin.
- Üniteler bıçağın kesim çizgileriyle ayrılan aynı ölçüdeki parçalardan bulunuyor. Ortak montajda (farklı parçalar aynı bıçakta) her parçadan biri gösteriliyor.
- Baskı dosyası montajın tamamı, değişmedi. Çıktıda "Onay formunda montajın (N ünite) yalnız tek açınımı gösterildi" notu çıkıyor.

## Değiştirilmeyenler
- **Taşma payı:** uygulama ofset karton 5 mm, sıvamalı 7 mm, flekso 10 mm kullanıyor (Engin'in kararı). Belgedeki 3 mm / 8 mm genel değer; belge de "matbaanın değeri önce gelir" diyor.
- **Güvenli alan:** ofset 3 mm, flekso 5 mm kaldı; belge bunun için tek bir sayı vermiyor.

## Açık kalanlar
- **Taşıma işareti klişeleri** (80 ve 50 mm, "DİKKAT KIRILIR"): dosyaları gelirse uygulamaya hazır öğe olarak eklenebilir.
- Belgenin "Açık sorular" bölümü: matbaa değerleri, Yıldırım Klişe değerleri, bıçak kodu anlamı.

## Yalnız onay PDF'i (11.12.2026)
Grafiği biz ya da başkası önceden hazırlamışsa uygulama yalnız We Pack onay formunu üretir.
- Sürümün altında "Yalnız onay PDF'i" düğmesi (hazır tasarımda da Claude sürümünde de). Yalnız "… vN ONAY.pdf" yazılır; .ai ve BASKI.pdf yok, künye ve makas eklenmez, karton ebadı/makas payı çıktıyı durdurmaz.
- Onay formu aynı format: iş bilgileri, plakalar, bıçaklı tasarım, ölçülü çizim; montajda tek açınım.
- Eski sürüm temizliği: yalnız eski "yalnız onay" çıktıları Çöp Sepeti'ne gider; baskı dosyası olan eski çıktılara dokunulmaz.
- Bıçak şartı yok: hazır dosyada da işte de bıçak yoksa tasarım olduğu gibi alınır, onayda bıçak çizgisi ve ölçülü çizim olmaz. Bu sürümden baskı dosyası alınamaz (önce bıçak izi eklenip dosya yeniden yüklenir).
