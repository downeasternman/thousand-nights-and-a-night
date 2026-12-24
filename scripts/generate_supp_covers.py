#!/usr/bin/env python3
"""Generate classic matching 682x1024 typographic covers for Supplemental Nights Vols 1-6."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]

VOLUMES = [
    (1, "I",   "Volume 11 of 16", "The Sleeper and the Waker\nThe Ten Wazirs · Ja'afar bin Yahya", (18, 34, 58),  (212, 175, 95)),
    (2, "II",  "Volume 12 of 16", "Al-Malik al-Zahir Bibars\nThe Sixteen Captains of Police",      (18, 52, 42),  (214, 180, 102)),
    (3, "III", "Volume 13 of 16", "Aladdin · Ali Baba · Zayn al-Asnam\nPrince Ahmad & Peri-Banu",  (78, 20, 28),  (222, 186, 104)),
    (4, "IV",  "Volume 14 of 16", "Sultan of Al-Yaman · Three Sharpers\nThe Qazi and the Bhang-Eater", (38, 26, 66), (214, 178, 100)),
    (5, "V",   "Volume 15 of 16", "King's Son of Sind · Lovers of Syria\nHarun al-Rashid & Manjab", (66, 38, 18),  (220, 184, 102)),
    (6, "VI",  "Volume 16 of 16", "Haykar the Sage · Al-Bundukani\nThe Tale of Attaf · Prince Habib", (56, 22, 52), (218, 182, 104)),
]

def load_font(names, size):
    dirs = [Path("/System/Library/Fonts/Supplemental"), Path("/System/Library/Fonts")]
    for name in names:
        for d in dirs:
            p = d / name
            if p.is_file():
                try:
                    return ImageFont.truetype(str(p), size)
                except Exception:
                    pass
    return ImageFont.load_default()

def draw_centered(draw, text, y, font, fill, W, line_spacing=10):
    lines = text.split("\n")
    cur_y = y
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text(((W - tw) / 2, cur_y), line, font=font, fill=fill)
        cur_y += th + line_spacing
    return cur_y

def make_cover(vol_num, roman, set_label, subtitle, bg, gold, out_path):
    W, H = 682, 1024
    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    # Subtle vertical gradient / vignette bands
    for y in range(H):
        dy = abs(y - H * 0.45) / (H * 0.65)
        f = max(0.68, 1.0 - 0.28 * (dy ** 1.6))
        c = tuple(max(0, min(255, int(ch * f))) for ch in bg)
        draw.line([(0, y), (W, y)], fill=c)

    gold_dim = tuple(int(c * 0.72) for c in gold)
    cream = (246, 238, 220)

    # Ornamental triple frame
    draw.rectangle([28, 28, W - 28, H - 28], outline=gold, width=3)
    draw.rectangle([40, 40, W - 40, H - 40], outline=gold_dim, width=1)
    draw.rectangle([48, 48, W - 48, H - 48], outline=gold, width=2)

    # Corner diamonds
    for cx, cy in [(48, 48), (W - 48, 48), (48, H - 48), (W - 48, H - 48)]:
        r = 10
        draw.polygon([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], fill=gold)

    f_author = load_font(["Georgia.ttf", "Baskerville.ttc", "Times.ttc"], 24)
    f_title_big = load_font(["Georgia Bold.ttf", "Baskerville.ttc", "Times.ttc"], 48)
    f_title_sm = load_font(["Georgia Italic.ttf", "Baskerville.ttc", "Times.ttc"], 26)
    f_title_med = load_font(["Georgia.ttf", "Baskerville.ttc", "Times.ttc"], 34)
    f_vol = load_font(["Georgia Bold.ttf", "Baskerville.ttc", "Times.ttc"], 38)
    f_set = load_font(["Georgia Italic.ttf", "Baskerville.ttc", "Times.ttc"], 20)
    f_sub = load_font(["Georgia Italic.ttf", "Baskerville.ttc", "Times.ttc"], 22)
    f_foot = load_font(["Georgia.ttf", "Baskerville.ttc", "Times.ttc"], 18)

    draw_centered(draw, "RICHARD F. BURTON", 102, f_author, gold, W)
    draw.line([(210, 146), (W - 210, 146)], fill=gold_dim, width=1)

    draw_centered(draw, "SUPPLEMENTAL\nNIGHTS", 190, f_title_big, cream, W, line_spacing=14)
    draw_centered(draw, "to the Book of the", 328, f_title_sm, gold, W)
    draw_centered(draw, "Thousand Nights\nand a Night", 374, f_title_med, cream, W, line_spacing=12)

    # Center ornamental divider with diamond
    ym = 498
    draw.line([(130, ym), (W - 130, ym)], fill=gold, width=2)
    draw.polygon([(W // 2, ym - 9), (W // 2 + 12, ym), (W // 2, ym + 9), (W // 2 - 12, ym)], fill=gold)

    draw_centered(draw, f"VOLUME {roman}", 546, f_vol, gold, W)
    draw_centered(draw, set_label, 606, f_set, cream, W)

    draw.line([(230, 660), (W - 230, 660)], fill=gold_dim, width=1)
    draw_centered(draw, subtitle, 696, f_sub, cream, W, line_spacing=14)

    draw.line([(170, 886), (W - 170, 886)], fill=gold_dim, width=1)
    draw_centered(draw, "BURTON ANNOTATED EDITION", 906, f_foot, gold, W)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="JPEG", quality=92, optimize=True, progressive=True)

def main():
    for vol_num, roman, set_label, subtitle, bg, gold in VOLUMES:
        out = ROOT / "volumes" / f"supp-{vol_num:02d}" / "cover.jpg"
        make_cover(vol_num, roman, set_label, subtitle, bg, gold, out)
        print(f"Generated {out} ({out.stat().st_size} bytes)")

if __name__ == "__main__":
    main()
