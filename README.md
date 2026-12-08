# Satış Akışı

Küçük ve orta ölçekli işletmelerin farklı aylardan gelen Excel/CSV satışlarını birleştiren, sorunlu kayıtları ayıran ve indirilebilir Excel raporu oluşturan Türkçe portfolyo uygulaması.

**Tamamen yerel ve ücretsizdir.** Ücretli API, abonelik, bulut hizmeti veya harici uygulama sunucusu gerektirmez. Streamlit yalnızca bilgisayarınızdaki `127.0.0.1` adresinde çalışır. İlk bağımlılık kurulumunda internet gerekir; kurulumdan sonra uygulama çevrimdışı kullanılabilir.

## Başlatma

Python 3.11 veya 3.12 önerilir. Windows PowerShell'de proje klasöründe:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Bu çalışma alanında sanal ortam ve bağımlılıklar hazırdır. Doğrudan son komutu çalıştırabilirsiniz. Aktivasyon veya PowerShell execution policy değişikliği gerekmez. Tarayıcıda **http://127.0.0.1:8501** adresini açın. Durdurmak için terminalde `Ctrl+C` kullanın.

Linux/macOS için `.venv/Scripts/python.exe` yerine `.venv/bin/python` kullanın.

## Kullanım

1. Uygulama sentetik **Demo verileri** ile açılır. Üç aylık dosyaları ZIP olarak indirebilir veya `demo_data/` klasöründen alabilirsiniz.
2. Kendi dosyalarınız için **Dosya yükle** seçin. Birden fazla `.xlsx` ve `.csv` dosyası ekleyin.
3. Excel dosyasında işlenecek sayfayı, CSV'de gerekirse ayıraç/kodlamayı seçin. Her Excel dosyasından tek sayfa işlenir.
4. Otomatik önerilen sütunları kontrol edin; farklı müşteri başlıklarını elle eşleştirin. Tüm dosyalar geçerli olmadan toplu analiz başlamaz.
5. Temizleme sayılarını ve sorunlu satırların gerekçelerini inceleyin. Tarih/kategori filtreleriyle grafikleri keşfedin.
6. Temiz verileri veya sekiz sayfalık analiz raporunu Excel olarak indirin.

İşleme ayarlar değiştikçe otomatik yapılır. Dosya başına **10 MB**, yükleme başına **20 dosya / 100.000 satır** sınırı vardır. Açılmış Excel arşivi 100 MB'ı aşamaz. Büyük veriler için toplu ETL sistemi hedeflenmez.

## Veri sözleşmesi

İlk satır benzersiz, boş olmayan sütun başlıkları olmalıdır. Birleştirilmiş başlıklar, tablo altı toplamlar ve boş açıklama satırları içermeyen düz tablolar kullanın.

| Ortak alan | Örnek başlıklar | Kural |
| --- | --- | --- |
| Kayıt No | Satış No, sale id, record id | Tek bir satış satırının kimliği; fatura numarası değildir |
| Tarih | Satış Tarihi, date | Excel tarihi veya `gg.aa.yyyy`, `gg/aa/yyyy`, `yyyy-aa-gg`; 1900–2100 |
| Ürün | Ürün Adı, product | Boş olmayan metin |
| Kategori | category | Boş olmayan metin |
| Adet | Miktar, quantity, qty | Pozitif tam sayı; en fazla 1.000.000 |
| Birim Fiyat | Fiyat, unit price | Sıfır veya pozitif sayı; en fazla 1 milyar TL |

Türkçe/İngilizce başlıklar, boşluklar ve Türkçe karakter varyasyonları otomatik tanınır. Birden çok olası başlık varsa kullanıcı eşleştirmesi istenir. Ek sütunlar bilerek analize ve çıktıya alınmaz. Yeni alanlar için `schema.py` ve ilgili iş kuralları genişletilebilir.

CSV, UTF-8 (BOM dahil) ve Windows-1254 kodlamasını destekler. Virgül, noktalı virgül, sekme ve `|` ayıraçları tanınır. Otomatik algılamanın başarısız olduğu dosyalarda elle seçim yapılabilir. Virgüllü alanların CSV standardına göre tırnak içinde olması gerekir.

Metin sayıların biçimi dosya bazında seçilir: `1.234,56` için Türkçe, `1,234.56` için uluslararası. Varsayılan Türkçedir. Gerçek Excel sayısal hücreleri bu ayardan etkilenmez. Para simgesi içeren metinler geçersiz sayılır. `1.234` gibi belirsiz metinler seçili biçime göre yorumlanır; eşleştirme bölümünden doğru biçimi seçin. Kayıt numaralarının baştaki sıfırlarını korumak için kaynak Excel'de metin hücresi kullanın.

## Temizleme ve hesaplama kuralları

