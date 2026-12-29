"""Generate the tiny *demo catalog* the frontend shows when no backend is connected.

    python -m scripts.make_demo_data

Writes frontend/public/demo/catalog.json plus one illustrative SVG per item.
These are drawings, not real products, and the 2D layout is a hand-made cluster
layout (NOT a UMAP of CLIP embeddings). The UI labels this mode clearly.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "demo"

CATEGORIES = ["sofa", "chair", "table", "lamp", "bed", "bookshelf", "rug", "mirror"]
COLORS = {
    "grey": "#9AA3AD",
    "beige": "#D8C3A0",
    "brown": "#8A5A3B",
    "blue": "#4A90E2",
    "navy": "#1F3A6E",
    "green": "#4F9D7A",
    "black": "#2A2D34",
    "white": "#F3F4F6",
}
STYLES = {
    "modern": {"leg": "#2B2F3A", "width": 4, "offset": (0.12, 0.00)},
    "rustic": {"leg": "#8B5A2B", "width": 9, "offset": (-0.06, 0.10)},
    "scandinavian": {"leg": "#D9B88F", "width": 6, "offset": (-0.06, -0.10)},
}
NAMES = ["Aria", "Bryn", "Cedar", "Dune", "Elm", "Finn", "Gale", "Haven", "Iris", "Juno",
         "Kai", "Lark", "Moss", "Nova", "Orla", "Pine", "Quill", "Reed", "Sage", "Tide"]
ITEMS_PER_CATEGORY = 18


def shade(hex_color: str, factor: float) -> str:
    hex_color = hex_color.lstrip("#")
    channels = [int(hex_color[i : i + 2], 16) for i in (0, 2, 4)]
    if factor <= 1:
        out = [c * factor for c in channels]
    else:  # blend toward white
        out = [c + (255 - c) * (factor - 1) for c in channels]
    return "#" + "".join(f"{max(0, min(255, int(round(v)))):02x}" for v in out)


def rect(x, y, w, h, fill, rx=0, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" {extra}/>'


def draw(category: str, color: str, style: str) -> str:
    c = COLORS[color]
    dark, light = shade(c, 0.78), shade(c, 1.18)
    leg, lw = STYLES[style]["leg"], STYLES[style]["width"]
    stroke = 'stroke="#0B1F4B" stroke-opacity=".18" stroke-width="1.5"' if color == "white" else ""
    p: list[str] = []

    if category == "sofa":
        p += [rect(42, 78, 156, 62, dark, 16, stroke), rect(34, 118, 172, 48, c, 14, stroke),
              rect(22, 102, 30, 66, shade(c, 0.92), 14, stroke), rect(188, 102, 30, 66, shade(c, 0.92), 14, stroke),
              '<line x1="120" y1="124" x2="120" y2="160" stroke="#0B1F4B" stroke-opacity=".18" stroke-width="2"/>',
              rect(44, 166, lw, 20, leg, 2), rect(196 - lw, 166, lw, 20, leg, 2)]
    elif category == "chair":
        p += [rect(88, 148, lw, 40, shade(leg, 0.85), 2), rect(152 - lw, 148, lw, 40, shade(leg, 0.85), 2),
              rect(78, 48, 84, 76, dark, 12, stroke), rect(70, 116, 100, 26, c, 10, stroke),
              rect(76, 142, lw, 46, leg, 2), rect(164 - lw, 142, lw, 46, leg, 2)]
    elif category == "table":
        p += [rect(48, 112, 144, 8, dark, 3), rect(52, 120, lw + 2, 68, leg, 2),
              rect(188 - lw - 2, 120, lw + 2, 68, leg, 2), rect(36, 96, 168, 16, c, 6, stroke)]
    elif category == "lamp":
        p += [f'<ellipse cx="120" cy="186" rx="34" ry="7" fill="{leg}"/>', rect(117, 96, 6, 90, leg, 2),
              f'<polygon points="88,52 152,52 172,100 68,100" fill="{c}" {stroke}/>',
              f'<polygon points="88,52 120,52 120,100 68,100" fill="{light}" opacity=".55"/>',
              '<circle cx="120" cy="104" r="6" fill="#FFF6C8"/>']
    elif category == "bed":
        p += [rect(34, 62, 172, 70, dark, 10, stroke), rect(28, 120, 184, 46, c, 10, stroke),
              rect(48, 104, 56, 24, "#F8FAFF", 12, 'stroke="#0B1F4B" stroke-opacity=".15"'),
              rect(136, 104, 56, 24, "#F8FAFF", 12, 'stroke="#0B1F4B" stroke-opacity=".15"'),
              rect(28, 140, 184, 26, shade(c, 1.12), 8), rect(36, 166, lw, 20, leg, 2), rect(204 - lw, 166, lw, 20, leg, 2)]
    elif category == "bookshelf":
        book_colors = ["#1D4ED8", "#93C5FD", "#0B1F4B", "#60A5FA", "#BFDBFE"]
        p += [rect(68, 38, 104, 152, c, 5, stroke), rect(76, 46, 88, 136, shade(c, 0.7), 2)]
        for row, y in enumerate((46, 84, 122)):
            x = 80
            for n in range(6):
                h = 22 + ((row * 7 + n * 5) % 12)
                w = 9 + (n % 3) * 2
                p.append(rect(x, y + 34 - h, w, h, book_colors[(row + n) % len(book_colors)], 1))
                x += w + 3
            p.append(rect(76, y + 34, 88, 5, c))
        p.append(rect(64, 34, 112, 6, leg, 2))
    elif category == "rug":
        dash = {"modern": "", "rustic": 'stroke-dasharray="7 5"', "scandinavian": 'stroke-dasharray="1 7" stroke-linecap="round"'}[style]
        p += [rect(26, 128, 188, 64, c, 32, stroke),
              f'<rect x="40" y="138" width="160" height="44" rx="22" fill="none" stroke="{light}" stroke-width="3" {dash}/>',
              f'<ellipse cx="120" cy="160" rx="36" ry="12" fill="{dark}" opacity=".5"/>']
    elif category == "mirror":
        p += [f'<ellipse cx="120" cy="108" rx="54" ry="76" fill="{c}" {stroke}/>',
              '<ellipse cx="120" cy="108" rx="46" ry="68" fill="url(#glass)"/>',
              '<path d="M92 70 Q100 52 116 46" stroke="#fff" stroke-opacity=".7" stroke-width="5" fill="none" stroke-linecap="round"/>',
              rect(100, 182, 40, 6, leg, 3)]

    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F2F8FF"/>'
        '<stop offset="1" stop-color="#D9EAFF"/></linearGradient>'
        '<linearGradient id="glass" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#EAF4FF"/>'
        '<stop offset="1" stop-color="#9CCBFF"/></linearGradient></defs>'
        '<rect width="240" height="240" fill="url(#bg)"/>'
        '<ellipse cx="120" cy="194" rx="82" ry="7" fill="#0B1F4B" opacity=".09"/>'
        + "".join(p)
        + "</svg>"
    )


def main() -> None:
    rng = random.Random(7)
    img_dir = OUT_DIR / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    for old in img_dir.glob("*.svg"):
        old.unlink()

    combos = [(color, style) for color in COLORS for style in STYLES]
    items = []
    for ci, category in enumerate(CATEGORIES):
        angle = 2 * math.pi * ci / len(CATEGORIES)
        cx, cy = 0.62 * math.cos(angle), 0.62 * math.sin(angle)
        for n, (color, style) in enumerate(rng.sample(combos, ITEMS_PER_CATEGORY), start=1):
            item_id = f"{category}-{n:03d}"
            color_idx = list(COLORS).index(color)
            ox, oy = STYLES[style]["offset"]
            x = cx + ox + 0.05 * math.cos(color_idx) + rng.gauss(0, 0.05)
            y = cy + oy + 0.05 * math.sin(color_idx) + rng.gauss(0, 0.05)
            (img_dir / f"{item_id}.svg").write_text(draw(category, color, style), encoding="utf-8")
            items.append(
                {
                    "id": item_id,
                    "title": f"{rng.choice(NAMES)} {style.title()} {color.title()} {category.title()}",
                    "category": category,
                    "color": color,
                    "color_hex": COLORS[color],
                    "style": style,
                    "image": f"/demo/img/{item_id}.svg",
                    "x": x,
                    "y": y,
                }
            )

    xs, ys = [i["x"] for i in items], [i["y"] for i in items]
    for item in items:
        item["x"] = round(0.05 + 0.9 * (item["x"] - min(xs)) / (max(xs) - min(xs)), 4)
        item["y"] = round(0.05 + 0.9 * (item["y"] - min(ys)) / (max(ys) - min(ys)), 4)

    (OUT_DIR / "catalog.json").write_text(
        json.dumps({"demo": True, "items": items, "categories": CATEGORIES}, indent=1), encoding="utf-8"
    )
    print(f"Wrote {len(items)} demo items to {OUT_DIR}")


if __name__ == "__main__":
    main()
