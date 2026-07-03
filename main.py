"""
Userbot لالتقاط أكواد redeem والرد عليها تلقائياً.
يراقب رسائل قناة خارجية، وعند وجود كود بالنمط XXX-XXXX-XXXX-XXXX-XXXX
يرد على الرسالة نفسها بـ /redeem بعد تأخير عشوائي.

يعمل بشكل دائم على JustRunMy.App (حاوية always-on).
"""
import os
import re
import asyncio
import logging
import random

def _load_env(path: str = ".env") -> None:
    """تحميل متغيرات البيئة من ملف .env (بدون حاجة python-dotenv)."""
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                os.environ.setdefault(key, value)

_load_env()

from aiohttp import web
from telethon import TelegramClient, events
from telethon.errors import FloodWaitError
from telethon.sessions import StringSession

# ---------------------------------------------------------------------------
# إعدادات (قابلة للتعديل بسهولة)
# ---------------------------------------------------------------------------

# نمط كود redeem — يدعم: EVP-XXXX-XXXX-XXXX-XXXX و XOX-XXXX-XXXX-XXXX-XXXX
CODE_PATTERN = re.compile(r"[A-Z]{3}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}")

# النص المُرسل كرد عند كشف كود
REDEEM_COMMAND = "/redeem"

# تأخير عشوائي قبل الرد (بالثواني): من 1 ثانية إلى 60 ثانية
MIN_REPLY_DELAY = 1.0
MAX_REPLY_DELAY = 60.0

# ---------------------------------------------------------------------------
# متغيرات البيئة
# ---------------------------------------------------------------------------
API_ID = int(os.environ.get("API_ID", "0") or "0")
API_HASH = os.environ.get("API_HASH", "")
SESSION_STRING = os.environ.get("SESSION_STRING", "")
CHANNEL_USERNAME = os.environ.get("CHANNEL_USERNAME", "")
PORT = int(os.environ.get("PORT", "8080"))

# تحويل CHANNEL_USERNAME إلى معرف رقمي
TARGET_CHAT_ID = None
if CHANNEL_USERNAME:
    try:
        clean = CHANNEL_USERNAME.replace("-100", "").replace("-", "")
        TARGET_CHAT_ID = int(clean)
    except ValueError:
        TARGET_CHAT_ID = None

# ---------------------------------------------------------------------------
# نظام السجلات
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("redeem-bot")

# ذاكرة الرسائل التي تم الرد عليها (تفادي التكرار عند إعادة التشغيل)
replied_messages: set[int] = set()
MAX_REMEMBERED = 500


# ---------------------------------------------------------------------------
# خادم health check (لإبقاء الحاوية حية على JustRunMy.App)
# ---------------------------------------------------------------------------
async def health_handler(request: web.Request) -> web.Response:
    """نقطة نهاية بسيطة تستجيب بـ OK لإعلام المنصة أن التطبيق يعمل."""
    return web.Response(text="OK", status=200)


async def start_health_server() -> None:
    """يشغّل خادم aiohttp على المنفذ المحدد في نفس event loop الخاص بـ Telethon."""
    app = web.Application()
    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("✅ خادم health يعمل على المنفذ %s", PORT)


# ---------------------------------------------------------------------------
# عميل Telethon ومعالج الرسائل
# ---------------------------------------------------------------------------
def build_client() -> TelegramClient:
    if not all([API_ID, API_HASH, SESSION_STRING]):
        raise RuntimeError(
            "متغيرات البيئة ناقصة. تأكد من ضبط: API_ID, API_HASH, SESSION_STRING"
        )
    return TelegramClient(
        StringSession(SESSION_STRING),
        API_ID,
        API_HASH,
    )


async def register_handlers(client: TelegramClient) -> None:
    if not CHANNEL_USERNAME or TARGET_CHAT_ID is None:
        log.warning("⚠️ CHANNEL_USERNAME غير مضبوط — لن تتم المراقبة")
        return

    log.info("🎯 الهدف: مراقبة أي رسالة تأتي من القناة ID=%s", TARGET_CHAT_ID)

    @client.on(events.NewMessage)
    async def on_new_message(event):
        # التحقق من أن الرسالة جاءت من القناة المطلوبة
        chat_id = event.chat_id
        if chat_id is None:
            return
        
        # مقارنة معرف القناة
        chat_id_str = str(chat_id).replace("-100", "")
        target_str = str(TARGET_CHAT_ID)
        
        if chat_id_str != target_str:
            return  # ليست القناة المطلوبة

        text = event.raw_text or ""
        if not CODE_PATTERN.search(text):
            return

        msg_id = event.id
        if msg_id in replied_messages:
            log.info("تم الرد مسبقاً على الرسالة %s — تجاوز", msg_id)
            return

        # ⏳ تأخير عشوائي قبل الرد (1 ثانية إلى 60 ثانية)
        delay = random.uniform(MIN_REPLY_DELAY, MAX_REPLY_DELAY)
        log.info("⏳ كشف كود في الرسالة %s — انتظار %.1f ثانية قبل الرد...", msg_id, delay)
        await asyncio.sleep(delay)

        try:
            await event.reply(REDEEM_COMMAND)
        except FloodWaitError as e:
            log.warning("⏳ FloodWait: انتظار %s ثانية", e.seconds)
            await asyncio.sleep(e.seconds + 1)
            await event.reply(REDEEM_COMMAND)
        except Exception as e:
            log.error("❌ فشل الرد: %s", e)
            return

        replied_messages.add(msg_id)
        # الحفاظ على حجم المجموعة محدوداً
        if len(replied_messages) > MAX_REMEMBERED:
            extra = len(replied_messages) - MAX_REMEMBERED // 2
            for old in list(replied_messages)[:extra]:
                replied_messages.discard(old)

        codes = CODE_PATTERN.findall(text)
        log.info("🎯 تم الرد على الرسالة %s — الأكواد: %s", msg_id, len(codes))


async def main() -> None:
    log.info("🚀 بدء تشغيل redeem-bot...")

    # 1) خادم health أولاً
    await start_health_server()

    # 2) عميل Telethon
    client = build_client()
    await client.connect()

    if not await client.is_user_authorized():
        raise RuntimeError("SESSION_STRING غير صالح أو منتهي — ولّد واحداً جديداً")

    me = await client.get_me()
    log.info("👤 متصل باسم: %s (ID: %s)", (me.first_name or ""), me.id)

    await register_handlers(client)

    log.info("👀 مراقبة القناة %s (ID=%s) ...", CHANNEL_USERNAME, TARGET_CHAT_ID)
    log.info("⏱️  التأخير العشوائي: من %.0f ثانية إلى %.0f ثانية", MIN_REPLY_DELAY, MAX_REPLY_DELAY)
    await client.run_until_disconnected()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("إيقاف يدوي")
    except Exception as e:  # noqa: BLE001
        log.exception("❌ خطأ قاتل: %s", e)
        raise