- Kaynaklar ortak altı alana dönüştürülür. Dosya adı, sayfa adı ve orijinal satır numarası izlenir. Kaynak çerçeveler değiştirilmez.
- Metinlerin baş/son boşlukları alınır. Ürün/kategori harf büyüklüğü korunur. Alanlar tahmini doldurulmaz.
- Eksik ve geçersiz kayıtlar sorun listesine ham değerleri ve gerekçeleriyle alınır.
- Geçerli kayıtlarda altı iş alanının tamamı aynıysa ilk kayıt tutulur. Kaynak dosya/satır bilgisi tekrar anahtarına dahil edilmez.
- Aynı Kayıt No farklı içerik taşıyorsa ilgili geçerli kayıtların hepsi çakışma gerekçesiyle ayrılır. Kaynak sistemde her satış satırının ayrı kimliği olmalıdır.
- Sayılar ayrık grupları ifade eder: **önce = temiz + tekrar + sorunlu**. Eksik alanlı satır sayısı sorunlu satırların alt kümesidir.
- Ciro, satır bazında `adet × birim fiyat` olarak iki ondalığa yuvarlanır (Pandas yuvarlama davranışı). Tüm fiyatlar TL kabul edilir; vergi, indirim, döviz dönüşümü ve iade işlemleri kapsam dışıdır.
- Aylık satışlar, ürün+kategori ve kategori toplamları aynı temiz veri üzerinden hesaplanır. Ortalama ciro satış **kaydı** başınadır; sepet/fatura ortalaması değildir.
- Analiz ve temiz veri indirmesi seçili tarih/kategori filtrelerini izler. Raporun kalite özeti ve sorun listesi tüm yüklemeyi kapsar. Kapsam raporda açıkça yazılır.
- Excel raporu statik bir anlık görüntüdür. Excel içinde veri düzenlenirse rapor yeniden hesaplanmaz; uygulamadan tekrar üretilmelidir.

## Demo

`demo_data/` altında Ocak, Şubat ve Mart 2026 için üç sentetik dosya bulunur. **Hiçbiri gerçek müşteri verisi değildir.** Başlıklar her ay farklıdır; eksik ürün/kategori, geçersiz tarih, negatif adet, hatalı fiyat ve dosyalar arası tekrarlar içerir.

Beklenen sonuç: **203 giriş → 180 temiz kayıt, 8 tekrar, 15 sorunlu kayıt**. Sorunlu kayıtların 6'sında eksik alan vardır.

```powershell
.\.venv\Scripts\python.exe -m salesflow.demo
```

Bu komut yalnızca proje içindeki sentetik demo dosyalarını yeniden üretir.

## Mimari ve müşteri uyarlaması

```text
app.py                       Türkçe Streamlit arayüzü ve Plotly grafikleri
salesflow/
  schema.py                  Alan adları, başlık eş anlamlıları, sınırlar
  ingestion.py               Bellekten Excel/CSV okuma, eşleme, birleştirme
  cleaning.py                Doğrulama, tekrar temizliği, kalite sonucu
  analysis.py                Ortak özet ve gruplama hesaplamaları
  reporting.py               Güvenli ve biçimlendirilmiş Excel çıktıları
  demo.py                    Deterministik sentetik veri üreticisi
tests/                       İş katmanı, rapor ve arayüz testleri
demo_data/                   Üç aylık sentetik Excel dosyaları
.streamlit/config.toml       Yerel bağlantı, tema ve telemetri ayarları
```

İş modülleri Streamlit'ten bağımsızdır; başka bir arayüz veya otomasyon betiğinden kullanılabilir. Yeni müşteri başlıkları için `ALIASES`, limitler için `Rules`, veri kalitesi politikaları için `cleaning.py` değiştirilir. İş kuralını değiştirdiğinizde ilgili testleri de güncelleyin.

## Gizlilik ve dosya güvenliği

Yüklemeler `bytes`/`BytesIO` üzerinden okunur ve yalnızca bellekte işlenir. Kullanıcı verileri için disk yazımı, disk önbelleği, veritabanı veya dış servise veri aktarımı yoktur. Streamlit indirme dosyalarını bellekte hazırlar; kullanıcı indirirse tarayıcı kendi indirme klasörüne kaydeder. Kaynak Excel/CSV dosyaları açılıp üzerine yazılmaz. Oturum kapandıktan sonra uygulama verileri kalıcı olarak saklamaz; işletim sistemi bellek/swap yönetimi uygulamanın dışındadır.

Streamlit kullanım telemetrisi kapalıdır ve servis yalnızca loopback adresine bağlıdır. Kaynak Excel formülleri çalıştırılmaz; gerekli alanlardaki formüller geçersizdir. Excel çıktılarındaki `=`, `+`, `-`, `@` ile başlayan kullanıcı metinleri formül olarak çalışmaması için kaçırılır. Şifreli/bozuk Excel, desteklenmeyen biçim, eksik eşleştirme, hatalı CSV ve sınır aşımlarında Türkçe mesaj gösterilir.

## Test ve doğrulama

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Testler; çoklu Excel/CSV okuma, kodlama ve ayıraçlar, sayfa seçimi, otomatik/elle eşleştirme, bozuk dosyalar, sınırlar, kaynakların korunması, tekrarlar/kimlik çakışmaları, eksik/geçersiz değerler, farklı sayı biçimleri, bilinen analiz toplamları, boş sonuç, rapor içeriği, Excel formül güvenliği ve demo uçtan uca akışını kapsar.

Streamlit AppTest ile demo arayüzü, kategori filtresi, dosyasız durum, Excel+CSV yükleme ve bozuk dosya mesajı test edilir. AppTest'in dosya yükleme etkileşimi için `file_uploader` dönüşü bellek dosyalarıyla taklit edilir; gerçek dosya okuma/eşleme/temizleme/raporlama modülleri çalışır. Bu test tarayıcı işletim sistemi dosya seçicisini sürmez.

Kullanılan API referansları: [Streamlit dosya yükleme](https://docs.streamlit.io/develop/api-reference/widgets/st.file_uploader), [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest), [Pandas Excel okuma](https://pandas.pydata.org/docs/reference/api/pandas.read_excel.html).

## Teknolojiler ve kapsam

Python, Pandas, OpenPyXL, Streamlit, Plotly ve Pytest. Ücretli hizmet veya API anahtarı yoktur. Bilerek kullanıcı hesabı, bulut depolama, müşteri verisi geçmişi, zamanlanmış işler veya muhasebe entegrasyonu eklenmemiştir. `.xls`, `.xlsm`, çoklu para birimi ve iadeler desteklenmez.
