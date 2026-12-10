import json
from datetime import datetime
from config import SPISOK_JSON, PENDING_STUDENTS_JSON

def load_students():
    if SPISOK_JSON.exists() and SPISOK_JSON.stat().st_size > 0:
        try:
            with open(SPISOK_JSON, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"ОШИБКА ЧТЕНИЯ JSON: {e}")
            return []
    return []

def save_students(data):
    with open(SPISOK_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def sync_with_telegram(tg_students_list):
    """
    Логика синхронизации:
    1. Если ученик есть в базе и в Telegram -> is_active = True
    2. Если ученик есть в базе, но нет в Telegram -> is_active = False
    """
    current_data = load_students()
    
    # Собираем все ID и ники из свежего списка Telegram
    tg_ids = {s['from_id'] for s in tg_students_list if s.get('from_id')}
    tg_usernames = {s.get('username', '').lower() for s in tg_students_list if s.get('username')}
    
    for student in current_data:
        s_id = student.get('from_id', '').strip()
        s_username = student.get('username', '').strip().lower()
        
        # Проверяем: совпал ли ID ИЛИ совпал ник
        is_found_in_telegram = False
        
        if s_id and s_id in tg_ids:
            is_found_in_telegram = True
        elif s_username and s_username in tg_usernames:
            is_found_in_telegram = True
            
        if is_found_in_telegram:
            student['is_active'] = True
            # Бонус: если ученик найден, но у нас не хватало его ID или ника — обновляем их!
            for tg_s in tg_students_list:
                if (s_id and tg_s['from_id'] == s_id) or (s_username and tg_s.get('username', '').lower() == s_username):
                    if not student.get('from_id') and tg_s.get('from_id'):
                        student['from_id'] = tg_s['from_id']
                    if not student.get('username') and tg_s.get('username'):
                        student['username'] = tg_s['username']
                    break
        else:
            # Если его нет в Telegram — выключаем
            student['is_active'] = False

    save_students(current_data)
    return current_data

def add_unknown_students_to_pending(unknown_users):
    """Добавляет новых (незнакомых) учеников в желтую плашку."""
    if not unknown_users:
        return
        
    pending = []
    if PENDING_STUDENTS_JSON.exists() and PENDING_STUDENTS_JSON.stat().st_size > 0:
        with open(PENDING_STUDENTS_JSON, "r", encoding="utf-8") as f:
            pending = json.load(f)
            
    pending_map = {p['from_id']: p for p in pending}
    for u in unknown_users:
        pending_map[u['from_id']] = u
        
    with open(PENDING_STUDENTS_JSON, "w", encoding="utf-8") as f:
        json.dump(list(pending_map.values()), f, ensure_ascii=False, indent=2)