# SPDX-FileCopyrightText: openmod-tracker contributors
#
# SPDX-License-Identifier: MIT


"""Streamlit app test suite."""

import datetime
import logging
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = Path("website").absolute()
MAIN_PAGE = "⚡️_Tool_Repository_Metrics.py"
DEEP_DIVE_PAGE = "pages/🔍_Tool_Deep_Dive.py"
TOOL_URL = "https://github.com/pypsa/pypsa"
TOOL_NAME = "PyPSA"

# Add to PATH so that the relative import of `util.py` works in the app
sys.path.append(str(APP_PATH))


def get_file_paths() -> list[str]:
    """Get a list of file paths for the main page + each page in the pages folder."""
    page_folder = APP_PATH / "pages"
    page_files = page_folder.glob("*.py")
    file_paths = [str(file.absolute().relative_to(APP_PATH)) for file in page_files]
    return [MAIN_PAGE] + file_paths


@pytest.mark.limit_memory("500 MB", current_thread_only=True)
@pytest.mark.parametrize("file_path", get_file_paths())
def test_smoke_page(file_path):
    """Basic test to check against memory limits."""
    at = AppTest.from_file(APP_PATH / file_path, default_timeout=100).run()
    assert not at.exception


class TestMainPageSessionState:
    """Test main page with different session states."""

    @pytest.fixture(scope="class")
    def main_page_app(self) -> AppTest:
        """Create main page app instance."""
        return AppTest.from_file(APP_PATH / MAIN_PAGE, default_timeout=100).run()

    @pytest.mark.parametrize(
        "toggle_key",
        [
            "Docs",
            "Dependents",
            "1 Month Downloads",
            "Category",
            "Stars",
            "Contributors",
            "DDS",
            "Forks",
        ],
    )
    def test_nan_filter_toggles(self, main_page_app: AppTest, toggle_key: str):
        """Test toggling NaN filters for columns that actually have missing data."""
        at = main_page_app
        # Find the toggle by key (only exists if column has missing data)
        try:
            toggle = at.toggle(key=f"exclude_nan_{toggle_key}")
            at = toggle.set_value(True).run()
        except KeyError:
            # Toggle doesn't exist because column has no missing data
            pytest.skip(f"Toggle {toggle_key} not present (no missing data)")

    @pytest.mark.parametrize(
        "key",
        ["Stars", "Contributors", "DDS", "Forks", "Dependents", "1 Month Downloads"],
    )
    def test_range_sliders(self, main_page_app: AppTest, key: str):
        """Test adjusting each range slider."""
        at = main_page_app
        slider_key = f"slider_{key}"
        slider = at.slider(key=slider_key)

        # For numeric sliders, work directly with the numeric values
        min_val, max_val = slider.min, slider.max
        quarter = (max_val - min_val) / 4
        new_range = (min_val + quarter, max_val - quarter)

        # Set to a subset of the range
        at = slider.set_value(new_range).run()
        # Get slider again after rerun
        slider = at.slider(key=slider_key)
        # Reset to full range
        slider.set_value((min_val, max_val)).run()

    @pytest.mark.parametrize("key", ["Created", "Updated"])
    def test_range_sliders_dt(self, main_page_app: AppTest, key: str):
        """Test adjusting each datetime range slider."""
        at = main_page_app
        slider_key = f"slider_{key}"
        slider = at.slider(key=slider_key)

        # For date sliders, need to convert min/max to date objects
        # (AppTest returns timestamp floats but expects date objects for set_value)

        min_val = datetime.date.fromtimestamp(slider.min / 1_000_000)
        max_val = datetime.date.fromtimestamp(slider.max / 1_000_000)
        days_range = (max_val - min_val).days
        quarter_days = days_range // 4
        new_range = (
            min_val + datetime.timedelta(days=quarter_days),
            max_val - datetime.timedelta(days=quarter_days),
        )
        # Set to a subset of the range
        at = slider.set_value(new_range).run()
        # Get slider again after rerun
        slider = at.slider(key=slider_key)
        # Reset to full range
        slider.set_value((min_val, max_val)).run()

    @pytest.mark.parametrize(
        "multiselect_key", ["multiselect_Category", "multiselect_Language"]
    )
    def test_categorical_multiselects(
        self, main_page_app: AppTest, multiselect_key: str
    ):
        """Test categorical multiselect filters."""
        at = main_page_app
        multiselect = at.multiselect(key=multiselect_key)
        # Select just first option
        at = multiselect.set_value([multiselect.options[0]]).run()
        # Get multiselect again after rerun
        multiselect = at.multiselect(key=multiselect_key)
        # Reset to all options
        multiselect.set_value(multiselect.options).run()

    def test_proprietary_language_toggle(self, main_page_app: AppTest):
        """Test the proprietary language exclusion toggle."""
        at = main_page_app
        toggle = at.toggle(key="exclude_proprietary")
        # Toggle off (include proprietary)
        at = toggle.set_value(False).run()
        # Get toggle again after rerun
        toggle = at.toggle(key="exclude_proprietary")
        # Toggle back on (exclude proprietary)
        toggle.set_value(True).run()

    def test_custom_scoring_toggle(self, main_page_app: AppTest):
        """Test toggling custom scoring on and off."""
        at = main_page_app
        at = at.toggle(key="score_toggle").set_value(True).run()
        at = at.selectbox(key="scoring_method").set_value("min-max").run()
        at = at.selectbox(key="scoring_method").set_value("rank").run()
        at.toggle(key="score_toggle").set_value(False).run()
        assert not at.exception

    @pytest.mark.parametrize(
        "column",
        ["Stars", "Contributors", "DDS", "Forks", "Dependents", "1 Month Downloads"],
    )
    def test_scoring_weights(self, main_page_app: AppTest, column: str):
        """Test adjusting scoring weights for each metric."""
        at = main_page_app.toggle(key="score_toggle").set_value(True).run()
        at = at.number_input(key=f"scoring_{column}").set_value(0.8).run()
        assert not at.exception


