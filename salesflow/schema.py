"""Müşteriye göre genişletilebilen sütun sözlüğü ve kurallar."""
import re
import unicodedata
from dataclasses import dataclass


LABELS = {
    "kayit_no": "Kayıt No", "tarih": "Tarih", "urun": "Ürün",
    "kategori": "Kategori", "adet": "Adet", "birim_fiyat": "Birim Fiyat",
    "ciro": "Ciro (TL)", "kaynak": "Kaynak Dosya", "sayfa": "Kaynak Sayfa",
    "satir": "Kaynak Satır", "neden": "Sorun", "durum": "Durum",
}
REQUIRED = ("kayit_no", "tarih", "urun", "kategori", "adet", "birim_fiyat")
ALIASES = {
    "kayit_no": ["Kayıt No", "Satış No", "Satış ID", "record id", "sale id", "transaction id"],
    "tarih": ["Tarih", "Satış Tarihi", "date", "sale date"],
    "urun": ["Ürün", "Ürün Adı", "product", "product name"],
    "kategori": ["Kategori", "category", "ürün kategorisi"],
    "adet": ["Adet", "Miktar", "quantity", "qty"],
    "birim_fiyat": ["Birim Fiyat", "Fiyat", "unit price", "price"],
}


@dataclass(frozen=True)
class Rules:
    max_file_bytes: int = 10 * 1024 * 1024
    max_rows: int = 100_000
    max_files: int = 20
    max_uncompressed_bytes: int = 100 * 1024 * 1024
    max_quantity: int = 1_000_000
    max_unit_price: float = 1_000_000_000


DEFAULT_RULES = Rules()


def normalize_header(value: object) -> str:
    text = str(value).strip().replace("ı", "i").replace("İ", "I")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", text.lower())


def suggest_mapping(columns) -> dict[str, str | None]:
    result = {}
    for key in REQUIRED:
        aliases = {normalize_header(x) for x in [key, *ALIASES[key]]}
        matches = [str(c) for c in columns if normalize_header(c) in aliases]
        result[key] = matches[0] if len(matches) == 1 else None
    return result


def display_frame(frame):
    return frame.rename(columns=LABELS)
