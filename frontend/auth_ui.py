import streamlit as st

import auth
from config import APP_NAME, TAGLINE

PASSWORD_HINTS = (
    "8+ characters, with letters and digits",
    "No common words (e.g. “password”) or runs like abcd / 1234",
    "No character repeated 3+ times in a row",
    "Must not contain your email name (the part before @)",
)


def _set_mode(mode: str) -> None:
    st.session_state["auth_mode"] = mode


def _login_form() -> None:
    st.subheader("Log in")
    if st.session_state.pop("account_created", False):
        st.success("Account created. Log in below.")
    with st.form("login_form"):
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in", type="primary", width="stretch")
    if submitted:
        err = auth.login(email, password)
        if err:
            st.error(err)
    st.button("New here? Create an account", type="tertiary",
              on_click=_set_mode, args=("register",))


def _register_form() -> None:
    st.subheader("Create account")
    with st.form("register_form"):
        email = st.text_input("Email", key="reg_email")
        password = st.text_input("Password", type="password", key="reg_pw")
        st.caption("Password rules:\n" + "\n".join(f"- {h}" for h in PASSWORD_HINTS))
        submitted = st.form_submit_button("Create account", type="primary", width="stretch")
    if submitted:
        err = auth.register(email, password)
        if err:
            st.error(err)
        else:
            st.session_state["auth_mode"] = "login"
            st.session_state["account_created"] = True
            st.rerun()
    st.button("Already have an account? Log in", type="tertiary",
              on_click=_set_mode, args=("login",))


def render_auth_card() -> None:
    _, mid, _ = st.columns([1, 1.4, 1])
    with mid:
        st.markdown(f"## {APP_NAME}")
        st.caption(TAGLINE)
        with st.container(border=True):
            if st.session_state.get("auth_mode", "login") == "login":
                _login_form()
            else:
                _register_form()