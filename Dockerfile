FROM python:3.11-slim

WORKDIR /app

# تثبيت التبعيات أولاً للاستفادة من cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# نسخ بقية الملفات
COPY . .

# المنفذ الافتراضي (يمكن لـ JustRunMy.App تجاوزه عبر متغير PORT)
ENV PORT=8080
EXPOSE 8080

# تشغيل البوت
CMD ["python", "main.py"]
