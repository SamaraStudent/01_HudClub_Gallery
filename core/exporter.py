import shutil
from pathlib import Path
from config import SPISOK_JSON, CHATS_ROOT
from core.utils import load_json_file
from core.collector import collect_user_data


def _sanitize_filename(s: str) -> str:
    """Убирает символы, недопустимые в именах файлов Windows."""
    for ch in '<>:"/\\|?*':
        s = s.replace(ch, '_')
    s = s.strip().rstrip('.')
    return s or 'unnamed'


def _student_prefix(list_number, name, username):
    """Строит префикс: '{list_number}_{name}' или '{list_number}_{name}_@{username}'."""
    prefix = f"{list_number}_{name}"
    username = (username or '').strip()
    if username:
        if not username.startswith('@'):
            username = '@' + username
        prefix += f"_{username}"
    return _sanitize_filename(prefix)


def export_works(dest_dir, target_hashtags, log_func=print):
    """
    Копирует работы студентов в папку dest_dir.
    Для каждого автора создаётся папка «{list_number}_{name}[_@ник]»,
    внутри — файлы «{prefix}_{tag}__{index}{ext}» (если работ несколько)
    или «{prefix}_{tag}{ext}».
    """
    dest_dir = Path(dest_dir)
    if not dest_dir.exists():
        log_func(f"Ошибка: папка назначения не найдена: {dest_dir}")
        return False

    if not target_hashtags:
        log_func("Не выбрано ни одного хештега для экспорта.")
        return False

    log_func(f"📦 Экспорт работ в: {dest_dir}")
    target_set = set(target_hashtags)

    spisok_data = load_json_file(SPISOK_JSON)
    if not spisok_data:
        log_func("Ошибка: не удалось загрузить список студентов.")
        return False

    json_files = sorted(Path(CHATS_ROOT).rglob("*.json"))
    if not json_files:
        log_func("Не найдено JSON файлов с чатами.")
        return False

    user_photos, potential_names = collect_user_data(
        json_files, target_set, target_set, {}, []
    )

    student_map = {str(u.get('from_id', '')): u for u in spisok_data}

    authors = []
    for fid, photos in user_photos.items():
        if fid in student_map:
            u = student_map[fid]
            list_number = u.get('list_number', '?')
            name = u.get('name', 'Unknown')
            username = u.get('username', '')
        else:
            list_number = '?'
            name = potential_names.get(fid, 'Unknown')
            username = ''
        authors.append((fid, list_number, name, username, photos))

    def sort_key(a):
        try:
            return int(a[1])
        except Exception:
            return 999
    authors.sort(key=sort_key)

    total_copied = 0

    for fid, list_number, name, username, photos in authors:
        filtered = [p for p in photos if p['tag'] in target_set]
        if not filtered:
            continue

        prefix = _student_prefix(list_number, name, username)
        student_dir = dest_dir / prefix
        student_dir.mkdir(parents=True, exist_ok=True)

        by_tag = {}
        for p in filtered:
            by_tag.setdefault(p['tag'], []).append(p)

        for tag, items in by_tag.items():
            items.sort(key=lambda x: x['time'])
            tag_clean = _sanitize_filename(tag)
            count = len(items)

            for idx, p in enumerate(items, 1):
                src = Path(p['path'])
                if not src.exists():
                    continue

                ext = src.suffix
                if count > 1:
                    fname = f"{prefix}_{tag_clean}__{idx}{ext}"
                else:
                    fname = f"{prefix}_{tag_clean}{ext}"

                dst = student_dir / fname
                try:
                    shutil.copy2(src, dst)
                    total_copied += 1
                except Exception as e:
                    log_func(f"  [warn] Ошибка копирования {src}: {e}")

        log_func(f"  {prefix}: {len(filtered)} работ")

    log_func(f"✅ Экспорт завершён. Скопировано файлов: {total_copied}")
    return True