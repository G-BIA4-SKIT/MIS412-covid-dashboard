# MIS412 COVID Dashboard

Interactive Streamlit dashboard comparing COVID-19 cases, deaths, and fatality rate across up to 5 countries in 2023. Built for MIS 412.

**Live app:** https://gbs-mis412-covid-dashboard.streamlit.app/

## Features

- **Sidebar controls:** pick 1 to 5 countries and choose a metric (Confirmed Cases, Confirmed Deaths, or Fatality Rate)
- **Trend chart:** interactive Plotly line chart with a date range slider
- **Summary table:** latest cumulative value for each selected country, sorted highest to lowest
- **Comparison chart:** bar chart of the 7-day average of new daily values

## Files

| File | Purpose |
|------|---------|
| `app.py` | The Streamlit app |
| `requirements.txt` | Python libraries needed to run it |
| `global_health_data.csv` | Daily data for the United States, Brazil, Germany, Japan, and India (2023) |

## Run it locally

```
pip install -r requirements.txt
streamlit run app.py
```

## Built with

Python, Streamlit, Pandas, Plotly
