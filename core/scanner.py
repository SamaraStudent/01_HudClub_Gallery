import json
from datetime import datetime
from pathlib import Path
from config import CHATS_ROOT, HASHTAGS_JSON, IGNORED_HASHTAGS_JSON, PENDING_HASHTAGS_JSON

def run_scan_and_save():
    """Сканирует чаты и сохраняет найденные хештеги в PENDING_HASHTAGS_JSON"""
    if HASHTAGS_JSON.exists():
        with open(HASHTAGS_JSON, "r", encoding="utf-8") as f:
            known_tags = {item.get('hashtag', '').lower() for item in json.load(f)}
    else:
        known_tags = set()
        
    ignored_tags = set()
    if IGNORED_HASHTAGS_JSON.exists():
        with open(IGNORED_HASHTAGS_JSON, "r", encoding="utf-8") as f:
            ignored_tags = set(json.load(f))
            
    # Загружаем уже найденные, но пока не обработанные (чтобы не искать их заново)
    pending_tags = {}
    if PENDING_HASHTAGS_JSON.exists():
        with open(PENDING_HASHTAGS_JSON, "r", encoding="utf-8") as f:
            for item in json.load(f):
                pending_tags[item['hashtag']] = item['raw_timestamp']

    chats_root = Path(CHATS_ROOT)
    if not chats_root.exists():
        return 0

    json_files = list(chats_root.rglob("*.json"))
    
    for jfile in json_files:
        try:
            with open(jfile, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            continue

        for msg in data.get("messages", []):
            if msg.get("type") != "message": continue
            current_time = int(msg.get("date_unixtime", 0))
            if current_time == 0: continue

            for ent in msg.get("text_entities", []):
                if ent.get("type") == "hashtag":
                    tag = ent.get("text", "").lower()
                    if not tag: continue
                        
                    if tag not in known_tags and tag not in ignored_tags:
                        if tag not in pending_tags or current_time < pending_tags[tag]:
                            pending_tags[tag] = current_time
                            
    # Формируем итоговый список
    result = []
    for tag, timestamp in pending_tags.items():
        dt = datetime.fromtimestamp(timestamp)
        result.append({
            "hashtag": tag,
            "first_seen_date": dt.strftime("%d.%m.%Y"),
            "raw_timestamp": timestamp
        })
        
    result.sort(key=lambda x: x['raw_timestamp'])
    
    # Сохраняем
    with open(PENDING_HASHTAGS_JSON, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
        
    return len(result)

def add_to_ignored(hashtag):
    ignored = []
    if IGNORED_HASHTAGS_JSON.exists():
        with open(IGNORED_HASHTAGS_JSON, "r", encoding="utf-8") as f:
            ignored = json.load(f)
    if hashtag not in ignored:
        ignored.append(hashtag)
        with open(IGNORED_HASHTAGS_JSON, "w", encoding="utf-8") as f:
            json.dump(ignored, f, ensure_ascii=False, indent=2)

def remove_from_pending(hashtag):
    if PENDING_HASHTAGS_JSON.exists():
        with open(PENDING_HASHTAGS_JSON, "r", encoding="utf-8") as f:
            pending = json.load(f)
        pending = [x for x in pending if x['hashtag'] != hashtag]
        with open(PENDING_HASHTAGS_JSON, "w", encoding="utf-8") as f:
            json.dump(pending, f, ensure_ascii=False, indent=2)