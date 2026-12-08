"""Satış Akışı: Türkçe, tamamen yerel Excel/CSV otomasyonu."""
from io import BytesIO
from zipfile import ZipFile

import pandas as pd
import plotly.express as px
import streamlit as st

from salesflow.analysis import analyze
from salesflow.cleaning import clean_data
from salesflow.demo import demo_files
from salesflow.ingestion import DataError, excel_sheets, map_source, merge_sources, read_upload
from salesflow.reporting import analysis_report, cleaned_excel
from salesflow.schema import DEFAULT_RULES, LABELS, REQUIRED, display_frame, suggest_mapping


st.set_page_config(page_title="Satış Akışı | Excel & CSV Otomasyonu", page_icon="📊", layout="wide")
st.markdown("""<style>
.block-container {padding-top:2.2rem; max-width:1450px;}
h1 {letter-spacing:-1.2px; font-weight:750;}
[data-testid="stMetric"] {background:white; border:1px solid #E0E7EF; border-radius:14px; padding:18px;}
[data-testid="stMetricLabel"] {color:#566680;}
[data-testid="stSidebar"] {border-right:1px solid #E0E7EF;}
.eyebrow {color:#087F8C; font-size:13px; font-weight:700; letter-spacing:2px;}
</style>""", unsafe_allow_html=True)


def tr_number(value, decimals=0):
    return f"{value:,.{decimals}f}".replace(",", "X").replace(".", ",").replace("X", ".")


with st.sidebar:
    st.markdown("### Satış Akışı")
    st.caption("Excel & CSV otomasyonu")
    mode = st.radio("Veri kaynağı", ["Demo verileri", "Dosya yükle"])
    st.divider()
    st.markdown("**Nasıl çalışır?**")
    st.write("1. Dosyaları seçin\n2. Sütunları eşleştirin\n3. Temizleyin ve analiz edin\n4. Excel raporunu indirin")
    st.divider()
    st.caption("Veriler yalnızca bu yerel oturumun belleğinde işlenir. Kaynak dosyalar değiştirilmez. Kullanım telemetrisi kapalıdır.")
    st.caption("Tüm fiyatlar TL kabul edilir. Her Kayıt No tek bir satış satırını temsil etmelidir.")

st.markdown('<div class="eyebrow">YEREL VERİ ÇALIŞMA ALANI</div>', unsafe_allow_html=True)
st.title("Dağınık dosyalardan, anlaşılır verilere.")
st.write("Satış dosyalarınızı birleştirin, veri kalitesini kontrol edin ve sonuçları tek ekranda inceleyin.")

demo = mode == "Demo verileri"
uploads = []
if demo:
    st.info("DEMO VERİLERİ — Ocak, Şubat ve Mart 2026 kayıtları tamamen sentetiktir. Gerçek müşteri verisi içermez.")
    files = demo_files()
    uploads = list(files.items())
    zip_buffer = BytesIO()
    with ZipFile(zip_buffer, "w") as archive:
        for filename, content in uploads:
            archive.writestr(filename, content)
    st.download_button("Üç demo Excel dosyasını indir", zip_buffer.getvalue(), "DEMO_satis_dosyalari.zip", "application/zip")
else:
    loaded = st.file_uploader("Excel veya CSV dosyalarını seçin", type=["xlsx", "csv"], accept_multiple_files=True,
                              help="En fazla 20 dosya, dosya başına 10 MB ve toplam 100.000 satır. İlk satır sütun başlıklarını içermeli.")
    uploads = [(f.name, f.getvalue()) for f in loaded]
    if not uploads:
        st.info("Başlamak için dosyalarınızı yükleyin veya soldan demo verilerini seçin.")
        st.stop()
if len(uploads) > DEFAULT_RULES.max_files:
    st.error("Tek seferde en fazla 20 dosya yükleyebilirsiniz.")
    st.stop()

