import streamlit as st

from services.api_client import (
    ask_question,
    get_asset_image,
    get_conversation_messages,
    get_conversations,
)


def render_student_styles():
    st.html(
        """
        <style>
        .stApp {
            background: #f7f8fc;
        }

        [data-testid="stSidebar"] {
            background: #111827;
            border-right: 1px solid #202b3e;
        }

        [data-testid="stSidebar"] * {
            color: #e5e7eb;
        }

        [data-testid="stSidebar"] button {
            width: 100%;
            text-align: left;
            border: 1px solid transparent;
            background: transparent;
            border-radius: 9px;
            padding: 0.45rem 0.65rem;
        }

        [data-testid="stSidebar"] button:hover {
            background: #263449;
            border-color: #35445b;
        }

        .student-heading {
            color: #172033;
            font-size: 1.65rem;
            font-weight: 700;
            margin-bottom: 0.2rem;
        }

        .student-subheading {
            color: #687386;
            font-size: 0.92rem;
            margin-bottom: 1.5rem;
        }

        .welcome-panel {
            background: #ffffff;
            border: 1px solid #e6e9f0;
            border-radius: 16px;
            padding: 2rem;
            margin-top: 2rem;
        }

        .welcome-title {
            color: #172033;
            font-size: 1.45rem;
            font-weight: 700;
            margin-bottom: 0.5rem;
        }

        .welcome-description {
            color: #687386;
            font-size: 0.95rem;
        }

        div[data-testid="stChatMessage"] {
            border-radius: 14px;
        }

        div[data-testid="stChatInput"] {
            border-color: #d9deea;
        }

        .sidebar-brand {
            font-size: 1.15rem;
            font-weight: 700;
            color: #ffffff;
            padding: 0.5rem 0 1rem 0;
        }

        .sidebar-caption {
            color: #9ca3af;
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            margin-top: 1.25rem;
            margin-bottom: 0.45rem;
        }
        </style>
        """
    )


