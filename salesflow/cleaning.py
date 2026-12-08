"""Açık kurallarla doğrulama; tahmini değer doldurma yapılmaz."""
from dataclasses import dataclass
from datetime import date, datetime
import math
import re

import pandas as pd

from salesflow.schema import DEFAULT_RULES, LABELS, REQUIRED, Rules


@dataclass
class CleaningResult:
    clean: pd.DataFrame
    issues: pd.DataFrame
    counts: dict[str, int]


def is_missing(value) -> bool:
    return value is None or bool(pd.isna(value)) or (isinstance(value, str) and not value.strip())


def parse_number(value, locale: str = "tr") -> float:
    if isinstance(value, bool) or is_missing(value):
        raise ValueError("Sayı bekleniyor")
    if isinstance(value, (int, float)):
        result = float(value)
    else:
        text = str(value).strip()
        # Gruplama yalnızca üçlü bloklarla kabul edilir. Para simgesi ve belirsiz metin reddedilir.
        pattern = r"[+-]?(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d+)?" if locale == "tr" else r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?"
        if not re.fullmatch(pattern, text):
            raise ValueError("Geçersiz sayı biçimi")
        text = text.replace(".", "").replace(",", ".") if locale == "tr" else text.replace(",", "")
        result = float(text)
    if not math.isfinite(result):
        raise ValueError("Sonlu sayı bekleniyor")
    return result


def parse_date(value) -> pd.Timestamp:
    if isinstance(value, (datetime, date, pd.Timestamp)):
        result = pd.Timestamp(value)
    elif isinstance(value, str):
        result = None
        for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y"):
            try:
                result = pd.Timestamp(datetime.strptime(value.strip(), fmt))
                break
            except ValueError:
                continue
        if result is None:
            raise ValueError("Geçersiz tarih")
    else:
        raise ValueError("Geçersiz tarih")
    if result.tzinfo is not None or not 1900 <= result.year <= 2100:
        raise ValueError("Tarih 1900–2100 aralığında olmalı")
    return result.normalize()


def clean_data(raw: pd.DataFrame, *, locale: str = "tr", locales_by_row: list[str] | None = None,
               rules: Rules = DEFAULT_RULES) -> CleaningResult:
    if locale not in {"tr", "en"}:
        raise ValueError("Sayı biçimi tr veya en olmalı.")
    if locales_by_row is not None and (len(locales_by_row) != len(raw) or any(x not in {"tr", "en"} for x in locales_by_row)):
        raise ValueError("Her satır için geçerli bir sayı biçimi gerekir.")
    work = raw.copy(deep=True).reset_index(drop=True).astype(object)
    reasons = [[] for _ in range(len(work))]
    missing_rows = set()
    for key in REQUIRED:
        for idx, value in work[key].items():
            if is_missing(value):
                reasons[idx].append(f"{LABELS[key]} eksik")
                missing_rows.add(idx)
                work.at[idx, key] = None
                continue
            try:
                if key in {"kayit_no", "urun", "kategori"}:
                    if isinstance(value, bool) or str(value).startswith("="):
                        raise ValueError()
                    work.at[idx, key] = str(value).strip()
                elif key == "tarih":
                    work.at[idx, key] = parse_date(value)
                else:
                    number = parse_number(value, locales_by_row[idx] if locales_by_row else locale)
                    valid = (number > 0 and number.is_integer() and number <= rules.max_quantity) if key == "adet" else (0 <= number <= rules.max_unit_price)
                    if not valid:
                        raise ValueError()
                    work.at[idx, key] = number
            except (ValueError, TypeError, OverflowError):
                expected = {"tarih": "gg.aa.yyyy, gg/aa/yyyy veya yyyy-aa-gg; 1900–2100",
                            "adet": f"1–{rules.max_quantity} arası tam sayı",
                            "birim_fiyat": f"0–{rules.max_unit_price:g} arası sayı"}.get(key, "metin bekleniyor; formül olamaz")
                reasons[idx].append(f"{LABELS[key]} geçersiz ({expected})")
    valid_indices = [i for i, errors in enumerate(reasons) if not errors]
    candidates = work.loc[valid_indices].copy()
    # Aynı satır kimliği farklı içerikle gelirse hangi kaydın doğru olduğuna karar verilmez.
    unique = candidates.drop_duplicates(subset=list(REQUIRED))
    conflict_ids = unique.loc[unique.duplicated("kayit_no", keep=False), "kayit_no"]
    conflicts = candidates["kayit_no"].isin(conflict_ids)
    for idx in candidates.index[conflicts]:
        reasons[idx].append("Kayıt No çakışması: aynı kimlik farklı içerikle kullanılmış")
    candidates = candidates.loc[~conflicts]
    duplicates = candidates.duplicated(subset=list(REQUIRED), keep="first")
    duplicate_indices = set(candidates.index[duplicates])
    clean = candidates.loc[~duplicates].copy()
    clean["tarih"] = pd.to_datetime(clean["tarih"])
    clean["adet"] = pd.to_numeric(clean["adet"]).astype("int64")
    clean["birim_fiyat"] = pd.to_numeric(clean["birim_fiyat"]).astype(float)
    clean["ciro"] = (clean["adet"] * clean["birim_fiyat"]).round(2)
    issue_indices = [i for i in range(len(work)) if reasons[i] or i in duplicate_indices]
    issues = raw.reset_index(drop=True).loc[issue_indices].copy()
    issues["durum"] = ["Tekrar" if i in duplicate_indices else "Sorunlu" for i in issue_indices]
    issues["neden"] = ["Birebir tekrar; ilk geçerli kayıt korundu" if i in duplicate_indices else "; ".join(reasons[i]) for i in issue_indices]
    invalid_count = sum(bool(r) for r in reasons)
    counts = {"once": len(raw), "sonra": len(clean), "tekrar": len(duplicate_indices),
              "sorunlu": invalid_count, "eksik_satir": len(missing_rows)}
    return CleaningResult(clean.reset_index(drop=True), issues.reset_index(drop=True), counts)
