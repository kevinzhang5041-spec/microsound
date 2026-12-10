"""The title card before the film and the end card after it: your words in a corner of the frame, over the
background video (or black).

Two cards, set up the same way: `title:` comes first, for `title.seconds`, in silence, and then the film and the
music start exactly as they would without it; `end_card:` comes after the film's last frame, for
`end_card.seconds`, in silence. The background video plays under the title card from `background.start` and
carries straight on into the film; under the end card it carries on from where the film left it, so there's
no jump either way. The text is plain, in the same monospace font as the characters, steady (no gate weave or
grain on it). Nothing changes until a card's `text` has words in it.

A full render always has both. A preview shows the title card only when it starts at 0 s, and the end card
only when it runs to the end of the track.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import ascii_film as af

CORNERS = ("top-right", "top-left", "bottom-right", "bottom-left", "centre")
CARDS = ("title", "end_card")                       # config keys: before the film, after it


def lines(cfg: dict, key: str = "title") -> list[str]:
    """The text, line by line (trailing spaces dropped so right-aligned lines meet the margin)."""
    text = str(cfg[key].get("text") or "").replace("\r\n", "\n").replace("\\n", "\n")
    out = [ln.rstrip() for ln in text.split("\n")]
    while out and not out[-1]:
        out.pop()
    while out and not out[0]:
        out.pop(0)
    return out


def frames(cfg: dict, key: str = "title") -> int:
    """How many frames the card lasts (0: no card)."""
    t = cfg[key]
    if not t["enabled"] or not lines(cfg, key):
        return 0
    return max(1, int(round(float(t["seconds"]) * cfg["video"]["fps"])))


def layer(cfg: dict, W: int, H: int, font_path: str, key: str = "title") -> tuple[np.ndarray, np.ndarray]:
    """The text for a W x H frame: (colour (3,), coverage (H, W, 1) float32 0-1)."""
    t = cfg[key]
    size = max(6, int(round(float(t["size"]) * H)))
    margin = int(round(float(t["margin"]) * H))
    font = ImageFont.truetype(font_path, size)
    text = "\n".join(lines(cfg, key))
    corner = t["corner"]
    align = "right" if corner.endswith("right") else ("center" if corner == "centre" else "left")
    spacing = int(round(size * 0.45))
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    x0, y0, x1, y1 = d.multiline_textbbox((0, 0), text, font=font, spacing=spacing, align=align)
    bw, bh = x1 - x0, y1 - y0
    x = {"left": margin, "right": W - margin - bw, "center": (W - bw) // 2}[align] - x0
    y = (H - margin - bh if corner.startswith("bottom") else (H - bh) // 2 if corner == "centre" else margin) - y0
    d.multiline_text((x, y), text, font=font, fill=255, spacing=spacing, align=align)
    color = af.parse_color(t["color"] or cfg["ascii"]["tint"])
    return np.asarray(color, np.float32), (np.asarray(mask, np.float32) * (1 / 255))[..., None]


def rows(cfg: dict, bg: dict | None, T: int, band: int, key: str = "title") -> list[dict]:
    """The card's frames for the renderer: the background video (or black), steady. The title card plays it from
    its start; the end card from where the film left it (background.assign notes that as bg['clock_end'])."""
    b = cfg["background"]
    level = float(np.clip(b["level"], 0, 1))
    loop = bg["frames"] - bg["start"] if bg else 0
    first = (bg.get("clock_end", 0) if key == "end_card" else 0) if bg else 0
    grain = float(cfg["treatments"]["grain"]["intensity"]) if cfg["treatments"]["grain"]["enabled"] else 0.0
    kind = "title" if key == "title" else "end"
    return [dict(title=True, card=key, kind=kind, frame=i, image=None, band=band, grain=grain, jx=0.0, jy=0.0,
                 bg=bg["start"] + (first + i) % loop if bg else -1, bg_gain=level if bg else 0.0) for i in range(T)]
