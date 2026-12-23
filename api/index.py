import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Header, HTTPException, Request  # noqa: E402

from bot import core, db  # noqa: E402

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
logging.basicConfig(level=logging.INFO)
COMMANDS = {"stats": "Статистика продаж", "orders": "Последние заказы",
            "ai_on": "Включить ИИ", "ai_off": "Выключить ИИ",
            "models": "Модели rusapix", "help": "Список команд"}


def check(value):
    if value != os.environ["CRON_SECRET"]:
        raise HTTPException(403)


@app.get("/")
def home():
    return {"ok": True}


@app.get("/setup")
def setup(key: str, request: Request):
    check(key)
    url = f"https://{request.headers['host']}/telegram"
    r = core.tg("setWebhook", url=url, secret_token=os.environ["CRON_SECRET"])
    core.tg("setMyCommands",
            commands=[{"command": c, "description": d} for c, d in COMMANDS.items()])
    return r.json()


@app.get("/cron/{job}")
def cron(job: str, x_cron_secret: str = Header("")):
    check(x_cron_secret)
    env = {"funpay": "FUNPAY_KEY", "playerok": "PLAYEROK_TOKEN"}.get(job)
    if not env or not os.getenv(env):
        return {"skip": "выключено"}
    if not db.lock(job):
        return {"skip": "уже работает"}
    try:
        module = __import__(f"bot.{job}", fromlist=["run"])
        module.run(time.time() + 12)
        db.put(f"err:{job}", 0)
    except Exception as e:
        logging.exception(job)
        if time.time() - db.get(f"err:{job}", 0) > 3600:  # не чаще раза в час
            core.send_owner(f"⚠️ {job}: {type(e).__name__}: {str(e)[:300]}")
            db.put(f"err:{job}", time.time())
        return {"ok": False}
    finally:
        db.unlock(job)
    return {"ok": True}


def command(text):
    cmd = text.split()[0].split("@")[0]
    if cmd == "/stats":
        now = datetime.now(timezone(timedelta(hours=3)))  # МСК
        periods = (("Сегодня", now.replace(hour=0, minute=0, second=0, microsecond=0)),
                   ("7 дней", now - timedelta(days=7)), ("30 дней", now - timedelta(days=30)),
                   ("Всё время", datetime(2000, 1, 1, tzinfo=timezone.utc)))
        out = []
        for name, since in periods:
            lines = [f"  {r['platform']}: {r['n']} шт. на {r['total']} {r['currency']}"
                     for r in db.stats(since)]
            out.append("\n".join([f"📊 {name}", *(lines or ["  продаж нет"])]))
        return "\n\n".join(out)
    if cmd == "/orders":
        return "\n".join(f"{o['platform']} #{o['id']} | {o['title'][:40]} | {o['price']} "
                         f"{o['currency']} | {o['buyer']} | {o['status']}"
                         for o in db.last_orders()) or "Заказов пока нет."
    if cmd in ("/ai_on", "/ai_off"):
        db.put("ai", cmd == "/ai_on")
        return "🤖 ИИ включён" if cmd == "/ai_on" else "⏸ ИИ выключен"
    if cmd == "/models":
        try:
            return "\n".join(m.id for m in core.ai_client().models.list()) or "Список пуст"
        except Exception as e:
            return f"Ошибка: {e}"
    return "\n".join(f"/{c} - {d}" for c, d in COMMANDS.items())


@app.post("/telegram")
def telegram(update: dict, x_telegram_bot_api_secret_token: str = Header("")):
    check(x_telegram_bot_api_secret_token)
    owner = int(os.environ["OWNER_ID"])
    try:
        if cb := update.get("callback_query"):
            if cb["from"]["id"] == owner:
                action, key = cb["data"].split(":", 1)
                if action == "off":
                    core.pause(key, 24)
                else:
                    db.put(f"pause:{key}", 0)
                core.tg("answerCallbackQuery", callback_query_id=cb["id"],
                        text="ИИ молчит 24 часа" if action == "off" else "ИИ снова отвечает")
        elif (msg := update.get("message")) and msg["from"]["id"] == owner and msg.get("text"):
            core.send_owner(command(msg["text"]))
    except Exception:
        logging.exception("telegram")  # отвечаем 200, чтобы Telegram не повторял
    return {"ok": True}
