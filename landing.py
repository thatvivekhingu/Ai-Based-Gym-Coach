
import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path


def show_landing():
    BASE_DIR = Path(__file__).parent
    LANDING_DIR = BASE_DIR / "landing_page"

    html_file = LANDING_DIR / "index.html"
    css_file = LANDING_DIR / "style.css"

    if not html_file.exists():
        st.error(f"HTML file not found: {html_file}")
        return

    if not css_file.exists():
        st.error(f"CSS file not found: {css_file}")
        return

    html = html_file.read_text(encoding="utf-8")
    css = css_file.read_text(encoding="utf-8")

    if not html.strip():
        st.error("Landing page HTML is empty.")
        return

    # Remove external CSS link because CSS is embedded below
    html = html.replace(
        '<link rel="stylesheet" href="style.css" />', ""
    )

    page = f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <style>{css}</style>
    </head>
    <body>
        {html}
    </body>
    </html>
    """

    components.html(page, height=1800, scrolling=True)

    st.markdown("---")
    if st.button("START WORKOUT", type="primary", use_container_width=True):
        st.query_params["page"] = "workout"
        st.rerun()