frames = []
locales = []
errors = False
inventory = []
with st.expander("1. Dosyalar ve sütun eşleştirme", expanded=not demo):
    st.caption("Başlıklar otomatik eşleştirilir. Her dosya için kontrol edebilirsiniz. Eşleştirilmeyen ek sütunlar çıktıya alınmaz.")
    for index, (name, content) in enumerate(uploads):
        st.markdown(f"**{index + 1}. {name}**")
        try:
            sheet, separator, encoding = None, "Otomatik", "Otomatik"
            if name.lower().endswith(".xlsx"):
                sheets = excel_sheets(content)
                sheet = st.selectbox("Excel sayfası", sheets, key=f"sheet_{index}", help="Her dosyadan seçilen tek sayfa işlenir.")
            else:
                c1, c2 = st.columns(2)
                separator = c1.selectbox("CSV ayıracı", ["Otomatik", ";", ",", "\t", "|"], key=f"sep_{index}")
                encoding = c2.selectbox("CSV kodlaması", ["Otomatik", "utf-8-sig", "cp1254"], key=f"enc_{index}")
            locale_label = st.selectbox("Metin olarak yazılmış sayıların biçimi", ["Türkçe: 1.234,56", "Uluslararası: 1,234.56"], key=f"locale_{index}",
                                        help="Excel'in gerçek sayısal hücreleri bu ayardan etkilenmez.")
            source = read_upload(name, content, sheet=sheet, separator=separator, encoding=encoding)
            suggestion = suggest_mapping(source.frame.columns)
            options = ["— Seçin —", *source.frame.columns]
            mapping = {}
            cols = st.columns(3)
            for i, key in enumerate(REQUIRED):
                choice = cols[i % 3].selectbox(LABELS[key], options,
                    index=options.index(suggestion[key]) if suggestion[key] else 0, key=f"map_{index}_{key}")
                mapping[key] = None if choice == options[0] else choice
            frame = map_source(source, mapping)
            frames.append(frame)
            locales.append("tr" if locale_label.startswith("Türkçe") else "en")
            inventory.append({"Dosya": name, "Sayfa": source.sheet, "Kayıt": len(frame)})
            st.caption(f"{len(frame):,} kayıt okundu.")
        except DataError as exc:
            errors = True
            st.error(f"{name}: {exc}")
    if inventory:
        st.dataframe(pd.DataFrame(inventory), hide_index=True, width="stretch")
if errors:
    st.warning("Tüm dosyalar hazır olduğunda analiz oluşturulur. Yukarıdaki hataları düzeltin veya sorunlu dosyayı kaldırın.")
    st.stop()
try:
    raw = merge_sources(frames)
    # Ham değerler sorun listesinde korunur; sayı biçimi kaynak bazında uygulanır.
    result = clean_data(raw, locales_by_row=[locale for frame, locale in zip(frames, locales) for _ in range(len(frame))])
except DataError as exc:
    st.error(str(exc))
    st.stop()

st.subheader("2. Veri kalitesi")
for col, (label, key) in zip(st.columns(4), [("İşlem öncesi", "once"), ("Temiz kayıt", "sonra"), ("Çıkarılan tekrar", "tekrar"), ("Ayrılan sorunlu", "sorunlu")]):
    col.metric(label, tr_number(result.counts[key]))
st.caption(f"Önceki kayıt = temiz kayıt + tekrar + sorunlu kayıt. {result.counts['eksik_satir']} satırda eksik alan var (sorunlu kayıtların içinde).")
with st.expander("Temizleme kuralları ve sorunlu kayıtlar"):
    st.write("Eksik veya geçersiz kayıtlar gerekçesiyle ayrılır; değer tahmin edilmez. Tüm iş alanları aynı olan tekrarların ilki tutulur. Aynı Kayıt No farklı içerik taşıyorsa ilgili kayıtların tamamı ayrılır. Ürün ve kategori metinlerinin baş/son boşlukları temizlenir; büyük/küçük harf korunur.")
    st.caption("Adet pozitif tam sayı (en fazla 1.000.000), fiyat sıfır veya pozitif sayı (en fazla 1 milyar TL), tarih 1900–2100 aralığında olmalıdır. İade/eksi satış bu demo kapsamının dışındadır.")
    st.dataframe(display_frame(result.issues), hide_index=True, width="stretch")
