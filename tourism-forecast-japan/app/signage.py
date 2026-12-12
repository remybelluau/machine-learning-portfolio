"""Look of the app: colours, map and tables drawn in HTML."""

from html import escape

import pandas as pd

from drawing import draw_asakusa

# Position of each prefecture on the simplified map: column, row.
TILES = {
    "Hokkaido": (12, 0), "Aomori": (12, 2), "Akita": (11, 3), "Iwate": (12, 3), "Yamagata": (11, 4),
    "Miyagi": (12, 4), "Niigata": (11, 5), "Fukushima": (12, 5), "Fukui": (7, 6), "Ishikawa": (8, 6),
    "Toyama": (9, 6), "Nagano": (10, 6), "Gunma": (11, 6), "Tochigi": (12, 6), "Ibaraki": (13, 6),
    "Shimane": (4, 7), "Tottori": (5, 7), "Hyogo": (6, 7), "Kyoto": (7, 7), "Shiga": (8, 7), "Gifu": (9, 7),
    "Yamanashi": (10, 7), "Saitama": (11, 7), "Tokyo": (12, 7), "Chiba": (13, 7), "Yamaguchi": (3, 8),
    "Hiroshima": (4, 8), "Okayama": (5, 8), "Osaka": (7, 8), "Nara": (8, 8), "Aichi": (9, 8), "Shizuoka": (10, 8),
    "Kanagawa": (11, 8), "Wakayama": (7, 9), "Mie": (8, 9), "Nagasaki": (0, 9), "Saga": (1, 9), "Fukuoka": (2, 9),
    "Oita": (3, 9), "Kumamoto": (2, 10), "Miyazaki": (3, 10), "Kagoshima": (2, 11), "Ehime": (5, 10),
    "Kagawa": (6, 10), "Kochi": (5, 11), "Tokushima": (6, 11), "Okinawa": (0, 12),
}
# Classes of the map: lowest share (%), strength of the colour, label.
CLASSES = [(10, 100, "10% or more"), (3, 62, "3 to 10%"), (1, 36, "1 to 3%"), (0, 14, "less than 1%")]

