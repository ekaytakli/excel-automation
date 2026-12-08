from streamlit.testing.v1 import AppTest
from io import BytesIO
from unittest.mock import patch

from salesflow.demo import demo_files


class Upload(BytesIO):
    def __init__(self, name, content):
        super().__init__(content)
        self.name = name


def test_demo_ui_and_category_filter():
    app = AppTest.from_file("app.py", default_timeout=30).run()
    assert not app.exception
    assert app.metric[0].value == "203"
    assert app.metric[1].value == "180"
    assert app.metric[2].value == "8"
    assert app.metric[3].value == "15"
    app.multiselect[0].set_value([]).run()
    assert not app.exception
    assert app.metric[4].value == "0,00"
    assert len(app.warning) == 1


def test_upload_empty_state():
    app = AppTest.from_file("app.py", default_timeout=30).run()
    app.sidebar.radio[0].set_value("Dosya yükle").run()
    assert not app.exception
    assert len(app.get("file_uploader")) == 1
    assert "Başlamak" in app.info[0].value


def test_uploaded_excel_and_csv_flow():
    filename, content = next(iter(demo_files().items()))
    csv_data = "Kayıt No;Tarih;Ürün;Kategori;Adet;Birim Fiyat\nCSV-1;01.04.2026;Kalem;Ofis;2;10,50\n".encode("utf-8")
    app = AppTest.from_file("app.py", default_timeout=30).run()
    with patch("streamlit.file_uploader", return_value=[Upload(filename, content), Upload("sales.csv", csv_data)]):
        app.sidebar.radio[0].set_value("Dosya yükle").run()
    assert not app.exception
    assert len(app.error) == 0
    assert app.metric[0].value == "68"
    assert app.metric[1].value == "61"
    assert len(app.get("download_button")) == 2


def test_bad_upload_displays_turkish_error():
    app = AppTest.from_file("app.py", default_timeout=30).run()
    with patch("streamlit.file_uploader", return_value=[Upload("broken.xlsx", b"broken")]):
        app.sidebar.radio[0].set_value("Dosya yükle").run()
    assert not app.exception
    assert "Excel dosyası okunamadı" in app.error[0].value
    assert len(app.metric) == 0
