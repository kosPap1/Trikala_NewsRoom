from __future__ import annotations

from typing import Optional

import requests


DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    )
}


def make_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    return session


def fetch_html(session: requests.Session, url: str, timeout: int = 25) -> Optional[str]:
    try:
        response = session.get(url, timeout=timeout)
        response.raise_for_status()

        if response.apparent_encoding:
            response.encoding = response.apparent_encoding

        return response.text
    except Exception as e:
        print(f"[FETCH ERROR] {url} -> {e}")
        return None