CSS = """
/* Large areas of one deep colour, large figures, round buttons. --deep, --line and --pale change with the visitors. */
:root{--deep:#143466;--line:#1f4e9e;--pale:#dfe9f7;--grey:#f1f3f5;--round:28px}
.stApp{background:#fff}
.block-container{max-width:1160px;padding-top:3.75rem;padding-bottom:3rem}
.stApp .block-container>div>[data-testid="stVerticalBlock"],.stApp .block-container>[data-testid="stVerticalBlock"]{gap:28px}
h3{font-weight:700!important;font-size:clamp(26px,3vw,36px)!important;line-height:1.15!important;letter-spacing:-.01em;
 color:var(--deep)!important;padding:0 0 6px!important}

/* A page to read, not to write: no text cursor, except where text can be typed. */
.stApp,.stApp input,[data-testid="stDialog"]{cursor:default;caret-color:transparent}
.stApp a,.stApp button,.stApp [data-testid="stSelectbox"] input,[role="option"],.stApp summary *{cursor:pointer}
.stApp .draglayer,.stApp .draglayer *{cursor:default!important}
.st-key-board_year .draglayer .nsewdrag{cursor:pointer!important}
.map,.stApp button,.stApp label,.stApp [data-testid="stSelectbox"]{user-select:none}

/* Menu and top of the page: one block of colour, from edge to edge. */
[data-testid="stHeader"]{background:var(--deep)}
[data-testid="stHeader"] *{color:#fff!important}
[data-testid="stTopNavLink"]{border-radius:100px!important;padding:6px 16px!important;background:rgba(255,255,255,.12)!important}
[data-testid="stTopNavLink"]:hover{background:rgba(255,255,255,.24)!important}
[data-testid="stTopNavLink"][aria-current="page"]{background:#fff!important}
[data-testid="stTopNavLink"][aria-current="page"] *{color:var(--deep)!important}
.st-key-hero{background:var(--deep);box-shadow:0 0 0 100vmax var(--deep);clip-path:inset(0 -100vmax);color:#fff;
 padding:36px 0 0}
.st-key-hero h1{font-weight:700!important;font-size:clamp(34px,4.4vw,54px)!important;line-height:1.08!important;color:#fff!important;
 letter-spacing:-.02em;padding:0 0 40px!important}
.st-key-hero h1.brand{font-size:21px!important;letter-spacing:0;margin:0;padding:0!important}
.st-key-hero label p{color:rgba(255,255,255,.75)!important}
.st-key-hero [role="group"]{background:#fff!important;border:0!important;border-radius:100px!important;padding-left:8px}
.scene{display:grid;grid-template-columns:1.25fr 1fr;gap:32px;align-items:end;margin-top:34px}
.scene .words{padding-bottom:56px}
.scene h2{font-size:clamp(34px,4.7vw,60px);font-weight:700;line-height:1.08;letter-spacing:-.02em;margin:0 0 20px;padding:0;color:#fff;
 text-wrap:balance}
.scene p{margin:0;font-size:17px;line-height:1.55;color:rgba(255,255,255,.82);max-width:52ch}
.drawing{aspect-ratio:620/402;background:url(DRAWING) center bottom/contain no-repeat}

/* Round buttons */
.stApp [role="radiogroup"]{gap:8px!important}
.stApp [role="radiogroup"] button[role="radio"]{border-radius:100px!important;border:0!important;margin:0!important;padding:9px 18px!important;
 min-height:0;background:var(--pale)!important;color:var(--deep)!important}
.stApp [role="radiogroup"] button[role="radio"] *{color:inherit!important;font-weight:500}
.stApp [role="radiogroup"] button[aria-checked="true"]{background:var(--deep)!important;color:#fff!important}
.st-key-hero [role="radiogroup"] button[role="radio"]{background:rgba(255,255,255,.14)!important;color:#fff!important}
.st-key-hero [role="radiogroup"] button[aria-checked="false"]:hover{background:rgba(255,255,255,.28)!important}
.st-key-hero [role="radiogroup"] button[aria-checked="true"]{background:#fff!important;color:var(--deep)!important}

/* Key figure of the business */
.key-figure{display:grid;grid-template-columns:1fr auto;gap:24px 56px;align-items:center;background:var(--pale);color:var(--deep);
 border-radius:var(--round);padding:36px 44px}
.key-figure .who{display:flex;align-items:center;gap:16px;font-size:26px;font-weight:700;margin:0 0 12px}
.key-figure .who i{flex:none;width:56px;height:56px;border-radius:50%;background:var(--deep);color:#fff;display:grid;place-content:center;
 font:400 30px/1 "Material Symbols Rounded";font-feature-settings:"liga"}
.key-figure p{margin:0;font-size:17px;line-height:1.55;max-width:50ch}
.key-figure .figure{font-size:clamp(54px,8.6vw,108px);font-weight:700;line-height:1;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.new{animation:arrive .6s cubic-bezier(.2,.8,.2,1) both}
@keyframes arrive{from{opacity:0;transform:translateY(22px)}}
@media(prefers-reduced-motion:reduce){.new{animation:none}}

/* Sections: each one has its own look */
[class*="st-key-board"]{padding:28px 0}
.st-key-board_plan,.st-key-board_check,.st-key-board_limits{background:var(--grey);border-radius:var(--round);padding:44px}
.st-key-board_wishes,.st-key-board_method{background:var(--pale);border-radius:var(--round);padding:44px}
.st-key-board_spend{background:var(--deep);border-radius:var(--round);padding:44px;color:#fff;--ink:#fff;--soft:rgba(255,255,255,.78);
 --track:rgba(255,255,255,.14);--bar:rgba(255,255,255,.42);--mine:#fff;--mark:#ffd9e4}
.st-key-board_spend h3{color:#fff!important}
.st-key-board_plan{display:grid!important;grid-template-columns:minmax(220px,1fr) 2fr;gap:24px 48px}
.st-key-board_plan>div{width:auto!important;min-width:0}
.lead{color:var(--soft,#4f5d6a);margin:0 0 18px;max-width:80ch;line-height:1.55}
[data-testid="stCaptionContainer"]{color:#4f5d6a!important;opacity:1!important}

.map{display:grid;grid-template-columns:repeat(14,1fr);gap:4px}
.map button{aspect-ratio:1;border-radius:9px;display:grid;place-content:center;font-family:inherit;font-weight:700;font-size:16px;line-height:1;
 color:#17212b;border:0;padding:0;margin:0;position:relative;transition:transform .12s ease-out}
.map button.strong{color:#fff}
.map button:hover,.map button:focus-visible{transform:scale(1.28);z-index:5;outline:3px solid var(--deep)}
.map button::after{content:attr(data-tip);position:absolute;bottom:calc(100% + 7px);left:50%;translate:-50% 0;
 background:var(--deep);color:#fff;font-size:12px;font-weight:700;line-height:1.3;white-space:nowrap;padding:6px 12px;
 border-radius:100px;opacity:0;pointer-events:none}
.map button.left::after{left:0;translate:0 0}.map button.right::after{left:auto;right:0;translate:0 0}
.map button:hover::after,.map button:focus-visible::after{opacity:1}
.map:has(button:hover) button:focus-visible:not(:hover){transform:none;z-index:0}
.map:has(button:hover) button:focus-visible:not(:hover)::after{opacity:0}
@media(prefers-reduced-motion:reduce){.map button{transition:none}}
.key{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:18px;font-size:14px;color:#4f5d6a}
.key span{display:flex;gap:6px;align-items:center}.key i{width:16px;height:16px;border-radius:5px}

.zoom{display:flex;align-items:center;gap:20px;margin-bottom:18px}
.zoom i{flex:none;width:80px;height:80px;border-radius:20px;display:grid;place-content:center;font-style:normal;font-weight:700;font-size:32px;line-height:1}
.zoom i.strong{color:#fff}
.zoom p{margin:0;font-size:16px;color:#4f5d6a;line-height:1.4}
.zoom p b{display:block;font-size:44px;font-weight:700;line-height:1.1;color:var(--deep);font-variant-numeric:tabular-nums}
.facts{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
.facts td{border:0;border-top:1px solid #d5dce1;padding:10px 0;color:#4f5d6a;line-height:1.35}
.facts td+td{text-align:right;font-weight:700;color:#17212b;padding-left:16px}

.grid{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
.grid th{font-size:14px;font-weight:500;color:#4f5d6a;text-align:right;padding:0 0 8px;border:0;
 border-bottom:2px solid var(--deep);vertical-align:bottom;line-height:1.3}
.grid td{padding:10px 0;border:0;border-bottom:1px solid #d5dce1;text-align:right}
.grid th:first-child,.grid td:first-child{text-align:left}.grid td:first-child{font-weight:700}
.grid .n{display:inline-block;width:1.6em;font-weight:700;color:var(--line)}
.grid.heat td{border:0;padding:3px 0 3px 4px}.grid.heat td:not(:first-child){width:19%}
.grid.heat td div{padding:8px 14px;border-radius:9px;font-weight:700}

.bars{display:grid;gap:16px}
.bars .row{display:grid;grid-template-columns:minmax(150px,24%) 1fr 104px;gap:16px;align-items:center}
.bars .v{text-align:right;font-weight:700}
.bars .track{height:22px;position:relative;background:var(--track,#fff);border-radius:100px}
.bars .f{position:absolute;inset:0 auto 0 0;border-radius:100px;background:var(--bar,color-mix(in srgb,var(--line) 38%,#fff))}
.bars .mine .f{background:var(--mine,var(--line))}
.bars .a{position:absolute;top:-5px;bottom:-5px;width:4px;border-radius:4px;background:var(--mark,#17212b)}
.big{font-size:clamp(44px,6vw,76px);font-weight:700;line-height:1;margin:0 0 14px;letter-spacing:-.03em;color:var(--ink,var(--deep))}

.advice{margin:0!important;padding:0!important;display:grid;grid-template-columns:170px 1fr}
.advice dt,.advice dd{margin:0!important;padding:16px 0;border-top:1px solid #cfd6db;font-size:17px;line-height:1.5}
.advice dt:first-of-type,.advice dd:first-of-type{border:0;padding-top:4px}
.advice dt{font-weight:700;color:var(--line)}.advice dd{max-width:60ch}
@media(max-width:760px){
 :root{--round:22px}
 .st-key-board_plan,.st-key-board_check,.st-key-board_limits,.st-key-board_wishes,.st-key-board_method,.st-key-board_spend{padding:28px 20px}
 .st-key-board_plan{grid-template-columns:1fr}
 .scene{grid-template-columns:1fr;gap:8px}.scene .words{padding-bottom:12px}
 .key-figure{grid-template-columns:1fr;padding:28px 22px}
 .map{gap:2px}.map button{font-size:13px;border-radius:6px}
 .bars .row{grid-template-columns:1fr auto;gap:6px 12px}.bars .track{grid-column:1/-1;grid-row:2}
 .advice{grid-template-columns:1fr}.advice dd{border:0;padding-top:0}.advice dt{padding-bottom:2px}
 .grid.heat td div{padding:7px 4px;text-align:center}.grid.heat th:not(:first-child){text-align:center}
}
"""

