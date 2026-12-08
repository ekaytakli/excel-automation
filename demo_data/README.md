# Sentetik demo satışları

Bu klasördeki üç Excel dosyası **tamamen sentetiktir**. Gerçek işletme veya kişi verisi içermez.

- Ocak 2026: 67 kayıt
- Şubat 2026: 68 kayıt
- Mart 2026: 68 kayıt

Üçü birlikte işlendiğinde: **203 giriş, 180 temiz kayıt, 8 tekrar, 15 sorunlu kayıt**.
Sorunlu kayıtların 6'sında eksik alan vardır. Diğerleri geçersiz tarih, negatif adet ve hatalı fiyat içerir.
Tekrarlar hem aynı dosyada hem farklı ay dosyaları arasında bulunur. Sütun adları eşleştirmeyi göstermek için farklıdır.

Uygulamada her dosya için **Satışlar** sayfasını seçin. **Demo Bilgisi** sayfası yalnızca açıklama içerir.

Dosyaları aynı sabit rastgele tohumla yeniden üretmek için proje kökünde:

```powershell
.\.venv\Scripts\python.exe -m salesflow.demo
```
