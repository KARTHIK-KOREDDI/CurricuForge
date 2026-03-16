"""
Restore the truncated app.py by appending the missing Python code after line 395.
The file currently ends mid-way through home_page() function.
"""

# What we need to append (everything that was lost)  
MISSING_CODE = '''        """, unsafe_allow_html=True)

    with gap:
        st.markdown("")  # visual spacer

    # ── STUDENT PORTAL ────────────────────────────────────────────────────────
    with col_s:
        st.markdown(\'<div class="portal-card student-card">\' \
                    \'<div class="portal-title student-title">🎓 Student Portal</div></div>\',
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
            f\'\'\'<div style="display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid rgba(255,255,255,0.08);margin-bottom:16px">
              <div class="sidebar-avatar">{username[0].upper()}</div>
              <div>
                <div style="font-weight:700;font-size:1rem">{username}</div>
                <div style="opacity:.6;font-size:.75rem">Student Account</div>
              </div>
            </div>\'\'\', unsafe_allow_html=True)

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
        st.markdown(\'\'\'<div class="hero">
  <div class="hero-title">🚀 AI Curriculum Generator</div>
  <div class="hero-sub">Powered by Generative AI • Create in seconds</div>
</div>\'\'\', unsafe_allow_html=True)

        st.markdown(\'<div class="sec-hdr"><div class="sec-icon">⚡</div><div class="sec-title">Popular Subjects</div></div>\', unsafe_allow_html=True)
        cols = st.columns(4)
        for i, ps in enumerate(POPULAR_SUBJECTS):
            with cols[i % 4]:
                label = f"{ps[\'icon\']}\\n**{ps[\'title\']}**\\n{ps[\'audience\']} · {ps[\'duration\']}"
                if st.button(label, use_container_width=True, key=f"ps_{i}"):
                    st.session_state.subject  = ps["title"]
                    st.session_state.audience = ps["audience"]
                    st.session_state.duration = ps["duration"]
                    st.rerun()

        st.markdown(\'<div class="sec-hdr"><div class="sec-icon">✏️</div><div class="sec-title">Customize Your Curriculum</div></div>\', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        with c1:
            subject  = st.text_input("📚 Subject / Topic", value=st.session_state.subject,
                                     placeholder="e.g. Machine Learning", key="sub_in")
        with c2:
            audience = st.text_input("👥 Target Audience", value=st.session_state.audience,
                                     placeholder="e.g. College Students", key="aud_in")
        with c3:
            duration = st.text_input("⏱ Duration", value=st.session_state.duration,
                                     placeholder="e.g. 8 Weeks", key="dur_in")

        if st.button("✨ Generate Curriculum", type="primary", use_container_width=True):
            if not subject or not audience or not duration:
                st.warning("Please fill in all fields.")
            else:
                with st.spinner("🤖 Generating your curriculum…"):
                    result = generate_curriculum(subject, audience, duration)
                st.session_state.curriculum = result
                st.session_state.subject    = subject
                st.session_state.audience   = audience
                st.session_state.duration   = duration
                save_curriculum(username, subject, audience, duration, result)
                st.success("✅ Curriculum generated and saved!")

        if st.session_state.curriculum:
            st.markdown(\'<div class="sec-hdr"><div class="sec-icon">📄</div><div class="sec-title">Generated Curriculum</div></div>\', unsafe_allow_html=True)
            st.markdown(f\'<div class="output-box">{st.session_state.curriculum}</div>\', unsafe_allow_html=True)
            safe = st.session_state.subject.replace(" ", "_").lower()
            st.download_button("⬇️ Download as PDF",
                               data=make_pdf(st.session_state.curriculum, st.session_state.subject),
                               file_name=f"curriculum_{safe}.pdf",
                               mime="application/pdf", use_container_width=True, key="dl_gen")

    # ── MY CURRICULA ───────────────────────────────────────────────────────────
    elif page == "📋  My Curricula":
        st.markdown(\'<div class="sec-hdr"><div class="sec-icon">📋</div><div class="sec-title">My Curricula</div></div>\', unsafe_allow_html=True)
        curricula = get_user_curricula(username)
        if curricula:
            for c in curricula:
                render_curriculum(c, key_prefix="mine")
        else:
            st.info("You haven\'t generated any curricula yet. Go to the Generate tab!")

    # ── SHARED WITH ME ─────────────────────────────────────────────────────────
    elif page == "📤  Shared With Me":
        st.markdown(\'<div class="sec-hdr"><div class="sec-icon">📤</div><div class="sec-title">Shared With Me</div></div>\', unsafe_allow_html=True)
        shared = get_shared_for_user(user["_id"])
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
            f\'\'\'<div style="display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid rgba(255,255,255,0.08);margin-bottom:16px">
              <div class="sidebar-avatar" style="background:linear-gradient(135deg,#ef4444,#8b5cf6)">{username[0].upper()}</div>
              <div>
                <div style="font-weight:700;font-size:1rem">{username}</div>
                <div style="opacity:.6;font-size:.75rem">Administrator</div>
              </div>
            </div>\'\'\', unsafe_allow_html=True)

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
        st.markdown(\'<div class="sec-hdr"><div class="sec-icon">📊</div><div class="sec-title">All Curricula</div></div>\', unsafe_allow_html=True)
        all_c = get_all_curricula()
        if all_c:
            for c in all_c:
                render_curriculum(c, show_author=True, key_prefix="adm")
        else:
            st.info("No curricula generated yet.")

    # ── USERS ──────────────────────────────────────────────────────────────────
    elif page == "👥  Users":
        st.markdown(\'<div class="sec-hdr"><div class="sec-icon">👥</div><div class="sec-title">Registered Users</div></div>\', unsafe_allow_html=True)
        users = get_all_users()
        for u in users:
            role_badge = \'<span class="badge badge-admin">Admin</span>\' if u["role"] == "admin" else \'<span class="badge badge-student">Student</span>\'
            st.markdown(f\'<div class="curr-card"><div class="curr-title">{u["username"]}</div>\' \
                        f\'<div class="curr-meta">{u.get("email","—")}&nbsp;&nbsp;{role_badge}</div></div>\',
                        unsafe_allow_html=True)

    # ── SHARE CURRICULA ────────────────────────────────────────────────────────
    elif page == "📤  Share Curricula":
        st.markdown(\'<div class="sec-hdr"><div class="sec-icon">📤</div><div class="sec-title">Share Curricula</div></div>\', unsafe_allow_html=True)
        all_c = get_all_curricula()
        all_u = get_all_users()
        students = [u for u in all_u if u["role"] == "student"]

        if not all_c:
            st.info("No curricula available to share.")
        elif not students:
            st.info("No students registered yet.")
        else:
            curr_options = {f"{c[\'subject\']} (by {c.get(\'username\',\'?\')})": c for c in all_c}
            selected_title = st.selectbox("Select Curriculum to Share", list(curr_options.keys()))
            selected_curr  = curr_options[selected_title]

            share_option = st.radio("Share With", ["All Students", "Specific Students"])
            if share_option == "Specific Students":
                student_options = {u["username"]: u for u in students}
                selected_names  = st.multiselect("Select Students", list(student_options.keys()))
                target_ids = [student_options[n]["_id"] for n in selected_names]
            else:
                target_ids = [u["_id"] for u in students]

            if st.button("📤 Share Now", type="primary", use_container_width=True):
                for uid in target_ids:
                    share_curriculum(selected_curr["id"], uid)
                st.success(f"✅ Shared \'{selected_title}\' with {len(target_ids)} student(s)!")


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
'''

with open("app.py", "r", encoding="utf-8") as f:
    current = f.read()

# The file ends mid-way; find where auth-hint div ends and append after
# We need to remove the incomplete last line and append complete code
lines = current.split('\n')
# Find the last complete line index
# The auth-hint div was cut at line 395, we need everything from auth-hint onward to be replaced
# Find line index of the st.markdown("""<div class="auth-hint"> line
cutoff = -1
for i, line in enumerate(lines):
    if 'auth-hint' in line and 'st.markdown' in line:
        cutoff = i
        break

if cutoff > 0:
    # Keep everything before the auth-hint line
    kept = '\n'.join(lines[:cutoff])
    # Now add the complete auth-hint + rest of code
    new_content = kept + '\n' + MISSING_CODE
    with open("app.py", "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"Restored! Cut at line {cutoff}, appended complete code.")
else:
    print("Could not find cutoff point, lines:", len(lines))
    for i, l in enumerate(lines[-20:], len(lines)-20):
        print(f"  {i}: {l[:80]}")