if result.clean.empty:
    st.warning("Analize uygun kayıt kalmadı. Sorun listesini inceleyerek kaynak verileri düzeltin.")
    st.download_button("Kalite raporunu indir", analysis_report(result, result.clean, scope="Geçerli kayıt yok", demo=demo), "veri_kalitesi.xlsx")
    st.stop()

st.subheader("3. Satış analizi")
data = result.clean
c1, c2 = st.columns([2, 3])
date_range = c1.date_input("Tarih aralığı", (data.tarih.min().date(), data.tarih.max().date()),
                           min_value=data.tarih.min().date(), max_value=data.tarih.max().date())
categories = c2.multiselect("Kategoriler", sorted(data.kategori.unique()), default=sorted(data.kategori.unique()))
if len(date_range) != 2:
    st.info("Analiz için başlangıç ve bitiş tarihlerini seçin.")
    st.stop()
filtered = data.loc[data.tarih.between(pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])) & data.kategori.isin(categories)]
analysis = analyze(filtered)
if filtered.empty:
    st.warning("Seçilen filtrelere uygun kayıt yok. Tarih aralığını veya kategorileri değiştirin.")
for col, key in zip(st.columns(4), ["Toplam ciro (TL)", "Satış kaydı", "Satılan adet", "Ürün çeşidi"]):
    col.metric(key, tr_number(analysis.metrics[key], 2 if "ciro" in key else 0))
st.caption(f"Kayıt başına ortalama ciro: {tr_number(analysis.metrics['Kayıt başına ortalama ciro (TL)'], 2)} TL. Ciro = adet × birim fiyat; vergi ve indirim hesaplanmaz.")
trend, product, quality = st.tabs(["Satış eğilimi", "Ürün ve kategori", "Temiz veri"])
with trend:
    fig = px.bar(analysis.monthly, x="ay", y="ciro", labels={"ay": "Ay", "ciro": "Ciro (TL)"}, color_discrete_sequence=["#087F8C"], title="Aylık satış cirosu")
    fig.update_layout(template="plotly_white", xaxis_type="category", margin=dict(l=10, r=10, t=55, b=10))
    st.plotly_chart(fig, width="stretch")
    st.dataframe(display_frame(analysis.monthly).rename(columns={"ay": "Ay", "kayit": "Satış Kaydı"}), hide_index=True, width="stretch")
with product:
    left, right = st.columns(2)
    left.plotly_chart(px.bar(analysis.products.head(10), x="ciro", y="urun", color="kategori", orientation="h", title="Ciroya göre ilk 10 ürün", labels={"ciro": "Ciro (TL)", "urun": "Ürün", "kategori": "Kategori"}), width="stretch")
    right.plotly_chart(px.pie(analysis.categories, names="kategori", values="ciro", hole=.6, title="Kategori bazında ciro"), width="stretch")
    st.dataframe(display_frame(analysis.products).rename(columns={"kayit": "Satış Kaydı"}), hide_index=True, width="stretch")
with quality:
    st.dataframe(display_frame(filtered), hide_index=True, width="stretch")

st.subheader("4. Excel çıktıları")
st.caption("Temiz veri ve satış analizleri seçili filtreleri kapsar. Rapordaki kalite özeti ve sorun listesi tüm yüklemeyi kapsar.")
scope = f"{date_range[0]:%d.%m.%Y}–{date_range[1]:%d.%m.%Y}; Kategoriler: {', '.join(categories) or 'Hiçbiri'}"
left, right = st.columns(2)
mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
left.download_button("Temizlenmiş verileri indir", cleaned_excel(filtered), "temiz_satis_verileri.xlsx", mime, width="stretch")
right.download_button("Analiz raporunu indir", analysis_report(result, filtered, scope=scope, demo=demo), "satis_analiz_raporu.xlsx", mime, width="stretch", type="primary")
st.caption("Satış Akışı • Python, Pandas, OpenPyXL, Streamlit ve Plotly ile geliştirilmiştir.")
