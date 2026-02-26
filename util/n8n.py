import os
import requests
import json

# Получаем URL из переменной окружения
N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "https://n8n.yourdomain.com/webhook/...")

def send_to_n8n(data: dict):
    try:
        response = requests.post(N8N_WEBHOOK_URL, json=data, timeout=10)
        if response.status_code == 200:
            print("✅ Данные успешно отправлены в n8n")
        else:
            print(f"❌ Ошибка n8n: {response.status_code}, {response.text}")
    except Exception as e:
        print(f"⚠️ Ошибка отправки в n8n: {e}")