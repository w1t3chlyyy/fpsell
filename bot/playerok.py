"""Один проход по Playerok (вызывается из cron)."""
import asyncio
import os
import time
from datetime import datetime, timezone

from PlayerokAPI import Account

from . import core, db

STATUS = {"PAID": "paid", "SENT": "paid", "CONFIRMED": "done", "ROLLED_BACK": "refund"}


def val(x):
    return getattr(x, "value", x)


async def _run(deadline):
    first = not db.get("po:started", False)
    seen = db.get("po:seen", [])
    sent = db.get("po:sent", [])
    async with Account(token=os.environ["PLAYEROK_TOKEN"], timeout=8, retries=1) as acc:
        me = await acc.get_me()
        deals = await acc.deals.search(filter={"userId": me.id, "direction": "OUT"}, first=20)
        for d in deals:
            if val(d.status) in STATUS:
                core.on_order("Playerok", d.id, (d.item and d.item.name) or "Товар",
                              (d.item and d.item.price) or 0, "₽",
                              (d.user and d.user.username) or "?", STATUS[val(d.status)],
                              d.created_at or datetime.now(timezone.utc), d.url, silent=first)

        for chat in await acc.chats.search(filter={"userId": me.id}, first=20):
            m = chat.last_message
            if not m or m.id in seen:
                continue
            if time.time() > deadline:
                break
            seen = (seen + [m.id])[-500:]
            db.put("po:seen", seen)
            if first or val(chat.type) != "PM" or not m.user or not m.text:
                continue
            if m.event or m.text.startswith("{{"):   # служебные
                continue
            if m.user.id == me.id:
                if m.id not in sent and not m.is_auto_response:
                    core.pause(f"Playerok:{chat.id}")
                continue

            replies = []
            core.on_buyer_message("Playerok", chat.id, m.user.username or "?", m.text,
                                  f"https://playerok.com/chats/{chat.id}", replies.append)
            for text in replies:
                msg = await acc.send_message(chat.id, text)
                sent = (sent + [msg.id])[-200:]
                db.put("po:sent", sent)
    if first:
        db.put("po:started", True)


def run(deadline):
    asyncio.run(_run(deadline))
