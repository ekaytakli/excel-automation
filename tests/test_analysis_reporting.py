from io import BytesIO

from openpyxl import load_workbook
import pandas as pd
import pytest

from salesflow.analysis import analyze
from salesflow.cleaning import clean_data
from salesflow.demo import demo_files
from salesflow.ingestion import map_source, merge_sources, read_upload
from salesflow.reporting import analysis_report, cleaned_excel


def test_analysis_known_totals_and_empty(raw):
    result = clean_data(raw)
    report = analyze(result.clean)
    assert report.metrics["Toplam ciro (TL)"] == 180
    assert report.metrics["Satılan adet"] == 6
    assert report.metrics["Kayıt başına ortalama ciro (TL)"] == 60
    assert list(report.monthly.ciro) == [20, 160]
    assert report.products.iloc[0].urun == "Mouse"
    assert report.categories.ciro.sum() == 180
    empty = analyze(result.clean.iloc[:0])
    assert empty.metrics["Toplam ciro (TL)"] == 0
    assert empty.monthly.empty


def test_cleaned_workbook_roundtrip_and_formula_protection(raw):
    raw.at[0, "urun"] = "+CMD test"
    clean = clean_data(raw).clean
    content = cleaned_excel(clean)
    book = load_workbook(BytesIO(content))
    ws = book["Temiz Veri"]
    assert ws.max_row == 8
    assert ws["C6"].data_type == "s"
    assert ws["C6"].value == "'+CMD test"
    assert ws["B6"].is_date
    assert ws["E6"].value == 2
    assert ws.freeze_panes == "B6"
    assert not ws.sheet_view.showGridLines
    assert all(c.data_type != "f" for sheet in book for row in sheet for c in row)


def test_report_filter_scope_and_reconciliation(raw):
    result = clean_data(raw)
    selected = result.clean.iloc[:1]
    content = analysis_report(result, selected, scope="Sadece ilk kayıt", demo=True)
    book = load_workbook(BytesIO(content))
    assert book.sheetnames == ["Özet", "Veri Kalitesi", "Aylık Satış", "Ürün Analizi", "Kategori Analizi", "Temiz Veri", "Sorunlu Kayıtlar", "Rapor Notları"]
    assert book["Özet"]["B6"].value == 20
    assert book["Veri Kalitesi"]["B6"].value == 3
    assert book["Temiz Veri"].max_row == 6
    assert len(book["Aylık Satış"]._charts) == 1
    assert "DEMO" in book["Rapor Notları"]["A6"].value
    assert "Sadece ilk kayıt" in book["Rapor Notları"]["A7"].value


def test_demo_end_to_end():
    files = demo_files()
    assert len(files) == 3
    frames = [map_source(read_upload(name, data)) for name, data in files.items()]
    result = clean_data(merge_sources(frames))
    assert result.counts == {"once": 203, "sonra": 180, "tekrar": 8, "sorunlu": 15, "eksik_satir": 6}
    analysis = analyze(result.clean)
    assert len(analysis.monthly) == 3
    assert analysis.metrics["Toplam ciro (TL)"] == pytest.approx(analysis.products.ciro.sum())
    assert analysis.metrics["Toplam ciro (TL)"] == pytest.approx(analysis.categories.ciro.sum())
    assert load_workbook(BytesIO(analysis_report(result, result.clean, scope="Tümü", demo=True)))["Temiz Veri"].max_row == 185


def test_empty_quality_report(raw):
    raw["adet"] = -1
    result = clean_data(raw)
    book = load_workbook(BytesIO(analysis_report(result, result.clean, scope="Boş")))
    assert book["Özet"]["B6"].value == 0
    assert len(book["Aylık Satış"]._charts) == 0
