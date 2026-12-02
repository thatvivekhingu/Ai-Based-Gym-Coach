import base64
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components


def _embed_gallery_images(html: str, images_dir: Path) -> str:
    """Replace relative ./images/i*.jpg paths with base64 data URIs for Streamlit iframe rendering."""
    for idx in range(1, 7):
        img_file = images_dir / f"i{idx}.jpg"
        if img_file.exists():
            b64 = base64.b64encode(img_file.read_bytes()).decode("utf-8")
            html = html.replace(
                f"./images/i{idx}.jpg",
                f"data:image/jpeg;base64,{b64}",
            )
    return html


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

    # Full-bleed dark styling for the Streamlit wrapper around the landing page
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #0a0a0a !important;
            background-image: none !important;
        }
        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stDecoration"],
        [data-testid="stSidebar"],
        [data-testid="stSidebarCollapsedControl"] {
            display: none !important;
        }
        .block-container {
            max-width: 100% !important;
            padding: 0 !important;
            margin: 0 !important;
        }
        iframe[title="streamlit.components.v1.html_v1"],
        [data-testid="stIFrame"] {
            display: block !important;
            width: 100% !important;
            border: none !important;
        }
        .st-key-landing_start_workout_trigger {
            position: fixed !important;
            left: -9999px !important;
            top: -9999px !important;
            opacity: 0 !important;
            height: 0 !important;
            overflow: hidden !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Hidden native Streamlit trigger button so the hero CTA can switch pages reliably without iframe sandbox blocks
    if st.button("START_WORKOUT_TRIGGER", key="landing_start_workout_trigger"):
        st.query_params["page"] = "workout"
        st.rerun()

    # Inline CSS into index.html instead of external stylesheet link
    inline_style = f"""
    <style>
        {css}
        html, body {{
            background-color: #0a0a0a !important;
            margin: 0;
            padding: 0;
            overflow-x: hidden;
        }}
        .hero {{
            min-height: 780px !important;
        }}
    </style>
    """
    html = html.replace('<link rel="stylesheet" href="style.css" />', inline_style)

    # Embed gallery images as base64 data URIs so they render inside Streamlit's iframe
    html = _embed_gallery_images(html, LANDING_DIR / "images")

    interaction_script = """
    <script>
        function resizeFrame() {
            try {
                if (window.frameElement) {
                    const h = document.body.scrollHeight;
                    window.frameElement.style.height = h + "px";
                    window.frameElement.setAttribute("height", String(h));
                    if (window.frameElement.parentElement) {
                        window.frameElement.parentElement.style.height = h + "px";
                    }
                }
            } catch (e) {}
        }

        // Trigger the native Streamlit button in parent document on START WORKOUT click
        const ctaBtn = document.getElementById("cta-button");
        if (ctaBtn) {
            ctaBtn.addEventListener("click", function (e) {
                e.preventDefault();
                try {
                    const parentDoc = window.parent.document;
                    const trigger = Array.from(parentDoc.querySelectorAll("button"))
                        .find(function (btn) {
                            return btn.innerText && btn.innerText.includes("START_WORKOUT_TRIGGER");
                        });
                    if (trigger) {
                        trigger.click();
                        return;
                    }
                } catch (err) {}
                window.open("?page=workout", "_blank");
            });
        }

        // Smooth scroll the actual scrollable Streamlit ancestor for #anchor links (e.g. WATCH DEMO)
        document.querySelectorAll('a[href^="#"]').forEach(function (link) {
            link.addEventListener("click", function (e) {
                const targetId = this.getAttribute("href").slice(1);
                const targetEl = document.getElementById(targetId);
                if (!targetEl) return;
                e.preventDefault();
                try {
                    const rect = targetEl.getBoundingClientRect();
                    const frameEl = window.frameElement;
                    const frameTop = frameEl ? frameEl.getBoundingClientRect().top : 0;
                    const parentDoc = window.parent.document;

                    let scrolled = false;
                    let el = frameEl;
                    while (el && el !== parentDoc.documentElement) {
                        el = el.parentElement;
                        if (!el) break;
                        const st = window.parent.getComputedStyle(el);
                        if ((st.overflowY === "auto" || st.overflowY === "scroll") && el.scrollHeight > el.clientHeight + 10) {
                            const dest = Math.max(0, el.scrollTop + frameTop + rect.top - 40);
                            el.scrollTo({ top: dest, behavior: "smooth" });
                            scrolled = true;
                            break;
                        }
                    }
                    if (!scrolled) {
                        const dest = Math.max(0, window.parent.scrollY + frameTop + rect.top - 40);
                        window.parent.scrollTo({ top: dest, behavior: "smooth" });
                    }
                } catch (err) {
                    targetEl.scrollIntoView({ behavior: "smooth", block: "start" });
                }
            });
        });

        window.addEventListener("load", resizeFrame);
        window.addEventListener("resize", resizeFrame);
        setTimeout(resizeFrame, 300);
        setTimeout(resizeFrame, 1000);
    </script>
    </body>
    """
    page = html.replace("</body>", interaction_script)

    components.html(page, height=3400, scrolling=False)
