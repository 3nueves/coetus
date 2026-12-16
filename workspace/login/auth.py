USERS = {
    "ana@example.com": "secreta",
    "luis@example.com": "1234"
}


def authenticate(email: str, password: str) -> bool:
    """Authenticates a user based on email and password."""
    return USERS.get(email) == password
