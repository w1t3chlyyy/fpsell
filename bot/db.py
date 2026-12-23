"""Supabase через REST."""
import os
from datetime import datetime, timedelta, timezone

import httpx


def _req(method, path, *, params=None, json=None, prefer=None):
    key = os.environ["SUPABASE_KEY"]
    headers = {"apikey": key}
    if key.startswith("eyJ"):  # старый service_role ключ
        headers["Authorization"] = f"Bearer {key}"
    if prefer:
        headers["Prefer"] = prefer
    r = httpx.request(method, f"{os.environ['SUPABASE_URL'].rstrip('/')}/rest/v1/{path}",
                      params=params, json=json, headers=headers, timeout=10)
    r.raise_for_status()
    return r.json() if r.content else None


def get(key, default=None):
    rows = _req("GET", "kv", params={"key": f"eq.{key}", "select": "value"})
    return rows[0]["value"] if rows else default


def put(key, value):
    _req("POST", "kv", json={"key": key, "value": value}, prefer="resolution=merge-duplicates")


def lock(name, seconds=55):
    """Не даёт двум запускам cron работать одновременно."""
    now = datetime.now(timezone.utc)
    rows = _req("PATCH", "locks", params={"name": f"eq.{name}", "until": f"lt.{now.isoformat()}"},
                json={"until": (now + timedelta(seconds=seconds)).isoformat()},
                prefer="return=representation")
    return bool(rows)


def unlock(name):
    _req("PATCH", "locks", params={"name": f"eq.{name}"},
         json={"until": datetime.now(timezone.utc).isoformat()})


def save_order(platform, oid, title, price, currency, buyer, status, created: datetime):
    """Возвращает прошлый статус (None, если заказ новый)."""
    old = _req("GET", "orders", params={"platform": f"eq.{platform}", "id": f"eq.{oid}",
                                        "select": "status"})
    old = old[0]["status"] if old else None
    if old != status:
        _req("POST", "orders", prefer="resolution=merge-duplicates", json={
            "platform": platform, "id": oid, "title": title, "price": price,
            "currency": currency, "buyer": buyer, "status": status,
            "created": created.astimezone(timezone.utc).isoformat()})
    return old


def stats(since: datetime):
    return _req("POST", "rpc/stats", json={"since": since.isoformat()})


def last_orders(limit=10, platform=None, buyer=None):
    params = {"order": "created.desc", "limit": limit}
    if platform:
        params["platform"] = f"eq.{platform}"
    if buyer:
        params["buyer"] = f"eq.{buyer}"
    return _req("GET", "orders", params=params)
