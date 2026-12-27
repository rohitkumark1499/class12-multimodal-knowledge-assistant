from pathlib import Path

import pandas as pd
import streamlit as st

from services.api_client import (
    APIError,
    get_documents,
    get_subjects,
    upload_document,
)


def format_file_size(size: int | None) -> str:
    if not size:
        return "—"

    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"

    return f"{size / (1024 * 1024):.1f} MB"


def format_date(value: str | None) -> str:
    if not value:
        return "—"

    try:
        return value.replace("T", " ")[:16]
    except AttributeError:
        return "—"


def status_label(value: str | None) -> str:
    labels = {
        "completed": "Ingested Successfully",
        "processing": "In Progress",
        "pending": "Pending",
        "failed": "Ingestion Failed",
    }

    return labels.get(
        (value or "").lower(),
        value or "Unknown",
    )


def render_admin_styles():

    st.html(
        """
        <style>
        [data-testid="stSidebar"] {
            background: linear-gradient(
                180deg,
                #071342 0%,
                #101f58 100%
            );
        }

        [data-testid="stSidebar"] * {
            color: #f4f5ff;
        }

        [data-testid="stSidebar"] [data-testid="stRadio"] label {
            padding: 9px 12px;
            border-radius: 8px;
        }

        /* Logout button - normal state */
        .st-key-admin_logout_button button {
            background: transparent !important;
            color: #ffffff !important;
            border: 1px solid #7b89b8 !important;
            border-radius: 9px !important;
            font-weight: 650 !important;
        }

        /* Logout button - hover state */
        .st-key-admin_logout_button button:hover {
            background: #ffffff !important;
            color: #071342 !important;
            border: 1px solid #ffffff !important;
        }

        .admin-header {
            color: #17192b;
            font-size: 27px;
            font-weight: 750;
            margin-bottom: 2px;
        }

        .admin-subtitle {
            color: #777d90;
            font-size: 13px;
            margin-bottom: 22px;
        }

        .admin-card {
            background: #ffffff;
            border: 1px solid #e4e6ed;
            border-radius: 12px;
            padding: 17px 18px;
            min-height: 105px;
            box-shadow: 0 2px 8px rgba(20, 25, 60, 0.025);
        }

        .admin-card-label {
            color: #73798b;
            font-size: 12px;
            font-weight: 600;
        }

        .admin-card-value {
            color: #17192b;
            font-size: 27px;
            font-weight: 750;
            margin-top: 7px;
        }

        .admin-card-icon {
            font-size: 19px;
            margin-right: 7px;
        }

        .upload-panel {
            background: #ffffff;
            border: 1px solid #e4e6ed;
            border-radius: 13px;
            padding: 22px;
        }

        div.stButton > button[kind="primary"] {
            background: linear-gradient(
                90deg,
                #5926d9,
                #7134e7
            );
            border: none;
            color: white;
            border-radius: 9px;
            font-weight: 650;
        }

        div.stButton > button[kind="primary"]:hover {
            background: #4f20c5;
            color: white;
            border: none;
        }

        div[data-testid="stMetric"] {
            background: white;
            border: 1px solid #e4e6ed;
            padding: 14px 16px;
            border-radius: 11px;
        }
        </style>
        """
    )


def render_sidebar():

    with st.sidebar:

        st.markdown("## 🎓 Class 12 Assistant")
        st.caption("ADMIN PORTAL")

        st.divider()

        page = st.radio(
            "Navigation",
            [
                "Dashboard",
                "Upload Document",
                "Documents",
                "Ingestion Jobs",
            ],
            label_visibility="collapsed",
            key="admin_navigation",
        )

        st.divider()

        user = st.session_state.get("user", {})

        st.markdown("### 👤 Admin User")
        st.caption(user.get("email", ""))

        with st.sidebar.container(key="admin_logout_button"):
            if st.button(
                "Logout",
                use_container_width=True,
            ):
                for key in [
                    "access_token",
                    "user",
                    "authenticated",
                ]:
                    st.session_state.pop(key, None)

                st.rerun()

    return page


