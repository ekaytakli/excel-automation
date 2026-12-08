"""Gerçek müşteri içermeyen, deterministik üç aylık demo üreticisi."""
from datetime import datetime
from io import BytesIO
from pathlib import Path
import random

import pandas as pd

from salesflow.reporting import excel_bytes


def demo_files() -> dict[str, bytes]:
    rng = random.Random(42)
    products = [("Kablosuz Mouse", "Elektronik", 450), ("USB-C Adaptör", "Elektronik", 690),
                ("Defter A5", "Kırtasiye", 95), ("Kalem Seti", "Kırtasiye", 120),
                ("Masa Lambası", "Ofis", 850), ("Dosya Düzenleyici", "Ofis", 240)]
    files = {}
    previous = None
    headers = ["Kayıt No", "Tarih", "Ürün", "Kategori", "Adet", "Birim Fiyat"]
    variants = [headers, ["sale id", "date", "product", "category", "quantity", "unit price"],
                ["Satış No", "Satış Tarihi", "Ürün Adı", "Kategori", "Miktar", "Fiyat"]]
    for month, label in [(1, "ocak"), (2, "subat"), (3, "mart")]:
        rows = []
        for n in range(1, 61):
            product, category, price = rng.choice(products)
            rows.append([f"DEMO-{month:02}-{n:04}", datetime(2026, month, rng.randint(1, 28)),
                         product, category, rng.randint(1, 12), price])
        rows += [rows[0].copy(), rows[1].copy()]
        if previous is not None:
            rows.append(previous.copy())
        previous = rows[0].copy()
        broken = [
            [f"DEMO-{month}-E1", datetime(2026, month, 5), None, "Ofis", 2, 240],
            [f"DEMO-{month}-E2", "31.02.2026", "Defter A5", "Kırtasiye", 3, 95],
            [f"DEMO-{month}-E3", datetime(2026, month, 6), "Kalem Seti", "Kırtasiye", -4, 120],
            [f"DEMO-{month}-E4", datetime(2026, month, 7), "Masa Lambası", "Ofis", 2, "hatalı"],
            [f"DEMO-{month}-E5", datetime(2026, month, 8), "USB-C Adaptör", None, 1, 690],
        ]
        table = pd.DataFrame(rows + broken, columns=variants[month - 1])
        files[f"DEMO_2026_{month:02}_{label}.xlsx"] = excel_bytes({"Satışlar": table,
            "Demo Bilgisi": pd.DataFrame({"Açıklama": ["DEMO VERİSİ: Tamamı sentetiktir. Gerçek kişi veya işletme verisi içermez.",
                "Ocak, Şubat ve Mart 2026. Her dosyada tekrar, eksik ve hatalı kayıtlar bulunur.",
                "Satışlar sayfasında ilk satır sütun başlıklarıdır."]})})
        # Yükleme sözleşmesi ilk satırda başlık bekler. Demo tablosunu buna uygun yaz.
        from openpyxl import load_workbook
        book = load_workbook(BytesIO(files[f"DEMO_2026_{month:02}_{label}.xlsx"]))
        sheet = book["Satışlar"]
        sheet.delete_rows(1, 4)
        sheet.freeze_panes = "B2"
        sheet.auto_filter.ref = sheet.dimensions
        buffer = BytesIO()
        book.save(buffer)
        files[f"DEMO_2026_{month:02}_{label}.xlsx"] = buffer.getvalue()
    return files


def write_demo(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in demo_files().items():
        (directory / name).write_bytes(data)


if __name__ == "__main__":
    write_demo(Path(__file__).resolve().parents[1] / "demo_data")
