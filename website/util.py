# SPDX-FileCopyrightText: openmod-tracker contributors
#
# SPDX-License-Identifier: MIT


"""Utility functions to support rendering the web app."""

import re
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

SELECTED_TOOL_KEY = "selected_tool"


def is_datetime_column(series: pd.Series) -> bool:
    """Check if a column is datetime."""
    return pd.api.types.is_datetime64_any_dtype(series)


def is_numeric_column(series: pd.Series) -> bool:
    """Check if a column is numeric."""
    return pd.api.types.is_numeric_dtype(series)


def is_categorical_column(series: pd.Series) -> bool:
    """Check if a column should be treated as categorical."""
    return isinstance(series.dtype, pd.StringDtype | pd.CategoricalDtype)


def is_list_column(series: pd.Series) -> bool:
    """Check if a column contains lists of items."""
    return all(series.dropna().apply(lambda x: isinstance(x, list)))


def nan_filter(col: pd.Series) -> pd.Series:
    """Remove rows with NaNs in column.

    Args:
        col (pd.Series): Column potentially containing NaNs

    Returns:
        pd.Series: Filtered `col`.
    """
    return col.notna()


def get_state(key, default=None):
    """Get a value from Streamlit session state, or set it to default if not present."""
    return st.session_state.get(key, default)


def set_state(key, value, subkey: str | None = None):
    """Set a value in Streamlit session state."""
    if subkey is None:
        st.session_state[key] = value
    else:
        st.session_state[key][subkey] = value


def init_state(key, default, subkey: str | None = None):
    """Initialise a key in Streamlit session state."""
    if subkey is None:
        set_state(key, get_state(key, default))
    else:
        set_state(key, get_state(key, default)[subkey], subkey)


def get_selected_tool() -> str | None:
    """Get the URL of the tool selected for the deep-dive, preferring the `tool` query parameter."""
    if "tool" in st.query_params:
        st.session_state[SELECTED_TOOL_KEY] = st.query_params["tool"]
    return st.session_state.get(SELECTED_TOOL_KEY)


def set_selected_tool(url: str | None) -> None:
    """Set the URL of the tool selected for the deep-dive and mirror it to the `tool` query parameter."""
    st.session_state[SELECTED_TOOL_KEY] = url
    if url is None:
        st.query_params.pop("tool", None)
    else:
        st.query_params["tool"] = url


@st.cache_data
def load_user_classifications(filepath: Path) -> pd.DataFrame:
    """Load user classification data.

    Args:
        filepath: Path to user_classifications.csv.

    Returns:
        pd.DataFrame: User classifications including username, company, location, classification and repos columns.
    """
    return pd.read_csv(filepath)


@st.cache_data
def load_downloads(filepath: Path) -> pd.DataFrame:
    """Load and reshape the package downloads CSV into long format.

    Args:
        filepath: Path to package_downloads.csv.

    Returns:
        pd.DataFrame: Long-format DataFrame with columns: id, display_name, html_url,
            pypi_package_url, anaconda_package_url, juliahub_package_url,
            other_source, date, downloads.
    """
    raw = pd.read_csv(filepath)
    date_cols = [c for c in raw.columns if re.match(r"^\d{4}-\d{2}$", c)]
    raw["display_name"] = raw["pypi_package_name"].fillna(raw["id"])
    long = raw.melt(
        id_vars=[
            "id",
            "display_name",
            "html_url",
            "pypi_package_url",
            "anaconda_package_url",
            "juliahub_package_url",
            "other_source",
        ],
        value_vars=date_cols,
        var_name="date",
        value_name="downloads",
    )
    long["date"] = pd.to_datetime(long["date"])
    long = long.dropna(subset=["downloads"]).copy()
    long["downloads"] = long["downloads"].astype(int)
    return long


def user_locations_map(locations: pd.Series, title: str) -> go.Figure:
    """Create a world map showing the number of users per country, styled for the active theme.

    Args:
        locations: ISO-3 country code of each user.
        title: Figure title.

    Returns:
        go.Figure: Choropleth figure.
    """
    if st.context.theme.type == "dark":
        geo_colors = {
            "landcolor": "rgb(30, 30, 35)",
            "oceancolor": "rgb(14, 17, 23)",
            "coastlinecolor": "rgb(100, 100, 100)",
            "countrycolor": "rgb(80, 80, 80)",
        }
    else:
        geo_colors = {
            "landcolor": "rgb(243, 243, 243)",
            "oceancolor": "rgb(220, 240, 255)",
            "coastlinecolor": "rgb(80, 80, 80)",
            "countrycolor": "rgb(150, 150, 150)",
        }
    counts = (
        locations.value_counts()
        .rename_axis(index="country")
        .to_frame("Number of Users")
        .reset_index()
    )
    fig = px.choropleth(
        counts,
        locations="country",
        locationmode="ISO-3",
        color="Number of Users",
        hover_name="country",
        color_continuous_scale=px.colors.sequential.Viridis,
        title=title,
    )
    fig.update_layout(
        geo=dict(
            showframe=True,
            showcoastlines=True,
            projection_type="equirectangular",
            **geo_colors,
        ),
        margin=dict(l=0, r=0, t=50, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def exclude_bot_interactions(df: pd.DataFrame, hide_bots: bool = True) -> pd.DataFrame:
    """Filter out interactions by bots.

    Removes rows where username matches common bot patterns including dependabot,
    actions, renovate, codecov, and other automated services.

    Args:
        df: DataFrame containing user interaction data with 'username' column.
        hide_bots: Whether to filter out bot interactions. Defaults to True.

    Returns:
        pd.DataFrame: Filtered DataFrame with bot interactions removed if hide_bots
            is True, otherwise returns the original DataFrame unchanged.
    """
    bot_patterns = [
        "-bot",
        r"\[bot\]",
        "actions",
        "dependabot",
        "JuliaTagBot",
        "pudlbot",
        "codebot",
        "renovate",
        "sonarqube",
        "codecov",
        "coveralls",
        "pre-commit-ci",
        "pull-request-size",
        "copilot",
        "github-advanced-security",
        "coderabbitai",
    ]
    if hide_bots:
        mask = ~df["username"].str.contains(
            "|".join(bot_patterns), case=False, na=False
        )
        df = df[mask]
    return df
