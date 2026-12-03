import base64
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

from services.persistence.exercise_repository import (
    get_or_create_user,
    init_db,
    migrate_legacy_user_id,
)


def _embed_media_assets(html: str, landing_dir: Path) -> str:
    """Replace relative ./images/i*.jpg and videos/video.mp4 paths with base64 data URIs for Streamlit iframe."""
    images_dir = landing_dir / "images"
    for idx in range(1, 7):
        img_file = images_dir / f"i{idx}.jpg"
        if img_file.exists():
            b64 = base64.b64encode(img_file.read_bytes()).decode("utf-8")
            html = html.replace(
                f"./images/i{idx}.jpg",
                f"data:image/jpeg;base64,{b64}",
            )

    for book_img in ("book-front.jpg", "book-back.jpg"):
        book_file = images_dir / book_img
        if book_file.exists():
            b64 = base64.b64encode(book_file.read_bytes()).decode("utf-8")
            html = html.replace(
                f"./images/{book_img}",
                f"data:image/jpeg;base64,{b64}",
            )

    video_file = landing_dir / "videos" / "video.mp4"
    if video_file.exists():
        v_b64 = base64.b64encode(video_file.read_bytes()).decode("utf-8")
        html = html.replace(
            'src="videos/video.mp4"',
            f'src="data:video/mp4;base64,{v_b64}"',
        )
    return html


def show_landing():
    init_db()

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
        .stApp,
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            background-color: #0a0a0a !important;
            background-image: none !important;
            overflow-y: auto !important;
            height: auto !important;
            max-height: none !important;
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
        [data-testid="stForm"],
        .st-key-landing_auth_form {
            position: fixed !important;
            left: 0 !important;
            top: 0 !important;
            width: 1px !important;
            height: 1px !important;
            opacity: 0 !important;
            pointer-events: none !important;
            overflow: hidden !important;
            z-index: -1 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Hidden native Streamlit form bridge for landing-page authentication -> direct workout navigation
    with st.form("landing_auth_form"):
        st.text_input("AUTH_USER", key="landing_auth_user", label_visibility="collapsed")
        st.text_input("AUTH_GOAL", key="landing_auth_goal", label_visibility="collapsed")
        submitted = st.form_submit_button("START_WORKOUT_TRIGGER")

    if submitted:
        clean_user = st.session_state.get("landing_auth_user", "").strip()
        goal = st.session_state.get("landing_auth_goal", "").strip() or "💪 Muscle Building"
        if clean_user:
            user = get_or_create_user(clean_user)
            legacy_id = f"user_{clean_user.lower().replace(' ', '_')}"
            migrate_legacy_user_id(legacy_id, user["id"])

            st.session_state["username"] = clean_user
            st.session_state["user_id"] = int(user["id"])
            st.session_state["workout_goal"] = goal
            st.session_state["workout_started"] = False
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
            min-height: 660px !important;
        }}
        @media (max-width: 640px) {{
            .hero {{
                min-height: auto !important;
                padding: 84px 20px 20px !important;
            }}
        }}
    </style>
    """
    html = html.replace('<link rel="stylesheet" href="style.css" />', inline_style)

    # Embed gallery images and demo video as base64 data URIs so they render inside Streamlit's iframe
    html = _embed_media_assets(html, LANDING_DIR)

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

        function setReactInputValue(el, value) {
            el.focus();
            const parentWin = window.parent || window;
            const setter = Object.getOwnPropertyDescriptor(parentWin.HTMLInputElement.prototype, "value").set;
            setter.call(el, value);
            el.dispatchEvent(new parentWin.Event("input", { bubbles: true }));
            el.dispatchEvent(new parentWin.Event("change", { bubbles: true }));
            el.blur();
        }

        function submitLandingAuth() {
            const userInput = document.getElementById("hero-username");
            const goalSelect = document.getElementById("hero-goal");
            const errBox = document.getElementById("hero-auth-error");

            const username = userInput ? userInput.value.trim() : "";
            const goal = goalSelect ? goalSelect.value : "💪 Muscle Building";

            if (!username) {
                if (errBox) errBox.style.display = "block";
                if (userInput) {
                    userInput.style.borderColor = "#ff6b6b";
                    userInput.focus();
                }
                return;
            }
            if (errBox) errBox.style.display = "none";

            try {
                const parentDoc = window.parent.document;
                const stUser = parentDoc.querySelector('.st-key-landing_auth_user input') || parentDoc.querySelector('input[aria-label="AUTH_USER"]');
                const stGoal = parentDoc.querySelector('.st-key-landing_auth_goal input') || parentDoc.querySelector('input[aria-label="AUTH_GOAL"]');
                const trigger = Array.from(parentDoc.querySelectorAll("button"))
                    .find(function (btn) {
                        return btn.innerText && btn.innerText.includes("START_WORKOUT_TRIGGER");
                    });

                if (stUser && stGoal && trigger) {
                    setReactInputValue(stUser, username);
                    setReactInputValue(stGoal, goal);
                    setTimeout(function () {
                        parentDoc.querySelectorAll("*").forEach(function (el) {
                            if (el.scrollTop && el.scrollTop > 0) el.scrollTop = 0;
                        });
                        window.parent.scrollTo(0, 0);
                        trigger.click();
                    }, 150);
                }
            } catch (err) {
                console.error(err);
            }
        }

        const ctaBtn = document.getElementById("cta-button");
        if (ctaBtn) {
            ctaBtn.addEventListener("click", function (e) {
                e.preventDefault();
                submitLandingAuth();
            });
        }

        const heroUsername = document.getElementById("hero-username");
        if (heroUsername) {
            heroUsername.addEventListener("keydown", function (e) {
                if (e.key === "Enter") {
                    e.preventDefault();
                    submitLandingAuth();
                } else {
                    heroUsername.style.borderColor = "";
                    const errBox = document.getElementById("hero-auth-error");
                    if (errBox) errBox.style.display = "none";
                }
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