@pytest.fixture
def main_app() -> AppTest:
    """Create a fresh main page app instance."""
    return AppTest.from_file(APP_PATH / MAIN_PAGE, default_timeout=100).run()


@pytest.fixture
def deep_dive_app() -> AppTest:
    """Create a deep-dive page app instance with a tool selected via the query parameter."""
    at = AppTest.from_file(APP_PATH / DEEP_DIVE_PAGE, default_timeout=100)
    at.query_params["tool"] = TOOL_URL
    return at.run()


def test_proprietary_language_can_be_deselected(main_app: AppTest):
    """With proprietary languages included, a deselected proprietary language stays deselected."""
    at = main_app.toggle(key="exclude_proprietary").set_value(False).run()
    languages = at.multiselect(key="multiselect_Language").value
    assert "matlab" in languages
    at.multiselect(key="multiselect_Language").set_value(
        [i for i in languages if i != "matlab"]
    ).run()
    at.run()
    assert "matlab" not in at.multiselect(key="multiselect_Language").value


def test_reset_filters(main_app: AppTest):
    """The reset button restores filters to their defaults and keeps the selected tool."""
    at = main_app
    default_languages = at.multiselect(key="multiselect_Language").value
    at.session_state["selected_tool"] = TOOL_URL
    at.multiselect(key="multiselect_Language").set_value(["julia"]).run()
    at.toggle(key="exclude_nan_Docs").set_value(True).run()

    at.button(key="reset_filters").click().run()

    assert at.multiselect(key="multiselect_Language").value == default_languages
    assert not at.toggle(key="exclude_nan_Docs").value
    assert at.success[0].value == f"**{TOOL_NAME}** selected for deep-dive"