def _initialize_student_state():
    defaults = {
        "student_conversation_id": None,
        "student_messages": [],
        "student_loaded_conversation_id": None,
        "student_asset_cache": {},
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _as_list(value):
    if value is None:
        return []

    if isinstance(value, list):
        return value

    if isinstance(value, tuple):
        return list(value)

    if isinstance(value, dict):
        # Some APIs wrap a list inside a named property.
        for key in ("items", "results", "citations", "images"):
            if isinstance(value.get(key), list):
                return value[key]
        return [value]

    return []


def _get_conversation_list(token):
    try:
        result = get_conversations(token, skip=0, limit=50)

        if isinstance(result, dict):
            return result.get("conversations", [])

        if isinstance(result, list):
            return result

    except Exception as exc:
        st.sidebar.error(f"Unable to load chat history: {exc}")

    return []


def _start_new_conversation():
    st.session_state["student_conversation_id"] = None
    st.session_state["student_messages"] = []
    st.session_state["student_loaded_conversation_id"] = None
    st.rerun()


def _select_conversation(conversation_id):
    st.session_state["student_conversation_id"] = str(conversation_id)
    st.session_state["student_loaded_conversation_id"] = None
    st.rerun()


def _load_selected_conversation(token):
    conversation_id = st.session_state["student_conversation_id"]

    if not conversation_id:
        st.session_state["student_messages"] = []
        st.session_state["student_loaded_conversation_id"] = None
        return

    loaded_id = st.session_state["student_loaded_conversation_id"]

    if loaded_id == conversation_id:
        return

    try:
        result = get_conversation_messages(
            token=token,
            conversation_id=conversation_id,
            skip=0,
            limit=100,
        )

        messages = result.get("messages", []) if isinstance(result, dict) else []

        normalized_messages = []

        for message in messages:
            normalized_messages.append(
                {
                    "role": message.get("role", "assistant"),
                    "content": message.get("content", ""),
                    "citations": message.get("citations", []),
                    "images": message.get("images", []),
                    "detected_subjects": message.get(
                        "detected_subjects", []
                    ),
                    "answerable": message.get("answerable"),
                }
            )

        st.session_state["student_messages"] = normalized_messages
        st.session_state["student_loaded_conversation_id"] = conversation_id

    except Exception as exc:
        st.error(f"Unable to load this conversation: {exc}")
        st.session_state["student_messages"] = []
        st.session_state["student_loaded_conversation_id"] = conversation_id


def _get_source_value(source, keys, default=None):
    if not isinstance(source, dict):
        return default

    for key in keys:
        value = source.get(key)
        if value not in (None, ""):
            return value

    return default


def _render_source_image(token, asset_id, source_title):
    if not asset_id:
        return

    cache = st.session_state["student_asset_cache"]

    try:
        if asset_id not in cache:
            cache[asset_id] = get_asset_image(token, str(asset_id))

        st.image(
            cache[asset_id],
            caption=source_title,
            use_container_width=True,
        )

    except Exception:
        st.caption(f"Supporting image could not be loaded: {source_title}")


def _render_citations(token, citations):
    citations = _as_list(citations)

    if not citations:
        return

    st.markdown("**Sources**")

    for index, citation in enumerate(citations, start=1):
        if isinstance(citation, str):
            with st.expander(f"Source {index}"):
                st.write(citation)
            continue

        if not isinstance(citation, dict):
            continue

        document_title = _get_source_value(
            citation,
            (
                "document_title",
                "document_name",
                "title",
                "file_name",
                "filename",
            ),
            "Textbook source",
        )

        subject = _get_source_value(
            citation,
            ("subject_name", "subject"),
        )

        chapter = _get_source_value(
            citation,
            ("chapter", "section_title", "section"),
        )

        page_number = _get_source_value(
            citation,
            ("page_number", "page"),
        )

        excerpt = _get_source_value(
            citation,
            ("excerpt", "source_excerpt", "content", "text", "chunk_text"),
        )

        asset_id = citation.get("asset_id")

        heading_parts = [f"Source {index}: {document_title}"]

        if page_number is not None:
            heading_parts.append(f"Page {page_number}")

        with st.expander(" | ".join(heading_parts)):
            if subject:
                st.caption(f"Subject: {subject}")

            if chapter:
                st.caption(f"Chapter / Section: {chapter}")

            if page_number is not None:
                st.caption(f"Page: {page_number}")

            if excerpt:
                st.markdown("**Supporting excerpt**")
                st.text(str(excerpt))

            if asset_id:
                _render_source_image(
                    token,
                    asset_id,
                    str(document_title),
                )


def _render_message(token, message):
    role = message.get("role", "assistant")
    content = message.get("content", "")

    if role not in ("user", "assistant"):
        role = "assistant"

    with st.chat_message(role):
        st.markdown(content or "")

        if role == "assistant":
            detected_subjects = _as_list(
                message.get("detected_subjects")
            )

            if detected_subjects:
                subject_names = []

                for subject in detected_subjects:
                    if isinstance(subject, dict):
                        name = subject.get("name") or subject.get("subject_name")
                        if name:
                            subject_names.append(str(name))
                    else:
                        subject_names.append(str(subject))

                if subject_names:
                    st.caption(
                        "Detected subjects: " + ", ".join(subject_names)
                    )

            _render_citations(
                token,
                message.get("citations"),
            )

            # Some answer responses may include visual assets separately
            # from the citation records.
            images = _as_list(message.get("images"))

            for image_item in images:
                if not isinstance(image_item, dict):
                    continue

                asset_id = image_item.get("asset_id")

                if asset_id:
                    caption = (
                        image_item.get("caption")
                        or image_item.get("description")
                        or "Supporting textbook visual"
                    )

                    _render_source_image(
                        token,
                        asset_id,
                        str(caption),
                    )


def _render_sidebar(token, user, conversations):
    with st.sidebar:
        st.markdown(
            '<div class="sidebar-brand">Class 12 Knowledge Assistant</div>',
            unsafe_allow_html=True,
        )

        if st.button(
            "＋  New conversation",
            key="student_new_conversation",
            use_container_width=True,
        ):
            _start_new_conversation()

        st.markdown(
            '<div class="sidebar-caption">Your conversations</div>',
            unsafe_allow_html=True,
        )

        if not conversations:
            st.caption("Your previous conversations will appear here.")
        else:
            current_id = st.session_state["student_conversation_id"]

            for conversation in conversations:
                conversation_id = str(conversation.get("id", ""))

                if not conversation_id:
                    continue

                title = (
                    conversation.get("title")
                    or "New conversation"
                )

                label = str(title).strip()

                if len(label) > 34:
                    label = label[:31] + "..."

                if conversation_id == current_id:
                    label = "●  " + label

                if st.button(
                    label,
                    key=f"student_chat_{conversation_id}",
                    use_container_width=True,
                ):
                    _select_conversation(conversation_id)

        st.divider()

        email = (
            user.get("email", "Student")
            if isinstance(user, dict)
            else "Student"
        )

        st.caption(f"Signed in as {email}")

        if st.button(
            "Log out",
            key="student_logout",
            use_container_width=True,
        ):
            for key in (
                "access_token",
                "user",
                "authenticated",
                "student_conversation_id",
                "student_messages",
                "student_loaded_conversation_id",
                "student_asset_cache",
            ):
                st.session_state.pop(key, None)

            st.rerun()


def render_student_portal(token, user):
    _initialize_student_state()
    render_student_styles()

    conversations = _get_conversation_list(token)

    _render_sidebar(
        token=token,
        user=user,
        conversations=conversations,
    )

    _load_selected_conversation(token)

    st.markdown(
        '<div class="student-heading">Student Learning Assistant</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="student-subheading">'
        "Ask questions from your Class 12 textbooks. "
        "The assistant identifies the relevant subject automatically."
        "</div>",
        unsafe_allow_html=True,
    )

    messages = st.session_state["student_messages"]

    if not messages:
        st.markdown(
            """
            <div class="welcome-panel">
                <div class="welcome-title">
                    What would you like to learn today?
                </div>
                <div class="welcome-description">
                    Ask a question from Physics, Chemistry, Biology,
                    Mathematics or another subject available in the
                    textbook knowledge base.
                    <br><br>
                    You can also ask questions that connect multiple subjects.
                    Relevant textbook sources will be shown with the answer
                    whenever citations are available.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    else:
        for message in messages:
            _render_message(token, message)

    prompt = st.chat_input(
        "Ask a question about your Class 12 textbooks..."
    )

    if prompt and prompt.strip():
        question = prompt.strip()

        st.session_state["student_messages"].append(
            {
                "role": "user",
                "content": question,
                "citations": [],
            }
        )

        try:
            with st.spinner("Searching your textbooks and preparing an answer..."):
                result = ask_question(
                    token=token,
                    question=question,
                    conversation_id=st.session_state[
                        "student_conversation_id"
                    ],
                )

            if not isinstance(result, dict):
                raise ValueError("The question API returned an unexpected response.")

            new_conversation_id = result.get("conversation_id")

            if new_conversation_id:
                st.session_state["student_conversation_id"] = str(
                    new_conversation_id
                )
                st.session_state["student_loaded_conversation_id"] = str(
                    new_conversation_id
                )

            answer = (
                result.get("answer")
                or result.get("content")
                or result.get("message")
                or "The API did not return an answer."
            )

            st.session_state["student_messages"].append(
                {
                    "role": "assistant",
                    "content": str(answer),
                    "citations": result.get("citations", []),
                    "images": result.get("images", []),
                    "detected_subjects": result.get(
                        "detected_subjects", []
                    ),
                    "answerable": result.get("answerable"),
                }
            )

        except Exception as exc:
            st.session_state["student_messages"].append(
                {
                    "role": "assistant",
                    "content": (
                        "I couldn't process that question because the "
                        f"request failed.\n\nDetails: `{exc}`"
                    ),
                    "citations": [],
                }
            )

        st.rerun()