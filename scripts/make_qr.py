"""QR-код на приложение для слайдов и отчёта: report/qr.png.
Использование: python scripts/make_qr.py https://<имя>.streamlit.app [путь.png]"""
import sys
from pathlib import Path

import pandas as pd
import qrcode
from PIL import Image, ImageDraw, ImageFont
from plotly.colors import sample_colorscale

ROOT = Path(__file__).resolve().parents[1]
SIZE, FRAME, CAPTION = 1200, 60, 110
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def stripe_colors():
    """Цвета полос потепления: аномалия средней t 7 центров к норме 1951–1980, шкала RdBu_r ±2 °C."""
    ca = pd.read_parquet(ROOT / "data" / "city_annual.parquet")
    nat = ca.groupby("year").tmean.mean()
    anom = nat - nat.loc[1951:1980].mean()
    return sample_colorscale("RdBu_r", ((anom.clip(-2, 2) + 2) / 4).tolist())


def make(url, out):
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=2)
    qr.add_data(url)
    qr.make(fit=True)
    inner = SIZE - 2 * FRAME
    qr.box_size = inner // (qr.modules_count + 2 * qr.border)  # целый размер модуля — ровные квадраты
    code = qr.make_image(fill_color="#0b1020", back_color="#ffffff").convert("RGB")
    img = Image.new("RGB", (SIZE, SIZE + CAPTION), "#ffffff")
    draw = ImageDraw.Draw(img)
    cols = stripe_colors()
    w = SIZE / len(cols)
    for i, c in enumerate(cols):  # рамка из полос: сверху и снизу
        rgb = tuple(int(float(v)) for v in c[c.index("(") + 1:-1].split(","))
        x0, x1 = round(i * w), round((i + 1) * w)
        draw.rectangle([x0, 0, x1, FRAME - 16], fill=rgb)
        draw.rectangle([x0, SIZE - FRAME + 16, x1, SIZE], fill=rgb)
    off = (SIZE - code.width) // 2
    img.paste(code, (off, off))
    text = url.removeprefix("https://").removeprefix("http://").rstrip("/")
    try:
        font = ImageFont.truetype(FONT, 54)
    except OSError:  # нет DejaVu — стандартный шрифт PIL
        font = ImageFont.load_default(54)
    tw = draw.textlength(text, font=font)
    draw.text(((SIZE - tw) / 2, SIZE + 22), text, fill="#0b1020", font=font)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print("ok", out, qr.version, "версия QR")


if __name__ == "__main__":
    if len(sys.argv) < 2 or not sys.argv[1].startswith(("http://", "https://")):
        sys.exit(__doc__)
    make(sys.argv[1], Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "report" / "qr.png")
