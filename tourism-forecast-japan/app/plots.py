"""Interactive charts of the app (Plotly)."""

import pandas as pd
import plotly.graph_objects as go

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
BLUE = "#257de0"
GREY = "#8c8c8c"  # readable on light and dark backgrounds
SOFT_GRID = "rgba(140,140,140,0.25)"
SHADE = "rgba(140,140,140,0.15)"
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


def plot_forecast(history: pd.Series, forecast: pd.DataFrame, color: str, ink: str) -> go.Figure:
    """Past arrivals, forecast, 80% interval and the "same as last year" benchmark."""
    last = history.index.max()
    dates = forecast["date"]
    figure = go.Figure()
    figure.add_scatter(x=dates, y=forecast["high"], mode="lines", line_width=0, showlegend=False, hoverinfo="skip")
    figure.add_scatter(
        x=dates, y=forecast["low"], mode="lines", line_width=0, fill="tonexty", fillcolor=_fade(color, 0.22),
        name="80% interval", customdata=forecast["high"],
        hovertemplate="%{y:,.0f} to %{customdata:,.0f}",
    )
    figure.add_scatter(
        x=history.index, y=history, mode="lines", name="Actual",
        line={"color": ink, "width": 2}, hovertemplate="%{y:,.0f}",
    )
    figure.add_scatter(
        x=dates, y=forecast["naive"], mode="lines", name="Same month last year",
        line={"color": GREY, "width": 2, "dash": "dot"}, hovertemplate="%{y:,.0f}",
    )
    figure.add_scatter(
        x=dates, y=forecast["forecast"], name="Forecast", mode="lines+markers",
        line={"color": color, "width": 3}, marker_size=7, hovertemplate="%{y:,.0f}",
    )
    if history.index.min() < pd.Timestamp("2022-10-01"):
        start = max(history.index.min(), pd.Timestamp("2020-02-01"))
        figure.add_vrect(
            x0=start, x1=pd.Timestamp("2022-10-11"), fillcolor=SHADE, line_width=0, layer="below",
            annotation_text="Borders closed", annotation_position="top left",
        )
    figure.add_vline(x=last + pd.Timedelta(days=15), line_color=GREY, line_width=1)
    figure.update_layout(hovermode="x unified")
    figure.update_xaxes(hoverformat="%B %Y")
    figure.update_yaxes(title="Arrivals per month", rangemode="tozero", tickformat="~s")
    return _style(figure, 460)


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


def plot_origin_change(share: pd.DataFrame, before: int, after: int, count: int, ink: str) -> go.Figure:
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
            showarrow=False, xanchor="left", xshift=12, font_color=ink,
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
