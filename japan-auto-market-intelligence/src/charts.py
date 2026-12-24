"""Static charts of the notebooks (matplotlib: GitHub can display them)."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.ticker import FuncFormatter

# One colour per carmaker, the same in every chart.
MAKER_COLORS = {"Toyota": "#257de0", "Honda": "#f47230", "Nissan": "#00b894"}
POWERTRAIN_COLORS = {
    "Petrol": "#257de0", "Diesel": "#f47230", "Hybrid": "#00b894", "Plug-in hybrid": "#f2a600",
    "Battery electric": "#ee7fac",
}
INK, MUTED, GRID, AXIS, SHADE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#f1f1f1"
# Fall = red, stable = grey, growth = blue.
DIVERGING = LinearSegmentedColormap.from_list("fall_growth", ["#ec4647", "#efefef", "#257de0"])
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def set_style() -> None:
    """Apply the same sober style to every chart."""
    plt.rcParams.update({
        "figure.dpi": 110, "font.size": 10, "text.color": INK,
        "axes.edgecolor": AXIS, "axes.labelcolor": MUTED, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
        "axes.titlesize": 11, "axes.titlelocation": "left",
        "xtick.color": MUTED, "ytick.color": MUTED, "ytick.left": False,
        "figure.constrained_layout.use": True,
    })


def _title(fig: plt.Figure, title: str, subtitle: str = "") -> None:
    """Left-aligned title, with the unit and the source below."""
    fig.suptitle(title + ("\n" if subtitle else ""), x=0.01, ha="left", fontsize=13, fontweight="bold")
    if subtitle:
        fig.text(0.01, 0.985 - 0.27 / fig.get_figheight(), subtitle, color=MUTED, fontsize=9.5, va="top")


def _millions(value: float, _=None) -> str:
    return f"{value / 1e6:g}M" if value else "0"


def _thousands(value: float, _=None) -> str:
    return f"{value / 1000:,.0f}k" if value else "0"


def _percent(value: float, _=None) -> str:
    return f"{value:g}%"


def _label_ends(ax: plt.Axes, table: pd.DataFrame, text) -> None:
    """Write the name and the last value at the end of each line, without overlap."""
    gap = 0.06 * ax.get_ylim()[1]  # smallest distance between two labels
    position = -np.inf
    for name in table.iloc[-1].sort_values().index:
        last = table[name].dropna()
        position = max(last.iloc[-1], position + gap)
        ax.plot(last.index[-1], last.iloc[-1], "o", color=MAKER_COLORS[name], markersize=6,
                markeredgecolor="white", markeredgewidth=1.5, clip_on=False)
        ax.annotate(f"{name} {text(last.iloc[-1])}", (last.index[-1], position), xytext=(8, 0),
                    textcoords="offset points", va="center", annotation_clip=False)


def plot_lines(table: pd.DataFrame, title: str, subtitle: str, unit: str = "millions") -> plt.Figure:
    """One line per carmaker, named at its end."""
    formatter, text = {
        "millions": (_millions, lambda value: f"{value / 1e6:.2f}M"),
        "percent": (_percent, lambda value: f"{value:.0f}%"),
    }[unit]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    for name in table:
        ax.plot(table[name], color=MAKER_COLORS[name], linewidth=2)
    ax.set_ylim(bottom=0)
    _label_ends(ax, table, text)
    ax.yaxis.set_major_formatter(FuncFormatter(formatter))
    _title(fig, title, subtitle)
    return fig


def plot_monthly_panels(table: pd.DataFrame, periods: pd.DataFrame, title: str, subtitle: str) -> plt.Figure:
    """One panel per carmaker, each with its own scale, with shaded periods."""
    fig, axes = plt.subplots(len(table.columns), 1, figsize=(10, 7), sharex=True)
    for ax, name in zip(axes, table):
        for period in periods.itertuples():
            ax.axvspan(period.start, period.end + pd.DateOffset(months=1), facecolor=SHADE, edgecolor="white", linewidth=3,
                       zorder=0)
            if ax is axes[0]:
                ax.text(period.start, 1.0, f" {period.label}", transform=ax.get_xaxis_transform(), color=MUTED,
                        fontsize=9, va="top")
        ax.plot(table[name], color=MAKER_COLORS[name], linewidth=1.8)
        ax.set_title(name)
        ax.set_ylim(0, table[name].max() * 1.15)
        ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    _title(fig, title, subtitle)
    return fig


def plot_change_heatmap(change: pd.DataFrame, title: str, subtitle: str) -> plt.Figure:
    """Change in % by carmaker (rows) and region (columns)."""
    fig, ax = plt.subplots(figsize=(10, 3.3))
    ax.imshow(change, cmap=DIVERGING, norm=TwoSlopeNorm(0, vmin=-80, vmax=80), aspect="auto")
    for row, column in np.ndindex(change.shape):
        value = change.iloc[row, column]
        strong = abs(value) > 55
        ax.text(column, row, "no plant" if np.isnan(value) else f"{value:+.0f}%", ha="center", va="center",
                color="white" if strong else INK, fontsize=12)
    ax.set_xticks(range(change.shape[1]), change.columns)
    ax.set_yticks(range(change.shape[0]), change.index)
    ax.set_xticks(np.arange(-0.5, change.shape[1]), minor=True)
    ax.set_yticks(np.arange(-0.5, change.shape[0]), minor=True)
    ax.grid(False)
    ax.grid(which="minor", axis="both", color="white", linewidth=3)
    ax.tick_params(which="both", length=0, labelcolor=INK)
    ax.spines[:].set_visible(False)
    _title(fig, title, subtitle)
    return fig


def plot_seasonality(index: pd.DataFrame, title: str, subtitle: str) -> plt.Figure:
    """Average month (line) and lowest and highest year (band)."""
    fig, axes = plt.subplots(1, len(index.columns), figsize=(10, 3.9), sharey=True)
    for ax, name in zip(axes, index):
        months = index[name].groupby("month_number")
        average = months.mean()
        ax.axhline(100, color=AXIS, linewidth=1)
        ax.fill_between(average.index, months.min(), months.max(), color=MAKER_COLORS[name], alpha=0.2, linewidth=0)
        ax.plot(average, color=MAKER_COLORS[name], linewidth=2)
        for month, offset in ((average.idxmax(), 11), (average.idxmin(), -15)):
            ax.annotate(f"{MONTH_NAMES[month - 1]} {average[month]:.0f}", (month, average[month]),
                        xytext=(0, offset), textcoords="offset points", ha="center")
        ax.set_xticks(range(1, 13), [month[0] for month in MONTH_NAMES])
        ax.set_title(name)
    axes[0].margins(y=0.15)
    _title(fig, title, subtitle)
    return fig


def plot_mix(share: pd.DataFrame, title: str, subtitle: str) -> plt.Figure:
    """Stacked bars: share of each powertrain, one bar per year."""
    fig, ax = plt.subplots(figsize=(10, 4.6))
    bottom = pd.Series(0.0, index=share.index)
    for name in share.columns[share.max() > 0.5]:  # nothing to see below 0.5%
        ax.bar(share.index.astype(str), share[name], bottom=bottom, width=0.6, color=POWERTRAIN_COLORS[name],
               edgecolor="white", linewidth=1.5, label=name)
        for position, (value, start) in enumerate(zip(share[name], bottom)):
            if value >= 5:
                ax.text(position, start + value / 2, f"{value:.0f}%", ha="center", va="center",
                        color="white" if name == "Petrol" else INK)
        bottom += share[name]
    ax.yaxis.set_major_formatter(FuncFormatter(_percent))
    ax.set_ylim(0, 100)
    ax.legend(loc="center left", bbox_to_anchor=(1.0, 0.5), frameon=False, reverse=True)
    _title(fig, title, subtitle)
    return fig


def plot_model_errors(errors: pd.Series, chosen: str, title: str, subtitle: str) -> plt.Figure:
    """One bar per model, the chosen one in blue."""
    errors = errors.sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(10, 3.2))
    bars = ax.barh(errors.index, errors, height=0.6, color=["#257de0" if name == chosen else AXIS for name in errors.index])
    ax.bar_label(bars, fmt="%.1f%%", padding=5, color=INK)
    ax.grid(False)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", labelcolor=INK)
    _title(fig, title, subtitle)
    return fig


def plot_forecasts(history: pd.DataFrame, forecasts: pd.DataFrame, region: str, title: str, subtitle: str) -> plt.Figure:
    """Production of a region: past (line), forecast (dashes) and interval (band)."""
    fig, axes = plt.subplots(len(MAKER_COLORS), 1, figsize=(10, 7), sharex=True)
    for ax, (maker, color) in zip(axes, MAKER_COLORS.items()):
        past = history[f"{maker} | production | {region}"]
        table = forecasts[(forecasts["maker"] == maker) & (forecasts["indicator"] == "production")
                          & (forecasts["region"] == region) & forecasts["interval_low"].notna()].set_index("month")
        ax.fill_between(table.index, table["interval_low"], table["interval_high"], color=color, alpha=0.2, linewidth=0)
        ax.plot(past, color=color, linewidth=1.8)
        # Start from the last known month, so that the two lines meet
        ax.plot([past.index[-1], *table.index], [past.iloc[-1], *table["central"]], color=color, linewidth=1.8,
                linestyle=(0, (3, 1.5)))
        ax.axvline(past.index[-1], color=AXIS, linewidth=1)
        ax.set_title(maker)
        ax.set_ylim(0, max(past.max(), table["interval_high"].max()) * 1.08)
        ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    axes[0].text(history.index[-1], 0.04, " Forecast", transform=axes[0].get_xaxis_transform(), color=MUTED, fontsize=9)
    _title(fig, title, subtitle)
    return fig


def plot_scenarios(change: pd.DataFrame, title: str, subtitle: str) -> plt.Figure:
    """Low, central and high change (%) of each series, as a range."""
    fig, ax = plt.subplots(figsize=(10, 0.36 * len(change) + 1.3))
    for position, row in enumerate(change.iloc[::-1].itertuples()):
        color = MAKER_COLORS[row.Index.split(" - ")[0]]
        ax.plot([row.low, row.high], [position, position], color=color, linewidth=5, alpha=0.3, solid_capstyle="round")
        ax.plot(row.central, position, "o", color=color, markersize=8, markeredgecolor="white", markeredgewidth=1.5)
        ax.annotate(f"{round(row.central) or 0:+d}%", (row.high, position), xytext=(9, 0), textcoords="offset points", va="center")
    ax.axvline(0, color=MUTED, linewidth=1)
    ax.set_yticks(range(len(change)), change.index[::-1])
    ax.tick_params(axis="y", labelcolor=INK)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:+g}%" if value else "0"))
    _title(fig, title, subtitle)
    return fig


def plot_before_after(table: pd.DataFrame, title: str, subtitle: str) -> plt.Figure:
    """Share one year ago (hollow dot) and today (full dot), one line per market."""
    fig, ax = plt.subplots(figsize=(10, 0.36 * len(table) + 1.3))
    for position, row in enumerate(table.iloc[::-1].itertuples()):
        color = MAKER_COLORS[row.Index.split(" - ")[0]]
        ax.plot([row.before, row.today], [position, position], color=color, linewidth=2, alpha=0.5)
        ax.plot(row.before, position, "o", markersize=8, color="white", markeredgecolor=color, markeredgewidth=1.8)
        ax.plot(row.today, position, "o", markersize=8, color=color)
        ax.annotate(f"{row.today:.1f}%", (max(row.before, row.today), position), xytext=(10, 0),
                    textcoords="offset points", va="center")
    ax.set_yticks(range(len(table)), table.index[::-1])
    ax.tick_params(axis="y", labelcolor=INK)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.set_xlim(left=0)
    ax.margins(x=0.08)
    ax.xaxis.set_major_formatter(FuncFormatter(_percent))
    _title(fig, title, subtitle)
    return fig


def plot_changes(change: pd.Series, title: str, subtitle: str) -> plt.Figure:
    """Gains and losses in units, from the largest gain to the largest loss."""
    change = change.sort_values()
    fig, ax = plt.subplots(figsize=(10, 0.36 * len(change) + 1.2))
    bars = ax.barh(change.index, change, height=0.6, color=["#257de0" if value > 0 else "#ec4647" for value in change])
    ax.bar_label(bars, labels=[f"{value / 1000:+,.0f}k" for value in change], padding=5, color=INK)
    ax.axvline(0, color=MUTED, linewidth=1)
    ax.grid(False)
    ax.set_xticks([])
    ax.margins(x=0.1)
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", labelcolor=INK)
    _title(fig, title, subtitle)
    return fig


def plot_curves(table: pd.DataFrame, colors: list[str], title: str, subtitle: str, log: bool = False,
                xlabel: str = "", band: tuple[str, str] | None = None) -> plt.Figure:
    """One line per column, with its name and last value at the end."""
    fig, ax = plt.subplots(figsize=(10, 4.4))
    if band:
        ax.fill_between(table.index, table[band[0]], table[band[1]], color=MUTED, alpha=0.12, linewidth=0)
    for color, (name, line) in zip(colors, table.items()):
        line = line.dropna()
        ax.plot(line.index, line, color=color, linewidth=2)
        ax.plot(line.index[-1], line.iloc[-1], "o", color=color, markersize=7)
        ax.annotate(f"{name}\n{line.iloc[-1]:,.0f}", (line.index[-1], line.iloc[-1]), xytext=(9, 0),
                    textcoords="offset points", va="center")
    if log:
        ax.set_yscale("log")
    else:
        ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
    ax.set_xlabel(xlabel)
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.set_xlim(table.index.min(), table.index.max() + 0.14 * (table.index.max() - table.index.min()))
    _title(fig, title, subtitle)
    return fig


def plot_production_outlook(history: pd.Series, outlook: pd.DataFrame, maker: str) -> plt.Figure:
    """Monthly production of one carmaker, then the next 12 months with the two scenarios."""
    fig, ax = plt.subplots(figsize=(10, 3.6))
    color = MAKER_COLORS[maker]
    joined = pd.concat([history.iloc[-1:], outlook["central"]])
    ax.plot(history.index, history, color=color, linewidth=2, label="Published")
    ax.plot(joined.index, joined, color=color, linewidth=2, linestyle=(0, (4, 2)), label="Central forecast")
    ax.fill_between(outlook.index, outlook["low_scenario"], outlook["high_scenario"], color=color, alpha=0.15,
                    linewidth=0, label="Low to high scenario")
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(FuncFormatter(_thousands))
    ax.legend(loc="lower left", ncols=3, frameon=False)
    _title(fig, f"{maker}: vehicles built each month, all regions",
           "The two scenarios suppose that every region goes up, or down, at the same time.")
    return fig
