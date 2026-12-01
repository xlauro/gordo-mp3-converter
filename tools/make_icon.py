"""Generate app/icone.ico: white musical note on a green rounded square."""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app" / "icone.ico"
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def make_icon() -> Image.Image:
    s = 1024
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Green rounded square background
    pad = 40
    draw.rounded_rectangle(
        [pad, pad, s - pad, s - pad],
        radius=210,
        fill=(27, 135, 63, 255),
    )

    # White beamed eighth notes (bold proportions so 16x16 stays legible)
    white = (255, 255, 255, 255)
    stem_w = 72
    dx = 27  # visually center between 0..1024

    # Noteheads
    draw.ellipse([215 + dx, 635, 425 + dx, 815], fill=white)
    draw.ellipse([545 + dx, 565, 755 + dx, 745], fill=white)

    # Stems rising from the right edge of each notehead into the beam
    left_stem_x = 353 + dx
    right_stem_x = 683 + dx
    draw.rectangle([left_stem_x, 285, left_stem_x + stem_w, 725], fill=white)
    draw.rectangle([right_stem_x, 230, right_stem_x + stem_w, 655], fill=white)

    # Angled top beam connecting both stems cleanly
    beam_h = 98
    draw.polygon(
        [
            (left_stem_x, 265),
            (right_stem_x + stem_w, 200),
            (right_stem_x + stem_w, 200 + beam_h),
            (left_stem_x, 265 + beam_h),
        ],
        fill=white,
    )

    return img


if __name__ == "__main__":
    OUT.parent.mkdir(parents=True, exist_ok=True)
    base = make_icon()
    base.save(OUT, format="ICO", sizes=SIZES)
    print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")
