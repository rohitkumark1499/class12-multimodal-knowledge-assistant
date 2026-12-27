import streamlit as st

from components.login_view import render_login
from components.admin_dashboard import render_admin_dashboard
from components.student_portal import render_student_portal


st.set_page_config(
    page_title="Class 12 Knowledge Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def logout():

    for key in [
        "access_token",
        "user",
        "authenticated",
        "admin_navigation",
    ]:
        st.session_state.pop(key, None)

    st.rerun()


def render_student_placeholder():

    with st.sidebar:

        st.markdown("## 🎓 Class 12 Assistant")
        st.caption("STUDENT PORTAL")

        st.divider()

        st.info("Student Chat Portal will be implemented next.")

        if st.button("Logout", use_container_width=True):
            logout()

    st.title("Student Chat Portal")

    st.info(
        "The student chat interface will be connected to "
        "the questions, conversations and messages APIs "
        "in the next implementation step."
    )


def main():

    authenticated = st.session_state.get(
        "authenticated",
        False,
    )

    if not authenticated:
        render_login()
        return

    user = st.session_state.get("user", {})
    role = user.get("role")

    if role == "admin":
        render_admin_dashboard()

    elif role == "student":
        render_student_portal(
            token=st.session_state.get("access_token"),
            user=st.session_state.get("user", {}),
        )

    else:
        st.error("Unsupported user role.")
        logout()


if __name__ == "__main__":
    main()