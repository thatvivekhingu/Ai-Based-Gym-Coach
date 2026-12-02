import base64
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

from services.persistence.exercise_repository import (
    get_or_create_user,
    migrate_legacy_user_id,
)


def _get_gym_bg_css() -> str:
    """Return CSS background-image value using the classic dark gym equipment photo."""
    return 'url("https://images.unsplash.com/photo-1534438327276-14e5300c3a48?auto=format&fit=crop&w=1920&q=80")'


def render_login_wall():
    # 1. Check existing session
    current_id = st.session_state.get("user_id")

    if current_id is not None:
        if isinstance(current_id, int):
            return True

        username = st.session_state.get("username")

        if username:
            user = get_or_create_user(username)
            legacy_id = f"user_{username.lower().replace(' ', '_')}"
            migrate_legacy_user_id(legacy_id, user["id"])
            st.session_state["user_id"] = int(user["id"])
            return True

    bg_url = _get_gym_bg_css()

    # 2. Custom Styling (Gym background + Landing Page palette + Friendly rounded UI)
    st.markdown(
        f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

html, body, [class*="css"], .stApp {{
    font-family: 'Plus Jakarta Sans', sans-serif !important;
    color: #F8FAFC !important;
}}

.stApp {{
    background-color: #0a0a0a !important;
    background-image:
        radial-gradient(circle at 50% 10%, rgba(245, 166, 35, 0.16), transparent 50%),
        radial-gradient(circle at 85% 85%, rgba(0, 212, 255, 0.10), transparent 45%),
        linear-gradient(180deg, rgba(6, 6, 8, 0.86) 0%, rgba(6, 6, 8, 0.95) 100%),
        {bg_url} !important;
    background-size: cover !important;
    background-position: center !important;
    background-attachment: fixed !important;
}}

[data-testid="stHeader"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stHeaderActionElements"],
[data-testid="stBottom"] {{
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
}}

[data-testid="stIFrame"] {{
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    width: 1px !important;
    height: 1px !important;
    min-height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    opacity: 0 !important;
    pointer-events: none !important;
    overflow: hidden !important;
}}

.block-container {{
    position: fixed !important;
    inset: 0 !important;
    margin: auto !important;
    max-width: 500px !important;
    width: 100% !important;
    height: fit-content !important;
    max-height: 100vh !important;
    padding: 0 1.5rem !important;
    overflow: visible !important;
    z-index: 10 !important;
}}

html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
    height: 100vh !important;
    max-height: 100vh !important;
    overflow: hidden !important;
}}

[data-testid="stVerticalBlock"] {{
    gap: 0.45rem !important;
}}

.login-brand {{
    text-align: center;
    margin-bottom: 6px;
}}

.login-tag {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: #f5a623;
    background: rgba(245, 166, 35, 0.10);
    border: 1px solid rgba(245, 166, 35, 0.30);
    border-radius: 999px;
    padding: 5px 14px;
    margin-bottom: 10px;
}}

.login-tag-dot {{
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #f5a623;
    display: inline-block;
}}

.brand-title {{
    font-family: 'Instrument Serif', serif !important;
    font-size: clamp(36px, 4.4vw, 46px) !important;
    font-weight: 400 !important;
    color: #FFFFFF !important;
    margin: 0 0 6px 0 !important;
    line-height: 1.08 !important;
    letter-spacing: -0.01em;
}}

