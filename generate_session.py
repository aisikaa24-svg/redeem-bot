"""
سكريبت محلي لتوليد SESSION_STRING — يُشغَّل على جهازك مرة واحدة فقط.

الاستخدام:
    pip install telethon
    python generate_session.py

سيطلب منك:
    1) api_id (من https://my.telegram.org)
    2) api_hash (من https://my.telegram.org)
    3) رقم هاتفك بالصيغة الدولية (مثل: +9665XXXXXXXX)
    4) كود التأكيد الذي يصلك على تيلجرام
    5) كلمة مرور الطبقتين (إن كانت مفعّلة)

ثم يطبع SESSION_STRING — انسخها وضعها في متغيرات البيئة على JustRunMy.App.
"""
import getpass
from telethon.sync import TelegramClient
from telethon.sessions import StringSession


def main() -> None:
    print("=" * 60)
    print("توليد SESSION_STRING لـ redeem-bot")
    print("=" * 60)

    api_id = input("أدخل API_ID: ").strip()
    api_hash = input("أدخل API_HASH: ").strip()
    phone = input("أدخل رقم الهاتف (بالصيغة الدولية +...): ").strip()

    if not (api_id and api_hash and phone):
        print("❌ جميع الحقول مطلوبة.")
        return

    client = TelegramClient(StringSession(), int(api_id), api_hash)
    client.connect()

    try:
        client.send_code_request(phone)
        code = input("أدخل كود التأكيد الذي وصلك على تيلجرام: ").strip()

        try:
            client.sign_in(phone=phone, code=code)
        except Exception as e:  # noqa: BLE001
            # إن كانت طبقتان مفعّلتان، يُطلب كلمة المرور
            if "2FA" in str(e) or "password" in str(e).lower() or "SessionPasswordNeeded" in type(e).__name__:
                password = getpass.getpass("أدخل كلمة مرور الطبقتين (2FA): ")
                client.sign_in(password=password)
            else:
                raise

        session_string = client.session.save()
        print("\n" + "=" * 60)
        print("✅ تم التوليد بنجاح! هذه هي SESSION_STRING الخاصة بك:")
        print("=" * 60)
        print(session_string)
        print("=" * 60)
        print("انسخها وضعها في متغير البيئة SESSION_STRING على JustRunMy.App")
        print("⚠️ لا تشاركها مع أحد — تمنح وصولاً كاملاً لحسابك.")
        print("=" * 60)

    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
