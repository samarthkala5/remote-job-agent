import socket

import pytest

from shared.io_utils import load_config, load_profile


@pytest.fixture(autouse=True)
def no_network(monkeypatch, request):
    """Tests must pass with no internet and no logins."""
    for name in ("IMAP_HOST", "IMAP_USER", "IMAP_PASS", "GITHUB_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    if "app" in request.node.name:
        return  # Streamlit's test runner opens local sockets

    def blocked(*args, **kwargs):
        raise OSError("network is blocked in tests")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)


@pytest.fixture
def profile():
    return load_profile()


@pytest.fixture
def config():
    return load_config()
