"""İndirilebilir Excel çıktıları BytesIO ile yalnızca bellekte oluşturulur."""
from io import BytesIO

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, Reference

from salesflow.analysis import analyze
from salesflow.schema import display_frame


def _safe(value):
    # Kullanıcı kaynaklı metinlerin Excel formülü olarak yürütülmesini önler.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def excel_bytes(tables: dict[str, pd.DataFrame], *, chart=False) -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name, table in tables.items():
            table.map(_safe).to_excel(writer, sheet_name=name, index=False, startrow=4)
            ws = writer.sheets[name]
            ws.cell(2, 1, name).font = Font(name="Calibri", size=14, bold=True, color="233B50")
            ws.cell(3, 1, "Satış Akışı | Yerel veri raporu").font = Font(name="Calibri", size=10, italic=True)
            ws.sheet_view.showGridLines = False
            ws.freeze_panes = "B6"
            ws.auto_filter.ref = f"A5:{get_column_letter(ws.max_column)}{ws.max_row}"
            for row in ws.iter_rows(min_row=5):
                for cell in row:
                    cell.font = Font(name="Calibri", size=10, bold=cell.row == 5, color="233B50")
                    cell.alignment = Alignment(vertical="center", horizontal="left" if isinstance(cell.value, str) else "right")
                    if cell.row == 5:
                        cell.fill = PatternFill("solid", fgColor="E8EFF4")
                    elif isinstance(cell.value, (int, float)):
                        header = str(ws.cell(5, cell.column).value)
                        cell.number_format = '#,##0.00' if any(t in header.lower() for t in ["ciro", "fiyat", "ortalama"]) else '#,##0'
                    elif hasattr(cell.value, "year"):
                        cell.number_format = "dd.mm.yyyy"
                ws.row_dimensions[row[0].row].height = 16
            for i, col in enumerate(table.columns, 1):
                values = [str(col), *(str(v) for v in table[col].head(300) if pd.notna(v))]
                ws.column_dimensions[get_column_letter(i)].width = min(64, max(18, max(map(len, values)) + 3))
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            ws.page_setup.orientation = "landscape"
            ws.page_setup.paperSize = ws.PAPERSIZE_A4
            ws.page_setup.fitToWidth = 1
            ws.page_setup.fitToHeight = 0
            ws.print_title_rows = "1:5"
        if chart and "Aylık Satış" in writer.sheets:
            ws = writer.sheets["Aylık Satış"]
            if ws.max_row > 5:
                plot = BarChart()
                plot.title = "Aylık ciro (TL)"
                plot.add_data(Reference(ws, min_col=2, min_row=5, max_row=ws.max_row), titles_from_data=True)
                plot.set_categories(Reference(ws, min_col=1, min_row=6, max_row=ws.max_row))
                plot.width, plot.height = 19, 10
                ws.add_chart(plot, "F5")
    return output.getvalue()


def cleaned_excel(data: pd.DataFrame) -> bytes:
    return excel_bytes({"Temiz Veri": display_frame(data)})


def analysis_report(result, filtered: pd.DataFrame, *, scope: str, demo: bool = False) -> bytes:
    analysis = analyze(filtered)
    summary = pd.DataFrame([{"Gösterge": k, "Değer": v} for k, v in analysis.metrics.items()])
    quality_labels = {"once": "Önceki kayıt", "sonra": "Temiz kayıt", "tekrar": "Çıkarılan tekrar",
                      "sorunlu": "Ayrılan sorunlu kayıt", "eksik_satir": "Eksik alan içeren satır (sorunlu kayıtların alt kümesi)"}
    quality = pd.DataFrame([{"Gösterge": quality_labels[k], "Değer": v} for k, v in result.counts.items()])
    notes = pd.DataFrame({"Açıklama": ["DEMO: Tüm kayıtlar sentetiktir." if demo else "Kullanıcı tarafından yüklenen veriler.",
        f"Analiz kapsamı: {scope}", "Kalite sayıları ve sorun listesi yüklenen tüm veriyi kapsar. Analiz ve rapordaki temiz veri seçili filtreleri kapsar.",
        "Ciro = adet × birim fiyat; kayıt bazında iki ondalığa yuvarlanır. Tüm fiyatlar TL kabul edilir. Vergi/indirim hesaplanmaz.",
        "Kayıt No tek bir satış satırını tanımlar; fatura numarası değildir. Aynı kimlikte farklı içerikler sorunlu ayrılır.",
        "Eksik/geçersiz kayıtlar tahmini doldurulmaz. Birebir tekrarların ilki korunur. Ek sütunlar analize dahil edilmez.",
        "Bu rapor statik bir anlık görüntüdür; Excel'de değişiklik yapılırsa analiz otomatik güncellenmez."]})
    rename = {"ay": "Ay", "kayit": "Satış Kaydı"}
    return excel_bytes({"Özet": summary, "Veri Kalitesi": quality,
                        "Aylık Satış": display_frame(analysis.monthly).rename(columns=rename),
                        "Ürün Analizi": display_frame(analysis.products).rename(columns=rename),
                        "Kategori Analizi": display_frame(analysis.categories).rename(columns=rename),
                        "Temiz Veri": display_frame(filtered), "Sorunlu Kayıtlar": display_frame(result.issues),
                        "Rapor Notları": notes}, chart=True)
