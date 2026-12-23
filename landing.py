import base64
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

from services.persistence.exercise_repository import (
    get_or_create_user,
    get_user_profile,
    init_db,
    migrate_legacy_user_id,
    upsert_user_profile,
)


@st.cache_data(show_spinner=False)
def _embed_media_assets(html: str, landing_dir_str: str, asset_sig: tuple = ()) -> str:
    """Replace relative ./images/ and videos/video.mp4 paths with base64 data URIs (cached)."""
    landing_dir = Path(landing_dir_str)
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

    reel_file = landing_dir.parent / "static" / "videos" / "reel.mp4"
    if reel_file.exists():
        r_b64 = base64.b64encode(reel_file.read_bytes()).decode("utf-8")
        html = html.replace(
            'src="/app/static/videos/reel.mp4"',
            f'src="data:video/mp4;base64,{r_b64}"',
        )
    return html


def is_google_auth_configured() -> bool:
    """Return True if Streamlit [auth] secrets for Google OAuth are configured."""
    try:
        auth_sec = st.secrets.get("auth", {})
        if not auth_sec:
            return False
        if "google" in auth_sec:
            g = auth_sec["google"]
            return bool(g.get("client_id") and g.get("client_secret"))
        return bool(auth_sec.get("client_id") and auth_sec.get("client_secret"))
    except Exception:
        return False


def sync_google_user_to_session() -> bool:
    """If signed in via Streamlit OIDC (st.user), ensure SQLite user exists and populate session_state."""
    try:
        user_obj = getattr(st, "user", None)
        if not user_obj or not getattr(user_obj, "is_logged_in", False):
            return False
        email = str(getattr(user_obj, "email", "") or "").strip()
        name = str(getattr(user_obj, "name", "") or email or "Athlete").strip()
        db_key = email or name
        db_user = get_or_create_user(db_key)
        migrate_legacy_user_id(f"user_{name.lower().replace(' ', '_')}", int(db_user["id"]))
        st.session_state["username"] = name
        st.session_state["user_email"] = email
        st.session_state["user_picture"] = str(getattr(user_obj, "picture", "") or "")
        st.session_state["user_id"] = int(db_user["id"])
        st.session_state["auth_provider"] = "google"
        saved_profile = get_user_profile(int(db_user["id"]))
        st.session_state.setdefault("workout_goal", saved_profile["fitness_goal"])
        return True
    except Exception:
        return False


