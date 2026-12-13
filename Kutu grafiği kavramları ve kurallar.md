# Kutu grafiği: kavramlar ve kurallar

09.12.2026 — Grafik uygulamasını güncellemek için derlendi. Sayılar kaynaklardan; kaynaklar arasında fark olan yerlerde aralık verildi, kesin değer matbaaya göre değişir.
Uygulamada durumu: ✅ var · 🟡 yalnız Claude'a kural olarak yazılı (otomatik kontrol yok) · ❌ yok

---

## 1. Bıçak izi (dieline) ve yapı

| Kavram | Ne demek | Kural | Uygulamada |
|---|---|---|---|
| Bıçak izi / kesim | Kutunun açık hali; dış hat kesilir | Ayrı katman, ayrı adlı spot renk, baskıya çıkmaz (overprint) | ✅ |
| Pilyaj (crease/score) | Katlanma çizgisi, kesikli | Yazı/logo pilyajın üstüne gelmez | ✅ okunuyor |
| Paneller | Ön, arka, yanlar, üst/alt kapak, dil (tuck), toz kanatları, yapıştırma kanadı | Her panelin görevi farklı (ön satar, yan rafta görünür, arka bilgi verir) | ✅ Claude panel haritası verir (ön/arka/yan/kapak/dil/toz/yapıştırma); bıçaktan panel tespiti var |
| Yapıştırma kanadı | Kutuyu birleştiren dil (ofsette genelde 15–22 mm) | **Mürekkep, lak, selefon olmaz** — tutkal tutmaz | ✅ yazı kontrolü + lak/selefonda laksız alan kalıbı (Claude haritası ya da tek ünitede geometriden tahmin) |
| Toz kanatları | Kapak altındaki küçük kanatlar | Yalnız zemin rengi | 🟡 |
| Kapanınca okuma yönü | Kapak/dip kanatları kutu kapanınca ters dönebilir | İçerik kapalı kutuda doğru okunmalı | 🟡 |
| Lif yönü (grain) | Kartondaki liflerin yönü | Katlama ve dayanımı etkiler; montajda matbaa belirler | ❌ (grafik işi değil, montaj) |
| Montaj | Aynı tabakaya birden fazla kutu | Birim tasarlanır, tekrar edilir | ✅ |

## 2. Taşma, güvenli alan, makas

| Kavram | Kural | Uygulamada |
|---|---|---|
| Taşma (bleed) | Zemin kesimden dışarı taşar. Ofset karton 3–5 mm (bizde 5), sıvamalı 7, flekso 10 | ✅ piksel kontrolü + harita |
| Güvenli alan | Yazı/logo kesim ve pilyajdan içeride: ofset **3–5 mm**, oluklu flekso **5 mm** (inliner/otomatik yapıştırmada 10 mm), kesim/pilyaj yanında baskı yapılmaz (makine kayması) | ✅ yazıların gerçek sınırlarıyla otomatik kontrol (ofset 3, flekso 5 mm) |
| Makas payı | Karton kenarından bıçağa | ✅ (18/12 mm kuralı) |

## 3. Renk

