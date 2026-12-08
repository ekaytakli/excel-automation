import pandas as pd
import pytest

from salesflow.cleaning import clean_data, parse_date, parse_number


def test_duplicate_missing_invalid_reconcile_and_no_mutation(raw):
    before = raw.copy(deep=True)
    missing = raw.iloc[[0]].copy().astype(object)
    missing.loc[:, "urun"] = None
    bad = raw.iloc[[1]].copy().astype(object)
    bad.loc[:, "adet"] = -1
    batch = pd.concat([raw, raw.iloc[[0]], missing, bad], ignore_index=True)
    result = clean_data(batch)
    assert result.counts == {"once": 6, "sonra": 3, "tekrar": 1, "sorunlu": 2, "eksik_satir": 1}
    assert len(result.issues) == 3
    assert result.clean.ciro.sum() == 180
    assert "Ürün eksik" in " ".join(result.issues.neden)
    pd.testing.assert_frame_equal(raw, before)


@pytest.mark.parametrize("field,value", [("adet", 1.5), ("adet", 0), ("adet", float("inf")),
    ("adet", True), ("adet", 1_000_001), ("birim_fiyat", -1), ("birim_fiyat", "=1+2"),
    ("birim_fiyat", "nan"), ("birim_fiyat", 1_000_000_001), ("tarih", "31.02.2026"),
    ("tarih", 46000), ("tarih", "1800-01-01"), ("urun", "=SUM(A1)"), ("kategori", " ")])
def test_invalid_values_quarantined(raw, field, value):
    raw = raw.astype(object)
    raw.at[0, field] = value
    result = clean_data(raw)
    assert result.counts["sorunlu"] == 1
    assert len(result.clean) == 2


def test_conflicting_ids_are_not_silently_dropped(raw):
    conflict = raw.iloc[[0]].copy()
    conflict["adet"] = 9
    result = clean_data(pd.concat([raw, conflict], ignore_index=True))
    assert result.counts["sorunlu"] == 2
    assert result.counts["sonra"] == 2
    assert result.issues.neden.str.contains("çakışması").all()


@pytest.mark.parametrize("text,locale,expected", [("1.234,56", "tr", 1234.56), ("1,234.56", "en", 1234.56), ("0", "tr", 0), (1234.56, "tr", 1234.56)])
def test_locale_numbers(text, locale, expected):
    assert parse_number(text, locale) == expected


def test_per_source_locale_and_zero_price(raw):
    raw = raw.astype(object)
    raw.at[0, "birim_fiyat"] = "1.234,56"
    raw.at[1, "birim_fiyat"] = "1,234.56"
    raw.at[2, "birim_fiyat"] = 0
    result = clean_data(raw, locales_by_row=["tr", "en", "tr"])
    assert len(result.clean) == 3
    assert result.clean.ciro.sum() == pytest.approx(6172.8)


@pytest.mark.parametrize("value", ["2026-03-02", "02.03.2026", "02/03/2026"])
def test_date_formats(value):
    assert parse_date(value) == pd.Timestamp("2026-03-02")


def test_all_invalid_and_empty(raw):
    raw["adet"] = -1
    result = clean_data(raw)
    assert result.clean.empty
    assert result.counts["sorunlu"] == 3
    assert clean_data(raw.iloc[:0]).counts["once"] == 0
