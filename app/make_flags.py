"""Draw a waving 3D flag for every team from the flag-icons drawings (MIT licence).

    python -m app.make_flags path/to/flag-icons

Teams with no drawing (former countries, and Chinese Taipei, which plays under
its own emblem) get a plain flag with their initials, never another country's.
"""
from __future__ import annotations

import io
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

import numpy as np
import resvg_py
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "app/static/flags"
SAME = {"England": "gb-eng", "Scotland": "gb-sct", "Wales": "gb-wls", "Northern Ireland": "gb-nir", "Republic of Ireland": "ie",
        "United States": "us", "DR Congo": "cd", "Congo": "cg", "Ivory Coast": "ci", "Cape Verde": "cv", "Turkey": "tr",
        "Czech Republic": "cz", "Kosovo": "xk", "Palestine": "ps", "Macau": "mo", "Micronesia": "fm", "Swaziland": "sz",
        "U.S. Virgin Islands": "vi", "British Virgin Islands": "vg", "Bonaire": "bq", "Saint Martin": "mf", "Brunei": "bn",
        "São Tomé and Príncipe": "st", "Réunion": "re", "Curaçao": "cw", "Russia": "ru", "Syria": "sy", "Hong Kong": "hk", "Tahiti": "pf"}
W, H = 480, 360


def slug(name: str) -> str:
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower()).strip("-")


def initials(name: str) -> Image.Image:
    img = Image.new("RGB", (W, H), "#5C6B64")
    letters = "".join(w[0] for w in name.split() if w[0].isupper())[:3] if " " in name else name[:3].upper()
    font = ImageFont.load_default(170)
    ImageDraw.Draw(img).text((W / 2, H / 2), letters, "#F2F5F3", font=font, anchor="mm")
    return img


def wave(flat: Image.Image) -> Image.Image:
    """Bend the flag in depth, look at it slightly from the side, and light the folds."""
    src = np.asarray(flat.convert("RGB"), float)
    out_w, out_h, pad = 420, 340, 34
    x = (np.arange(out_w) + 0.5) / out_w
    free = x ** 0.8                                                    # the cloth is held at the pole
    phase = 2 * np.pi * (1.35 * x - 0.1)
    depth, slope = free * np.sin(phase), np.gradient(free * np.sin(phase), x)
    lift = 15 * free * np.sin(phase + 0.7) + 7 * x
    size = (out_h - 2 * pad) * (1 + 0.06 * depth)
    y = np.arange(out_h)[:, None]
    v = (y - out_h / 2 - lift) / size + 0.5
    step = np.sqrt(1 + (0.22 * slope) ** 2)
    u = np.cumsum(step) / step.sum()
    skew = 0.012 * np.sin(phase)[None, :] * (v - 0.5)
    px = np.clip((u[None, :] + skew) * W - 0.5, 0, W - 1.001)
    py = np.clip(v * H - 0.5, 0, H - 1.001)
    x0, y0 = px.astype(int), py.astype(int)
    fx, fy = (px - x0)[..., None], (py - y0)[..., None]
    color = (src[y0, x0] * (1 - fx) + src[y0, x0 + 1] * fx) * (1 - fy) + (src[y0 + 1, x0] * (1 - fx) + src[y0 + 1, x0 + 1] * fx) * fy
    tilt = -slope / 7 + 0.05 * np.sin(phase * 2 + 1.5)
    light = np.clip(0.93 + 0.30 * tilt, 0.55, 1.12)[None, :, None]
    shine = 255 * 0.20 * np.clip(tilt - 0.35, 0, 1)[None, :, None] ** 1.5
    color = np.clip(color * light + shine, 0, 255)
    edge = np.clip(np.minimum(v, 1 - v) * size + 0.5, 0, 1) * np.clip(np.minimum(np.arange(out_w), out_w - 1 - np.arange(out_w)) + 0.5, 0, 1)
    img = Image.fromarray(np.dstack([color, edge * 255]).astype("uint8"), "RGBA")
    return img.resize((out_w * 2 // 3, out_h * 2 // 3), Image.LANCZOS)


def main(package: Path) -> None:
    codes = {c["name"]: c["code"] for c in json.loads((package / "country.json").read_text(encoding="utf-8"))}
    codes.update(SAME)
    con = sqlite3.connect(ROOT / "data/football.db")
    index, plain = {}, []
    for name, former in con.execute("SELECT name, former FROM teams"):
        code = None if former or name == "Chinese Taipei" else codes.get(name) or codes.get(name.replace("Saint", "St."))
        if code:
            png = resvg_py.svg_to_bytes(svg_path=str(package / f"flags/4x3/{code}.svg"), width=W, height=H)
            flat = Image.new("RGB", (W, H), "white")
            drawn = Image.open(io.BytesIO(bytes(png))).convert("RGBA").resize((W, H))
            flat.paste(drawn, mask=drawn)
        else:
            flat = initials(name)
            plain.append(name)
        index[name] = slug(name)
        flat.resize((256, 192), Image.LANCZOS).save(OUT / f"{slug(name)}-flat.webp", quality=88)
        wave(flat).save(OUT / f"{slug(name)}.webp", quality=86)
    (OUT / "index.json").write_text(json.dumps(index, indent=0, ensure_ascii=False), encoding="utf-8")
    print(f"{len(index)} teams; initials used for: {', '.join(plain)}")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
