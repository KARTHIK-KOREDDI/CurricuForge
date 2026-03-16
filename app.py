import io
import os
import re
from dotenv import load_dotenv
import streamlit as st
from ai_generator import generate_curriculum
from database import (init_db, get_user, register_user, save_curriculum,
                      get_user_curricula, get_all_curricula, get_all_users,
                      share_curriculum, get_shared_for_user)
from auth import hash_password, verify_password, validate_password
from email_utils import send_verification_email
import random

load_dotenv()
load_dotenv(os.path.join(os.path.dirname(__file__), 'venv', '.env'))

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(page_title="CurricuForge", page_icon="🎓",
                   layout="wide", initial_sidebar_state="expanded")

# ── PDF generator (BytesIO + epw = reliable download) ─────────────────────────
def make_pdf(text: str, subject: str) -> bytes:
    try:
        from fpdf import FPDF
        def cl(t):
            # Remove bolding/italics
            t = re.sub(r'\*\*(.*?)\*\*', r'\1', t)
            t = re.sub(r'_(.*?)_', r'\1', t)
            # Map smart quotes and common markdown emojis to latin-1 equivalents
            replacements = {
                '”': '"', '“': '"', '’': "'", '‘': "'", '–': '-', '—': '-', '…': '...',
                '•': '*', '·': '*', '✔': 'v', '✅': 'v', '⭐': '*', '🚀': '*', '📚': '', '👥': '', '⏱': ''
            }
            for k, v in replacements.items():
                t = t.replace(k, v)
            # Use 'replace' so unknown unicode turns into '?' instead of disappearing completely!
            return t.encode('latin-1', errors='replace').decode('latin-1')

        M = 15
        pdf = FPDF()
        pdf.set_margins(M, M, M)
        pdf.set_auto_page_break(True, M)
        pdf.add_page()
        W = pdf.epw
        
        # Title
        pdf.set_font("Helvetica", "B", 20)
        pdf.set_text_color(75, 30, 180)
        pdf.multi_cell(W, 12, cl(f"Curriculum: {subject}"), align='C')
        pdf.ln(3)
        pdf.set_draw_color(124, 58, 237)
        pdf.set_line_width(0.8)
        pdf.line(M, pdf.get_y(), pdf.w - M, pdf.get_y())
        pdf.ln(8)
        
        # Parse Lines
        for line in text.split('\n'):
            s = line.rstrip()  # Keep leading spaces for indentation!
            c = cl(s)
            
            if not c.strip():
                pdf.ln(3)
            elif c.lstrip().startswith('### ') or c.lstrip().startswith('###'):
                text_clean = c.replace('###', '').strip()
                pdf.set_font("Helvetica", "B", 12); pdf.set_text_color(60, 30, 140)
                pdf.multi_cell(W, 7, text_clean, align='L'); pdf.ln(2)
            elif c.lstrip().startswith('## ') or c.lstrip().startswith('##'):
                text_clean = c.replace('##', '').strip()
                pdf.set_font("Helvetica", "B", 14); pdf.set_text_color(50, 20, 130)
                pdf.multi_cell(W, 8, text_clean, align='L'); pdf.ln(3)
            elif c.lstrip().startswith('# ') or c.lstrip().startswith('#'):
                text_clean = c.replace('#', '').strip()
                pdf.set_font("Helvetica", "B", 16); pdf.set_text_color(40, 10, 120)
                pdf.multi_cell(W, 10, text_clean, align='L'); pdf.ln(4)
            elif c.lstrip().startswith(('- ', '* ')):
                # Detect the leading spaces to preserve indentation depth
                leading_spaces = len(c) - len(c.lstrip())
                indent = " " * leading_spaces
                clean_bullet = c.lstrip()[2:]
                pdf.set_font("Helvetica", "", 10); pdf.set_text_color(30, 30, 30)
                pdf.multi_cell(W, 6, f"{indent}  * {clean_bullet}", align='L'); pdf.ln(1)
            elif re.match(r'^\s*\d+\.\s', c):
                # Detect numbered lists (1. , 2. )
                pdf.set_font("Helvetica", "B", 10); pdf.set_text_color(40, 40, 40)
                pdf.multi_cell(W, 6, c, align='L'); pdf.ln(1)
            elif c.startswith('---'):
                pdf.set_draw_color(200, 200, 200); pdf.set_line_width(0.3)
                pdf.line(M, pdf.get_y(), pdf.w - M, pdf.get_y()); pdf.ln(4)
            else:
                pdf.set_font("Helvetica", "", 10); pdf.set_text_color(40, 40, 40)
                pdf.multi_cell(W, 6, c, align='L'); pdf.ln(1)
                
        buf = io.BytesIO()
        buf.write(pdf.output())
        return buf.getvalue()
    except Exception as ex:
        # Fallback: plain-text PDF
        print(f"PDF Error: {ex}", flush=True)
        from fpdf import FPDF
        pdf = FPDF(); pdf.add_page()
        pdf.set_font("Helvetica", "", 11)
        for line in text.split('\n'):
            safe = line.strip().encode('latin-1', errors='replace').decode('latin-1')
            pdf.multi_cell(0, 6, safe)
        buf = io.BytesIO(); buf.write(pdf.output()); return buf.getvalue()

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700;800&family=Inter:wght@400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif !important;
    color: #e2e8f0 !important;
}