CSS = CSS.replace("DRAWING", draw_asakusa())

# Colours of the top of the page and of the panels, for each colour of config.GROUP_COLORS: deep, pale.
SHADES = {"#1f4e9e": ("#143466", "#dfe9f7"), "#2a9d8f": ("#0b4f4a", "#d5ece8"), "#8c2f55": ("#5a1c38", "#f5e0e8")}


def tint(strength: float) -> str:
    """Colour of the current line, mixed with white (100 = full colour)."""
    return f"color-mix(in srgb,var(--line) {strength:.0f}%,#fff)"


def set_colors(line: str) -> str:
    """Style sheet that gives the page the colour of the chosen visitors."""
    deep, pale = SHADES[line]
    return f"<style>:root{{--line:{line};--deep:{deep};--pale:{pale}}}</style>"


def draw_scene(headline: str, text: str, is_new: bool) -> str:
    """Main result in one sentence, next to the drawing. `is_new`: animated, the user has just changed it."""
    return (
        f'<div class="scene"><div class="words{" new" if is_new else ""}"><h2>{escape(headline)}</h2><p>{escape(text)}</p></div>'
        '<div class="drawing" role="img" aria-label="Line drawing of Asakusa: pagoda, Kaminarimon gate, Skytree"></div></div>'
    )


