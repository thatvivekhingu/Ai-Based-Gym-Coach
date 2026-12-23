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
    return html


def _get_missing_google_auth_keys() -> list[str]:
    """Return list of missing or invalid [auth] / [auth.google] Streamlit Secret keys."""
    missing: list[str] = []
    try:
        auth_sec = st.secrets.get("auth", {})
        if not auth_sec:
            return ["[auth] section"]
        redir = str(auth_sec.get("redirect_uri", "") or "").strip()
        if not redir or not redir.endswith("/oauth2callback"):
            missing.append("auth.redirect_uri (must end with /oauth2callback)")
        if not str(auth_sec.get("cookie_secret", "") or "").strip():
            missing.append("auth.cookie_secret")
        provider_sec = auth_sec["google"] if "google" in auth_sec else auth_sec
        for k in ("client_id", "client_secret", "server_metadata_url"):
            if not str(provider_sec.get(k, "") or "").strip():
                missing.append(f"auth.google.{k}" if "google" in auth_sec else f"auth.{k}")
    except Exception:
        return ["[auth] section"]
    return missing


def is_google_auth_configured() -> bool:
    """Return True if all required Streamlit [auth] secrets for Google OAuth are configured."""
    return len(_get_missing_google_auth_keys()) == 0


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
        html, body {
            background-color: #0a0a0a !important;
            overflow: hidden !important;
        }
        .stApp {
            background-color: #0a0a0a !important;
            background-image: none !important;
            overflow-y: auto !important;
            overflow-x: hidden !important;
            height: 100vh !important;
        }
        [data-testid="stAppViewContainer"],
        [data-testid="stMain"] {
            background-color: #0a0a0a !important;
            background-image: none !important;
            overflow: visible !important;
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

    import json as _json

    # Hidden native Streamlit form bridge for landing-page authentication -> direct workout navigation
    with st.form("landing_auth_form"):
        st.text_input("AUTH_USER", key="landing_auth_user", label_visibility="collapsed")
        st.text_input("AUTH_GOAL", key="landing_auth_goal", label_visibility="collapsed")
        st.text_input("AUTH_META", key="landing_auth_meta", label_visibility="collapsed")
        submitted = st.form_submit_button("START_WORKOUT_TRIGGER")

    if st.button("GOOGLE_LOGIN_TRIGGER", key="google_login_btn"):
        missing_keys = _get_missing_google_auth_keys()
        if not missing_keys:
            try:
                _trigger_google_login()
            except Exception as auth_err:
                st.error(f"Google Sign-In error: {auth_err}")
        else:
            st.error(
                "Google Sign-In Secrets incomplete — missing: " + ", ".join(missing_keys)
            )

    if st.button("GOOGLE_LOGOUT_TRIGGER", key="google_logout_btn"):
        was_google = st.session_state.get("auth_provider") == "google"
        for k in ("username", "user_email", "user_picture", "user_id", "auth_provider", "google_login_pending", "stay_on_home", "workout_started"):
            st.session_state.pop(k, None)
        if was_google:
            try:
                st.logout()
            except Exception:
                st.rerun()
        else:
            st.rerun()

    if submitted:
        st.session_state.pop("stay_on_home", None)
        clean_user = st.session_state.get("landing_auth_user", "").strip()
        goal = st.session_state.get("landing_auth_goal", "").strip() or "💪 Muscle Building"
        raw_meta = st.session_state.get("landing_auth_meta", "").strip()
        meta = {}
        if raw_meta:
            try:
                meta = _json.loads(raw_meta) or {}
            except Exception:
                meta = {}

        if google_logged_in and not clean_user:
            st.session_state["workout_goal"] = goal
            st.session_state["workout_started"] = False
            st.session_state["scroll_to_top_once"] = True
            st.query_params["page"] = "workout"
            st.rerun()
        else:
            effective_user = clean_user or str(meta.get("name") or "").strip() or "Guest"
            user = get_or_create_user(effective_user)
            legacy_id = f"user_{effective_user.lower().replace(' ', '_')}"
            migrate_legacy_user_id(legacy_id, user["id"])

            st.session_state["username"] = effective_user
            st.session_state["user_id"] = int(user["id"])
            st.session_state["auth_provider"] = "google" if google_logged_in else "guest"
            st.session_state["workout_goal"] = goal
            prof = get_user_profile(int(user["id"]))
            try:
                age_val = int(meta.get("age") or prof["age"])
            except Exception:
                age_val = prof["age"]
            try:
                weight_val = float(meta.get("weight_kg") or prof["weight_kg"])
            except Exception:
                weight_val = prof["weight_kg"]
            try:
                height_val = float(meta.get("height_cm") or prof["height_cm"])
            except Exception:
                height_val = prof["height_cm"]
            phone_val = str(meta.get("phone") or prof.get("phone", "")).strip()

            upsert_user_profile(
                int(user["id"]),
                goal,
                age_val,
                weight_val,
                height_val,
                prof["daily_rep_goal"],
                phone=phone_val,
            )
            st.session_state["workout_started"] = False
            st.session_state["scroll_to_top_once"] = True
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
            overflow: visible !important;
            overflow-x: clip !important;
            height: auto !important;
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
    asset_sig = (video_path.stat().st_mtime_ns, video_path.stat().st_size) if video_path.exists() else (0, 0)
    html = _embed_media_assets(html, str(LANDING_DIR), asset_sig)

    # Inject Auth state (Google or Guest) for the landing page UI
    active_user = str(st.session_state.get("username", "") or "")
    auth_provider = str(st.session_state.get("auth_provider", "") or ("google" if google_logged_in else ""))
    g_name = active_user.replace('"', "&quot;")
    html = html.replace(
        "<body>",
        f'<body data-google-configured="{str(google_configured).lower()}" data-google-user="{g_name}" data-auth-provider="{auth_provider}">',
    )

    interaction_script = """
    <script>
        function resizeFrame() {
            try {
                if (window.frameElement) {
                    const h = Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);
                    window.frameElement.style.height = h + "px";
                    window.frameElement.setAttribute("height", String(h));
                    window.frameElement.style.overflow = "hidden";
                }
            } catch (e) {}
        }
        if (window.ResizeObserver && document.body) {
            new ResizeObserver(resizeFrame).observe(document.body);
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

        function submitLandingAuth(forcedUsername, metaObj) {
            const userInput = document.getElementById("hero-username");
            const goalSelect = document.getElementById("hero-goal");
            const errBox = document.getElementById("hero-auth-error");

            const username = (forcedUsername || (userInput ? userInput.value : "") || "Guest").trim();
            const goal = goalSelect ? goalSelect.value : "💪 Muscle Building";
            const metaJson = metaObj ? JSON.stringify(metaObj) : "";

            if (errBox) errBox.style.display = "none";

            try {
                const parentDoc = window.parent.document;
                const stUser = parentDoc.querySelector('.st-key-landing_auth_user input') || parentDoc.querySelector('input[aria-label="AUTH_USER"]');
                const stGoal = parentDoc.querySelector('.st-key-landing_auth_goal input') || parentDoc.querySelector('input[aria-label="AUTH_GOAL"]');
                const stMeta = parentDoc.querySelector('.st-key-landing_auth_meta input') || parentDoc.querySelector('input[aria-label="AUTH_META"]');
                const trigger = Array.from(parentDoc.querySelectorAll("button"))
                    .find(function (btn) {
                        return btn.innerText && btn.innerText.includes("START_WORKOUT_TRIGGER");
                    });

                if (stUser && stGoal && trigger) {
                    const loader = document.createElement("div");
                    loader.style.cssText = "position:fixed;inset:0;z-index:99999;background:rgba(10,10,12,0.94);display:flex;align-items:center;justify-content:center;color:#f5a623;font-family:sans-serif;font-size:16px;font-weight:700;letter-spacing:0.08em;";
                    loader.textContent = "LOADING WORKOUT STUDIO...";
                    document.body.appendChild(loader);
                    setReactInputValue(stUser, username);
                    setReactInputValue(stGoal, goal);
                    if (stMeta) setReactInputValue(stMeta, metaJson);
                    setTimeout(function () {
                        parentDoc.querySelectorAll("*").forEach(function (el) {
                            if (el.scrollTop && el.scrollTop > 0) el.scrollTop = 0;
                        });
                        window.parent.scrollTo(0, 0);
                        trigger.click();
                    }, 220);
                }
            } catch (err) {
                console.error(err);
            }
        }

        const ctaBtn = document.getElementById("cta-button");
        if (ctaBtn) {
            ctaBtn.addEventListener("click", function (e) {
                e.preventDefault();
                ctaBtn.disabled = true;
                ctaBtn.textContent = "OPENING EXERCISES...";
                submitLandingAuth();
            });
        }

        const guestModal = document.getElementById("guest-modal");
        const guestBtn = document.getElementById("guest-login-btn");
        const guestClose = document.getElementById("guest-modal-close");
        const guestSubmit = document.getElementById("guest-modal-submit");
        const guestName = document.getElementById("guest-name");
        const guestAge = document.getElementById("guest-age");
        const guestHeight = document.getElementById("guest-height");
        const guestWeight = document.getElementById("guest-weight");
        const guestPhone = document.getElementById("guest-phone");
        const guestErr = document.getElementById("guest-modal-error");

        if (guestBtn && guestModal) {
            guestBtn.addEventListener("click", function (e) {
                e.preventDefault();
                if (guestBtn.getAttribute("data-guest-resume") === "true") {
                    const resumeUser = document.body.getAttribute("data-google-user") || "Guest";
                    guestBtn.disabled = true;
                    guestBtn.textContent = "OPENING EXERCISES...";
                    submitLandingAuth(resumeUser);
                    return;
                }
                const heroUser = document.getElementById("hero-username");
                if (guestName && heroUser && heroUser.value.trim() && !guestName.value.trim()) {
                    guestName.value = heroUser.value.trim();
                }
                if (guestErr) guestErr.style.display = "none";
                try {
                    const frameRect = window.frameElement ? window.frameElement.getBoundingClientRect() : { top: 0 };
                    const viewportTop = Math.max(0, -frameRect.top);
                    const viewportH = (window.parent && window.parent.innerHeight) || window.innerHeight || 760;
                    const cardH = 440;
                    const topPad = Math.max(24, Math.round(viewportTop + Math.max(20, (viewportH - cardH) / 2)));
                    guestModal.style.paddingTop = topPad + "px";
                } catch (err) {}
                guestModal.style.display = "flex";
                if (guestName) guestName.focus({ preventScroll: true });
            });
        }

        if (guestClose && guestModal) {
            guestClose.addEventListener("click", function () {
                guestModal.style.display = "none";
            });
        }

        if (guestModal) {
            guestModal.addEventListener("click", function (e) {
                if (e.target === guestModal) guestModal.style.display = "none";
            });
        }

        if (guestSubmit) {
            guestSubmit.addEventListener("click", function () {
                const nameVal = (guestName ? guestName.value : "").trim();
                const ageVal = guestAge ? parseInt(guestAge.value, 10) : 22;
                const heightVal = guestHeight ? parseFloat(guestHeight.value) : NaN;
                const weightVal = guestWeight ? parseFloat(guestWeight.value) : NaN;
                const phoneVal = (guestPhone ? guestPhone.value : "").trim();
                const phoneDigits = phoneVal.replace(/[^0-9]/g, "");

                function showGuestErr(msg, focusEl) {
                    if (guestErr) {
                        guestErr.textContent = msg;
                        guestErr.style.display = "block";
                    }
                    if (focusEl) focusEl.focus({ preventScroll: true });
                }

                if (!nameVal) {
                    return showGuestErr("Please enter your name to continue.", guestName);
                }
                if (!Number.isFinite(heightVal) || heightVal < 100 || heightVal > 240) {
                    return showGuestErr("Please enter a valid height in cm (100–240).", guestHeight);
                }
                if (!Number.isFinite(weightVal) || weightVal < 25 || weightVal > 250) {
                    return showGuestErr("Please enter a valid weight in kg (25–250).", guestWeight);
                }
                if (phoneDigits.length < 10 || phoneDigits.length > 15) {
                    return showGuestErr("Please enter a valid 10-digit phone number.", guestPhone);
                }

                if (guestErr) guestErr.style.display = "none";
                guestSubmit.disabled = true;
                guestSubmit.textContent = "OPENING EXERCISES...";
                submitLandingAuth(nameVal, {
                    name: nameVal,
                    age: Number.isFinite(ageVal) ? ageVal : 22,
                    height_cm: heightVal,
                    weight_kg: weightVal,
                    phone: phoneVal
                });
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
        const authProvider = document.body.getAttribute("data-auth-provider") || "";
        if (loggedUser) {
            const userInput = document.getElementById("hero-username");
            if (userInput && !userInput.value) userInput.value = loggedUser;
            const signedBar = document.getElementById("google-signed-bar");
            const signedName = document.getElementById("google-signed-name");
            if (signedBar && signedName) {
                signedName.textContent = authProvider === "guest" ? loggedUser + " (Guest)" : loggedUser;
                signedBar.style.display = "inline-flex";
            }
            if (authProvider === "google" && googleBtn) googleBtn.style.display = "none";
            if (guestBtn && authProvider === "guest") {
                guestBtn.textContent = "CONTINUE AS " + loggedUser.toUpperCase() + " →";
                guestBtn.setAttribute("data-guest-resume", "true");
            }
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
