"""Line drawing of Asakusa (pagoda, Kaminarimon gate, Skytree), made of simple shapes."""

from base64 import b64encode

GROUND = 400


def _line(*points: tuple[float, float]) -> str:
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points)


def _roof(x: float, y: float, width: float, top: float, height: float) -> str:
    """Japanese roof: curved sides and raised corners. (x, y) = middle of the lower edge."""
    half, narrow = width / 2, top / 2
    return (
        f"M{x - half:.1f} {y - 5:.1f}Q{x - narrow - 6:.1f} {y - 4:.1f} {x - narrow:.1f} {y - height:.1f}"
        f"H{x + narrow:.1f}Q{x + narrow + 6:.1f} {y - 4:.1f} {x + half:.1f} {y - 5:.1f}"
        f"Q{x + half * 0.6:.1f} {y + 3:.1f} {x:.1f} {y + 3:.1f}Q{x - half * 0.6:.1f} {y + 3:.1f} {x - half:.1f} {y - 5:.1f}Z"
    )


def _draw_pagoda(x: float) -> list[str]:
    paths, base = [_line((x - 62, GROUND), (x - 62, GROUND - 12), (x + 62, GROUND - 12), (x + 62, GROUND))], GROUND - 12
    for floor in range(5):
        body, roof, wall = 74 - 8 * floor, 138 - 13 * floor, 30 - 2 * floor
        paths.append(_line((x - body / 2, base), (x - body / 2, base - wall), (x + body / 2, base - wall), (x + body / 2, base)))
        paths += [_line((x + body * k, base), (x + body * k, base - wall)) for k in (-1 / 6, 1 / 6)]
        paths.append(_line((x - body / 2 - 5, base - 7), (x + body / 2 + 5, base - 7)))
        paths.append(_roof(x, base - wall, roof, body - 4, 21))
        base -= wall + 21
    paths.append(_line((x, base), (x, base - 66)))
    paths += [_line((x - 7 + k * 0.6, base - 12 - 6 * k), (x + 7 - k * 0.6, base - 12 - 6 * k)) for k in range(8)]
    return paths


def _draw_tower(x: float) -> list[str]:
    """Skytree: a narrow lattice, two round decks and an aerial."""
    top, deck, foot, neck = 62, 150, 30, 9
    paths = [_line((x - foot, GROUND), (x - neck, deck)), _line((x + foot, GROUND), (x + neck, deck))]
    steps = 11
    for k in range(steps):
        low, high = (foot + (neck - foot) * i / steps for i in (k, k + 1))
        y, up = (GROUND + (deck - GROUND) * i / steps for i in (k, k + 1))
        paths += [_line((x - low, y), (x + high, up)), _line((x + low, y), (x - high, up)), _line((x - high, up), (x + high, up))]
    paths.append(_line((x - 10, deck), (x - 19, deck - 17), (x + 19, deck - 17), (x + 10, deck), (x - 10, deck)))
    paths.append(_line((x - 7, deck - 17), (x - 7, deck - 44), (x + 7, deck - 44), (x + 7, deck - 17)))
    paths.append(_line((x - 7, deck - 44), (x - 13, deck - 55), (x + 13, deck - 55), (x + 7, deck - 44)))
    paths.append(_line((x - 4, deck - 55), (x - 2, top - 34), (x + 2, top - 34), (x + 4, deck - 55)))
    paths.append(_line((x, top - 34), (x, top - 52)))
    return paths


def _draw_gate(x: float) -> list[str]:
    """Kaminarimon: a wide roof, four posts and the big lantern."""
    y = GROUND - 92
    paths = [_roof(x, y, 196, 108, 42), _line((x - 60, y - 48), (x + 60, y - 48)), _line((x - 72, y + 3), (x - 72, y + 18), (x + 72, y + 18), (x + 72, y + 3))]
    for side in (-1, 1):
        for post in (70, 38):
            paths.append(_line((x + side * post - 4, GROUND), (x + side * post - 4, y + 18)))
            paths.append(_line((x + side * post + 4, GROUND), (x + side * post + 4, y + 18)))
    paths.append(f"M{x - 17} {y + 26}H{x + 17}C{x + 29} {y + 38} {x + 29} {y + 58} {x + 17} {y + 70}H{x - 17}C{x - 29} {y + 58} {x - 29} {y + 38} {x - 17} {y + 26}Z")
    paths += [f"M{x - 24} {y + k}H{x + 24}" for k in (36, 60)]
    paths.append(_line((x, y + 18), (x, y + 26)))
    return paths


def draw_asakusa() -> str:
    """Address of the drawing, to use as a background image (Streamlit removes SVG tags from HTML)."""
    paths = [*_draw_tower(470), *_draw_gate(330), *_draw_pagoda(120), f"M0 {GROUND}H620"]
    image = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 620 {GROUND + 2}" fill="none" stroke="#fff" stroke-width="1.6" '
        f'stroke-linejoin="round" stroke-linecap="round"><path d="{"".join(paths)}"/></svg>'
    )
    return "data:image/svg+xml;base64," + b64encode(image.encode()).decode()
