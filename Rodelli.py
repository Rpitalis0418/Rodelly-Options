# ---------- Password gate ----------
def check_password():
    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False

    if st.session_state["authenticated"]:
        return True

    def password_entered():
        if st.session_state.get("pwd_input") == st.secrets.get("app_password"):
            st.session_state["authenticated"] = True
            st.session_state["pwd_error"] = False
        else:
            st.session_state["authenticated"] = False
            st.session_state["pwd_error"] = True

    st.text_input("Password", type="password", on_change=password_entered, key="pwd_input")
    
    if st.session_state.get("pwd_error"):
        st.error("Incorrect password")
        
    return False

if not check_password():
    st.stop()