def test_score_weights_survive_toggle(
    main_app: AppTest, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
):
    """Score weights keep their values when the score toggle is switched off and on, without a Streamlit warning."""
    policy_logger = logging.getLogger("streamlit.elements.lib.policies")
    monkeypatch.setattr(policy_logger, "handlers", [caplog.handler])
    at = main_app.toggle(key="score_toggle").set_value(True).run()
    at.number_input(key="scoring_Stars").set_value(0.8).run()
    at.toggle(key="score_toggle").set_value(False).run()
    at.toggle(key="score_toggle").set_value(True).run()
    assert at.number_input(key="scoring_Stars").value == 0.8
    assert not caplog.records


def test_filtered_out_tool_hidden_from_deep_dive(main_app: AppTest):
    """A selected tool hidden by a filter stays selected in the table but is not shown in the deep-dive."""
    at = main_app
    at.session_state["selected_tool"] = TOOL_URL
    at.run()
    assert at.success[0].value == f"**{TOOL_NAME}** selected for deep-dive"

    at.multiselect(key="multiselect_Language").set_value(["julia"]).run()
    assert not at.success
    assert "open_deep_dive" not in [button.key for button in at.button]
    assert at.session_state["selected_tool"] == TOOL_URL

    at.switch_page(DEEP_DIVE_PAGE).run()
    assert not at.exception
    assert at.selectbox(key="tool_selector_dropdown").value is None
    assert "No tool selected" in at.info[0].value

    at.switch_page(MAIN_PAGE).run()
    assert at.multiselect(key="multiselect_Language").value == ["julia"]
    at.multiselect(key="multiselect_Language").set_value(["python"]).run()
    assert at.success[0].value == f"**{TOOL_NAME}** selected for deep-dive"

    at.switch_page(DEEP_DIVE_PAGE).run()
    assert at.selectbox(key="tool_selector_dropdown").value == TOOL_URL
    assert len(at.tabs) == 4


def test_open_deep_dive_button(main_app: AppTest):
    """The deep-dive button opens the deep-dive page for the selected tool."""
    at = main_app
    at.session_state["selected_tool"] = TOOL_URL
    at.run().button(key="open_deep_dive").click().run()
    assert not at.exception
    assert at.query_params["tool"] == [TOOL_URL]
    assert at.selectbox(key="tool_selector_dropdown").value == TOOL_URL


def test_deep_dive_without_selection():
    """Without a selected tool, the deep-dive page explains how to select one."""
    at = AppTest.from_file(APP_PATH / DEEP_DIVE_PAGE, default_timeout=100).run()
    assert not at.exception
    assert "No tool selected" in at.info[0].value
    assert not at.tabs


def test_deep_dive_sidebar_selection(main_app: AppTest):
    """Selecting a tool in the deep-dive sidebar updates the shared selection."""
    at = main_app.switch_page(DEEP_DIVE_PAGE).run()
    at.selectbox(key="tool_selector_dropdown").set_value(TOOL_URL).run()
    assert at.session_state["selected_tool"] == TOOL_URL
    assert at.query_params["tool"] == [TOOL_URL]
    assert len(at.tabs) == 4


@pytest.mark.parametrize(
    ("widget", "key", "value"),
    [
        ("date_input", "date_range_picker", "mid-pick"),
        ("date_input", "date_range_picker", "full-range"),
        ("radio", "time_resolution", "Daily"),
        ("radio", "time_resolution", "Weekly"),
        ("radio", "time_resolution", "Monthly"),
        ("toggle", "hide_bots_checkbox", False),
        ("toggle", "cumulative_toggle", False),
    ],
)
def test_deep_dive_widgets(deep_dive_app: AppTest, widget: str, key: str, value):
    """Development metric widgets rerender every tab without exceptions."""
    at = deep_dive_app
    assert not at.exception
    element = at.get(widget)
    element = next(i for i in element if i.key == f"{key}_{TOOL_URL}")
    if value == "mid-pick":
        value = (element.value[1],)
    elif value == "full-range":
        value = (element.min, element.max)
    element.set_value(value).run()
    assert not at.exception
    assert len(at.tabs) == 4
