"""Look of the app: station signs, map and tables drawn in HTML."""

from html import escape

import pandas as pd

INK, SOFT, RULE = "#17212b", "#586673", "#d5dce1"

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
/* A page to read, not to write: no text cursor, except where text can be typed. */
.stApp,.stApp input,[data-testid="stDialog"]{cursor:default;caret-color:transparent}
.stApp a,.stApp button,.stApp [data-testid="stSelectbox"] input,[role="option"],.stApp summary *{cursor:pointer}
.stApp .draglayer,.stApp .draglayer *{cursor:default!important}
.st-key-board_year .draglayer .nsewdrag{cursor:pointer!important}
.sign,.map,.stApp button,.stApp label,.stApp [data-testid="stSelectbox"]{user-select:none}
.block-container{max-width:1120px;padding-top:4.5rem}
h1{font-weight:900!important;font-size:2rem!important;padding-bottom:.4rem!important}
h3{font-weight:900!important;font-size:1.6rem!important}
/* The page is a metro line: the band of the sign turns and runs down, one stop per section. */
:root{--line:#257de0;--x:9px;--thick:16px;--indent:64px}
.stApp,[data-testid="stHeader"]{background:#fff}
[class*="st-key-board"]{position:relative;padding:8px 0 56px var(--indent)}
[class*="st-key-board"]::before{content:"";position:absolute;left:var(--x);top:0;bottom:calc(-1rem - 2px);width:var(--thick);
 background:var(--line)}
[class*="st-key-board"]:has(h3)::after{content:"";position:absolute;left:calc(var(--x) + var(--thick)/2 - 16px);top:16px;
 width:32px;height:32px;box-sizing:border-box;border-radius:50%;background:#fff;border:6px solid #17212b}
.st-key-board_change::before,.st-key-board_method::before{top:32px}
.st-key-board_check::before,.st-key-board_season::before,.st-key-board_limits::before{bottom:auto;height:32px}
.sign{margin-top:12px;font-variant-numeric:tabular-nums}
.sign .names{display:grid;grid-template-columns:1fr auto 1fr;align-items:end;padding:20px 0 18px;gap:16px}
.sign .side{font-weight:700;font-size:20px}.sign .side small{display:block;font-size:14px;font-weight:500;color:#586673}
.sign .side:last-child{text-align:right}
.sign .here{display:flex;align-items:center;gap:22px}
.sign .month{font-size:clamp(40px,7.5vw,78px);font-weight:900;line-height:1;letter-spacing:-.02em}
.sign .month span{display:block;font-size:18px;font-weight:700;letter-spacing:0;margin-top:8px;color:#586673}
.sign .code{flex:none;width:84px;height:84px;border-radius:50%;border:11px solid var(--line);display:grid;
 place-content:center;text-align:center;font-weight:900;line-height:1;font-size:17px}
.sign .code b{font-size:25px;font-weight:900}
.sign .band{height:26px;background:var(--line);position:relative;margin-left:var(--x);border-top-left-radius:26px}
.sign .band i{position:absolute;left:50%;width:26px;height:26px;background:#fff;transform:translateX(-50%);
 clip-path:polygon(0 0,100% 50%,0 100%)}
.sign .answer{position:relative;padding:26px 0 12px var(--indent);display:grid;grid-template-columns:1fr 1fr;gap:24px 48px}
.sign .answer p{margin:0;font-size:16px;font-weight:500;color:#586673;line-height:1.5}
.sign .answer .main{font-size:22px;font-weight:700;line-height:1.35;color:#17212b;margin-bottom:8px}
.sign .answer::before{content:"";position:absolute;left:var(--x);top:0;bottom:calc(-1rem - 2px);width:var(--thick);background:var(--line)}
.sign .who{display:flex;align-items:center;gap:12px;font-size:18px!important;font-weight:900!important;color:#17212b!important}
.sign .who i{flex:none;width:44px;height:44px;border-radius:5px;background:#17212b;color:#fff;display:grid;place-content:center;
 font:400 27px/1 "Material Symbols Rounded";font-feature-settings:"liga"}
.sign .figure{font-size:40px!important;font-weight:900!important;line-height:1.2!important;color:#17212b!important;
 font-variant-numeric:tabular-nums;margin-top:8px!important}
.new{animation:arrive .55s cubic-bezier(.2,.8,.3,1) both;transform-origin:50% 0}
@keyframes arrive{from{opacity:0;transform:perspective(500px) rotateX(-80deg)}}
@media(prefers-reduced-motion:reduce){.new{animation:none}}
.stApp [data-testid="stButtonGroup"] button[aria-checked="true"]{background:#17212b!important;color:#fff!important;border-color:#17212b!important}
.stApp [data-testid="stButtonGroup"] button[aria-checked="true"] *{color:#fff!important}
.lead{color:#586673;margin:0 0 14px;max-width:96ch}
[data-testid="stCaptionContainer"]{color:#586673!important;opacity:1!important}
.map{display:grid;grid-template-columns:repeat(14,1fr);gap:3px}
.map button{aspect-ratio:1;border-radius:3px;display:grid;place-content:center;font-family:inherit;font-weight:900;font-size:16px;line-height:1;
 color:#17212b;border:0;padding:0;margin:0;position:relative;transition:transform .12s ease-out}
.map button:hover,.map button:focus-visible{transform:scale(1.28);z-index:5;outline:3px solid #17212b}
.map button::after{content:attr(data-tip);position:absolute;bottom:calc(100% + 7px);left:50%;translate:-50% 0;
 background:#17212b;color:#fff;font-size:12px;font-weight:700;line-height:1.3;white-space:nowrap;padding:5px 9px;
 border-radius:3px;opacity:0;pointer-events:none}
.map button.left::after{left:0;translate:0 0}.map button.right::after{left:auto;right:0;translate:0 0}
.map button:hover::after,.map button:focus-visible::after{opacity:1}
.map:has(button:hover) button:focus-visible:not(:hover){transform:none;z-index:0}
.map:has(button:hover) button:focus-visible:not(:hover)::after{opacity:0}
@media(prefers-reduced-motion:reduce){.map button{transition:none}}
.zoom{display:flex;align-items:center;gap:20px;margin-bottom:18px}
.zoom i{flex:none;width:76px;height:76px;border-radius:5px;display:grid;place-content:center;font-style:normal;font-weight:900;font-size:30px;line-height:1}
.zoom p{margin:0;font-size:16px;color:#586673;line-height:1.4}
.zoom p b{display:block;font-size:40px;font-weight:900;line-height:1.1;color:#17212b;font-variant-numeric:tabular-nums}
.facts{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
.facts td{border:0;border-top:1px solid #d5dce1;padding:10px 0;color:#586673;line-height:1.35}
.facts td+td{text-align:right;font-weight:700;color:#17212b;padding-left:16px}
.key{display:flex;flex-wrap:wrap;gap:6px 16px;margin-top:16px;font-size:14px;color:#586673}
.key span{display:flex;gap:6px;align-items:center}.key i{width:16px;height:16px;border-radius:3px}
.grid{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
.grid th{font-size:14px;font-weight:500;color:#586673;text-align:right;padding:0 0 8px;border:0;
 border-bottom:2px solid #17212b;vertical-align:bottom;line-height:1.3}
.grid td{padding:9px 0;border:0;border-bottom:1px solid #d5dce1;text-align:right}
.grid th:first-child,.grid td:first-child{text-align:left}.grid td:first-child{font-weight:700}
.grid .n{display:inline-block;width:1.6em;font-weight:900}
.grid.heat td{border:0;padding:3px 0 3px 4px}.grid.heat td:not(:first-child){width:19%}
.grid.heat td div{padding:7px 12px;border-radius:3px;font-weight:700}
.bars{display:grid;gap:16px}
.bars .row{display:grid;grid-template-columns:minmax(150px,24%) 1fr 104px;gap:16px;align-items:center}
.bars .v{text-align:right;font-weight:700}
.bars .track{height:24px;position:relative;background:#eef1f3}
.bars .f{position:absolute;inset:0 auto 0 0;background:color-mix(in srgb,var(--line) 32%,#fff)}
.bars .mine .f{background:var(--line)}
.bars .a{position:absolute;top:-4px;bottom:-4px;width:3px;background:#17212b}
.big{font-size:46px;font-weight:900;line-height:1.05;margin:0 0 8px;letter-spacing:-.01em}
.advice{margin:8px 0 0!important;padding:0!important;display:grid;grid-template-columns:190px 1fr}
.advice dt,.advice dd{margin:0!important;padding:15px 0;border-top:1px solid #d5dce1;font-size:18px}
.advice dt{font-weight:900}.advice dd{max-width:64ch}
@media(max-width:760px){
 :root{--x:0px;--thick:8px;--indent:30px}
 [class*="st-key-board"]{padding-bottom:40px}
 [class*="st-key-board"]:has(h3)::after{width:22px;height:22px;border-width:5px;left:-7px}
 .sign .names{grid-template-columns:1fr 1fr;padding:14px 0 14px}
 .sign .here{grid-column:1/-1;grid-row:1}
 .sign .code{width:70px;height:70px;border-width:9px;font-size:14px}.sign .code b{font-size:20px}
 .sign .answer{grid-template-columns:1fr;padding:20px 0 28px var(--indent)}
 .map{gap:2px}.map button{font-size:13px}
 .bars .row{grid-template-columns:1fr auto;gap:6px 12px}.bars .track{grid-column:1/-1;grid-row:2}
 .advice{grid-template-columns:1fr}.advice dd{border:0;padding-top:0}.advice dt{padding-bottom:2px}
 .grid.heat td div{padding:7px 4px;text-align:center}.grid.heat th:not(:first-child){text-align:center}
 .big{font-size:36px}
}
"""


def tint(strength: float) -> str:
    """Colour of the current line, mixed with white (100 = full colour)."""
    return f"color-mix(in srgb,var(--line) {strength:.0f}%,#fff)"


def draw_sign(
    letter: str, date: pd.Timestamp, first: str, second: str, icon: str, title: str, figure: str, text: str, changes: set[str]
) -> str:
    """Station sign: one month is one stop of the line. Left: the visitors. Right: the business.

    `changes` names the choices just made ("group", "business"): their part is animated.
    """
    group, business = (" new" if name in changes else "" for name in ("group", "business"))
    own = " new" if changes else ""  # the key figure depends on both choices
    before, after = date - pd.DateOffset(months=1), date + pd.DateOffset(months=1)
    return f"""<div class="sign"><div class="names">
    <div class="side"><small>Previous</small>{before:%B}</div>
    <div class="here"><div class="code{group}">{letter}<b>{date.month:02d}</b></div>
    <div class="month">{date:%B}<span>{date.year}年{date.month}月</span></div></div>
    <div class="side"><small>Next</small>{after:%B}</div></div>
    <div class="band"><i></i></div>
    <div class="answer"><div class="{group}"><p class="main">{escape(first)}</p><p>{escape(second)}</p></div>
    <div class="own"><p class="who{business}"><i>{icon}</i>{escape(title)}</p>
    <div class="{own}"><p class="figure">{figure}</p><p>{escape(text)}</p></div></div></div></div>"""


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
        label = f"{name}: about {round_nights(row['nights'])} nights"
        squares.append(
            f'<button type="button" class="{side}" data-name="{name}" data-tip="{label}" aria-label="{label}" '
            f'style="grid-column:{column + 1}{span};grid-row:{line + 1}{span};background:{get_shade(row["share"])}">'
            f'{rank if rank <= 8 else ""}</button>'
        )
    key = "".join(f'<span><i style="background:{tint(strength)}"></i>{label}</span>' for _, strength, label in CLASSES)
    return f'<div class="map">{"".join(squares)}</div><div class="key">Share of the nights: {key}</div>'


def draw_zoom(rank: int, row: pd.Series, facts: dict[str, str]) -> str:
    """Card of one prefecture: large figure, then a small table."""
    lines = "".join(f"<tr><td>{escape(title)}</td><td>{escape(value)}</td></tr>" for title, value in facts.items())
    return (
        f'<div class="zoom"><i style="background:{get_shade(row["share"])}">{rank}</i>'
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
