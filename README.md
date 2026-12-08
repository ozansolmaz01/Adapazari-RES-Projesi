# Adapazarı RES | Gün Öncesi Piyasası üretim tahmini ve teklif simülasyonu

EEM3146 Elektrik Piyasası, 2026-2027 Güz Dönemi ara sınav projesi. 2024 geçmiş üretimi ile eğitilen modelin 2025 saatlik verileri üzerinde geriye dönük değerlendirilmesi.

## Çalıştırma
Python 3.10+ önerilir. Terminali proje klasöründe açın:

```bash
python -m pip install -r requirements.txt
python main.py
```

Kod, 12 ham EPİAŞ CSV dosyasını `veriler/ham` klasöründen okur, saatleri doğrular, modeli eğitir ve `sonuclar` ile `grafikler` klasörlerini oluşturur. Dosya içindeki tarih/saat Türkiye yerel saatidir (UTC+3). Ham dosyalarda santral adı yer almadığı için indirirken doğru santralin seçildiği kabul edilmiştir.

## Yöntem
- Basit tahmin: 48 saat önceki üretim.
- RF: Random Forest, yalnız 2024 geçmişiyle eğitim; teslimden önceki gün 10:00'a kadar biten saatler, 48 saat ve daha uzun gecikmeler, kayan istatistikler ve takvim özellikleri. İlk teklif tarihi için 31 Aralık 2024 saat 10:00 ve sonrasındaki etiketler eğitim dışında bırakılır.
- Optimize: Önceki 60 tamamlanmış günün, altı saatlik dilim bazında, RF tahmin hataları ile gerçekleşmiş PTF/SMF fiyatlarından hesaplanan dengesizlik kaybını minimize eden miktar düzeltmesi. 14 tamamlanmış gün birikene kadar RF kullanılır. Arama aralığı ±30 MWh, adım 1 MWh. Gerçekleşen teslim günü fiyatları ve üretimi teklifte kullanılmaz.
- KGÜP ilk: bağımsız referans, gerçek kabul edilen GÖP satış miktarı değildir; GÖP öncesinde bilindiği varsayılmadı.
- İdeal: gerçekleşen üretimin önceden bilindiği, uygulanamaz teorik üst sınır.

## Çıktılar
`sonuclar/uretim_2024_2025.csv`: birleştirilmiş üretim. `saatlik_2025.csv`: üretim, fiyatlar, tahmin/teklif miktarları, pozitif/negatif dengesizlik miktarı, GÖP geliri, alacak, borç, kayıp ve net gelir. `gop_teklifleri_2025.csv`: simüle edilmiş saatlik teklif tablosu. `yillik_ozet.csv` ve `aylik_ozet.csv`: karşılaştırmalar. `grafikler/`: dört görsel. Rapor PDF olarak sunulur.

## Finansal varsayımlar ve sınırlar
2025 için k=l=0,03; pozitif fiyat=0,97 min(PTF,SMF), negatif fiyat=1,03 max(PTF,SMF). Fiyat-alıcı tek santral, teklif fiyatı 0 TL/MWh, teklifin tamamının kabul edildiği varsayımı. PTF nihai PTF'ye vekil; saatlik SMF kullanılır. 0 TL PTF saatlerinde tam eşleşme garanti değildir. Net gelir işletme kârı değildir; ikili anlaşmalar, GİP, YEKDEM, grup netleştirmesi, işletme maliyetleri, komisyonlar ve ayrı KÜPST sapma bedeli hesaba katılmamıştır. Gerçek şirket faturası değil, karşılaştırmalı simülasyondur. Hava tahmini ve gerçek kabul edilmiş teklif verisi mevcut değildir. Gerçek zamanlı üretim verisinin 10:00 kesitinde erişilebilirliği varsayılmıştır. Sistem yönü analiz amaçlıdır, 2025 sabit katsayı formülünde kullanılmaz. Optimize strateji RF'yi ve KGÜP referansını geçmemiştir; sonuçlar değiştirilmemiştir.

## Kaynaklar
- EPİAŞ Şeffaflık Platformu: https://seffaflik.epias.com.tr/ (kullanıcı tarafından indirilen 2024-2025 verileri).
- Adapazarı RES: https://www.adapazarires.com/
- EPİAŞ GÖP süreçleri: https://www.epias.com.tr/gun-oncesi-piyasasi/surecler/
- EPİAŞ SMF ve katsayılar: https://www.epias.com.tr/smf-hesaplanmasi/
- EPİAŞ 29.12.2025 günlük raporu, s. 9 (basılı sayfa): https://www.epias.com.tr/wp-content/uploads/2025/12/epias-bulten-29.12.2025.pdf
- 14030 sayılı EPDK kararı (2026 başlangıcı): https://www.lexpera.com.tr/resmi-gazete/metin/enerji-piyasasi-duzenleme-kurulunun-11-12-2025-tarihli-ve-14030-sayili-karari-33122

Yapay zekâ kullanımı: ChatGPT; yöntem tasarımı, kod geliştirme, veri kontrolleri, hesaplamalar, görseller, kaynak araştırması ve raporun hazırlanması. Kullanıcı ham verileri temin etmiştir. 8 Aralık 2026 tarihinde ana Python kodu yeniden çalıştırılmış ve yıllık özet sonuçlarının önceki sürümle birebir aynı olduğu doğrulanmıştır. Ham verilerin santral filtresi ve paylaşım izinleri bu yazılımsal kontrolün kapsamı dışındadır.

Raporu yeniden oluşturmak için `python rapor_olustur.py` çalıştırılabilir. Öğrenci numarası, yalnızca kişisel teslim kopyası için `--ogrenci-no` seçeneğiyle eklenebilir.
