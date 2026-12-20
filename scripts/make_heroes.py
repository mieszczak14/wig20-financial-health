"""Hero banners for the Power BI pages: crop the source photos, lay a dark indigo gradient under the titles.

    uv run --with pillow python -I scripts/make_heroes.py

Sources and licences: powerbi/assets_src/LICENSE.md (changes: cropped, scaled, darkened with a gradient).
"""

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC, OUT = ROOT / "powerbi" / "assets_src", ROOT / "powerbi" / "assets"
SHADE = (11, 18, 46)  # deep indigo-navy
# name: (output size, vertical focus of the crop 0 = top .. 1 = bottom)
JOBS = {
    "cover": ((2560, 1200), 0.55),
    "overview": ((2560, 460), 0.55),
    "corporates": ((2560, 460), 0.45),
    "returns": ((2560, 460), 0.5),
    "financials": ((2560, 460), 0.6),
    "market": ((2560, 460), 0.45),
}


def crop(img: Image.Image, size: tuple[int, int], focus: float) -> Image.Image:
    w, h = size
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    left = (img.width - w) // 2
    top = round((img.height - h) * focus)
    return img.crop((left, top, left + w, top + h))


def shade(img: Image.Image, strong: float, weak: float) -> Image.Image:
    """Left-to-right gradient from `strong` to `weak` opacity, so white text on the left stays readable."""
    w, h = img.size
    mask = Image.new("L", (w, 1))
    mask.putdata([round(255 * (strong + (weak - strong) * min(1.0, x / (0.75 * w)))) for x in range(w)])
    overlay = Image.new("RGB", (w, h), SHADE)
    return Image.composite(overlay, img, mask.resize((w, h)))


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for name, (size, focus) in JOBS.items():
        img = crop(Image.open(SRC / f"{name}.jpg").convert("RGB"), size, focus)
        img = shade(img, 0.9, 0.35) if name != "cover" else shade(img, 0.85, 0.2)
        img.save(OUT / f"hero_{name}.jpg", quality=84, optimize=True, progressive=True)
        print(name, img.size, (OUT / f"hero_{name}.jpg").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
