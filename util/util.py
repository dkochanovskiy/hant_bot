import uuid

def normalize_phone(phone: str) -> str:
    """
    Нормализует номер телефона к формату 7XXXXXXXXXX (без +, пробелов, скобок).
    Примеры:
        +7 (999) 123-45-67 → 79991234567
        89991234567 → 79991234567
    """
    if not phone:
        return ""

    # Удаляем всё, кроме цифр
    cleaned = ''.join(filter(str.isdigit, phone))

    # Если номер начинается с 8 и длина 11 → заменяем на 7
    if cleaned.startswith('8') and len(cleaned) == 11:
        return '7' + cleaned[1:]
    # Если начинается с 7 и длина 11 — оставляем как есть
    elif cleaned.startswith('7') and len(cleaned) == 11:
        return cleaned
    # Если длина около 10-11, но без кода — можно добавить 7 (осторожно!)
    elif len(cleaned) == 10 and not cleaned.startswith('7'):
        return '7' + cleaned
    else:
        # Возвращаем как есть (для отладки)
        return cleaned

def generate_uuid() -> str:
    """
    Генерирует случайный UUID4 и возвращает его в виде строки.
    
    Пример: 'a1b2c3d4-e5f6-7890-g1h2-i3j4k5l6m7n8'
    """
    return str(uuid.uuid4())