import textwrap
from pathlib import Path
from typing import Tuple
from PIL import Image, ImageDraw, ImageFont

WIDTH = 1080
HEIGHT = 1920


def _hex_to_rgb(hex_color: str, fallback: Tuple[int, int, int] = (245, 158, 11)) -> Tuple[int, int, int]:
    c = (hex_color or "").lstrip("#")
    if len(c) != 6:
        return fallback
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        return fallback


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def generate_documentary_card(
    output_path: Path,
    scene_number: int,
    total_scenes: int,
    channel_name: str,
    accent_hex: str,
    label: str,
    headline: str,
    subtext: str,
    stat_badge: str | None = None,
    editing_style: str = "cinematic_documentary",
) -> Path:
    """
    Create a crisp 1080x1920 documentary editorial visual card using Pillow.
    Used when licensed stock footage is not yet attached to a scene.
    """
    accent = _hex_to_rgb(accent_hex)
    # Distinct subtle dark palette per scene for visual pacing
    palettes = [
        ((12, 14, 20), (24, 29, 41)),
        ((18, 15, 13), (36, 26, 18)),
        ((11, 18, 22), (18, 34, 42)),
        ((16, 16, 22), (31, 31, 44)),
        ((13, 17, 15), (22, 34, 28)),
    ]
    top_col, bot_col = palettes[(scene_number - 1) % len(palettes)]

    img = Image.new("RGB", (WIDTH, HEIGHT), top_col)
    draw = ImageDraw.Draw(img)

    # Smooth vertical gradient background
    for y in range(HEIGHT):
        t = y / HEIGHT
        r = int(top_col[0] + (bot_col[0] - top_col[0]) * t)
        g = int(top_col[1] + (bot_col[1] - top_col[1]) * t)
        b = int(top_col[2] + (bot_col[2] - top_col[2]) * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b))

    # Subtle architectural documentary grid lines
    grid_col = (255, 255, 255, 10)
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for x in range(120, WIDTH, 160):
        odraw.line([(x, 0), (x, HEIGHT)], fill=grid_col, width=1)
    for y in range(160, HEIGHT, 160):
        odraw.line([(0, y), (WIDTH, y)], fill=grid_col, width=1)

    # Soft radial accent glow behind headline
    cx, cy = WIDTH // 2, 740
    for rad in range(440, 40, -35):
        alpha = int(18 * (1 - rad / 440))
        odraw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(accent[0], accent[1], accent[2], alpha))

    # Corner documentary viewfinder marks
    mark_col = (accent[0], accent[1], accent[2], 140)
    m = 56
    l = 42
    for (x, y, dx, dy) in [
        (m, m, 1, 1),
        (WIDTH - m, m, -1, 1),
        (m, HEIGHT - m, 1, -1),
        (WIDTH - m, HEIGHT - m, -1, -1),
    ]:
        odraw.line([(x, y), (x + dx * l, y)], fill=mark_col, width=3)
        odraw.line([(x, y), (x, y + dy * l)], fill=mark_col, width=3)

    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)

    # Top editorial masthead
    f_mono = _load_font(26, bold=True)
    f_label = _load_font(30, bold=True)
    f_stat = _load_font(128, bold=True)
    f_head = _load_font(68, bold=True)
    f_body = _load_font(40, bold=False)
    f_small = _load_font(24, bold=False)

    draw.rectangle([90, 128, 102, 178], fill=accent)
    draw.text((120, 128), channel_name.upper(), font=f_mono, fill=(235, 235, 240))
    draw.text((120, 160), f"SCENE {scene_number:02d} / {total_scenes:02d}  •  {label.upper()}", font=f_small, fill=(160, 168, 184))

    # Progress bar along top safe edge
    bar_w = WIDTH - 180
    fill_w = int(bar_w * (scene_number / max(1, total_scenes)))
    draw.rounded_rectangle([90, 212, 90 + bar_w, 220], radius=4, fill=(45, 50, 62))
    draw.rounded_rectangle([90, 212, 90 + fill_w, 220], radius=4, fill=accent)

    y_cursor = 520

    # Optional bold stat/year callout
    if stat_badge:
        draw.text((90, y_cursor - 130), str(stat_badge), font=f_stat, fill=accent)
        y_cursor += 35

    # Horizontal divider accent
    draw.rectangle([90, y_cursor, 210, y_cursor + 8], fill=accent)
    y_cursor += 46

    # Headline (wrapped nicely)
    head_lines = textwrap.wrap(headline.upper(), width=18)[:4]
    for line in head_lines:
        draw.text((90, y_cursor), line, font=f_head, fill=(250, 250, 252))
        y_cursor += 82

    y_cursor += 28

    # Supporting editorial subtext
    body_lines = textwrap.wrap(subtext, width=34)[:5]
    for line in body_lines:
        draw.text((90, y_cursor), line, font=f_body, fill=(195, 202, 214))
        y_cursor += 54

    # Footer licence / graphic tag (leaves clear room above Shorts caption safe zone)
    draw.line([(90, 1410), (WIDTH - 90, 1410)], fill=(45, 50, 64), width=2)
    draw.text(
        (90, 1430),
        f"STYLE: {editing_style.replace('_', ' ').upper()}  •  ORIGINAL EDITORIAL GRAPHIC",
        font=f_small,
        fill=(120, 128, 145),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, quality=95)
    return output_path