def draw_key_figure(icon: str, title: str, figure: str, text: str, is_new: bool) -> str:
    """Panel of the chosen business: one large figure and what it means."""
    new = " new" if is_new else ""
    return (
        f'<div class="key-figure"><div class="{new}"><p class="who"><i>{icon}</i>{escape(title)}</p><p>{escape(text)}</p></div>'
        f'<div class="figure{new}">{figure}</div></div>'
    )


def get_shade(share: float) -> str:
    """Colour of a prefecture on the map, from its share (%) of the nights."""
    return tint(next(strength for lowest, strength, _ in CLASSES if share >= lowest))


def draw_map(month: pd.DataFrame) -> str:
    """One square (a button) per prefecture. `month` is indexed by prefecture, largest first."""
    squares = []
    for rank, (name, row) in enumerate(month.iterrows(), start=1):
        column, line = TILES[name]
        span = " / span 2" if name == "Hokkaido" else ""
        # Near the edges, the label opens towards the middle of the map.
        side = "left" if column <= 3 else "right" if column >= 10 else ""
        strong = " strong" if row["share"] >= CLASSES[0][0] else ""  # white figures on the darkest squares
        label = f"{name}: about {round_nights(row['nights'])} nights"
        squares.append(
            f'<button type="button" class="{side}{strong}" data-name="{name}" data-tip="{label}" aria-label="{label}" '
            f'style="grid-column:{column + 1}{span};grid-row:{line + 1}{span};background:{get_shade(row["share"])}">'
            f'{rank if rank <= 8 else ""}</button>'
        )
    key = "".join(f'<span><i style="background:{tint(strength)}"></i>{label}</span>' for _, strength, label in CLASSES)
    return f'<div class="map">{"".join(squares)}</div><div class="key">Share of the nights: {key}</div>'


