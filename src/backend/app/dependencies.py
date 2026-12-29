from __future__ import annotations

from collections.abc import AsyncIterator
from functools import lru_cache

import httpx
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from .config import Settings, get_settings
from .db import async_session_factory
from .integrations.steam import SteamClient
from .integrations.tmdb import TMDBClient
from .integrations.trakt import TraktClient
from .integrations.watchmode import WatchmodeClient
from .integrations.youtube import YouTubeClient
from .services.limits import SlidingWindowLimiter


async def get_http_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(
        timeout=180.0,
        follow_redirects=True,
        headers={"User-Agent": "MediaPulse/0.1"},
    ) as client:
        yield client


async def get_session() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session


def get_tmdb_client(
    http: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_settings),
) -> TMDBClient:
    return TMDBClient(http, settings)


def get_trakt_client(
    http: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_settings),
) -> TraktClient:
    return TraktClient(http, settings)


def get_youtube_client(
    http: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_settings),
) -> YouTubeClient:
    return YouTubeClient(http, settings)


def get_steam_client(
    http: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_settings),
) -> SteamClient:
    return SteamClient(http, settings)


def get_watchmode_client(
    http: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_settings),
) -> WatchmodeClient:
    return WatchmodeClient(http, settings)


@lru_cache
def get_rate_limiter() -> SlidingWindowLimiter:
    settings = get_settings()
    return SlidingWindowLimiter(settings.rate_limit_per_hour, settings.rate_limit_per_day)


def resolve_client_ip(request: Request, trusted_proxy_hops: int) -> str:
    """Return the client address used as the rate-limit key.

    Each trusted reverse proxy appends the address it received the request
    from to ``X-Forwarded-For``; anything further left is client-supplied and
    can be forged. Only the entry written by the outermost trusted proxy is
    used, so a spoofed header cannot mint fresh rate-limit buckets.
    """
    direct = request.client.host if request.client and request.client.host else "unknown"
    if trusted_proxy_hops <= 0:
        return direct
    forwarded = [
        part.strip()
        for part in request.headers.get("x-forwarded-for", "").split(",")
        if part.strip()
    ]
    if not forwarded:
        return direct
    return forwarded[-min(trusted_proxy_hops, len(forwarded))]


def client_ip(request: Request) -> str:
    return resolve_client_ip(request, get_settings().trusted_proxy_hops)
