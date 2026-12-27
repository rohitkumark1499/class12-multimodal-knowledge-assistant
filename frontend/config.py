import os


API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000",
).rstrip("/")


LOGIN_URL = f"{API_BASE_URL}/api/v1/auth/login"
CURRENT_USER_URL = f"{API_BASE_URL}/api/v1/test/me"