| Kavram | Ne demek | Kural | Uygulamada |
|---|---|---|---|
| CMYK (proses) | 4 renk baskı | Foto ve geçişler | ✅ |
| Spot / Pantone | Hazır karışım mürekkep | Kurumsal renk, flekso | ✅ |
| Toplam mürekkep (TAC) | C+M+Y+K toplamı | Ofset karton **en çok %280–300**; fazlası kurumaz, çıkar, bulaşır | ✅ otomatik (ofset 300, flekso 260) |
| Zengin siyah | Büyük siyah zemin için C+M+Y+K | Büyük alanda (ör. C60 M40 Y40 K100); **küçük yazı ve ince çizgide yalnız K100** (kayıt kaçarsa renkli hale çıkar) | 🟡 |
| Üst baskı (overprint) | Üstteki renk alttakini delmez | K100 küçük yazı ve ince siyah çizgi overprint; **beyaz asla overprint olmaz** (kaybolur) | ✅ baskı dosyasında K100 yazı (≤24 pt) ve ince K100 çizgi overprint; hazır dosyada beyaz overprint bulunup kaldırılır |
| Kayıt (register) | Renklerin üst üste oturması | Küçük yazıyı 2+ renkten kurma; ince negatif yazının altındaki renkleri geri çek | ✅ çok plakalı küçük yazı kontrolü |
| Trap | Bitişik renklerin hafif bindirilmesi (beyaz çizgi kalmasın) | Açık renk koyuya taşar; ofsette matbaa yapar, fleksoda daha büyük (≈1/8") | ❌ (matbaa işi) |
| Opak / metalik | Opak beyaz, altın, gümüş | Baskı sırası matbaayla konuşulur | ❌ |
| Kağıt beyazı | Baskısız alan | Beyaz kartonda beyaz, krafta kahverengi görünür | ✅ |

## 4. Çözünürlük, yazı, çizgi

| Kural | Ofset | Oluklu flekso | Uygulamada |
|---|---|---|---|
| Görsel çözünürlüğü (baskı ölçüsünde) | 300 dpi (bizde alt sınır 250) | 150 dpi | ✅ |
| En küçük pozitif yazı | 6 pt | **8 pt** (kaynaklar 4–8 pt; yazı tipi inceyse büyüt) | ✅ |
| En küçük negatif (ters) yazı | ≈ 7–8 pt | **≈ 10–12 pt** | ✅ otomatik (ofset 7, flekso 10 pt) |
| En ince pozitif çizgi | 0,1 mm | 0,2–0,5 mm (bizde 0,3) | ✅ |
| En ince negatif çizgi | ≈ 0,15 mm | 0,3–0,7 mm | ✅ otomatik (0,15 / 0,4 mm) |
| Tram | 150–175 lpi | 35–65 lpi (14–26 l/cm); **en açık nokta %5**, en koyu ≈ %90 (nokta kazancı yüksek) | ✅ fleksoda %5 altı ton uyarısı |
| Renk geçişi | Serbest | Kaçın; varsa %5'in altına düşmesin | 🟡 |
| Fontlar | Dış hatta çevrilir ya da gömülür | Aynı | ✅ |

## 5. Barkod (GS1)

| Kural | Değer | Uygulamada |
|---|---|---|
| EAN-13 nominal boyut (%100) | 37,29 × 25,93 mm (sessiz alanlar dahil) | ✅ sistem çizer (Bilgiler › Barkod); boy/ölçek/renk otomatik |
| Ölçek | %80–200 serbest; mümkünse **%80–120**. %100 altında baskı kalitesi kritik | ✅ sistem çizer (Bilgiler › Barkod); boy/ölçek/renk otomatik |
| Koli (oluklu) üzerine doğrudan baskı | EAN-13 en az **%150** (en ince çubuk ≥ 0,495 mm) ya da **ITF-14** (X ≥ 0,495 mm, çerçeve çubukları/bearer bar ile, çubuk yüksekliği 32 mm) | ✅ sistem çizer (Bilgiler › Barkod); boy/ölçek/renk otomatik |
| Yükseklik kısaltma | Yapılmaz (zorunlu değilse) | ✅ sistem çizer (Bilgiler › Barkod); boy/ölçek/renk otomatik |
| Sessiz alan | EAN-13 solda 11, sağda 7 modül boş (%100'de ≈ 3,6 / 2,3 mm); `<` `>` işaretleri önerilir | ✅ sistem çizer (Bilgiler › Barkod); boy/ölçek/renk otomatik |
| Renk | Koyu çubuk (siyah, lacivert, koyu yeşil) / açık zemin (beyaz, sarı, turuncu, **kırmızı**). **Kırmızı, turuncu, sarı çubuk okunmaz** (tarayıcı kırmızı ışık kullanır). Ters (açık çubuk koyu zemin) okunmaz. Çubuklar **tek saf renk**, CMYK karışımından değil | ✅ sistem çizer (Bilgiler › Barkod); boy/ölçek/renk otomatik |
| Yer | Pilyaj/katlama/dikişe **en az 8 mm** uzak, düz yüzeyde, aynı ürün ailesinde hep aynı yerde. Kolide: dik kenara ≥ 19 mm, alt kenarı tabandan ≈ 32 mm, çubuklar dik ("çit" yönü); kısa ve uzun yanda birer tane önerilir | ✅ katlama/kesime 8 mm (kolide 19 mm) ve yapıştırma kanadı kontrolü |
| İçteki ürün barkodu | Dış koliden okunmamalı | ❌ |
| Çubuk inceltme (BWR) | Mürekkep yayılmasına karşı matbaa uygular (fleksoda daha çok) | ❌ (matbaa) |
| Laksız alan | Lak/selefon varsa barkod ve SKT/parti alanı laksız | ✅ lak/selefonda barkod + Claude'un tarih/parti alanı laksız kalıba |

## 6. Kaplama ve ek işlemler

| Kavram | Hazırlık | Uygulamada |
|---|---|---|
| Selefon (mat/parlak/soft touch) | Yapıştırma kanadı selefonsuz bırakılır (ya da tutkal ona göre seçilir) | ✅ yapıştırma kanadı laksız kalıba (bulunamazsa uyarı) |
| Dispersiyon / UV lak | Yapıştırma kanadı, barkod, SKT alanı laksız | ✅ yapıştırma kanadı, barkod, SKT alanı laksız kalıba |
| Lokal lak | Ayrı katman, ayrı spot ("LOKAL LAK"), %100 vektör, overprint; altındaki baskıyla birebir | ✅ ayrı katman + 'LOKAL LAK' spotu + overprint (kaplamada seçiliyse) |
| Yaldız (varak, hot foil) | Ayrı katman, ayrı spot ("YALDIZ"), düz vektör, geçiş yok; ince çizgi/yazıya dikkat (≥ 0,3 mm) | ✅ ayrı katman + 'VARAK' spotu, öğe CMYK'dan çıkar (kaplamada seçiliyse) |
| Gofre / kabartma | Ayrı katman, ayrı spot ("GOFRE"), sade şekil; altındaki baskıyla kayıtlı | ✅ ayrı katman + 'GOFRE' spotu (kaplamada seçiliyse) |
| Pencere (PVC/asetat) | Pencere kesimi + yapıştırma çevresi baskısız/laksız | ❌ |
| Pilyajda çatlama | Koyu zemin pilyajdan geçerse katlanınca beyaz çatlak görünür; selefon azaltır | ❌ |

## 7. Gıda ambalajı — Türk Gıda Kodeksi Etiketleme Yönetmeliği (değişiklik RG 06.04.2024/32512 dahil)

- **Zorunlu bilgiler (Md. 9):** gıdanın adı · bileşenler listesi · alerjenler · belirli bileşenlerin miktarı (% — adında/görselinde vurgulanan bileşen) · net miktar · tavsiye edilen / son tüketim tarihi · muhafaza ve kullanım koşulları · işletmeci adı/unvanı ve adresi · **işletme kayıt/onay numarası** · menşe ülke · gerekiyorsa kullanım talimatı · %1,2 üstü alkolde alkol derecesi · **beslenme bildirimi**.
- **Yazı boyutu (Md. 16):** zorunlu bilgiler **x-yüksekliği en az 1,2 mm** (en geniş yüzü 80 cm²'den küçük ambalajda 0,9 mm). Çoğu fontta x-yüksekliği ≈ yazı boyunun yarısı → **zorunlu bilgiler için en az ≈ 7 pt (2,4 mm)**; bizim genel 6 pt alt sınırımız bu metinler için yetmez.
- **Temel görüş alanı (Md. 16/4, 16/6):** gıdanın adı, net miktar (ve alkol derecesi) temel görüş alanında (ön panel). Gıdanın adı **bütün kelimeler aynı boyut, aynı font, aynı stil**, zeminle kontrastlı (2024 değişikliği).
- Bilgiler gizlenmez, bölünmez, kesilmez; yazı ile zemin arasında belirgin kontrast (Md. 16/1) → **pilyaj üstüne ya da iki panele bölünmüş zorunlu bilgi olmaz**.
- **Alerjenler (Md. 24):** bileşenler listesinde punto, stil ya da zemin rengiyle vurgulanır (genelde **kalın**). Liste yoksa "… içerir".
- **Bileşenler (Md. 21):** "İçindekiler" ya da "Bileşenler" başlığı, ağırlıkça azalan sıra.
- **Beslenme bildirimi (Md. 35, 41):** Enerji (kJ/kcal), Yağ, Doymuş yağ, Karbonhidrat, Şekerler, Protein, Tuz; 100 g ya da 100 ml başına; hepsi aynı görüş alanında, **hizalı tablo** (yer yoksa satır halinde).
- **Net miktar (Md. 26):** g/kg, sıvıda ml/cl/l.
- **Dil (Md. 18):** Türkçe zorunlu; başka diller ek olabilir.
- 10 cm²'den küçük ambalajda yalnız ad, alerjen, net miktar, tarih, işletme no zorunlu (Md. 19/2).
- Tarih ve parti no çoğu zaman sonradan (mürekkep püskürtme) basılır → laksız boş alan bırakılır.

## 8. Diğer işaretler

- **Ambalaj geri dönüşüm işareti:** karton PAP 20 (oluklu) / PAP 21 (karton). Ambalaj Atıklarının Kontrolü Yönetmeliği (RG 26.06.2021/31523) işaretlemeyi tanımlıyor; hangi işaretin zorunlu olduğunu resmi metinden ayrıca doğrulamak gerek. 🟡
- **℮ işareti, CE, ilaçta Braille (kabartma yazı), gıdaya uygun mürekkep (düşük migrasyon)** — ürüne göre; müşteri istediğinde.

## 9. Teslim dosyası

- PDF/X (X-1a ya da X-4), fontlar gömülü/dış hat, görseller gömülü, bıçak ayrı spot ve overprint, kesim işaretleri taşma dışında. ✅
- Renk skalası, kayıt işaretleri, künye. ✅

---

## Kaynaklar

- STI Group, *Technical Guidelines Prepress / Flexo Postprint* (02/2024) — oluklu flekso yazı/çizgi, kesim-pilyaj mesafesi, trap, opak renkler
- The BoxMaker, *Artwork Preparation: Flexo Corrugated Print* — oluklu flekso 8/12 pt, 1,5/2 pt çizgi, tram %5–35, trap 1/8"
- GS1 UK, *Barcoding – getting it right* — EAN-13/ITF-14 ölçü, renk, yer kuralları
- Türk Gıda Kodeksi Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği (mevzuat.gov.tr, 2024 değişiklikleriyle)
- Ambalaj ön hazırlık rehberleri (boxyourbrand.com, theretailpackaging.com, hspackfactory.com, preflight.art, spektar.bg) — taşma, güvenli alan, yapıştırma alanı, TAC, zengin siyah, overprint, yaldız/gofre katmanları


## Uygulamaya eklenenler (10.12.2026)
- Gerçek barkod: EAN-13/EAN-8/UPC-A/ITF-14, kontrol rakamı denetimi, ofset %100 / koli %150 EAN ya da ITF-14, renk seçimi (kırmızı-sarı değil), Claude yalnız yer ayırır.
- Panel haritası (Claude) + bıçaktan panel tespiti; güvenli alan, yapıştırma kanadı, barkod yeri kontrolleri yazıların Illustrator'daki gerçek sınırlarıyla.
- Baskı kontrolleri: TAC, flekso %5, çok plakalı küçük yazı, negatif yazı/çizgi.
- Baskı dosyası: K100 overprint, hazır dosyada beyaz overprint düzeltmesi, VARAK / GOFRE / LOKAL LAK / LAKSIZ ALAN ayrı katman ve spot; onay formunda laksız gizli, gofre/lokal lak kesikli iz.
- Seçilmedi: gıda etiketi modu.
