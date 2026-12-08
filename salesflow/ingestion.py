"""Dosyaları yalnızca bellekte okur. Diskte kullanıcı verisi oluşturmaz."""
import csv
from dataclasses import dataclass
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook

from salesflow.schema import DEFAULT_RULES, REQUIRED, Rules, suggest_mapping


class DataError(ValueError):
    """Arayüzde doğrudan gösterilebilen açıklayıcı hata."""


@dataclass
class Source:
    name: str
    sheet: str
    frame: pd.DataFrame


def _table(rows, rules: Rules) -> pd.DataFrame:
    iterator = iter(rows)
    header = next(iterator, None)
    if header is None:
        raise DataError("Dosya veya seçilen sayfa boş.")
    headers = [str(x).strip() if x is not None else "" for x in header]
    if not all(headers) or len(set(headers)) != len(headers):
        raise DataError("İlk satırda boş veya tekrarlanan sütun başlığı var. Başlıkları düzeltin.")
    data = []
    for row in iterator:
        if len(data) >= rules.max_rows:
            raise DataError(f"Dosya en fazla {rules.max_rows:,} veri satırı içerebilir.")
        if len(row) != len(headers):
            raise DataError("Satırlardaki alan sayısı başlıkla eşleşmiyor. CSV ayıracını kontrol edin.")
        data.append(list(row))
    if not data:
        raise DataError("Başlık bulundu ancak veri satırı yok.")
    return pd.DataFrame(data, columns=headers)


def _workbook(data: bytes, rules: Rules):
    try:
        with ZipFile(BytesIO(data)) as archive:
            if sum(i.file_size for i in archive.infolist()) > rules.max_uncompressed_bytes:
                raise DataError("Excel dosyasının açılmış boyutu çok büyük. Daha küçük dosya kullanın.")
        return load_workbook(BytesIO(data), read_only=True, data_only=False)
    except DataError:
        raise
    except Exception as exc:
        raise DataError("Excel dosyası okunamadı. Geçerli, şifresiz bir .xlsx dosyası yükleyin.") from exc


def excel_sheets(data: bytes, rules: Rules = DEFAULT_RULES) -> list[str]:
    _validate_size(data, rules)
    book = _workbook(data, rules)
    try:
        return book.sheetnames
    finally:
        book.close()


def _validate_size(data: bytes, rules: Rules):
    if not data:
        raise DataError("Dosya boş. Veri içeren bir dosya seçin.")
    if len(data) > rules.max_file_bytes:
        raise DataError("Dosya 10 MB sınırını aşıyor. Dosyayı bölerek yükleyin.")


def read_upload(name: str, data: bytes, *, sheet: str | None = None,
                separator: str = "Otomatik", encoding: str = "Otomatik",
                rules: Rules = DEFAULT_RULES) -> Source:
    _validate_size(data, rules)
    suffix = Path(name).suffix.lower()
    if suffix not in {".csv", ".xlsx"}:
        raise DataError("Yalnızca .xlsx ve .csv desteklenir. Eski .xls dosyalarını .xlsx olarak kaydedin.")
    if suffix == ".xlsx":
        book = _workbook(data, rules)
        try:
            selected = sheet or book.sheetnames[0]
            if selected not in book.sheetnames:
                raise DataError("Seçilen Excel sayfası bulunamadı.")
            table = _table(book[selected].iter_rows(values_only=True), rules)
        except DataError:
            raise
        except Exception as exc:
            raise DataError("Excel sayfası okunamadı. Dosyanın bozuk olmadığını kontrol edin.") from exc
        finally:
            book.close()
        return Source(name, selected, table)
    text = None
    encodings = ["utf-8-sig", "cp1254"] if encoding == "Otomatik" else [encoding]
    for codec in encodings:
        try:
            text = data.decode(codec)
            break
        except UnicodeDecodeError:
            pass
    if text is None or "\x00" in text:
        raise DataError("CSV metni çözülemedi. UTF-8 veya Windows-1254 kodlaması kullanın.")
    try:
        delimiter = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter if separator == "Otomatik" else separator
        table = _table(csv.reader(StringIO(text), delimiter=delimiter, strict=True), rules)
    except DataError:
        raise
    except (csv.Error, TypeError) as exc:
        raise DataError("CSV ayıracı algılanamadı veya dosya bozuk. Ayıracı elle seçin.") from exc
    return Source(name, "CSV", table)


def map_source(source: Source, mapping: dict | None = None) -> pd.DataFrame:
    mapping = mapping if mapping is not None else suggest_mapping(source.frame.columns)
    missing = [key for key in REQUIRED if not mapping.get(key) or mapping[key] not in source.frame.columns]
    if missing:
        from salesflow.schema import LABELS
        raise DataError("Sütun eşleştirmesi eksik: " + ", ".join(LABELS[k] for k in missing))
    selected = [mapping[key] for key in REQUIRED]
    if len(set(selected)) != len(selected):
        raise DataError("Aynı kaynak sütunu birden fazla alana eşleştirilemez.")
    frame = source.frame[selected].copy()
    frame.columns = list(REQUIRED)
    frame["kaynak"] = source.name
    frame["sayfa"] = source.sheet
    frame["satir"] = range(2, len(frame) + 2)
    return frame


def merge_sources(frames: list[pd.DataFrame], rules: Rules = DEFAULT_RULES) -> pd.DataFrame:
    if not frames:
        raise DataError("İşlemek için en az bir dosya yükleyin.")
    if len(frames) > rules.max_files or sum(len(f) for f in frames) > rules.max_rows:
        raise DataError(f"Toplam en fazla {rules.max_files} dosya ve {rules.max_rows:,} satır işlenebilir.")
    return pd.concat(frames, ignore_index=True)
