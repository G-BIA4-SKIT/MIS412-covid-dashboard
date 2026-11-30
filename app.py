"""
app.py - Global COVID-19 Trend Dashboard built with Streamlit.

Lets a user compare up to five countries on cumulative confirmed cases,
confirmed deaths, and fatality rate. The data file global_health_data.csv
must sit in the same folder as this script.

Run locally with:  streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DATA_FILE = Path(__file__).resolve().parent / "global_health_data.csv"
MAX_COUNTRIES = 5
DEFAULT_COUNTRIES = ["United States", "Brazil"]
METRICS = ["Confirmed Cases", "Confirmed Deaths", "Fatality Rate"]

# Maps each dashboard metric to the cleaned column that holds its values.
METRIC_COLUMNS = {
    "Confirmed Cases": "Confirmed",
    "Confirmed Deaths": "Deaths",
    "Fatality Rate": "Fatality Rate",
}


# ---------------------------------------------------------------------------
# Data loading and cleaning
# ---------------------------------------------------------------------------
@st.cache_data
def load_data(path: Path) -> pd.DataFrame:
    """Read the raw CSV file into a DataFrame.

    Args:
        path: Location of the CSV file.

    Returns:
        The raw data exactly as stored in the file.
    """
    return pd.read_csv(path)


@st.cache_data
def clean_data(raw: pd.DataFrame) -> pd.DataFrame:
    """Turn raw rows into typed, validated daily records with extra metrics.

    Steps: parse dates, coerce numbers, drop incomplete or duplicate rows,
    derive daily new cases and deaths from the cumulative totals, and
    compute the fatality rate (deaths / confirmed * 100).

    Args:
        raw: DataFrame returned by load_data.

    Returns:
        Clean DataFrame sorted by country and date.
    """
    df = raw.copy()
    df.columns = [c.strip() for c in df.columns]

    # Convert types. Bad values become NaN and are removed below.
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Country"] = df["Country"].astype(str).str.strip()
    for col in ["Confirmed", "Deaths", "Recovered"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["Date", "Country", "Confirmed", "Deaths"])
    df = df.drop_duplicates(subset=["Date", "Country"])
    df = df.sort_values(["Country", "Date"]).reset_index(drop=True)

    # Daily new counts are the day-to-day change in the cumulative totals.
    # Negative changes (data corrections) are clipped to zero. The first
    # row for each country has no previous day, so its daily value is its
    # cumulative total.
    grouped = df.groupby("Country")
    df["New Cases"] = grouped["Confirmed"].diff().fillna(df["Confirmed"]).clip(lower=0)
    df["New Deaths"] = grouped["Deaths"].diff().fillna(df["Deaths"]).clip(lower=0)

    # Fatality rate as a percentage. Rows with zero cases are left empty.
    df["Fatality Rate"] = (df["Deaths"] / df["Confirmed"] * 100).where(df["Confirmed"] > 0)

    return df


def filter_data(df: pd.DataFrame, countries: list, start, end) -> pd.DataFrame:
    """Keep only the selected countries within an inclusive date range.

    Args:
        df: Cleaned DataFrame.
        countries: Country names to keep.
        start: First date to include.
        end: Last date to include.

    Returns:
        The filtered DataFrame.
    """
    in_range = df["Date"].between(pd.Timestamp(start), pd.Timestamp(end))
    return df[df["Country"].isin(countries) & in_range]


# ---------------------------------------------------------------------------
# Analysis and plotting
# ---------------------------------------------------------------------------
def plot_trends(df: pd.DataFrame, metric: str):
    """Build an interactive Plotly line chart of a cumulative metric.

    Args:
        df: Filtered DataFrame (selected countries and date range).
        metric: One of the values in METRICS.

    Returns:
        A Plotly Figure with one line per country.
    """
    column = METRIC_COLUMNS[metric]
    fig = px.line(
        df,
        x="Date",
        y=column,
        color="Country",
        title=f"Cumulative {metric} Over Time",
        labels={column: metric, "Date": "Date"},
    )
    fig.update_layout(hovermode="x unified", legend_title_text="Country")
    return fig


def build_summary_table(df: pd.DataFrame, countries: list, metric: str) -> pd.DataFrame:
    """Build a table of each country's latest cumulative value.

    The full history is used, not the slider range, so every country shows
    its most recent available date.

    Args:
        df: Cleaned DataFrame (all dates).
        countries: Selected countries.
        metric: One of the values in METRICS.

    Returns:
        DataFrame with Country, As Of, and the metric, sorted descending.
    """
    column = METRIC_COLUMNS[metric]
    latest = (
        df[df["Country"].isin(countries)]
        .sort_values("Date")
        .groupby("Country")
        .tail(1)
    )
    table = latest[["Country", "Date", column]].rename(
        columns={"Date": "As Of", column: metric}
    )
    return table.sort_values(metric, ascending=False).reset_index(drop=True)


def last_7_day_average(df: pd.DataFrame, countries: list, metric: str) -> pd.DataFrame:
    """Average each country's new daily value over its last 7 days.

    For Fatality Rate, the value is the 7-day total of new deaths divided
    by the 7-day total of new cases, as a percentage.

    Args:
        df: Cleaned DataFrame (all dates).
        countries: Selected countries.
        metric: One of the values in METRICS.

    Returns:
        DataFrame with Country and 7-Day Average columns.
    """
    rows = []
    for country in countries:
        recent = df[df["Country"] == country].sort_values("Date").tail(7)
        if recent.empty:
            continue

        if metric == "Confirmed Cases":
            value = recent["New Cases"].mean()
        elif metric == "Confirmed Deaths":
            value = recent["New Deaths"].mean()
        else:
            cases = recent["New Cases"].sum()
            value = recent["New Deaths"].sum() / cases * 100 if cases > 0 else 0.0

        rows.append({"Country": country, "7-Day Average": value})

    return pd.DataFrame(rows, columns=["Country", "7-Day Average"])


# ---------------------------------------------------------------------------
# Page layout
# ---------------------------------------------------------------------------
def main():
    """Build the page: sidebar controls, trend plot, summary table, and bar chart."""
    st.set_page_config(page_title="Global COVID-19 Dashboard", layout="wide")
    st.title("Global COVID-19 Dashboard")
    st.caption("Cumulative and daily trends for up to five countries, 2023.")

    # Load and clean the data. Stop with a clear message if the file is missing.
    try:
        raw = load_data(DATA_FILE)
    except FileNotFoundError:
        st.error(f"Data file not found: {DATA_FILE.name}. Put it in the same folder as app.py.")
        st.stop()

    df = clean_data(raw)
    if df.empty:
        st.error("No usable rows were found in the dataset after cleaning.")
        st.stop()

    # Sidebar: country selector and metric choice.
    st.sidebar.header("Controls")
    countries = st.sidebar.multiselect(
        "Countries (1 to 5)",
        options=sorted(df["Country"].unique()),
        default=DEFAULT_COUNTRIES,
        max_selections=MAX_COUNTRIES,
    )
    metric = st.sidebar.radio("Metric", METRICS)

    # Error handling: no countries selected, or too many.
    if not countries:
        st.warning("Select at least one country in the sidebar to see the dashboard.")
        st.stop()
    if len(countries) > MAX_COUNTRIES:
        st.warning(f"Select no more than {MAX_COUNTRIES} countries.")
        st.stop()

    # Date slider: limits the trend plot to a chosen range.
    min_date = df["Date"].min().date()
    max_date = df["Date"].max().date()
    start_date, end_date = st.slider(
        "Date range",
        min_value=min_date,
        max_value=max_date,
        value=(min_date, max_date),
    )
    if start_date > end_date:
        st.warning("The start date must be on or before the end date.")
        st.stop()

    # Main panel, section 1: trend plot.
    st.subheader("Trend")
    trend_df = filter_data(df, countries, start_date, end_date)
    if trend_df.empty:
        st.warning("No data for the chosen countries in this date range.")
    else:
        st.plotly_chart(plot_trends(trend_df, metric))

    # Sections 2 and 3 sit side by side: summary table and comparison chart.
    left, right = st.columns(2)

    with left:
        st.subheader("Summary (latest available date)")
        summary = build_summary_table(df, countries, metric)
        number_format = "%.2f%%" if metric == "Fatality Rate" else "%d"
        st.dataframe(
            summary,
            hide_index=True,
            column_config={
                metric: st.column_config.NumberColumn(metric, format=number_format)
            },
        )

    with right:
        st.subheader("Comparison: 7-day average of new daily values")
        averages = last_7_day_average(df, countries, metric)
        if averages.empty:
            st.info("Not enough data to compute the 7-day comparison.")
        else:
            st.bar_chart(averages.set_index("Country"))
            if metric == "Fatality Rate":
                st.caption("Fatality rate here = new deaths / new cases over the last 7 days.")

    st.caption("Source: global_health_data.csv. Recovered counts are cleaned but not charted.")


if __name__ == "__main__":
    from streamlit import runtime

    if runtime.exists():
        # Already running under "streamlit run" (locally or on Streamlit Cloud).
        main()
    else:
        # Started with the PyCharm Run button: relaunch through Streamlit.
        import sys
        from streamlit.web import cli as stcli

        sys.argv = ["streamlit", "run", __file__]
        sys.exit(stcli.main())
