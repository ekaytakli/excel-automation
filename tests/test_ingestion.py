from dataclasses import replace
from io import BytesIO

import pandas as pd
import pytest

from salesflow.ingestion import DataError, Source, excel_sheets, map_source, merge_sources, read_upload
from salesflow.schema import DEFAULT_RULES, REQUIRED, suggest_mapping


def workbook(frame):
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        frame.to_excel(writer, index=False, sheet_name="Satışlar")
        frame.head(1).to_excel(writer, index=False, sheet_name="İkinci")
    return buffer.getvalue()


def test_excel_read_sheet_mapping_and_original_unchanged(raw):
    data = workbook(raw[list(REQUIRED)])
    before = bytes(data)
    assert excel_sheets(data) == ["Satışlar", "İkinci"]
    source = read_upload("sales.xlsx", data, sheet="İkinci")
    mapped = map_source(source)
    assert len(mapped) == 1
    assert mapped.iloc[0].satir == 2
    assert mapped.iloc[0].sayfa == "İkinci"
    assert data == before


@pytest.mark.parametrize("codec,delimiter", [("utf-8-sig", ";"), ("cp1254", ";"), ("utf-8", ","), ("utf-8", "\t")])
def test_csv_encodings_and_delimiters(raw, codec, delimiter):
    frame = raw[list(REQUIRED)].rename(columns={"urun": "Ürün", "birim_fiyat": "Birim Fiyat"})
    data = frame.to_csv(index=False, sep=delimiter).encode(codec)
    mapped = map_source(read_upload("sales.csv", data))
    assert len(mapped) == 3
    assert mapped.iloc[0].urun == "Kalem"


@pytest.mark.parametrize("name,data,message", [
    ("bad.txt", b"abc", "Yalnızca"), ("bad.xls", b"abc", "Yalnızca"),
    ("empty.csv", b"", "boş"), ("bad.xlsx", b"not an excel", "Excel dosyası okunamadı"),
    ("bad.csv", b"a;b\n1;2;3", "alan sayısı"),
    ("header.csv", b"a;a\n1;2", "tekrarlanan"),
    ("empty_header.csv", b"a;\n1;2", "boş"),
    ("no_rows.csv", b"a;b\n", "veri satırı yok"),
    ("binary.csv", b"a;b\x00\n1;2", "çözülemedi"),
])
def test_bad_files(name, data, message):
    with pytest.raises(DataError, match=message):
        read_upload(name, data, separator=";")


def test_limits_and_missing_sheet(raw):
    with pytest.raises(DataError, match="sınırını"):
        read_upload("x.csv", b"1234", rules=replace(DEFAULT_RULES, max_file_bytes=3))
    with pytest.raises(DataError, match="veri satırı"):
        read_upload("x.csv", b"a;b\n1;2\n3;4", separator=";", rules=replace(DEFAULT_RULES, max_rows=1))
    with pytest.raises(DataError, match="açılmış boyutu"):
        read_upload("x.xlsx", workbook(raw), rules=replace(DEFAULT_RULES, max_uncompressed_bytes=1))
    with pytest.raises(DataError, match="bulunamadı"):
        read_upload("x.xlsx", workbook(raw), sheet="Yok")


def test_aliases_custom_mapping_and_ambiguity(raw):
    frame = raw[list(REQUIRED)].rename(columns={"urun": "Ürün Adı", "adet": "qty", "kayit_no": "sale id"})
    assert suggest_mapping(frame.columns)["urun"] == "Ürün Adı"
    assert list(map_source(Source("x", "CSV", frame)).columns)[:6] == list(REQUIRED)
    custom = raw[list(REQUIRED)].rename(columns={"urun": "Stok Açıklaması"})
    with pytest.raises(DataError, match="eşleştirmesi eksik"):
        map_source(Source("x", "CSV", custom))
    mapping = {k: k for k in REQUIRED}
    mapping["urun"] = "Stok Açıklaması"
    assert len(map_source(Source("x", "CSV", custom), mapping)) == 3
    mapping["kategori"] = mapping["urun"]
    with pytest.raises(DataError, match="birden fazla"):
        map_source(Source("x", "CSV", custom), mapping)
    assert suggest_mapping(["Ürün", "product"])["urun"] is None


def test_merge_and_batch_limits(raw):
    assert len(merge_sources([raw, raw])) == 6
    with pytest.raises(DataError, match="en az"):
        merge_sources([])
    with pytest.raises(DataError, match="Toplam"):
        merge_sources([raw, raw], replace(DEFAULT_RULES, max_rows=5))