h1, h2, h3, h4, h5, h6 { font-family: 'Outfit', sans-serif !important; color: #f1f5f9 !important; }
p { color: #cbd5e1 !important; }
label { color: #e2e8f0 !important; }
span { color: #e2e8f0; }

/* Full App Background */
.stApp {
    background: radial-gradient(ellipse at 20% 20%, #1e1b4b 0%, #0f172a 50%, #020617 100%) !important;
    min-height: 100vh;
}
[data-testid="stAppViewContainer"] {
    background: transparent !important;
}
[data-testid="stHeader"] {
    background: rgba(2, 6, 23, 0.8) !important;
    backdrop-filter: blur(12px);
}

/* Main Content Area */
[data-testid="stMain"] {
    background: transparent !important;
}
.main .block-container {
    background: transparent !important;
    padding-top: 2rem;
}

/* Sidebar */
section[data-testid="stSidebar"] {
    background: rgba(15, 23, 42, 0.85) !important;
    border-right: 1px solid rgba(139, 92, 246, 0.2);
    backdrop-filter: blur(20px);
}
section[data-testid="stSidebar"] * { color: #f1f5f9 !important; }

/* HOME PAGE */
.home-logo {
    font-size: 3.5rem; font-weight: 800; font-family: 'Outfit', sans-serif;
    background: linear-gradient(to right, #60a5fa, #c084fc, #f472b6);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    text-align: center; margin-bottom: 4px; line-height: 1.2;
}
.home-tag {
    color: #94a3b8 !important; text-align: center; font-size: 1rem;
    font-weight: 500; margin-bottom: 36px; letter-spacing: 2px; text-transform: uppercase;
}

/* Portal Cards */
.portal-card {
    border-radius: 20px; padding: 30px;
    backdrop-filter: blur(16px); margin-bottom: 16px;
    transition: transform 0.3s ease, box-shadow 0.3s ease;
}
.portal-card:hover { transform: translateY(-4px); }
.admin-card { background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.3); box-shadow: 0 0 30px -10px rgba(239,68,68,0.2); }
.admin-card:hover { box-shadow: 0 0 40px -5px rgba(239,68,68,0.3); }
.student-card { background: rgba(16,185,129,0.08); border: 1px solid rgba(16,185,129,0.3); box-shadow: 0 0 30px -10px rgba(16,185,129,0.2); }
.student-card:hover { box-shadow: 0 0 40px -5px rgba(16,185,129,0.3); }
.portal-title { font-size: 1.4rem; font-weight: 700; font-family: 'Outfit'; margin-bottom: 20px; }
.admin-title { color: #f87171 !important; }
.student-title { color: #34d399 !important; }

/* Auth Hint */
.auth-hint {
    background: rgba(139,92,246,0.1); border-left: 4px solid #8b5cf6;
    border-radius: 8px; padding: 12px 16px; margin-top: 16px; font-size: 0.8rem;
}
.auth-hint, .auth-hint p, .auth-hint strong, .auth-hint code { color: #c4b5fd !important; margin: 0; }

/* HERO */
.hero {
    background: linear-gradient(135deg, rgba(139,92,246,0.15), rgba(59,130,246,0.08));
    border: 1px solid rgba(139,92,246,0.25); border-radius: 20px;
    padding: 36px; margin-bottom: 24px; position: relative; overflow: hidden;
}
.hero-title {
    font-size: 2.2rem; font-weight: 800; font-family: 'Outfit';
    background: linear-gradient(to right, #e0e7ff, #a5b4fc);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}
.hero-sub { color: #94a3b8 !important; font-size: 0.95rem; margin-top: 6px; }

/* Curriculum Cards */
.curr-card {
    background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1);
    border-radius: 14px; padding: 18px 22px; margin-bottom: 14px;
    transition: all 0.25s ease;
}
.curr-card:hover {
    background: rgba(255,255,255,0.08); border-color: rgba(139,92,246,0.35);
    transform: translateY(-2px); box-shadow: 0 8px 25px -8px rgba(0,0,0,0.4);
}
.curr-title { font-size: 1rem; font-weight: 600; color: #f1f5f9 !important; font-family: 'Outfit'; }
.curr-meta { font-size: 0.78rem; color: #64748b !important; margin-top: 5px; }

/* Badges */
.badge { display: inline-flex; align-items: center; padding: 3px 10px; border-radius: 99px; font-size: 0.68rem; font-weight: 700; letter-spacing: 0.5px; text-transform: uppercase; }
.badge-admin { background: rgba(244,63,94,0.12); color: #fda4af !important; border: 1px solid rgba(244,63,94,0.25); }
.badge-student { background: rgba(16,185,129,0.12); color: #6ee7b7 !important; border: 1px solid rgba(16,185,129,0.25); }
.badge-shared { background: rgba(59,130,246,0.12); color: #93c5fd !important; border: 1px solid rgba(59,130,246,0.25); }

/* Section Headers */
.sec-hdr { display: flex; align-items: center; gap: 10px; margin: 24px 0 12px; }
.sec-icon { width: 32px; height: 32px; background: linear-gradient(135deg,#7c3aed,#3b82f6); border-radius: 9px; display: flex; align-items: center; justify-content: center; font-size: 0.85rem; }
.sec-title { font-size: 1.15rem; font-weight: 700; color: #f1f5f9 !important; font-family: 'Outfit'; margin: 0; }

/* Input Fields */
.stTextInput > label, .stTextArea > label, .stSelectbox > label, .stRadio > label, .stSlider > label {
    color: #cbd5e1 !important; font-size: 0.85rem !important; font-weight: 600 !important;
}
.stTextInput > div > div > input, .stTextArea > div > div > textarea {
    background: rgba(15, 23, 42, 0.7) !important;
    border: 1px solid rgba(139, 92, 246, 0.3) !important;
    border-radius: 10px !important;
    color: #f1f5f9 !important;
    caret-color: #a78bfa !important;
}
.stTextInput > div > div > input::placeholder, .stTextArea > div > div > textarea::placeholder {
    color: #94a3b8 !important; opacity: 1 !important;
}
.stTextInput > div > div > input:focus, .stTextArea > div > div > textarea:focus {
    border-color: #8b5cf6 !important;
    box-shadow: 0 0 0 3px rgba(139,92,246,0.2) !important;
    background: rgba(15, 23, 42, 0.9) !important;
}

/* Selectbox */
.stSelectbox > div > div {
    background: rgba(15, 23, 42, 0.7) !important;
    border: 1px solid rgba(139, 92, 246, 0.3) !important;
    border-radius: 10px !important;
    color: #f1f5f9 !important;
}

/* Buttons */
.stFormSubmitButton button, button[data-testid="baseButton-primary"] {
    background: linear-gradient(135deg, #7c3aed, #2563eb) !important;
    color: #ffffff !important; border: none !important;
    border-radius: 10px !important; font-weight: 600 !important;
    box-shadow: 0 4px 15px rgba(124,58,237,0.4) !important;
    transition: all 0.3s ease !important;
}
.stFormSubmitButton button:hover, button[data-testid="baseButton-primary"]:hover {
    box-shadow: 0 8px 20px rgba(124,58,237,0.6) !important;
    transform: translateY(-2px);
}
button[data-testid="baseButton-secondary"] {
    background: rgba(255,255,255,0.06) !important;
    border: 1px solid rgba(255,255,255,0.12) !important;
    color: #e2e8f0 !important; border-radius: 10px !important;
    font-weight: 500 !important; transition: all 0.3s ease !important;
}
button[data-testid="baseButton-secondary"]:hover {
    background: rgba(255,255,255,0.1) !important;
    border-color: rgba(167,139,250,0.4) !important;
    color: #fff !important; transform: translateY(-1px);
}
.stDownloadButton button {
    background: rgba(124,58,237,0.12) !important;
    border: 1px solid rgba(124,58,237,0.35) !important;
    color: #c4b5fd !important; border-radius: 10px !important;
}
.stDownloadButton button:hover { background: rgba(124,58,237,0.22) !important; }

/* Popular subject chips */
[data-testid="stHorizontalBlock"] .stButton button {
    background: rgba(255,255,255,0.06) !important;
    border: 1px solid rgba(139,92,246,0.3) !important;
    color: #e2e8f0 !important; border-radius: 12px !important;
    font-size: 0.8rem !important; min-height: 60px;
    transition: all 0.25s ease !important;
}
[data-testid="stHorizontalBlock"] .stButton button:hover {
    background: rgba(139,92,246,0.18) !important;
    border-color: rgba(167,139,250,0.6) !important;
    color: #fff !important;
}

/* Tabs */
.stTabs [data-baseweb="tab"] { color: #64748b !important; font-family: 'Outfit'; font-weight: 500; }
.stTabs [aria-selected="true"] { color: #a78bfa !important; border-bottom-color: #7c3aed !important; }

/* Misc */
hr { border-color: rgba(255,255,255,0.07) !important; }
.stSpinner > div { border-top-color: #7c3aed !important; }
.output-box { background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.1); border-radius: 14px; padding: 22px 26px; }
.output-box h1, .output-box h2, .output-box h3 { color: #c4b5fd !important; }
.output-box p, .output-box li { color: #e2e8f0 !important; }
</style>
""", unsafe_allow_html=True)


# ── Init ───────────────────────────────────────────────────────────────────────
try:
    init_db()
except Exception as e:
    st.error(f"⚠️ MongoDB connection failed: {e}\n\n"
             "Make sure MongoDB is running: `mongod` (local) or set MONGODB_URI in .env for Atlas.")
    st.stop()


for k, v in {"logged_in": False, "user": None, "curriculum": "",
              "subject": "", "audience": "", "duration": "", "remarks": "",
              "sub_in": "", "aud_in": "", "dur_in": "", "rem_in": "",
              "reg_step": "form", "reg_data": None, "reg_otp": None,
              "current_page": "🚀  Generate"}.items():
    if k not in st.session_state:
        st.session_state[k] = v

POPULAR_SUBJECTS = [
    {"icon": "🐍", "title": "Python for Data Science",       "audience": "Beginners",        "duration": "6 Weeks"},
    {"icon": "🤖", "title": "Machine Learning Fundamentals", "audience": "College Students", "duration": "8 Weeks"},
    {"icon": "🌐", "title": "Full-Stack Web Development",    "audience": "Intermediate Devs","duration": "12 Weeks"},
    {"icon": "📊", "title": "Data Analytics with Excel",     "audience": "Analysts",         "duration": "4 Weeks"},
    {"icon": "☁️", "title": "Cloud Computing (AWS/GCP)",    "audience": "IT Professionals", "duration": "8 Weeks"},
    {"icon": "🎨", "title": "UI/UX Design Principles",       "audience": "Designers",        "duration": "5 Weeks"},
    {"icon": "🔐", "title": "Cybersecurity Essentials",      "audience": "IT Students",      "duration": "6 Weeks"},
    {"icon": "🧠", "title": "Deep Learning & Neural Nets",   "audience": "ML Engineers",     "duration": "10 Weeks"},
]

def fmt_date(iso):
    try:
        from datetime import datetime
        return datetime.fromisoformat(iso).strftime("%b %d, %Y  %I:%M %p")
    except Exception:
        return iso

def render_curriculum(c, show_author=False, key_prefix="c"):
    meta = f"👥 {c['audience']}  ·  ⏱ {c['duration']}"
    if show_author:
        meta += f"  ·  ✍ {c.get('username', c.get('author', ''))}"
    meta += f"  ·  🗓 {fmt_date(c['created_at'])}"
    st.markdown(f'<div class="curr-card"><div class="curr-title">📋 {c["subject"]}</div>'
                f'<div class="curr-meta">{meta}</div></div>', unsafe_allow_html=True)
    with st.expander("View Full Curriculum"):
        st.markdown(c["content"])
    safe = c["subject"].replace(" ", "_").lower()
    st.download_button("⬇️ Download as PDF",
                       data=make_pdf(c["content"], c["subject"]),
                       file_name=f"curriculum_{safe}.pdf",
                       mime="application/pdf",
                       use_container_width=True,
                       key=f"{key_prefix}_{c['id']}")
    st.markdown("---")

# ══════════════════════════════════════════════════════════════════════════════
#  HOME PAGE  –  Side-by-side Admin Portal | Student Portal
# ══════════════════════════════════════════════════════════════════════════════
def home_page():
    # Logo + tagline
    st.markdown('<div class="home-logo">🎓 CurricuForge</div>', unsafe_allow_html=True)
    st.markdown('<p class="home-tag">Generative AI · Curriculum Design System</p>',
                unsafe_allow_html=True)

    col_a, gap, col_s = st.columns([1, 0.06, 1])

    # ── ADMIN PORTAL ──────────────────────────────────────────────────────────
    with col_a:
        st.markdown('<div class="portal-card admin-card">'
                    '<div class="portal-title admin-title">🛡️ Admin Portal</div></div>',
                    unsafe_allow_html=True)
        with st.form("admin_login_form"):
            au = st.text_input("Admin Username", placeholder="admin", key="al_u")
            ap = st.text_input("Password", type="password", placeholder="••••••••", key="al_p")
            if st.form_submit_button("Login as Admin →", type="primary", use_container_width=True):
                u = get_user(au)
                if u and verify_password(ap, u["password_hash"]):
                    if u["role"] == "admin":
                        st.session_state.logged_in = True
                        st.session_state.user = u
                        st.rerun()
                    else:
                        st.error("❌ This account is not an admin. Use Student Portal.")
                else:
                    st.error("❌ Invalid username or password.")
        st.markdown("""<div class="auth-hint">
        🔑 Default admin: <strong>admin</strong> / <strong>admin123</strong><br>
        Additional admins can be created in the Admin Panel → Users tab.
        </div>""", unsafe_allow_html=True)

    with gap:
        st.markdown("")  # visual spacer

    # ── STUDENT PORTAL ────────────────────────────────────────────────────────
    with col_s:
        st.markdown('<div class="portal-card student-card">'                     '<div class="portal-title student-title">🎓 Student Portal</div></div>',
                    unsafe_allow_html=True)
        tab_l, tab_r = st.tabs(["🔑  Login", "📝  Register"])

        with tab_l:
            with st.form("student_login_form"):
                su = st.text_input("Username", placeholder="your_username", key="sl_u")
                sp = st.text_input("Password", type="password", placeholder="••••••••", key="sl_p")
                if st.form_submit_button("Login as Student →", type="primary", use_container_width=True):
                    u = get_user(su)
                    if u and verify_password(sp, u["password_hash"]):
                        if u["role"] == "student":
                            st.session_state.logged_in = True
                            st.session_state.user = u
                            st.rerun()
                        else:
                            st.error("❌ This account is an admin. Use Admin Portal.")
                    else:
                        st.error("❌ Invalid username or password.")

        with tab_r:
            if st.session_state.reg_step == "form":
                with st.form("student_reg_form"):
                    ru = st.text_input("Choose Username", key="rr_u")
                    re_email = st.text_input("Email Address", key="rr_e")
                    rp1 = st.text_input("Password", type="password", key="rr_p1")
                    rp2 = st.text_input("Confirm Password", type="password", key="rr_p2")
                    if st.form_submit_button("Create Account →", use_container_width=True):
                        if not ru or not re_email or not rp1:
                            st.error("All fields are required.")
                        elif rp1 != rp2:
                            st.error("Passwords do not match.")
                        elif get_user(ru):
                            st.error("Username already taken.")
                        else:
                            ok, msg = validate_password(rp1)
                            if not ok:
                                st.error(msg)
                            else:
                                otp = str(random.randint(100000, 999999))
                                try:
                                    send_verification_email(re_email, otp)
                                    st.session_state.reg_data = {"username": ru, "email": re_email, "password": rp1}
                                    st.session_state.reg_otp  = otp
                                    st.session_state.reg_step = "verify"
                                    st.rerun()
                                except Exception as ex:
                                    st.error(f"Could not send verification email: {ex}")
            else:
                st.info("📧 A 6-digit verification code was sent to your email.")
                with st.form("verify_form"):
                    code = st.text_input("Enter 6-digit code", max_chars=6, key="otp_in")
                    if st.form_submit_button("Verify & Register →", use_container_width=True):
                        if code == st.session_state.reg_otp:
                            d = st.session_state.reg_data
                            hashed = hash_password(d["password"])
                            ok, msg = register_user(d["username"], d["email"], hashed)
                            if ok:
                                st.success("✅ Account created! Please login.")
                                st.session_state.reg_step = "form"
                                st.rerun()
                            else:
                                st.error(msg)
                        else:
                            st.error("❌ Incorrect code. Please try again.")
                if st.button("← Back", key="reg_back"):
                    st.session_state.reg_step = "form"
                    st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  STUDENT DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
def student_dashboard():
    user = st.session_state.user
    username = user["username"]

    with st.sidebar:
        st.markdown(
            f'''<div style="display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid rgba(255,255,255,0.08);margin-bottom:16px">
              <div class="sidebar-avatar">{username[0].upper()}</div>
              <div>
                <div style="font-weight:700;font-size:1rem">{username}</div>
                <div style="opacity:.6;font-size:.75rem">Student Account</div>
              </div>
            </div>''', unsafe_allow_html=True)

        pages = ["🚀  Generate", "📋  My Curricula", "📤  Shared With Me"]
        for p in pages:
            active = "primary" if st.session_state.current_page == p else "secondary"
            if st.button(p, use_container_width=True, type=active, key=f"nav_{p}"):
                st.session_state.current_page = p
                st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🚪 Logout", use_container_width=True):
            for k in ["logged_in", "user", "curriculum", "current_page"]:
                st.session_state[k] = False if k == "logged_in" else None if k == "user" else ""
            st.session_state.current_page = "🚀  Generate"
            st.rerun()

    page = st.session_state.current_page

    # ── GENERATE PAGE ──────────────────────────────────────────────────────────
    if page == "🚀  Generate":
        st.markdown('''<div class="hero">
  <div class="hero-title">🚀 AI Curriculum Generator</div>
  <div class="hero-sub">Powered by Generative AI • Create in seconds</div>
</div>''', unsafe_allow_html=True)

        st.markdown('<div class="sec-hdr"><div class="sec-icon">⚡</div><div class="sec-title">Popular Subjects</div></div>', unsafe_allow_html=True)
        cols = st.columns(4)
        for i, ps in enumerate(POPULAR_SUBJECTS):
            with cols[i % 4]:
                label = f"{ps['icon']}\n**{ps['title']}**\n{ps['audience']} · {ps['duration']}"
                if st.button(label, use_container_width=True, key=f"ps_{i}"):
                    st.session_state.sub_in = ps["title"]
                    st.session_state.aud_in = ps["audience"]
                    st.session_state.dur_in = ps["duration"]
                    st.rerun()

        st.markdown('<div class="sec-hdr"><div class="sec-icon">✏️</div><div class="sec-title">Customize Your Curriculum</div></div>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        with c1:
            subject  = st.text_input("📚 Subject / Topic", placeholder="e.g. Machine Learning", key="sub_in")
        with c2:
            audience = st.text_input("👥 Target Audience", placeholder="e.g. College Students", key="aud_in")
        with c3:
            duration = st.text_input("⏱ Duration", placeholder="e.g. 8 Weeks", key="dur_in")
        
        remarks = st.text_area("📝 Additional Requirements / Remarks", 
                               placeholder="e.g. Focus on practical projects, include weekly quizzes...", key="rem_in")

        if st.button("✨ Generate Curriculum", type="primary", use_container_width=True):
            if not subject or not audience or not duration:
                st.warning("Please fill in all fields.")
            else:
                hf_key = os.getenv("HUGGINGFACE_API_KEY")
                with st.spinner("🤖 Generating your curriculum…"):
                    result = generate_curriculum(hf_key, subject, audience, duration, remarks)
                st.session_state.curriculum = result
                st.session_state.subject    = subject
                st.session_state.audience   = audience
                st.session_state.duration   = duration
                save_curriculum(user["id"], subject, audience, duration, remarks, result)
                st.success("✅ Curriculum generated and saved!")

        if st.session_state.curriculum:
            st.markdown('<div class="sec-hdr"><div class="sec-icon">📄</div><div class="sec-title">Generated Curriculum</div></div>', unsafe_allow_html=True)
            st.markdown(f'<div class="output-box">{st.session_state.curriculum}</div>', unsafe_allow_html=True)
            safe = st.session_state.subject.replace(" ", "_").lower()
            st.download_button("⬇️ Download as PDF",
                               data=make_pdf(st.session_state.curriculum, st.session_state.subject),
                               file_name=f"curriculum_{safe}.pdf",
                               mime="application/pdf", use_container_width=True, key="dl_gen")

    # ── MY CURRICULA ───────────────────────────────────────────────────────────
    elif page == "📋  My Curricula":
        st.markdown('<div class="sec-hdr"><div class="sec-icon">📋</div><div class="sec-title">My Curricula</div></div>', unsafe_allow_html=True)
        curricula = get_user_curricula(user["id"])
        if curricula:
            for c in curricula:
                render_curriculum(c, key_prefix="mine")
        else:
            st.info("You haven't generated any curricula yet. Go to the Generate tab!")

    # ── SHARED WITH ME ─────────────────────────────────────────────────────────
    elif page == "📤  Shared With Me":
        st.markdown('<div class="sec-hdr"><div class="sec-icon">📤</div><div class="sec-title">Shared With Me</div></div>', unsafe_allow_html=True)
        shared = get_shared_for_user(user["id"])
        if shared:
            for c in shared:
                render_curriculum(c, show_author=True, key_prefix="shared")
        else:
            st.info("No curricula have been shared with you yet.")


# ══════════════════════════════════════════════════════════════════════════════
#  ADMIN DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
def admin_dashboard():
    user = st.session_state.user
    username = user["username"]

    with st.sidebar:
        st.markdown(
            f'''<div style="display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid rgba(255,255,255,0.08);margin-bottom:16px">
              <div class="sidebar-avatar" style="background:linear-gradient(135deg,#ef4444,#8b5cf6)">{username[0].upper()}</div>
              <div>
                <div style="font-weight:700;font-size:1rem">{username}</div>
                <div style="opacity:.6;font-size:.75rem">Administrator</div>
              </div>
            </div>''', unsafe_allow_html=True)

        pages = ["📊  All Curricula", "👥  Users", "📤  Share Curricula"]
        for p in pages:
            active = "primary" if st.session_state.current_page == p else "secondary"
            if st.button(p, use_container_width=True, type=active, key=f"anav_{p}"):
                st.session_state.current_page = p
                st.rerun()

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🚪 Logout", use_container_width=True):
            for k in ["logged_in", "user", "curriculum"]:
                st.session_state[k] = False if k == "logged_in" else None if k == "user" else ""
            st.session_state.current_page = "📊  All Curricula"
            st.rerun()

    page = st.session_state.current_page

    # ── ALL CURRICULA ──────────────────────────────────────────────────────────
    if page == "📊  All Curricula":
        st.markdown('<div class="sec-hdr"><div class="sec-icon">📊</div><div class="sec-title">All Curricula</div></div>', unsafe_allow_html=True)
        all_c = get_all_curricula()
        if all_c:
            for c in all_c:
                render_curriculum(c, show_author=True, key_prefix="adm")
        else:
            st.info("No curricula generated yet.")

    # ── USERS ──────────────────────────────────────────────────────────────────
    elif page == "👥  Users":
        st.markdown('<div class="sec-hdr"><div class="sec-icon">👥</div><div class="sec-title">Registered Users</div></div>', unsafe_allow_html=True)
        users = get_all_users()
        for u in users:
            role_badge = '<span class="badge badge-admin">Admin</span>' if u["role"] == "admin" else '<span class="badge badge-student">Student</span>'
            st.markdown(f'<div class="curr-card"><div class="curr-title">{u["username"]}</div>'                         f'<div class="curr-meta">{u.get("email","—")}&nbsp;&nbsp;{role_badge}</div></div>',
                        unsafe_allow_html=True)

    # ── SHARE CURRICULA ────────────────────────────────────────────────────────
    elif page == "📤  Share Curricula":
        st.markdown('<div class="sec-hdr"><div class="sec-icon">📤</div><div class="sec-title">Share Curricula</div></div>', unsafe_allow_html=True)
        all_c = get_all_curricula()
        all_u = get_all_users()
        students = [u for u in all_u if u["role"] == "student"]

        if not all_c:
            st.info("No curricula available to share.")
        elif not students:
            st.info("No students registered yet.")
        else:
            curr_options = {f"{c['subject']} (by {c.get('username','?')})": c for c in all_c}
            selected_title = st.selectbox("Select Curriculum to Share", list(curr_options.keys()))
            selected_curr  = curr_options[selected_title]

            share_option = st.radio("Share With", ["All Students", "Specific Students"])
            if share_option == "Specific Students":
                student_options = {u["username"]: u for u in students}
                selected_names  = st.multiselect("Select Students", list(student_options.keys()))
                target_ids = [student_options[n]["id"] for n in selected_names]
            else:
                target_ids = [u["id"] for u in students]

            if st.button("📤 Share Now", type="primary", use_container_width=True):
                for uid in target_ids:
                    share_curriculum(selected_curr["id"], user["id"], uid)
                st.success(f"✅ Shared '{selected_title}' with {len(target_ids)} student(s)!")


# ══════════════════════════════════════════════════════════════════════════════
#  ROUTER
# ══════════════════════════════════════════════════════════════════════════════
if not st.session_state.logged_in:
    home_page()
elif st.session_state.user["role"] == "admin":
    if st.session_state.current_page not in ["📊  All Curricula", "👥  Users", "📤  Share Curricula"]:
        st.session_state.current_page = "📊  All Curricula"
    admin_dashboard()
else:
    student_dashboard()
