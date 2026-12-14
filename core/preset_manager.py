import json
from datetime import datetime
from config import PRESETS_JSON


def load_presets():
    if PRESETS_JSON.exists() and PRESETS_JSON.stat().st_size > 0:
        try:
            return json.loads(PRESETS_JSON.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save_presets(presets):
    PRESETS_JSON.write_text(
        json.dumps(presets, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def create_preset(name, hashtags_data, sync_mode, image_mode_all, image_mode_user,
                  show_empty_cells, show_all_students, compress, quality):
    """
    Пресет (v2):
    - active_all_tags / active_user_tags — какие хештеги были включены
    - order_all_full / order_user_full — порядок ВСЕХ хештегов (включая выключенные)
    - все переключатели и ползунки
    """
    active_all_tags = [h['hashtag'] for h in hashtags_data if h.get('is_active')]
    active_user_tags = [h['hashtag'] for h in hashtags_data if h.get('is_active_user')]

    order_all_full = {h['hashtag']: h.get('order', 0) for h in hashtags_data}
    order_user_full = {h['hashtag']: h.get('order_user', 0) for h in hashtags_data}

    return {
        "name": name,
        "created": datetime.now().strftime("%d.%m.%Y"),
        "version": 2,
        "active_all_tags": active_all_tags,
        "active_user_tags": active_user_tags,
        "order_all_full": order_all_full,
        "order_user_full": order_user_full,
        "sync_mode": bool(sync_mode),
        "image_mode_all": str(image_mode_all),
        "image_mode_user": str(image_mode_user),
        "show_empty_cells": bool(show_empty_cells),
        "show_all_students": bool(show_all_students),
        "compress": bool(compress),
        "quality": int(quality),
    }


def apply_preset_to_hashtags(preset, hashtags_data):
    """
    Применяет пресет к списку хештегов.
    Поддерживает и новый формат (v2), и старый (v1).
    Возвращает обновлённый список.
    """
    # --- Активность ---
    if 'active_all_tags' in preset:
        active_all_set = set(preset.get('active_all_tags', []))
        active_user_set = set(preset.get('active_user_tags', []))
    else:
        # старый формат (v1): active_all / active_user — словари {тег: порядок}
        old_all = preset.get('active_all', {})
        old_user = preset.get('active_user', {})
        active_all_set = set(old_all.keys()) if isinstance(old_all, dict) else set(old_all)
        active_user_set = set(old_user.keys()) if isinstance(old_user, dict) else set(old_user)

    # --- Полный порядок (для всех хештегов, включая выключенные) ---
    order_all_full = preset.get('order_all_full', {})
    order_user_full = preset.get('order_user_full', {})

    # Совместимость со старым форматом — порядок из active_all / active_user
    old_order_all = preset.get('active_all', {}) if isinstance(preset.get('active_all'), dict) else {}
    old_order_user = preset.get('active_user', {}) if isinstance(preset.get('active_user'), dict) else {}

    for h in hashtags_data:
        tag = h['hashtag']
        h['is_active'] = tag in active_all_set
        h['is_active_user'] = tag in active_user_set

        # Восстанавливаем порядок: сначала из полной карты, потом из старой
        if tag in order_all_full:
            h['order'] = order_all_full[tag]
        elif tag in old_order_all:
            h['order'] = old_order_all[tag]

        if tag in order_user_full:
            h['order_user'] = order_user_full[tag]
        elif tag in old_order_user:
            h['order_user'] = old_order_user[tag]

    return hashtags_data