def _trigger_google_login() -> None:
    """Invoke Streamlit's OIDC login flow for Google."""
    auth_sec = st.secrets.get("auth", {})
    st.session_state["google_login_pending"] = True
    if "google" in auth_sec:
        st.login("google")
    else:
        st.login()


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
        .st-key-landing_auth_form,
        .st-key-google_login_btn,
        .st-key-google_logout_btn {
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

    google_configured = is_google_auth_configured()
    google_logged_in = sync_google_user_to_session()

    if google_logged_in and not st.session_state.get("stay_on_home", False):
        st.session_state.pop("google_login_pending", None)
        st.session_state["workout_started"] = False
        st.query_params["page"] = "workout"
        st.rerun()

    # Hidden native Streamlit form bridge for landing-page authentication -> direct workout navigation
    with st.form("landing_auth_form"):
        st.text_input("AUTH_USER", key="landing_auth_user", label_visibility="collapsed")
        st.text_input("AUTH_GOAL", key="landing_auth_goal", label_visibility="collapsed")
        submitted = st.form_submit_button("START_WORKOUT_TRIGGER")

    if st.button("GOOGLE_LOGIN_TRIGGER", key="google_login_btn"):
        if google_configured:
            _trigger_google_login()
        else:
            st.toast("Configure [auth] Google OAuth credentials in Streamlit Secrets first.", icon="⚠️")

    if st.button("GOOGLE_LOGOUT_TRIGGER", key="google_logout_btn"):
        for k in ("username", "user_email", "user_picture", "user_id", "auth_provider", "google_login_pending"):
            st.session_state.pop(k, None)
        try:
            st.logout()
        except Exception:
            st.rerun()

    if submitted:
        st.session_state.pop("stay_on_home", None)
        clean_user = st.session_state.get("landing_auth_user", "").strip()
        goal = st.session_state.get("landing_auth_goal", "").strip() or "💪 Muscle Building"
        if google_logged_in:
            st.session_state["workout_goal"] = goal
            st.session_state["workout_started"] = False
            st.query_params["page"] = "workout"
            st.rerun()
        elif clean_user:
            user = get_or_create_user(clean_user)
            legacy_id = f"user_{clean_user.lower().replace(' ', '_')}"
            migrate_legacy_user_id(legacy_id, user["id"])

            st.session_state["username"] = clean_user
            st.session_state["user_id"] = int(user["id"])
            st.session_state["auth_provider"] = "guest"
            st.session_state["workout_goal"] = goal
            prof = get_user_profile(int(user["id"]))
            upsert_user_profile(
                int(user["id"]),
                goal,
                prof["age"],
                prof["weight_kg"],
                prof["height_cm"],
                prof["daily_rep_goal"],
            )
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

    # Embed gallery images and demo video as base64 data URIs (cached across reruns, busted on asset change)
    video_path = LANDING_DIR / "videos" / "video.mp4"
    reel_path = LANDING_DIR.parent / "static" / "videos" / "reel.mp4"
    asset_sig = tuple(
        (p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else (0, 0)
        for p in (video_path, reel_path)
    )
    html = _embed_media_assets(html, str(LANDING_DIR), asset_sig)

    # Inject Google Auth state for the landing page UI
    g_name = (st.session_state.get("username", "") if google_logged_in else "").replace('"', "&quot;")
    html = html.replace(
        "<body>",
        f'<body data-google-configured="{str(google_configured).lower()}" data-google-user="{g_name}">',
    )

    interaction_script = """
    <script>
        function resizeFrame() {
            try {
                if (window.frameElement) {
                    const h = document.body.scrollHeight;
                    window.frameElement.style.height = h + "px";
                    window.frameElement.setAttribute("height", String(h));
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

        function submitLandingAuth(forcedUsername) {
            const userInput = document.getElementById("hero-username");
            const goalSelect = document.getElementById("hero-goal");
            const errBox = document.getElementById("hero-auth-error");

            const username = (forcedUsername || (userInput ? userInput.value : "") || "Guest").trim();
            const goal = goalSelect ? goalSelect.value : "💪 Muscle Building";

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

        const guestBtn = document.getElementById("guest-login-btn");
        if (guestBtn) {
            guestBtn.addEventListener("click", function (e) {
                e.preventDefault();
                submitLandingAuth("Guest");
            });
        }

        const reelVideo = document.getElementById("reel-video");
        const reelMuteBtn = document.getElementById("reel-mute-btn");
        if (reelVideo && reelMuteBtn) {
            reelMuteBtn.addEventListener("click", function (e) {
                e.preventDefault();
                e.stopPropagation();
                reelVideo.muted = !reelVideo.muted;
                reelMuteBtn.textContent = reelVideo.muted ? "🔇" : "🔊";
                if (!reelVideo.muted && reelVideo.paused) {
                    reelVideo.play().catch(function () {});
                }
            });
        }

        const googleBtn = document.getElementById("google-login-btn");
        if (googleBtn) {
            googleBtn.addEventListener("click", function (e) {
                e.preventDefault();
                const configured = document.body.getAttribute("data-google-configured") === "true";
                const errBox = document.getElementById("hero-auth-error");
                if (!configured) {
                    if (errBox) {
                        errBox.textContent = "Google Sign-In is not configured yet in Streamlit Secrets — enter a username above to continue.";
                        errBox.style.display = "block";
                    }
                    return;
                }
                try {
                    const parentDoc = window.parent.document;
                    const gTrigger = Array.from(parentDoc.querySelectorAll("button"))
                        .find(function (btn) {
                            return btn.innerText && btn.innerText.includes("GOOGLE_LOGIN_TRIGGER");
                        });
                    if (gTrigger) gTrigger.click();
                } catch (err) {
                    console.error(err);
                }
            });
        }

        const googleLogoutBtn = document.getElementById("google-logout-link");
        if (googleLogoutBtn) {
            googleLogoutBtn.addEventListener("click", function (e) {
                e.preventDefault();
                try {
                    const parentDoc = window.parent.document;
                    const outTrigger = Array.from(parentDoc.querySelectorAll("button"))
                        .find(function (btn) {
                            return btn.innerText && btn.innerText.includes("GOOGLE_LOGOUT_TRIGGER");
                        });
                    if (outTrigger) outTrigger.click();
                } catch (err) {
                    console.error(err);
                }
            });
        }

        const loggedUser = document.body.getAttribute("data-google-user");
        if (loggedUser) {
            const userInput = document.getElementById("hero-username");
            if (userInput && !userInput.value) userInput.value = loggedUser;
            const signedBar = document.getElementById("google-signed-bar");
            const signedName = document.getElementById("google-signed-name");
            if (signedBar && signedName) {
                signedName.textContent = loggedUser;
                signedBar.style.display = "inline-flex";
            }
            if (googleBtn) googleBtn.style.display = "none";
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

        // Smooth scroll the actual scrollable Streamlit ancestor for #anchor links and mouse-wheel ticks
        function getParentScrollTarget() {
            try {
                const frameEl = window.frameElement;
                const parentDoc = window.parent.document;
                let el = frameEl;
                while (el && el !== parentDoc.documentElement) {
                    el = el.parentElement;
                    if (!el) break;
                    const st = window.parent.getComputedStyle(el);
                    if ((st.overflowY === "auto" || st.overflowY === "scroll") && el.scrollHeight > el.clientHeight + 10) {
                        return { el: el, isWindow: false, frameEl: frameEl };
                    }
                }
                return { el: window.parent, isWindow: true, frameEl: frameEl };
            } catch (err) {
                return null;
            }
        }

        (function initSmoothWheel() {
            if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
            let rafId = null;
            let targetY = 0;
            let currentY = 0;
            let activeTarget = null;

            function getScrollPos(t) {
                return t.isWindow ? (t.el.scrollY || t.el.pageYOffset || 0) : t.el.scrollTop;
            }

            function getMaxScroll(t) {
                if (t.isWindow) {
                    const docEl = t.el.document.documentElement;
                    return Math.max(0, docEl.scrollHeight - t.el.innerHeight);
                }
                return Math.max(0, t.el.scrollHeight - t.el.clientHeight);
            }

            function setScrollPos(t, y) {
                if (t.isWindow) {
                    t.el.scrollTo(0, y);
                } else {
                    t.el.scrollTop = y;
                }
            }

            function step() {
                if (!activeTarget || (activeTarget.frameEl && !activeTarget.frameEl.isConnected)) {
                    rafId = null;
                    return;
                }
                const diff = targetY - currentY;
                if (Math.abs(diff) < 0.6) {
                    setScrollPos(activeTarget, targetY);
                    rafId = null;
                    return;
                }
                currentY += diff * 0.16;
                setScrollPos(activeTarget, currentY);
                rafId = window.requestAnimationFrame(step);
            }

            function onWheel(e) {
                if (e.ctrlKey || e.metaKey) return;
                const t = getParentScrollTarget();
                if (!t || (t.frameEl && !t.frameEl.isConnected)) return;
                let dy = e.deltaY;
                if (e.deltaMode === 1) dy *= 36;
                else if (e.deltaMode === 2) dy *= 400;
                if (Math.abs(dy) < 1) return;

                // Pass tiny 1:1 trackpad micro-deltas natively unless already animating
                if (e.deltaMode === 0 && Math.abs(dy) < 10 && !rafId) return;

                e.preventDefault();
                activeTarget = t;
                const maxY = getMaxScroll(t);
                if (!rafId) {
                    currentY = getScrollPos(t);
                    targetY = currentY;
                }
                targetY = Math.max(0, Math.min(maxY, targetY + dy));
                if (!rafId) {
                    rafId = window.requestAnimationFrame(step);
                }
            }

            window.addEventListener("wheel", onWheel, { passive: false });
        })();

        document.querySelectorAll('a[href^="#"]').forEach(function (link) {
            link.addEventListener("click", function (e) {
                const targetId = this.getAttribute("href").slice(1);
                const targetEl = document.getElementById(targetId);
                if (!targetEl) return;
                e.preventDefault();
                try {
                    const rect = targetEl.getBoundingClientRect();
                    const t = getParentScrollTarget();
                    const frameTop = (t && t.frameEl) ? t.frameEl.getBoundingClientRect().top : 0;
                    if (t && !t.isWindow) {
                        const dest = Math.max(0, t.el.scrollTop + frameTop + rect.top - 40);
                        t.el.scrollTo({ top: dest, behavior: "smooth" });
                    } else {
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
