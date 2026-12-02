
import streamlit as st
import streamlit.components.v1 as components
from pathlib import Path

st.set_page_config(page_title="AI Gym Coach", layout="wide")

st.title("AI Gym Coach - Landing Page Preview")

BASE_DIR = Path(__file__).parent
LANDING_DIR = BASE_DIR / "landing_page"

html_file = LANDING_DIR / "index.html"
css_file = LANDING_DIR / "style.css"

# Check files
if not html_file.exists():
    st.error(f"HTML file not found: {html_file}")
    st.stop()

if not css_file.exists():
    st.error(f"CSS file not found: {css_file}")
    st.stop()

html = html_file.read_text(encoding="utf-8")
css = css_file.read_text(encoding="utf-8")

if not html.strip():
    st.error("index.html is empty. Paste your HTML code first.")
    st.stop()

st.success("HTML and CSS files loaded successfully!")

page = f"""
<html>
<head>
<meta charset="UTF-8">
<style>{css}</style>
</head>
<body>
{html}
</body>
</html>
"""

components.html(page, height=1200, scrolling=True)
