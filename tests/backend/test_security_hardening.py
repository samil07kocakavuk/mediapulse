from __future__ import annotations

from types import SimpleNamespace

import pytest

from src.backend.app import auth
from src.backend.app.config import Settings
from src.backend.app.dependencies import resolve_client_ip


def _request(forwarded: str | None, host: str | None = "10.0.0.5") -> SimpleNamespace:
    headers = {"x-forwarded-for": forwarded} if forwarded is not None else {}
    client = SimpleNamespace(host=host) if host else None
    return SimpleNamespace(headers=headers, client=client)


@pytest.mark.parametrize(
    ("forwarded", "hops", "expected"),
    [
        # Single proxy: the entry it appended is the real client.
        ("203.0.113.7", 1, "203.0.113.7"),
        # A forged left-most entry must not become the rate-limit key.
        ("1.2.3.4, 203.0.113.7", 1, "203.0.113.7"),
        # Two trusted proxies: second entry from the right.
        ("1.2.3.4, 203.0.113.7, 10.0.0.2", 2, "203.0.113.7"),
        # More hops configured than entries present: fall back to the oldest one.
        ("203.0.113.7", 3, "203.0.113.7"),
        # Header ignored entirely when no proxy is trusted.
        ("1.2.3.4", 0, "10.0.0.5"),
        # No header: socket peer.
        (None, 1, "10.0.0.5"),
        ("  ,  ", 1, "10.0.0.5"),
    ],
)
def test_resolve_client_ip_ignores_spoofed_forwarded_entries(
    forwarded: str | None, hops: int, expected: str
) -> None:
    assert resolve_client_ip(_request(forwarded), hops) == expected  # type: ignore[arg-type]


def test_resolve_client_ip_without_socket_peer() -> None:
    assert resolve_client_ip(_request(None, host=None), 1) == "unknown"  # type: ignore[arg-type]


def test_production_never_signs_with_public_dev_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth, "_ephemeral_secret", None)
    dev_default = auth._DEV_SECRET.encode("utf-8")

    for configured in (auth._DEV_SECRET, "", "   "):
        prod = Settings(app_env="production", auth_secret_key=configured)
        key = auth._secret_bytes(prod)
        assert key != dev_default
        assert len(key) == 32
        # Stable within the process so issued tokens keep validating.
        assert auth._secret_bytes(prod) == key


def test_configured_secret_and_dev_default_are_respected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth, "_ephemeral_secret", None)

    prod = Settings(app_env="production", auth_secret_key="a-real-production-secret")
    assert auth._secret_bytes(prod) == b"a-real-production-secret"

    dev = Settings(app_env="development", auth_secret_key="")
    assert auth._secret_bytes(dev) == auth._DEV_SECRET.encode("utf-8")
