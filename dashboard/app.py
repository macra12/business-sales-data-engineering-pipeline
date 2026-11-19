"""Serve the offline report layout with a warehouse-backed snapshot."""
import sqlite3
from contextlib import closing
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from business_sales_pipeline.analytics import render_sales_report
from business_sales_pipeline.config import load_settings

st.set_page_config(page_title="Sales overview", layout="wide")


@st.cache_data(max_entries=2, show_spinner=False)
def report_html(path: Path, revision: tuple[int, int]) -> str:
    """Invalidate the cached report when the project's warehouse changes."""
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        return render_sales_report(connection)


database = load_settings().warehouse_path
if not database.is_file():
    st.info("Run python -m business_sales_pipeline to build the sales warehouse.")
    st.stop()

stat = database.stat()
components.html(
    report_html(database, (stat.st_mtime_ns, stat.st_size)), height=1080, scrolling=True
)