def draw_zoom(rank: int, row: pd.Series, facts: dict[str, str]) -> str:
    """Card of one prefecture: large figure, then a small table."""
    lines = "".join(f"<tr><td>{escape(title)}</td><td>{escape(value)}</td></tr>" for title, value in facts.items())
    return (
        f'<div class="zoom"><i class="{"strong" if row["share"] >= CLASSES[0][0] else ""}" style="background:{get_shade(row["share"])}">{rank}</i>'
        f'<p><b>{row["nights"]:,.0f}</b>nights expected</p></div><table class="facts">{lines}</table>'
    )


def draw_ranking(month: pd.DataFrame, count: int = 8) -> str:
    """Main prefectures of the month, next to the numbers of the map."""
    rows = "".join(
        f'<tr><td><span class="n">{rank}</span>{name}</td><td>{round_nights(row["nights"])}</td>'
        f'<td>{format_change(row["change"])}</td></tr>'
        for rank, (name, row) in enumerate(month.head(count).iterrows(), start=1)
    )
    return (
        '<table class="grid"><thead><tr><th>Prefecture</th><th>Nights</th><th>Compared with its<br>average month</th>'
        f"</tr></thead><tbody>{rows}</tbody></table>"
    )


def draw_heat_table(share: pd.DataFrame, ages: list[str], title: str) -> str:
    """Share of visitors by age, the darker the more popular."""
    head = "".join(f"<th>{age.replace('-', ' to ')}</th>" for age in ages)
    rows = "".join(
        f"<tr><td>{escape(str(name))}</td>"
        + "".join(f'<td><div style="background:{tint(max(6, 0.62 * row[age]))}">{row[age]:.0f}%</div></td>' for age in ages)
        + "</tr>"
        for name, row in share.iterrows()
    )
    return f'<table class="grid heat"><thead><tr><th>{title}</th>{head}</tr></thead><tbody>{rows}</tbody></table>'


def draw_bars(values: pd.Series, marks: pd.Series, highlight: list[str], unit: str) -> str:
    """Horizontal bars with a black mark for comparison."""
    top = 1.04 * max(values.max(), marks.max())
    rows = []
    for name, value in values.items():
        label = f"¥{round(value, -2):,.0f}" if unit == "yen" else f"{value:.0f}% → {marks[name]:.0f}%"
        rows.append(
            f'<div class="row{" mine" if name in highlight else ""}"><b>{escape(name)}</b><div class="track">'
            f'<div class="f" style="width:{100 * value / top:.1f}%"></div>'
            f'<div class="a" style="left:{100 * marks[name] / top:.1f}%"></div></div><div class="v">{label}</div></div>'
        )
    return f'<div class="bars">{"".join(rows)}</div>'


def draw_advice(advice: dict[str, str]) -> str:
    items = "".join(f"<dt>{escape(title)}</dt><dd>{escape(text)}</dd>" for title, text in advice.items())
    return f'<dl class="advice">{items}</dl>'


def round_nights(value: float) -> str:
    """Two or three significant digits: more would suggest a false precision."""
    step = 1000 if value >= 100_000 else 100 if value >= 1000 else 10
    return f"{step * round(value / step):,}"


def format_change(value: float) -> str:
    sign = "+" if value > 0.5 else "−" if value < -0.5 else ""
    return f"{sign}{abs(value):.0f}%"


def join_words(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"
