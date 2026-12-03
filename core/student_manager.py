import json
from config import SPISOK_JSON

def load_students():
    if SPISOK_JSON.exists():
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

def merge_new_students(new_students_list):
    """
    Принимает список словарей [{"name": "...", "from_id": "..."}] из ИИ.
    Сопоставляет в первую очередь по from_id, затем по имени.
    """
    current_data = load_students()
    
    # Создаем карты для быстрого поиска
    current_map_id = {s['from_id']: s for s in current_data if s.get('from_id')}
    current_map_name = {s['name'].strip().lower(): s for s in current_data if s.get('name')}
    
    found_ids = set()
    
    # Вычисляем максимальный номер
    max_num = 0
    for s in current_data:
        try:
            num = int(s.get('list_number', 0))
            if num > max_num: max_num = num
        except ValueError:
            pass

    for new_s in new_students_list:
        name = str(new_s.get("name", "")).strip()
        f_id = str(new_s.get("from_id", "")).strip()
        if not name: continue
        
        matched_student = None
        # 1. Ищем по Telegram ID (самый надежный способ)
        if f_id and f_id in current_map_id:
            matched_student = current_map_id[f_id]
        # 2. Если ID нет, ищем по имени
        elif name.lower() in current_map_name:
            matched_student = current_map_name[name.lower()]
            
        if matched_student:
            matched_student['is_active'] = True
            found_ids.add(id(matched_student))
            # Если у старого ученика не было ID, а ИИ его нашел - сохраняем
            if not matched_student.get('from_id') and f_id:
                matched_student['from_id'] = f_id
        else:
            # Это новый ученик
            max_num += 1
            new_item = {
                "name": name,
                "from_id": f_id,
                "list_number": str(max_num).zfill(2),
                "is_active": True,
                "class_name": "Основной"
            }
            current_data.append(new_item)
            found_ids.add(id(new_item))
            
    # Всех, кого не нашли в новом списке, выключаем
    for s in current_data:
        if id(s) not in found_ids:
            s['is_active'] = False
            
    save_students(current_data)
    return current_data