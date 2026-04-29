"""
Dhwani-Sanjeevani · Streamlit Frontend
=======================================
Single-file app:  Login → Signup → Dashboard
Talks to Flask backend (app_orm.py) via REST API.

Run:
    streamlit run streamlit_app.py

Env vars (optional):
    DHWANI_API_URL   — backend base URL (default: http://localhost:5000)
"""

import os
import base64
import pandas as pd
import requests
import streamlit as st
from datetime import datetime

# ── Config ────────────────────────────────────────────────────
API_URL = os.environ.get("DHWANI_API_URL", "http://localhost:5000").rstrip("/")

st.set_page_config(
    page_title="Dhwani-Sanjeevani",
    page_icon="🫀",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Global CSS ────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
    background-color: #0b0f14;
    color: #dde6f0;
}
.main { background-color: #0b0f14; }
[data-testid="stSidebar"] { background-color: #111820; border-right: 1px solid #1e2a38; }

/* ── Auth card ── */
.auth-card {
    background: #111820;
    border: 1px solid #1e2a38;
    border-radius: 16px;
    padding: 2.2rem 2rem;
    max-width: 440px;
    margin: 0 auto;
}
.brand-block { text-align: center; margin-bottom: 1.8rem; }
.brand-block h1 {
    font-family: 'Space Mono', monospace;
    font-size: 1.5rem; font-weight: 700;
    color: #dde6f0; margin: 0.4rem 0 0.2rem;
}
.brand-block p { font-size: 0.72rem; color: #5a6a7e; letter-spacing: 0.06em; }
.heart-beat { display:inline-block; animation: hbeat 1.4s ease-in-out infinite; font-size: 2rem; }
@keyframes hbeat {
    0%,100%{transform:scale(1)} 14%{transform:scale(1.18)}
    28%{transform:scale(1)}    42%{transform:scale(1.1)} 56%{transform:scale(1)}
}

/* ── Result cards ── */
.result-card {
    border-radius: 12px; padding: 1.8rem;
    text-align: center; margin: 0.5rem 0; border: 1px solid;
}
.result-normal  { background: #041810; border-color: #0e4d22; }
.result-abnormal{ background: #1a0808; border-color: #5a1010; }
.result-label   { font-family: 'Space Mono', monospace; font-size: 2.6rem; font-weight: 700; margin: 0; }
.result-normal   .result-label  { color: #2ecc71; }
.result-abnormal .result-label  { color: #ff4d4d; }
.result-meta    { font-size: 0.9rem; color: #8b949e; margin-top: 0.5rem; }
.result-rec     {
    font-size: 0.85rem; margin-top: 1rem;
    padding: 0.8rem 1rem; border-radius: 8px;
    background: rgba(255,255,255,0.04); color: #ccc; line-height: 1.6;
}

/* ── Doctor badge in sidebar ── */
.doctor-badge {
    background: #161d27; border: 1px solid #1e2a38;
    border-radius: 10px; padding: 0.8rem 1rem; margin-bottom: 0.5rem;
}
.doctor-badge .name { font-weight: 500; font-size: 0.9rem; color: #dde6f0; }
.doctor-badge .spec { font-size: 0.72rem; color: #5a6a7e; margin-top: 0.15rem; }

/* ── History table row colors ── */
.normal-row  { color: #2ecc71 !important; }
.abnormal-row{ color: #ff4d4d !important; }

/* ── Disclaimer ── */
.disclaimer {
    text-align: center; font-size: 0.68rem;
    color: #3d4f63; margin-top: 2rem; line-height: 1.6;
}

/* Hide streamlit branding elements */
#MainMenu, footer, header { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
# Session state helpers
# ══════════════════════════════════════════════════════════════
def init_state():
    defaults = {
        "page":        "login",   # "login" | "signup" | "dashboard"
        "token":       None,
        "doctor":      None,
        "history":     [],
        "last_result": None,
        "auth_error":  "",
        "auth_info":   "",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

init_state()


def auth_header():
    return {"Authorization": f"Bearer {st.session_state.token}"}


def go(page: str):
    st.session_state.page = page
    st.session_state.auth_error = ""
    st.session_state.auth_info  = ""
    st.rerun()


def logout():
    st.session_state.token       = None
    st.session_state.doctor      = None
    st.session_state.history     = []
    st.session_state.last_result = None
    go("login")


# ══════════════════════════════════════════════════════════════
# API helpers
# ══════════════════════════════════════════════════════════════
def api_login(email: str, password: str):
    """Returns (doctor_dict, token) or raises RuntimeError."""
    try:
        r = requests.post(
            f"{API_URL}/auth/login",
            json={"email": email, "password": password},
            timeout=8,
        )
        data = r.json()
        if not r.ok:
            raise RuntimeError(data.get("error", "Login failed."))
        return data["doctor"], data["token"]
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Cannot reach the Flask API. Is it running?")


def api_register(full_name, email, password, specialization):
    try:
        r = requests.post(
            f"{API_URL}/auth/register",
            json={
                "full_name":      full_name,
                "email":          email,
                "password":       password,
                "specialization": specialization or None,
            },
            timeout=8,
        )
        data = r.json()
        if not r.ok:
            raise RuntimeError(data.get("error", "Registration failed."))
        return data["doctor"], data["token"]
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Cannot reach the Flask API. Is it running?")


def api_predict(audio_bytes, filename, patient_name="", patient_age=None,
                patient_gender="", patient_id="", notes=""):
    try:
        files  = {"audio_file": (filename, audio_bytes, "audio/wav")}
        fields = {
            "patient_name":   patient_name or "Unknown Patient",
            "patient_gender": patient_gender,
            "patient_id":     patient_id,
            "notes":          notes,
        }
        if patient_age:
            fields["patient_age"] = str(patient_age)

        r = requests.post(
            f"{API_URL}/predict",
            files=files, data=fields,
            headers=auth_header(),
            timeout=120,
        )
        if r.status_code == 401:
            logout()
            return None
        data = r.json()
        if not r.ok:
            raise RuntimeError(data.get("error", f"Server error ({r.status_code})"))
        return data
    except requests.exceptions.ReadTimeout:
        raise RuntimeError("Request timed out. Backend is too slow.")
    except requests.exceptions.ConnectionError:
        raise RuntimeError("Cannot reach the Flask API. Is it running?")
    

def api_health():
    try:
        r  = requests.get(f"{API_URL}/health",     timeout=3)
        r2 = requests.get(f"{API_URL}/model_info", timeout=3)
        return r.json() if r.ok else {}, r2.json() if r2.ok else {}
    except Exception:
        return {}, {}


def api_readings():
    try:
        r = requests.get(f"{API_URL}/readings", headers=auth_header(), timeout=8)
        if r.ok:
            return r.json()
    except Exception:
        pass
    return []


# ══════════════════════════════════════════════════════════════
# PAGE: Login
# ══════════════════════════════════════════════════════════════
def page_login():
    # Centre the card
    _, mid, _ = st.columns([1, 1.6, 1])
    with mid:
        st.markdown("""
        <div class="brand-block">
            <div class="heart-beat">🫀</div>
            <h1>Dhwani-Sanjeevani</h1>
            <p>AI-BASED CARDIAC SCREENING · MIT SCHOOL OF COMPUTING</p>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("#### Doctor Login")

        if st.session_state.auth_error:
            st.error(st.session_state.auth_error)
        if st.session_state.auth_info:
            st.success(st.session_state.auth_info)

        email    = st.text_input("Email address", placeholder="doctor@hospital.com", key="li_email")
        password = st.text_input("Password",       placeholder="••••••••", type="password", key="li_pass")

        if st.button("→ Login", use_container_width=True, type="primary"):
            if not email or not password:
                st.session_state.auth_error = "Please enter email and password."
                st.rerun()
            else:
                try:
                    doctor, token = api_login(email.strip().lower(), password)
                    st.session_state.token  = token
                    st.session_state.doctor = doctor
                    st.session_state.auth_error = ""
                    go("dashboard")
                except RuntimeError as e:
                    st.session_state.auth_error = str(e)
                    st.rerun()

        st.markdown("")
        if st.button("No account? Register here", use_container_width=False):
            go("signup")

        st.markdown("""
        <div class="disclaimer">
            ⚠ For educational / research use only.<br>
            Not a substitute for professional medical diagnosis.
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
# PAGE: Signup
# ══════════════════════════════════════════════════════════════
def page_signup():
    _, mid, _ = st.columns([1, 1.6, 1])
    with mid:
        st.markdown("""
        <div class="brand-block">
            <div class="heart-beat">🫀</div>
            <h1>Dhwani-Sanjeevani</h1>
            <p>AI-BASED CARDIAC SCREENING · MIT SCHOOL OF COMPUTING</p>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("#### Create Account")

        if st.session_state.auth_error:
            st.error(st.session_state.auth_error)

        full_name = st.text_input("Full name",      placeholder="Dr. Firstname Lastname", key="su_name")
        email     = st.text_input("Email address",  placeholder="doctor@hospital.com",    key="su_email")

        col_p, col_c = st.columns(2)
        with col_p:
            password = st.text_input("Password",         placeholder="Min. 6 characters", type="password", key="su_pass")
        with col_c:
            confirm  = st.text_input("Confirm password", placeholder="Repeat password",   type="password", key="su_conf")

        spec = st.selectbox("Specialization (optional)", [
            "", "Cardiologist", "General Physician", "Pediatric Cardiologist",
            "Internist", "Emergency Medicine", "Other"
        ], key="su_spec")

        if st.button("→ Create Account", use_container_width=True, type="primary"):
            err = ""
            if not full_name or not email or not password:
                err = "Name, email, and password are required."
            elif len(password) < 6:
                err = "Password must be at least 6 characters."
            elif password != confirm:
                err = "Passwords do not match."

            if err:
                st.session_state.auth_error = err
                st.rerun()
            else:
                try:
                    doctor, token = api_register(full_name.strip(), email.strip().lower(),
                                                  password, spec)
                    st.session_state.token  = token
                    st.session_state.doctor = doctor
                    st.session_state.auth_error = ""
                    st.session_state.auth_info  = f"Account created! Welcome, {doctor['full_name']}."
                    go("dashboard")
                except RuntimeError as e:
                    st.session_state.auth_error = str(e)
                    st.rerun()

        st.markdown("")
        if st.button("Already have an account? Login here"):
            go("login")

        st.markdown("""
        <div class="disclaimer">
            ⚠ For educational / research use only.<br>
            Not a substitute for professional medical diagnosis.
        </div>
        """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
# PAGE: Dashboard
# ══════════════════════════════════════════════════════════════
def page_dashboard():
    doc = st.session_state.doctor or {}

    # ── Sidebar ──────────────────────────────────────────────
    with st.sidebar:
        # Doctor info
        st.markdown(f"""
        <div class="doctor-badge">
            <div class="name">👤 {doc.get('full_name', '—')}</div>
            <div class="spec">{doc.get('specialization', '') or 'Doctor'}</div>
        </div>
        """, unsafe_allow_html=True)

        if st.button("→ Logout", use_container_width=True):
            logout()

        st.divider()

        # API / model status
        st.markdown("**⚙️ System Status**")
        health, model_info = api_health()
        if health.get("status") == "ok":
            ver = health.get("version", "v7").upper()
            st.success(f"API Online · {ver}")
            st.caption(f"Threshold: {health.get('threshold', 0):.4f}")
        else:
            st.error("API Offline — start Flask backend")
            st.code("cd flask_backend\npython app_orm.py", language="bash")

        if model_info:
            st.divider()
            st.markdown("**📊 Model Metrics**")
            c1, c2 = st.columns(2)
            c1.metric("ROC-AUC",  f"{model_info.get('roc_auc', 0.9478):.4f}")
            c2.metric("Accuracy", f"{model_info.get('accuracy', 0.86)*100:.0f}%")
            st.caption(
                f"Input: {model_info.get('n_mels', 64)} mel bands  "
                f"· SR: {model_info.get('sr', 4000)} Hz"
            )

        st.divider()
        st.markdown("**👥 Team**")
        st.caption(
            "Roshan Warade · Honey Soni\n"
            "Sujal Jadhavar · Poornima Rayavarapu\n\n"
            "Guide: Prof. Dr. Anant Kaulage"
        )

    # ── Header ───────────────────────────────────────────────
    st.markdown("""
    <div style="padding:1rem 0 0.5rem">
        <h2 style="font-family:'Space Mono',monospace;font-size:1.6rem;
                   font-weight:700;color:#dde6f0;margin:0">
            🫀 Dhwani-Sanjeevani
        </h2>
        <div style="font-size:0.78rem;color:#5a6a7e;margin-top:0.2rem">
            AI-Based Cardiac Screening System &nbsp;·&nbsp;
            MIT School of Computing &nbsp;·&nbsp; TY CORE 402
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Tabs: Analyze | History ───────────────────────────────
    tab_analyze, tab_history = st.tabs(["🔍 Analyze", "📋 Session History"])

    # ════════════════════════════════════════
    # TAB 1 — Analyze
    # ════════════════════════════════════════
    with tab_analyze:
        col_left, col_right = st.columns([1, 1.5], gap="large")

        with col_left:
            st.markdown("#### 📁 Upload Heart Sound")
            uploaded = st.file_uploader(
                "Upload WAV file",
                type=["wav"],
                help="Only WAV files are supported",
                key="wav_upload",
            )

            if uploaded:
                st.audio(uploaded, format="audio/wav")
                st.caption(f"`{uploaded.name}`  ·  {uploaded.size/1024:.1f} KB")

            st.markdown("#### 🧑‍⚕️ Patient Info")
            with st.expander("Fill patient details (stored in PostgreSQL)", expanded=True):
                patient_name   = st.text_input("Patient name",   placeholder="Full name",  key="pt_name")
                col_a, col_g   = st.columns(2)
                with col_a:
                    patient_age = st.number_input("Age", min_value=0, max_value=120,
                                                  step=1, value=None, key="pt_age",
                                                  placeholder="—")
                with col_g:
                    patient_gender = st.selectbox("Gender", ["", "Male", "Female", "Other"], key="pt_gender")
                patient_id = st.text_input("Patient ID / MRN",  placeholder="Optional", key="pt_id")
                notes      = st.text_area("Clinical notes",     placeholder="Optional",  key="pt_notes", height=80)

            analyze_btn = st.button(
                "🔍 Analyze Heart Sound",
                use_container_width=True,
                type="primary",
                disabled=(uploaded is None),
            )

            # Model info row
            st.divider()
            mc1, mc2, mc3 = st.columns(3)
            mc1.metric("AUC",   "0.9478")
            mc2.metric("Sens.", "91.7%")
            mc3.metric("Spec.", "84.7%")
            st.caption("V7 Custom CNN · PhysioNet 2016 · 3 240 samples")

        # ── Analyze action ───────────────────────────────────
        if analyze_btn and uploaded:
            with st.spinner("Processing audio and running inference…"):
                try:
                    uploaded.seek(0)
                    result = api_predict(
                        audio_bytes    = uploaded.read(),
                        filename       = uploaded.name,
                        patient_name   = patient_name,
                        patient_age    = int(patient_age) if patient_age else None,
                        patient_gender = patient_gender,
                        patient_id     = patient_id,
                        notes          = notes,
                    )
                    if result:
                        st.session_state.last_result = result
                        st.session_state.history.append({
                            "Time":       datetime.now().strftime("%H:%M:%S"),
                            "Patient":    patient_name or "Unknown",
                            "File":       uploaded.name,
                            "Result":     result["prediction"],
                            "Confidence": f"{result['confidence']:.1f}%",
                            "Risk":       result["risk_level"],
                        })
                        st.rerun()
                except RuntimeError as e:
                    st.error(f"Analysis failed: {e}")

        # ── Result panel ─────────────────────────────────────
        with col_right:
            st.markdown("#### 📈 Analysis Result")

            if st.session_state.last_result:
                r = st.session_state.last_result

                label      = r.get("prediction", "Unknown")
                card_class = "result-normal" if label == "Normal" else "result-abnormal"
                icon       = "✅" if label == "Normal" else "⚠️"

                confidence = r.get("confidence", 0)
                risk_level = r.get("risk_level", "N/A")
                recommendation = r.get("recommendation", "No recommendation available.")

                score = r.get("raw_probability")
                score_text = f"{score:.4f}" if isinstance(score, (int, float)) else "N/A"

                st.markdown(f"""
                    <div class="result-card {card_class}">
                    <p class="result-label">{icon} {label}</p>
                    <p class="result-meta">
                    Confidence: <strong>{confidence:.1f}%</strong>
                    &nbsp;·&nbsp; Risk: <strong>{risk_level}</strong>
                    &nbsp;·&nbsp; Score: <code>{score_text}</code>
                </p>
                    <div class="result-rec">{recommendation}</div>
                    </div>
                """, unsafe_allow_html=True)

                if r.get("spectrogram"):
                    st.markdown("##### 🎵 Mel-Spectrogram")
                    img_bytes = base64.b64decode(r["spectrogram"])
                    st.image(img_bytes, use_container_width=True)
                    st.caption(
                        "Butterworth bandpass filtered (25–400 Hz)  "
                        "· 64 mel bands · SR: 4000 Hz"
                    )

                if r.get("reading_id"):
                    st.caption(f"Reading ID: {r['reading_id']}  ·  Saved to PostgreSQL ✓")
            else:
                st.markdown("""
                <div style="background:#111820;border:1px solid #1e2a38;
                            border-radius:12px;padding:3rem;text-align:center;color:#5a6a7e">
                    <div style="font-size:3rem">🫀</div>
                    <div style="margin-top:1rem;font-size:1rem">
                        Upload a WAV file and click Analyze
                    </div>
                    <div style="margin-top:0.5rem;font-size:0.8rem">
                        Mel-spectrogram and prediction will appear here
                    </div>
                </div>
                """, unsafe_allow_html=True)

    # ════════════════════════════════════════
    # TAB 2 — Session History
    # ════════════════════════════════════════
    with tab_history:
        sub_session, sub_db = st.tabs(["This Session", "All Readings (PostgreSQL)"])

        with sub_session:
            if st.session_state.history:
                df = pd.DataFrame(st.session_state.history)

                def color_result(val):
                    return "color: #2ecc71" if val == "Normal" else "color: #ff4d4d"

                st.dataframe(
                    df.style.map(color_result, subset=["Result"]),
                    use_container_width=True,
                    hide_index=True,
                )
                csv = df.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "⬇️ Download Session CSV",
                    data      = csv,
                    file_name = f"dhwani_session_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
                    mime      = "text/csv",
                )
            else:
                st.info("No analyses yet this session. Upload a WAV file and click Analyze.")

        with sub_db:
            st.markdown("All readings saved by your account in PostgreSQL.")
            if st.button("🔄 Refresh from Database"):
                st.rerun()

            readings = api_readings()
            if readings:
                db_rows = []
                for rd in readings:
                    db_rows.append({
                        "ID":         rd["id"],
                        "Patient":    rd["patient_name"],
                        "Age":        rd.get("patient_age", "—"),
                        "Result":     rd["prediction"],
                        "Confidence": f"{rd['confidence']:.1f}%",
                        "Risk":       rd["risk_level"],
                        "Date":       rd["created_at"][:10],
                        "Time":       rd["created_at"][11:19],
                    })
                df_db = pd.DataFrame(db_rows)

                def color_result(val):
                    return "color: #2ecc71" if val == "Normal" else "color: #ff4d4d"

                st.dataframe(
                    df_db.style.map(color_result, subset=["Result"]),
                    use_container_width=True,
                    hide_index=True,
                )
                csv_db = df_db.to_csv(index=False).encode("utf-8")
                st.download_button(
                    "⬇️ Download All Readings CSV",
                    data      = csv_db,
                    file_name = f"dhwani_all_readings_{datetime.now().strftime('%Y%m%d')}.csv",
                    mime      = "text/csv",
                )
            else:
                st.info("No readings found in the database for your account.")

    # ── Disclaimer ───────────────────────────────────────────
    st.markdown("""
    <div class="disclaimer">
        ⚠ This tool is for educational / research purposes only.
        It is not a substitute for professional medical diagnosis.
        Always consult a qualified cardiologist for clinical decisions.
    </div>
    """, unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════
# Router
# ══════════════════════════════════════════════════════════════
page = st.session_state.page

# If token exists but page is auth → go straight to dashboard
if st.session_state.token and page in ("login", "signup"):
    st.session_state.page = "dashboard"
    page = "dashboard"

if page == "login":
    page_login()
elif page == "signup":
    page_signup()
elif page == "dashboard":
    if not st.session_state.token:
        go("login")
    else:
        page_dashboard()