.brand-accent {{
    font-style: italic;
    background: linear-gradient(135deg, #f5a623 0%, #00d4ff 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}}

.brand-sub {{
    font-size: 14px;
    color: #CBD5E1;
    margin: 0;
}}

[data-testid="stForm"] {{
    background: rgba(16, 18, 24, 0.86) !important;
    backdrop-filter: blur(18px) !important;
    border: 1px solid rgba(255, 255, 255, 0.12) !important;
    border-radius: 16px !important;
    padding: 20px 24px 18px !important;
    box-shadow: 0 24px 60px rgba(0, 0, 0, 0.65) !important;
}}

.form-heading {{
    font-size: 20px;
    font-weight: 700;
    color: #FFFFFF;
    margin-bottom: 3px;
}}

.form-hint {{
    font-size: 13px;
    color: #94A3B8;
    margin-bottom: 16px;
}}

[data-testid="stWidgetLabel"] p {{
    color: #E2E8F0 !important;
    font-weight: 600 !important;
    font-size: 13px !important;
}}

.stTextInput [data-baseweb="input"] {{
    background: rgba(10, 12, 16, 0.9) !important;
    border: 1px solid rgba(255, 255, 255, 0.15) !important;
    border-radius: 10px !important;
    min-height: 46px !important;
    padding: 0 4px !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}}

.stTextInput [data-baseweb="input"]:focus-within {{
    border-color: #f5a623 !important;
    box-shadow: 0 0 0 2px rgba(245, 166, 35, 0.22) !important;
}}

.stTextInput input {{
    background: transparent !important;
    color: #FFFFFF !important;
    border: none !important;
    box-shadow: none !important;
    min-height: 44px !important;
    font-size: 14px !important;
    padding: 0 10px !important;
}}

.stTextInput input::placeholder {{
    color: #64748B !important;
}}

div[data-baseweb="select"] > div {{
    background: rgba(10, 12, 16, 0.9) !important;
    border: 1px solid rgba(255, 255, 255, 0.15) !important;
    border-radius: 10px !important;
    min-height: 46px !important;
}}

div[data-baseweb="select"] * {{
    color: #FFFFFF !important;
}}

div[data-testid="stFormSubmitButton"] > button {{
    width: 100% !important;
    min-height: 48px !important;
    background: linear-gradient(135deg, #f5a623 0%, #f59e0b 100%) !important;
    border: none !important;
    border-radius: 10px !important;
    font-size: 15px !important;
    font-weight: 700 !important;
    margin-top: 10px !important;
    box-shadow: 0 8px 24px -4px rgba(245, 166, 35, 0.4) !important;
    transition: all 0.2s ease !important;
}}

div[data-testid="stFormSubmitButton"] p {{
    color: #09090B !important;
    font-weight: 700 !important;
}}

div[data-testid="stFormSubmitButton"] > button:hover {{
    background: linear-gradient(135deg, #ffc04d 0%, #f5a623 100%) !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 12px 28px -4px rgba(245, 166, 35, 0.55) !important;
}}

.login-perks {{
    display: flex;
    justify-content: center;
    gap: 18px;
    flex-wrap: wrap;
    margin-top: 4px;
    font-size: 12px;
    color: #94A3B8;
}}

.login-perks span b {{
    color: #f5a623;
}}

.st-key-login_back_home {{
    position: fixed !important;
    top: 20px !important;
    left: 24px !important;
    width: auto !important;
    z-index: 999 !important;
}}

.st-key-login_back_home button,
.st-key-login_back_home button p {{
    white-space: nowrap !important;
}}

.st-key-login_back_home button {{
    background: rgba(16, 18, 24, 0.65) !important;
    backdrop-filter: blur(10px) !important;
    border: 1px solid rgba(255, 255, 255, 0.14) !important;
    color: #CBD5E1 !important;
    font-size: 12px !important;
    font-weight: 500 !important;
    text-transform: none !important;
    letter-spacing: 0.02em !important;
    border-radius: 999px !important;
    padding: 0.4rem 0.95rem !important;
    min-height: 36px !important;
    width: auto !important;
}}

.st-key-login_back_home button:hover,
.st-key-login_back_home button:hover p {{
    color: #f5a623 !important;
    border-color: rgba(245, 166, 35, 0.5) !important;
}}

@media (max-width: 640px) {{
    html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
        height: auto !important;
        max-height: none !important;
        overflow-y: auto !important;
    }}
    .block-container {{
        position: relative !important;
        inset: auto !important;
        max-height: none !important;
        padding: 4.2rem 1rem 1.5rem !important;
    }}
    .st-key-login_back_home {{
        top: 12px !important;
        left: 12px !important;
    }}
    .brand-title {{
        font-size: clamp(30px, 8.5vw, 38px) !important;
    }}
    [data-testid="stForm"] {{
        padding: 20px 18px 18px !important;
    }}
    .login-perks {{
        gap: 8px 14px;
        font-size: 11px;
    }}
}}
</style>
""",
        unsafe_allow_html=True,
    )

    # Reset scroll to top across all Streamlit scroll containers
    components.html(
        """
        <script>
        function resetScroll() {
            try {
                const pDoc = window.parent.document;
                const brand = pDoc.querySelector(".login-brand");
                if (brand) {
                    brand.scrollIntoView({ block: "start" });
                }
                pDoc.querySelectorAll("*").forEach(function (el) {
                    if (el.scrollTop && el.scrollTop > 0) {
                        el.scrollTop = 0;
                    }
                });
                window.parent.scrollTo(0, 0);
            } catch (e) {}
        }
        resetScroll();
        setTimeout(resetScroll, 50);
        setTimeout(resetScroll, 150);
        setTimeout(resetScroll, 350);
        setTimeout(resetScroll, 700);
        </script>
        """,
        height=0,
    )

    # 3. Branding Section
    st.markdown(
        '<div class="login-brand">'
        '<div class="login-tag"><span class="login-tag-dot"></span><span>AI Based · Real-Time · Gym Coach</span></div>'
        '<h1 class="brand-title">AI Based <span class="brand-accent">Gym Coach</span></h1>'
        "</div>",
        unsafe_allow_html=True,
    )

    # 4. Login Form
    with st.form("login_form", clear_on_submit=False):
        st.markdown(
            '<div class="form-heading">Welcome Back 👋</div>'
            '<div class="form-hint">Enter your name and fitness goal to personalize your session.</div>',
            unsafe_allow_html=True,
        )

        username = st.text_input("Username", placeholder="Enter your username")

        workout_goal = st.selectbox(
            "What's your fitness goal?",
            options=[
                "💪 Muscle Building",
                "🔥 Weight Loss",
                "🏋️ Strength",
                "⚡ General Fitness",
            ],
            index=0,
            key="login_workout_goal",
        )

        submit_button = st.form_submit_button("Start Workout ➔", use_container_width=True)

    st.markdown(
        '<div class="login-perks">'
        "<span><b>✓</b> Live Pose Tracking</span>"
        "<span><b>✓</b> AI Voice Coach</span>"
        "<span><b>✓</b> Rep & Form Analytics</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    if st.button("← Home", key="login_back_home"):
        st.query_params["page"] = "home"
        st.rerun()

    # 5. Form Processing
    if submit_button:
        clean_user = username.strip()
        if not clean_user:
            st.error("Please enter a username to continue.")
            return False

        st.session_state["username"] = clean_user
        legacy_id = f"user_{clean_user.lower().replace(' ', '_')}"
        user = get_or_create_user(clean_user)
        migrate_legacy_user_id(legacy_id, user["id"])

        st.session_state["user_id"] = int(user["id"])
        st.session_state["workout_goal"] = workout_goal
        st.session_state["workout_started"] = False
        st.rerun()

    return False
