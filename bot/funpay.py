"""Один проход по FunPay (вызывается из cron)."""
import os
import time

from FunPayAPI import Account
from FunPayAPI.common.enums import MessageTypes, OrderStatuses

from . import core, db

STATUS = {OrderStatuses.PAID: "paid", OrderStatuses.CLOSED: "done",
          OrderStatuses.REFUNDED: "refund", OrderStatuses.PARTIALLY_REFUNDED: "refund"}


def run(deadline):
    acc = Account(os.environ["FUNPAY_KEY"], requests_timeout=8).get(load_catalog=False)
    base = db.get("fp:base")          # None = самый первый запуск
    seen = db.get("fp:seen", {})      # chat_id -> id последнего обработанного сообщения

    for o in reversed(acc.get_sales()[1]):
        if o.status in STATUS:
            core.on_order("FunPay", o.id, o.description, o.price, str(o.currency),
                          o.buyer_username, STATUS[o.status], o.date,
                          f"https://funpay.com/orders/{o.id}/", silent=base is None)

    chats = acc.request_chats()
    if base is None:
        db.put("fp:seen", {str(c.id): c.node_msg_id for c in chats})
        db.put("fp:base", max((c.node_msg_id for c in chats), default=0))
        return

    acc.add_chats(chats)
    for chat in chats:
        last = seen.get(str(chat.id), base)
        if chat.node_msg_id <= last:
            continue
        if time.time() > deadline:    # остальное обработаем в следующий запуск
            break
        messages = acc.get_chat_history(chat.id, interlocutor_username=chat.name)
        fresh = [m for m in messages if m.id > last]
        # отмечаем до ответа, чтобы не ответить дважды
        seen[str(chat.id)] = chat.node_msg_id
        db.put("fp:seen", seen)

        key = f"FunPay:{chat.id}"
        if any(m.author_id == acc.id and not m.by_bot and m.type == MessageTypes.NON_SYSTEM
               for m in fresh):
            core.pause(key)           # вы отвечали сами
            continue
        incoming = [m for m in fresh if m.text and m.type == MessageTypes.NON_SYSTEM
                    and m.author_id not in (0, acc.id) and not m.is_employee]
        if incoming:                  # несколько сообщений подряд - один ответ
            text = "\n".join(m.text for m in incoming)
            command = next((m.text for m in incoming
                            if m.text.lower().startswith(("/продавец", "!продавец"))), None)
            core.on_buyer_message("FunPay", chat.id, chat.name, command or text,
                                  f"https://funpay.com/chat/?node={chat.id}",
                                  lambda t, c=chat: acc.send_message(c.id, t, c.name))
