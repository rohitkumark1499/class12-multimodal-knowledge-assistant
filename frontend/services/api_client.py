import requests

from config import (
    LOGIN_URL,
    CURRENT_USER_URL,
    API_BASE_URL,
)


class APIError(Exception):
    """Raised when the backend API returns an error."""


def _get_error_message(response: requests.Response) -> str:
    try:
        detail = response.json().get("detail")
        if detail:
            return str(detail)
    except ValueError:
        pass

    return f"Backend request failed with status {response.status_code}."


def login_user(username: str, password: str) -> tuple[str, dict]:

    try:
        response = requests.post(
            LOGIN_URL,
            data={
                "username": username,
                "password": password,
            },
            timeout=30,
        )

        if response.status_code == 401:
            raise APIError("Incorrect email or password.")

        response.raise_for_status()

        token_data = response.json()
        token = token_data.get("access_token")

        if not token:
            raise APIError("No access token returned by the backend.")

        user_response = requests.get(
            CURRENT_USER_URL,
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
        )

        user_response.raise_for_status()

        user_data = user_response.json()

        user = {
            "email": user_data["email"],
            "role": user_data["role"].strip().lower(),
        }

        if user["role"] not in {"admin", "student"}:
            raise APIError("Unsupported user role.")

        return token, user

    except APIError:
        raise

    except requests.RequestException as exc:
        raise APIError(
            "Unable to connect to the authentication service."
        ) from exc

    except (ValueError, KeyError) as exc:
        raise APIError(
            "The backend returned an invalid authentication response."
        ) from exc


def _auth_headers(token: str) -> dict:
    return {
        "Authorization": f"Bearer {token}",
    }


def _handle_response(response: requests.Response) -> dict:
    if not response.ok:
        raise APIError(_get_error_message(response))

    try:
        return response.json()
    except ValueError as exc:
        raise APIError("The backend returned invalid JSON.") from exc


def get_subjects(token: str) -> list[dict]:

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/v1/documents/subjects",
            headers=_auth_headers(token),
            timeout=30,
        )

        data = _handle_response(response)
        return data.get("subjects", [])

    except APIError:
        raise

    except requests.RequestException as exc:
        raise APIError("Unable to retrieve subjects.") from exc


def get_documents(
    token: str,
    status: str | None = None,
    subject_id: str | None = None,
) -> list[dict]:

    params = {}

    if status:
        params["status"] = status

    if subject_id:
        params["subject_id"] = subject_id

    try:
        response = requests.get(
            f"{API_BASE_URL}/api/v1/documents/",
            headers=_auth_headers(token),
            params=params,
            timeout=30,
        )

        data = _handle_response(response)
        return data.get("documents", [])

    except APIError:
        raise

    except requests.RequestException as exc:
        raise APIError("Unable to retrieve documents.") from exc


def upload_document(
    token: str,
    uploaded_file,
    title: str,
    subject_id: str,
    description: str = "",
) -> dict:

    files = {
        "file": (
            uploaded_file.name,
            uploaded_file.getvalue(),
            "application/pdf",
        )
    }

    data = {
        "title": title,
        "subject_id": subject_id,
        "description": description,
    }

    try:
        response = requests.post(
            f"{API_BASE_URL}/api/v1/documents/upload",
            headers=_auth_headers(token),
            files=files,
            data=data,
            timeout=(20, 900),
        )

        return _handle_response(response)

    except APIError:
        raise

    except requests.Timeout as exc:
        raise APIError(
            "The upload request timed out. Check the backend before retrying "
            "to avoid uploading the same PDF twice."
        ) from exc

    except requests.RequestException as exc:
        raise APIError("Unable to upload the PDF.") from exc

def get_conversations(token: str, skip: int = 0, limit: int = 50):
    """Fetch the authenticated student's conversations."""
    response = requests.get(
        f"{API_BASE_URL}/api/v1/conversations/",
        headers=_auth_headers(token),
        params={"skip": skip, "limit": limit},
        timeout=30,
    )
    return _handle_response(response)


def get_conversation_messages(
    token: str,
    conversation_id: str,
    skip: int = 0,
    limit: int = 100,
):
    """Fetch messages belonging to one conversation."""
    response = requests.get(
        f"{API_BASE_URL}/api/v1/messages/conversation/{conversation_id}",
        headers=_auth_headers(token),
        params={"skip": skip, "limit": limit},
        timeout=30,
    )
    return _handle_response(response)


def ask_question(
    token: str,
    question: str,
    conversation_id: str | None = None,
):
    """Submit a question, optionally continuing an existing conversation."""
    response = requests.post(
        f"{API_BASE_URL}/api/v1/questions/ask",
        headers=_auth_headers(token),
        json={
            "question": question,
            "conversation_id": conversation_id,
        },
        timeout=300,
    )
    return _handle_response(response)


def get_asset_image(token: str, asset_id: str) -> bytes:
    """Download an extracted textbook image using the authenticated asset API."""
    response = requests.get(
        f"{API_BASE_URL}/api/v1/assets/{asset_id}",
        headers=_auth_headers(token),
        timeout=30,
    )
    response.raise_for_status()
    return response.content

