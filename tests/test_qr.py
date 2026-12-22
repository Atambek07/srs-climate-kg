import sys

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
from make_qr import make  # noqa: E402

zxingcpp = pytest.importorskip("zxingcpp")


def test_qr_decodes_to_url(tmp_path):
    from PIL import Image
    url = "https://kg-climate.streamlit.app"
    out = tmp_path / "qr.png"
    make(url, out)
    img = Image.open(out)
    assert img.width == 1200
    assert [r.text for r in zxingcpp.read_barcodes(img)] == [url]
