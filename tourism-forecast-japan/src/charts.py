"""Static charts of the notebooks (matplotlib: GitHub can display them)."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.ticker import FuncFormatter

from config import GROUP_COLORS

BLUE = "#257de0"
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SHADE = "#f1f1f1"
# Low = blue, average = grey, high = red.
DIVERGING = LinearSegmentedColormap.from_list("low_high", ["#257de0", "#efefef", "#ec4647"])
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
COVID = (pd.Timestamp("2020-02-01"), pd.Timestamp("2022-10-11"))
EARTHQUAKE = pd.Timestamp("2011-03-11")


def set_style() -> None:
    """Apply the same sober style to every chart."""
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "font.size": 10,
            "text.color": INK,
            "axes.edgecolor": AXIS,
            "axes.labelcolor": MUTED,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.axisbelow": True,
            "axes.titlesize": 11,
            "axes.titlelocation": "left",
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "ytick.left": False,
            "figure.constrained_layout.use": True,
        }
    )


def add_title(fig: plt.Figure, title: str) -> None:
    """Left-aligned title of the whole figure."""
    fig.suptitle(title, x=0.01, ha="left", fontsize=13, fontweight="bold")


def format_thousands(value: float, _=None) -> str:
    return f"{value / 1000:,.0f}k" if value else "0"


def format_percent(value: float, _=None) -> str:
    return f"{value:g}%"


def plot_monthly_arrivals(countries: pd.DataFrame) -> plt.Figure:
    """One panel per country, each with its own scale."""
    fig, axes = plt.subplots(len(countries.columns), 1, figsize=(10, 10), sharex=True)
    for ax, name in zip(axes, countries):
        ax.axvspan(*COVID, color=SHADE, zorder=0)
        ax.axvline(EARTHQUAKE, color=MUTED, linewidth=1)
        ax.plot(countries[name], color=BLUE, linewidth=1.5)
        ax.set_title(name)
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(FuncFormatter(format_thousands))
    top = axes[0].get_ylim()[1]
    axes[0].text(EARTHQUAKE, top, " March 2011 earthquake", color=MUTED, va="top", fontsize=9)
    axes[0].text(COVID[0], top, " Borders closed (COVID)", color=MUTED, va="top", fontsize=9)
    add_title(fig, "Monthly arrivals in Japan by nationality (scales differ)")
    return fig


def plot_group_share(share: pd.DataFrame) -> plt.Figure:
    """Share of all visitors, one panel per group, each with its own scale."""
    fig, axes = plt.subplots(1, len(share.columns), figsize=(11, 3.6))
    for ax, name in zip(axes, share):
        # 2020-2022: almost nobody entered, so the shares mean nothing.
        values = share[name].copy()
        values.loc[2020:2022] = np.nan
        ax.axvspan(2019.5, 2022.5, color=SHADE, zorder=0)
        ax.plot(values, color=GROUP_COLORS[name], linewidth=2)
        for year in (2003, 2019, 2025):
            ax.plot(year, values[year], "o", color=GROUP_COLORS[name], markersize=6, markeredgecolor="white")
            ax.annotate(f"{values[year]:.1f}%", (year, values[year]), (0, 8), textcoords="offset points", ha="center")
        ax.set_title(name)
        ax.set_ylim(0, values.max() * 1.2)
        ax.set_xlim(2001, 2027)
        ax.yaxis.set_major_formatter(FuncFormatter(format_percent))
    add_title(fig, "Share of all visitors to Japan (scales differ; 2020-2022 hidden)")
    return fig


def plot_origin_change(share: pd.DataFrame, before: int, after: int, count: int = 12) -> plt.Figure:
    """Compare the share of the main origins between two years."""
    top = share.loc[after].nlargest(count).index[::-1]
    start, end = share.loc[before, top], share.loc[after, top]
    rows = np.arange(len(top))
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.hlines(rows, start, end, color=AXIS, linewidth=2, zorder=1)
    ax.scatter(start, rows, s=60, color="#9c9c9c", label=str(before), zorder=2)
    ax.scatter(end, rows, s=60, color=BLUE, label=str(after), zorder=3)
    for row, (low, high) in enumerate(zip(start, end)):
        ax.text(max(low, high) + 0.6, row, f"{low:.1f}% → {high:.1f}%", va="center", color=MUTED, fontsize=9)
    ax.set_yticks(rows, top)
    ax.set_xlim(0, max(start.max(), end.max()) + 6)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.xaxis.set_major_formatter(FuncFormatter(format_percent))
    ax.legend(frameon=False, loc="lower right")
    add_title(fig, f"Share of all visitors by origin, {before} and {after}")
    return fig


def plot_seasonality(index: pd.DataFrame) -> plt.Figure:
    """Month x year heatmap, one panel per group (100 = average month)."""
    fig, axes = plt.subplots(1, len(index.columns), figsize=(13, 6.5), sharey=True)
    norm = TwoSlopeNorm(vmin=40, vcenter=100, vmax=160)
    cmap = DIVERGING.with_extremes(bad="white")
    for ax, name in zip(axes, index):
        values = index[name].dropna()
        table = values.groupby([values.index.year, values.index.month]).first().unstack()
        table.loc[2020:2022] = np.nan  # closed borders: no seasonality to read
        image = ax.pcolormesh(table, cmap=cmap, norm=norm, edgecolors="white", linewidth=1.5)
        ax.set_xticks(np.arange(12) + 0.5, [month[0] for month in MONTH_NAMES])
        ax.set_yticks(np.arange(len(table)) + 0.5, table.index)
        ax.invert_yaxis()
        ax.grid(visible=False)
        ax.tick_params(length=0)
        ax.spines["bottom"].set_visible(False)
        ax.set_title(name)
    bar = fig.colorbar(image, ax=axes, shrink=0.6, extend="both")
    bar.set_label("100 = average month of the year")
    bar.outline.set_visible(False)
    add_title(fig, "Seasonality: each month compared with the average month of its year")
    return fig


def plot_yearly_growth(growth: pd.DataFrame) -> plt.Figure:
    """Growth from one year to the next, one panel per group."""
    fig, axes = plt.subplots(len(growth.columns), 1, figsize=(10, 7.5), sharex=True, sharey=True)
    # 2020-2023: the fall and the reopening would crush the other years.
    shown = growth.copy()
    shown.loc[2020:2023] = np.nan
    for ax, name in zip(axes, shown):
        ax.axvspan(2019.5, 2023.5, color=SHADE, zorder=0)
        ax.bar(shown.index, shown[name], width=0.7, color=GROUP_COLORS[name])
        ax.axhline(0, color=AXIS, linewidth=1)
        for year in (2011, 2012, 2019, 2024, 2025):
            value = shown.loc[year, name]
            ax.annotate(
                f"{value:+.0f}%", (year, value), (0, 4 if value > 0 else -4),
                textcoords="offset points", ha="center", va="bottom" if value > 0 else "top", fontsize=9,
            )
        ax.set_title(name)
        ax.yaxis.set_major_formatter(FuncFormatter(format_percent))
    axes[0].set_ylim(-50, 55)
    axes[0].text(2021.5, 30, "closure and\nreopening", color=MUTED, ha="center", fontsize=9)
    axes[-1].set_xticks(range(2004, 2026, 3))
    add_title(fig, "Growth compared with the previous year (2020-2023 hidden)")
    return fig


def plot_bars(values: pd.Series, title: str, xlabel: str, ylabel: str, highlight: list) -> plt.Figure:
    """Simple bar chart; the highlighted bars are coloured and labelled."""
    fig, ax = plt.subplots(figsize=(9, 3.6))
    colors = [BLUE if position in highlight else AXIS for position in values.index]
    ax.bar(values.index, values, width=0.7, color=colors)
    ax.axhline(0, color=AXIS, linewidth=1)
    for position in highlight:
        value = values[position]
        ax.annotate(
            f"{value:.2f}", (position, value), (0, 4 if value > 0 else -4),
            textcoords="offset points", ha="center", va="bottom" if value > 0 else "top",
        )
    ax.margins(y=0.15)
    ax.set_xticks(values.index)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    add_title(fig, title)
    return fig


def plot_easter_effect(points: pd.DataFrame, countries: list[str]) -> plt.Figure:
    """March and April: does growth follow the moves of Easter?

    `points` has the columns country, easter_days_change and relative_growth.
    """
    fig, axes = plt.subplots(1, len(countries), figsize=(10, 4.2), sharex=True, sharey=True)
    for ax, country in zip(axes, countries):
        subset = points[points["country"] == country]
        x, y = subset["easter_days_change"], subset["relative_growth"]
        ax.axhline(0, color=AXIS, linewidth=1)
        ax.scatter(x, y, s=45, color=BLUE, edgecolor="white")
        line = np.array([x.min(), x.max()])
        ax.plot(line, np.polyval(np.polyfit(x, y, 1), line), color=MUTED, linewidth=1.5)
        ax.set_title(f"{country} (correlation {x.corr(y):.2f})")
        ax.set_xlabel("Easter days in the month, change from last year")
        ax.yaxis.set_major_formatter(FuncFormatter(format_percent))
    axes[0].set_ylabel("Growth, compared with\nthe average of the year")
    add_title(fig, "Easter effect on March and April arrivals")
    return fig


def plot_recovery(recovery: pd.DataFrame) -> plt.Figure:
    """Level of each month compared with the same month of 2019."""
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.axhline(100, color=MUTED, linewidth=1)
    ax.text(pd.Timestamp("2021-01-01"), 103, "2019 level", color=MUTED, fontsize=9)
    for name in recovery:
        ax.plot(recovery[name], color=GROUP_COLORS[name], linewidth=2, label=name)
    reopening = pd.Timestamp("2022-10-11")
    ax.axvline(reopening, color=MUTED, linewidth=1)
    ax.text(reopening, recovery.max().max(), " Borders fully reopen\n (11 October 2022)", color=MUTED, va="top", fontsize=9)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_formatter(FuncFormatter(format_percent))
    ax.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, 0.95))
    add_title(fig, "Arrivals compared with the same month of 2019")
    return fig


def plot_model_scores(scores: pd.Series, chosen: str, title: str) -> plt.Figure:
    """Average percentage error of each model, the chosen one highlighted."""
    scores = scores[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.5 * len(scores) + 1.2))
    ax.barh(scores.index, scores, height=0.6, color=[BLUE if name == chosen else AXIS for name in scores.index])
    for row, value in enumerate(scores):
        ax.text(value + 0.2, row, f"{value:.1f}%", va="center")
    ax.grid(visible=False)
    ax.xaxis.set_visible(False)
    ax.spines["bottom"].set_visible(False)
    add_title(fig, title)
    return fig


def plot_forecast_check(result: pd.DataFrame, history: pd.DataFrame, title: str) -> plt.Figure:
    """Forecast and interval against reality, one panel per series."""
    fig, axes = plt.subplots(history.shape[1], 1, figsize=(10, 8.5), sharex=True)
    for ax, name in zip(axes, history):
        rows = result[result["series"] == name].set_index("date")
        color = GROUP_COLORS[name]
        ax.fill_between(rows.index, rows["low"], rows["high"], color=color, alpha=0.2, linewidth=0, label="80% interval")
        ax.plot(history[name], color=INK, linewidth=1.5, label="Actual")
        ax.plot(rows["forecast"], color=color, linewidth=2, marker="o", markersize=4, label="Forecast")
        ax.set_title(f"{name} (average error {rows['percentage_error'].mean():.1f}%)")
        ax.set_ylim(bottom=0)
        ax.yaxis.set_major_formatter(FuncFormatter(format_thousands))
    axes[0].legend(frameon=False, loc="lower right", ncols=3)
    add_title(fig, title)
    return fig


def plot_share_check(shares: dict[str, pd.DataFrame], count: int = 8) -> plt.Figure:
    """Expected and real share of the nights in the main prefectures, one panel per group.

    Each table has one row per prefecture and the columns expected and actual (%).
    """
    fig, axes = plt.subplots(1, len(shares), figsize=(11, 4.2), sharex=True)
    for ax, (name, table) in zip(axes, shares.items()):
        table = table.nlargest(count, "actual")[::-1]
        rows = range(len(table))
        ax.hlines(rows, table["expected"], table["actual"], color=AXIS, linewidth=2)
        ax.scatter(table["expected"], rows, s=50, facecolor="white", edgecolor=MUTED, linewidth=1.5, zorder=3, label="Expected")
        ax.scatter(table["actual"], rows, s=50, color=GROUP_COLORS[name], zorder=3, label="Actual")
        ax.set_yticks(rows, table.index)
        ax.grid(axis="y", visible=False)
        ax.xaxis.set_major_formatter(FuncFormatter(format_percent))
        ax.set_title(name)
        ax.legend(frameon=False, loc="lower right")
    # After the loop: the panels share this axis, so it must fit all of them.
    axes[0].set_xlim(0, 1.1 * max(table.max().max() for table in shares.values()))
    add_title(fig, "Share of the nights by prefecture, January to September 2026")
    return fig