def render_statistics(documents: list[dict]):

    total = len(documents)

    completed = sum(
        1 for doc in documents
        if doc.get("ingestion_status") == "completed"
    )

    processing = sum(
        1 for doc in documents
        if doc.get("ingestion_status") in {"pending", "processing"}
    )

    failed = sum(
        1 for doc in documents
        if doc.get("ingestion_status") == "failed"
    )

    columns = st.columns(4)

    metrics = [
        ("📚", "Total Documents", total),
        ("🟢", "Completed", completed),
        ("🔄", "Processing / Pending", processing),
        ("❌", "Failed", failed),
    ]

    for column, (icon, label, value) in zip(columns, metrics):

        with column:
            st.metric(
                label=f"{icon} {label}",
                value=value,
            )


def documents_dataframe(documents: list[dict]):

    rows = []

    for doc in documents:

        rows.append({
            "Document": doc.get("file_name", doc.get("title")),
            "Title": doc.get("title"),
            "Subject": doc.get("subject_name"),
            "Pages": doc.get("total_pages") or "—",
            "File Size": format_file_size(
                doc.get("file_size")
            ),
            "Uploaded On": format_date(
                doc.get("created_at")
            ),
            "Ingestion Status": status_label(
                doc.get("ingestion_status")
            ),
        })

    return pd.DataFrame(rows)


def render_dashboard(documents: list[dict]):

    st.markdown(
        '<div class="admin-header">Documents</div>'
        '<div class="admin-subtitle">'
        'Manage your uploaded textbooks and track ingestion status'
        '</div>',
        unsafe_allow_html=True,
    )

    render_statistics(documents)

    st.divider()

    st.subheader("Recent Documents")

    if not documents:
        st.info(
            "No documents uploaded yet. "
            "Use Upload Document to add your first textbook."
        )
        return

    df = documents_dataframe(documents)

    st.dataframe(
        df.head(10),
        use_container_width=True,
        hide_index=True,
    )


def render_upload_page(token: str):

    st.markdown(
        '<div class="admin-header">Upload Document</div>'
        '<div class="admin-subtitle">'
        'Upload a PDF textbook and process it into the knowledge base'
        '</div>',
        unsafe_allow_html=True,
    )

    try:
        subjects = get_subjects(token)

    except APIError as exc:
        st.error(f"Unable to load subjects: {exc}")
        return

    if not subjects:
        st.warning(
            "No active subjects are available. "
            "Please check the subjects in the database."
        )
        return

    with st.container(border=True):

        st.markdown("### 📄 PDF Document Details")

        uploaded_file = st.file_uploader(
            "Choose a PDF file",
            type=["pdf"],
            accept_multiple_files=False,
            help="Only PDF files are supported by the current backend.",
        )

        default_title = (
            Path(uploaded_file.name).stem
            if uploaded_file
            else ""
        )

        title = st.text_input(
            "Document Title",
            value=default_title,
            max_chars=255,
            placeholder="Enter document title",
            key="admin_document_title",
        )

        selected_subject = st.selectbox(
            "Subject",
            options=subjects,
            format_func=lambda subject: subject["name"],
        )

        description = st.text_area(
            "Description (Optional)",
            max_chars=2000,
            placeholder="Enter a short description",
        )

        st.caption(
            "The current backend supports PDF files up to 25 MB "
            "and processes ingestion synchronously."
        )

        submitted = st.button(
            "Upload and Process",
            type="primary",
            use_container_width=True,
        )

        if submitted:

            if uploaded_file is None:
                st.error("Please select a PDF file.")

            elif not title.strip():
                st.error("Please enter a document title.")

            elif uploaded_file.size == 0:
                st.error("The selected file is empty.")

            elif uploaded_file.size > 25 * 1024 * 1024:
                st.error("The PDF exceeds the 25 MB upload limit.")

            else:

                try:
                    with st.spinner(
                        "Uploading PDF and running ingestion. "
                        "This may take a while..."
                    ):
                        result = upload_document(
                            token=token,
                            uploaded_file=uploaded_file,
                            title=title.strip(),
                            subject_id=selected_subject["id"],
                            description=description.strip(),
                        )

                    st.session_state["last_upload_result"] = result

                    ingestion_status = result.get(
                        "ingestion_status",
                        result.get("status"),
                    )

                    if ingestion_status == "completed":
                        st.success(
                            "PDF uploaded and ingested successfully."
                        )

                    elif ingestion_status == "failed":
                        st.error(
                            "PDF uploaded, but ingestion failed."
                        )

                    else:
                        st.warning(
                            f"Upload completed with status: "
                            f"{ingestion_status}"
                        )

                    st.markdown("#### Upload Result")

                    st.write(
                        "**Filename:**",
                        result.get("file_name"),
                    )

                    st.write(
                        "**Document status:**",
                        result.get("status"),
                    )

                    st.write(
                        "**Ingestion status:**",
                        status_label(ingestion_status),
                    )

                    st.write(
                        "**Document ID:**",
                        result.get("document_id"),
                    )

                    st.write(
                        "**Ingestion Job ID:**",
                        result.get("ingestion_job_id"),
                    )

                except APIError as exc:
                    st.error(str(exc))


