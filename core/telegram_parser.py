import os
import json
from datetime import datetime
from dotenv import load_dotenv
from telethon import TelegramClient
from config import TELEGRAM_ENV_PATH, TELEGRAM_SESSION_NAME, TELEGRAM_EXPORT_JSON

# Загружаем ключи (если путь существует)
if TELEGRAM_ENV_PATH and TELEGRAM_ENV_PATH.exists():
    load_dotenv(dotenv_path=TELEGRAM_ENV_PATH)
    API_ID = os.getenv("API_ID")
    API_HASH = os.getenv("API_HASH")
else:
    API_ID = None
    API_HASH = None

async def get_user_groups():
    """Возвращает список групп и супергрупп, в которых состоит пользователь."""
    if not TELEGRAM_ENV_PATH or not API_ID or not API_HASH:
        raise Exception("Ошибка: Не найдены ключи Telegram в secretConfig.")
        
    groups = []
    async with TelegramClient(str(TELEGRAM_SESSION_NAME), int(API_ID), API_HASH) as client:
        async for dialog in client.iter_dialogs():
            # Нас интересуют только группы и супергруппы
            if dialog.is_group:
                groups.append({
                    "name": dialog.name,
                    "id": dialog.id
                })
    return groups

async def fetch_participants_from_groups(chat_ids):
    """Подключается к Telegram и вытягивает участников из выбранных групп."""
    if not TELEGRAM_ENV_PATH or not API_ID or not API_HASH:
        raise Exception("Ошибка: Не найдены ключи Telegram в secretConfig.")

    all_participants = {}
    
    async with TelegramClient(str(TELEGRAM_SESSION_NAME), int(API_ID), API_HASH) as client:
        for chat_id in chat_ids:
            try:
                entity = await client.get_entity(chat_id)
                
                # client.iter_participants умеет работать и с Chat, и с Channel
                async for user in client.iter_participants(entity):
                    # Пропускаем ботов и удаленные аккаунты
                    if user.bot or user.deleted:
                        continue
                    
                    name = f"{user.first_name or ''} {user.last_name or ''}".strip()
                    if not name:
                        name = "Без имени"
                        
                    all_participants[user.id] = {
                        "name": name,
                        "from_id": f"user{user.id}",
                        "username": user.username or "",
                        "is_active": True,
                        "class_name": "Основной"
                    }
            except Exception as e:
                print(f"Ошибка при чтении группы {chat_id}: {e}")

    # Формируем итоговый словарь
    result_data = {
        "metadata": {
            "download_date": datetime.now().strftime("%d.%m.%Y"),
            "total_count": len(all_participants)
        },
        "students": list(all_participants.values())
    }
    
    # === СОХРАНЯЕМ ФАЙЛ ДЛЯ ПРОВЕРКИ ===
    try:
        with open(TELEGRAM_EXPORT_JSON, "w", encoding="utf-8") as f:
            json.dump(result_data, f, ensure_ascii=False, indent=2)
        print(f"Копия списка Telegram сохранена в {TELEGRAM_EXPORT_JSON}")
    except Exception as e:
        print(f"Не удалось сохранить копию списка Telegram: {e}")
    # ==================================

    return result_data