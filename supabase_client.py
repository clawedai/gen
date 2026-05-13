"""Shared Supabase REST client."""
from __future__ import annotations
import os
import httpx

SUPABASE_URL = os.getenv("SUPABASE_URL", "https://xdhnbivgzzjtfmidgwlt.supabase.co")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")


class SupabaseClient:
    """Sync Supabase REST client using httpx."""

    def __init__(self, timeout: int = 30):
        self.url = SUPABASE_URL
        self.key = SUPABASE_SERVICE_KEY
        self._timeout = timeout

    def _headers(self) -> dict:
        return {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def select(
        self,
        table: str,
        select: str = "*",
        eq: str = "",
        order: str = "",
        limit: int = 0,
        offset: int = 0,
    ) -> list[dict]:
        params = [f"select={select}"]
        if eq:
            params.append(eq)
        if order:
            params.append(f"order={order}")
        if limit > 0:
            params.append(f"limit={limit}")
        if offset > 0:
            params.append(f"offset={offset}")
        url = f"{self.url}/rest/v1/{table}?{'&'.join(params)}"
        resp = httpx.get(url, headers=self._headers(), timeout=self._timeout)
        resp.raise_for_status()
        return resp.json() if resp.text else []