def render_documents_page(token: str):

    st.markdown(
        '<div class="admin-header">Documents</div>'
        '<div class="admin-subtitle">'
        'View uploaded PDF files and their ingestion results'
        '</div>',
        unsafe_allow_html=True,
    )

    status_filter = st.selectbox(
        "Filter by ingestion status",
        [
            "All",
            "completed",
            "processing",
            "pending",
            "failed",
        ],
        format_func=lambda value: (
            "All Statuses"
            if value == "All"
            else status_label(value)
        ),
    )

    try:
        documents = get_documents(
            token,
            status=(
                None
                if status_filter == "All"
                else status_filter
            ),
        )

    except APIError as exc:
        st.error(str(exc))
        return

    if not documents:
        st.info("No documents found.")
        return

    st.dataframe(
        documents_dataframe(documents),
        use_container_width=True,
        hide_index=True,
    )


def render_ingestion_jobs_page(token: str):

    st.markdown(
        '<div class="admin-header">Ingestion Jobs</div>'
        '<div class="admin-subtitle">'
        'Monitor the processing results of uploaded documents'
        '</div>',
        unsafe_allow_html=True,
    )

    try:
        documents = get_documents(token)

    except APIError as exc:
        st.error(str(exc))
        return

    rows = []

    for doc in documents:

        rows.append({
            "Filename": doc.get("file_name"),
            "Subject": doc.get("subject_name"),
            "Status": status_label(
                doc.get("ingestion_status")
            ),
            "Current Stage": doc.get("ingestion_stage") or "—",
            "Retry Count": doc.get("retry_count", 0),
            "Error": doc.get("ingestion_error") or "—",
        })

    if not rows:
        st.info("No ingestion jobs are available.")
        return

    st.dataframe(
        pd.DataFrame(rows),
        use_container_width=True,
        hide_index=True,
    )


def render_admin_dashboard():

    render_admin_styles()

    token = st.session_state.get("access_token")

    if not token:
        st.error("Your session has expired. Please log in again.")
        st.session_state["authenticated"] = False
        st.rerun()
        return

    page = render_sidebar()

    if page == "Upload Document":
        render_upload_page(token)

    elif page == "Documents":
        render_documents_page(token)

    elif page == "Ingestion Jobs":
        render_ingestion_jobs_page(token)

    else:
        try:
            documents = get_documents(token)
            render_dashboard(documents)

        except APIError as exc:
            st.error(f"Unable to load dashboard: {exc}")