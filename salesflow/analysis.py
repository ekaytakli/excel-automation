"""Grafik ve raporda ortak kullanılan satış hesaplamaları."""
from dataclasses import dataclass
import pandas as pd


@dataclass
class Analysis:
    metrics: dict
    monthly: pd.DataFrame
    products: pd.DataFrame
    categories: pd.DataFrame


def analyze(data: pd.DataFrame) -> Analysis:
    metrics = {"Toplam ciro (TL)": float(data["ciro"].sum()),
               "Satış kaydı": len(data), "Satılan adet": int(data["adet"].sum()),
               "Ürün çeşidi": data["urun"].nunique(),
               "Kayıt başına ortalama ciro (TL)": float(data["ciro"].mean()) if len(data) else 0.0}
    monthly = (data.assign(ay=data["tarih"].dt.strftime("%Y-%m"))
               .groupby("ay", as_index=False).agg(ciro=("ciro", "sum"), adet=("adet", "sum"), kayit=("kayit_no", "size")))
    products = (data.groupby(["urun", "kategori"], as_index=False)
                .agg(ciro=("ciro", "sum"), adet=("adet", "sum"), kayit=("kayit_no", "size"))
                .sort_values("ciro", ascending=False))
    categories = (data.groupby("kategori", as_index=False)
                  .agg(ciro=("ciro", "sum"), adet=("adet", "sum"), kayit=("kayit_no", "size"))
                  .sort_values("ciro", ascending=False))
    return Analysis(metrics, monthly, products, categories)
