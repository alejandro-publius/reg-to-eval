"""Check that the mock grading loop can run with an empty token cache."""

import socket

import pytest


@pytest.fixture
def offline_grading(monkeypatch, tmp_path):
    # Inspect may estimate usage by downloading tokenizer data if a mock reply
    # omits its usage metadata. A warm developer cache can hide that regression.
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path / "tokens"))
    attempted = []
    connect = socket.socket.connect

    def check_connection(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            attempted.append(address)
            raise OSError("Mock grading must work offline")
        return connect(sock, address)

    monkeypatch.setattr(socket.socket, "connect", check_connection)
    yield
    # A provider may catch the exception and continue. Still fail the test.
    assert not attempted, f"Unexpected network connections from mock grading: {attempted}"
