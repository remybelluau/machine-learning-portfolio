"""Interactive charts of the app (Plotly)."""

import pandas as pd
import plotly.graph_objects as go

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
BLUE = "#257de0"
INK = "#17212b"
GREY = "#8c8c8c"
SOFT_GRID = "rgba(140,140,140,0.25)"
# Fixed order and colour for each continent.
REGION_COLORS = {
    "Asia": "#257de0",
    "North America": "#f47230",
    "Europe": "#00b894",
    "Oceania": "#f2a600",
    "South America": "#ee7fac",
    "Africa": "#008a17",
}


def _style(figure: go.Figure, height: int) -> go.Figure:
    figure.update_layout(
        height=height,
        margin={"l": 10, "r": 10, "t": 40, "b": 10},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    figure.update_xaxes(showgrid=False)
    figure.update_yaxes(gridcolor=SOFT_GRID, zeroline=False)
    return figure


def _fade(color: str, opacity: float) -> str:
    red, green, blue = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return f"rgba({red},{green},{blue},{opacity})"


def plot_year(forecast: pd.DataFrame, month: pd.Timestamp, color: str) -> go.Figure:
    """Next 12 months as stops of a line, compared with the same month one year before."""
    stops = list(range(len(forecast)))
    chosen = [date == month for date in forecast.index]
    figure = go.Figure()
    figure.add_bar(
        x=stops, y=forecast["forecast"], name="Forecast", width=0.56,
        marker={"color": [color if here else _fade(color, 0.35) for here in chosen]},
        customdata=list(zip(forecast.index.strftime("%B %Y"), forecast["low"], forecast["high"], forecast["naive"])),
        hovertemplate="<b>%{customdata[0]}</b><br>Forecast: %{y:,.0f}<br>Likely range: %{customdata[1]:,.0f} to "
        "%{customdata[2]:,.0f}<br>One year before: %{customdata[3]:,.0f}<extra></extra>",
        # Keep our own colours when a bar is clicked.
        selected={"marker": {"opacity": 1}}, unselected={"marker": {"opacity": 1}},
    )
    # One short line per month, as wide as the bar on any screen (None = gap).
    figure.add_scatter(
        x=[x for stop in stops for x in (stop - 0.36, stop + 0.36, None)],
        y=[y for value in forecast["naive"] for y in (value, value, None)],
        mode="lines", name="Same month one year before (real)", hoverinfo="skip", line={"width": 3, "color": INK},
    )
    # Values are written above both the bar and the black line.
    tops = forecast[["forecast", "naive"]].max(axis=1)
    for stop, top, value in zip(stops, tops, forecast["forecast"]):
        figure.add_annotation(
            x=stop, y=top, text=f"{value / 1000:,.0f}k", showarrow=False, yshift=12, font={"color": INK, "size": 13}
        )
    figure = _style(figure, 300)
    figure.update_xaxes(
        fixedrange=True, tickfont={"size": 12, "color": INK}, tickangle=0, range=[-0.5, len(stops) - 0.5],
        tickvals=stops, ticktext=[f"{date:%b}" for date in forecast.index],
    )
    figure.update_yaxes(visible=False, fixedrange=True, range=[0, 1.14 * tops.max()])
    figure.update_layout(clickmode="event+select", margin={"l": 0, "r": 0})
    return figure


def plot_check(check: pd.DataFrame, color: str) -> go.Figure:
    """Final test: what was forecast a year ago, and what happened."""
    figure = go.Figure()
    figure.add_scatter(x=check.index, y=check["high"], mode="lines", line_width=0, showlegend=False, hoverinfo="skip")
    figure.add_scatter(
        x=check.index, y=check["low"], mode="lines", line_width=0, fill="tonexty", fillcolor=_fade(color, 0.2),
        name="Likely range (80%)", customdata=check["high"], hovertemplate="%{y:,.0f} to %{customdata:,.0f}",
    )
    figure.add_scatter(
        x=check.index, y=check["forecast"], mode="lines+markers", name="Forecast made a year ago",
        line={"color": color, "width": 3}, marker_size=8, hovertemplate="%{y:,.0f}",
    )
    figure.add_scatter(
        x=check.index, y=check["actual"], mode="lines+markers", name="Reality",
        line={"color": INK, "width": 3}, marker_size=8, hovertemplate="%{y:,.0f}",
    )
    figure = _style(figure, 380)
    figure.update_layout(hovermode="x unified")
    figure.update_xaxes(hoverformat="%B %Y", tickformat="%b<br>%Y", dtick="M2", fixedrange=True)
    figure.update_yaxes(title="Visitors per month", rangemode="tozero", tickformat="~s", fixedrange=True)
    return figure


def plot_region_year(region: pd.DataFrame, color: str) -> go.Figure:
    """Nights in one prefecture over the next 12 months, with the 80% interval."""
    figure = go.Figure(
        go.Bar(
            x=region.index, y=region["nights"], marker_color=color, width=0.6 * 30 * 86_400_000,
            error_y={
                "type": "data", "array": region["high"] - region["nights"], "arrayminus": region["nights"] - region["low"],
                "color": GREY, "thickness": 1.5, "width": 4,
            },
            customdata=region[["low", "high"]],
            hovertemplate="%{x|%B %Y}: %{y:,.0f} nights<br>Likely range: %{customdata[0]:,.0f} to %{customdata[1]:,.0f}"
            "<extra></extra>",
        )
    )
    figure = _style(figure, 260)
    figure.update_layout(margin_t=10)
    figure.update_xaxes(tickformat="%b", dtick="M1", fixedrange=True)
    figure.update_yaxes(title="Nights per month", tickformat="~s", fixedrange=True)
    return figure


def plot_region_share(share: pd.DataFrame) -> go.Figure:
    """Share of each continent, one bar per year."""
    figure = go.Figure()
    for name, color in REGION_COLORS.items():
        figure.add_bar(
            x=share.index, y=share[name], name=name, marker_color=color, hovertemplate="%{y:.1f}%"
        )
    figure.update_layout(barmode="stack", bargap=0.2, hovermode="x unified")
    figure.update_xaxes(dtick=2)
    figure.update_yaxes(range=[0, 100], ticksuffix="%")
    return _style(figure, 420)


def plot_origin_change(share: pd.DataFrame, before: int, after: int, count: int) -> go.Figure:
    """Share of the main origins, compared between two years."""
    top = share.loc[after].nlargest(count).index[::-1]
    start, end = share.loc[before, top], share.loc[after, top]
    figure = go.Figure()
    for name in top:
        figure.add_scatter(
            x=[start[name], end[name]], y=[name, name], mode="lines",
            line={"color": SOFT_GRID, "width": 3}, showlegend=False, hoverinfo="skip",
        )
    for values, year, color in ((start, before, GREY), (end, after, BLUE)):
        figure.add_scatter(
            x=values, y=top, mode="markers", name=str(year), marker={"color": color, "size": 12},
            hovertemplate=f"%{{y}}, {year}: %{{x:.1f}}%<extra></extra>",
        )
    for name in top:
        figure.add_annotation(
            x=max(start[name], end[name]), y=name, text=f"{start[name]:.1f}% → {end[name]:.1f}%",
            showarrow=False, xanchor="left", xshift=12, font_color=INK,
        )
    figure = _style(figure, 110 + 30 * count)
    figure.update_xaxes(range=[0, max(start.max(), end.max()) * 1.25], ticksuffix="%", showgrid=True, gridcolor=SOFT_GRID)
    figure.update_yaxes(showgrid=False)
    return figure


def plot_seasonality(index: pd.Series) -> go.Figure:
    """Month x year heatmap; 100 is the average month of the year."""
    table = index.dropna().to_frame("value").assign(year=lambda t: t.index.year, month=lambda t: t.index.month)
    # 2020-2022: borders were closed, there is no season to read.
    table = table[~table["year"].between(2020, 2022)].pivot(index="year", columns="month", values="value")
    figure = go.Figure(
        go.Heatmap(
            z=table, x=MONTH_NAMES, y=[str(year) for year in table.index], zmin=40, zmid=100, zmax=160,
            colorscale=[[0, "#257de0"], [0.5, "#efefef"], [1, "#ec4647"]], xgap=2, ygap=2,
            colorbar={"title": "Index", "thickness": 12},
            hovertemplate="%{x} %{y}: %{z:.0f}<extra></extra>",
        )
    )
    figure = _style(figure, 560)
    figure.update_yaxes(type="category", autorange="reversed", showgrid=False)
    return figure
