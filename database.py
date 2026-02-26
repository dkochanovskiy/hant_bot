import os
import json
from typing import Dict, Any

def load_db() -> Dict[str, Any]:
    db_file = 'json/db.json'
    print(f"■ Попытка загрузки базы данных из файла: {db_file}")

    # Проверяем существование файла
    if not os.path.exists(db_file):
        print(f"▲ Файл {db_file} не найден. Создана пустая база данных.")
        return {'users': []}  # ИСПРАВЛЕНО: убрана лишняя скобка

    try:
        # Открываем и читаем файл
        with open(db_file, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # Проверяем структуру данных
        if 'users' not in data:
            print(f"▲ В файле {db_file} отсутствует ключ 'users'. Используется пустой список пользователей.")
            data['users'] = []
        
        # Подсчитываем количество пользователей
        user_count = len(data['users'])
        print(f"■ База данных успешно загружена. Пользователей: {user_count}")

        # Логируем структуру первого пользователя для отладки (если есть)
        if user_count > 0:
            sample_user = data['users'][0]  # ИСПРАВЛЕНО: индекс 0, не '0'
            print(f"■ Пример структуры пользователя: {list(sample_user.keys())}")

        return data

    except json.JSONDecodeError as e:
        print(f"✕ Ошибка парсинга JSON в файле {db_file}: {e}")
        print("▲ Используется пустая база данных.")
        return {'users': []}  # ИСПРАВЛЕНО: убрана лишняя скобка

    except Exception as e:
        print(f"✕ Неожиданная ошибка при загрузке {db_file}: {e}")
        print("▲ Используется пустая база данных.")
        return {'users': []}  # ИСПРАВЛЕНО: убрана лишняя скобка

def save_db(data: Dict[str, Any]) -> None:
    """Сохраняет данные в JSON-файл."""
    try:
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        print(f"✅ База данных сохранена в {DB_FILE}")
    except Exception as e:
        print(f"❌ Ошибка при сохранении базы: {e}")

def _is_valid_phone(phone: str) -> bool:
    if not phone:
        return False
    phone = phone.strip()
    return phone.startswith('+7') and len(phone) == 12 and phone[1:].isdigit()