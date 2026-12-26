import shutil
import json
import os
import stat
from datetime import datetime
from pathlib import Path
from PIL import Image
from config import IMG_DIR_NAME, SPISOK_JSON, CHATS_ROOT, WWW_ROOT, HASHTAGS_JSON, PENDING_STUDENTS_JSON, ADMIN_IDS
from core.utils import safe_id, get_russian_date, esc, load_json_file
from core.collector import collect_user_data
from core import renderer
from core.site_texts import load_site_texts


def _remove_readonly(func, path, exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception:
        pass


def filter_photos_by_mode(photos_list, target_set, mode):
    valid_photos = [p for p in photos_list if p['tag'] in target_set]
    if mode == 'all':
        return valid_photos
    seen = set()
    result = []
    if mode == 'first':
        for p in valid_photos:
            if p['tag'] not in seen:
                seen.add(p['tag'])
                result.append(p)
    elif mode == 'last':
        for p in reversed(valid_photos):
            if p['tag'] not in seen:
                seen.add(p['tag'])
                result.append(p)
        result.reverse()
    return result


def make_img_data(item, web_p, u):
    caption = f"{u['list_number']}. {u['name']} | {item['tag']}"
    if item.get("new_idx") is not None:
        caption += f" | НОВОЕ {item['new_idx']+1}"
    return {
        "web_p": web_p, "tag": item["tag"],
        "new_idx": item.get("new_idx"), "new_color": item.get("new_color"),
        "caption": caption
    }


def run_generation(target_hashtags_all, target_hashtags_user, image_mode_all='all', image_mode_user='all',
                   include_inactive=False, jpeg_quality=85, compress_images=True,
                   show_empty_cells=False, log_func=print):
    spisok_path = Path(SPISOK_JSON)
    chats_root = Path(CHATS_ROOT)
    output_dir = Path(WWW_ROOT)

    if not spisok_path.exists():
        log_func(f"Ошибка: Spisok.JSON не найден по пути {spisok_path}")
        return False

    target_hashtags_all_set = set(target_hashtags_all)
    target_hashtags_user_set = set(target_hashtags_user)

    grouped_hashtags_all = {}
    grouped_hashtags_user = {}
    order_map_all = {}
    order_map_user = {}

    all_hashtags = load_json_file(HASHTAGS_JSON)
    for item in all_hashtags:
        tag = item.get('hashtag')
        cat = item.get('category', 'Разное')
        if tag in target_hashtags_all_set:
            grouped_hashtags_all.setdefault(cat, []).append(tag)
            order_map_all[tag] = item.get('order', 999)
        if tag in target_hashtags_user_set:
            grouped_hashtags_user.setdefault(cat, []).append(tag)
            order_map_user[tag] = item.get('order_user', 999)

    for cat in grouped_hashtags_all:
        grouped_hashtags_all[cat].sort(key=lambda t: order_map_all.get(t, 999))
    grouped_hashtags_all = dict(sorted(
        grouped_hashtags_all.items(),
        key=lambda x: min(order_map_all.get(t, 999) for t in x[1]) if x[1] else 999
    ))

    for cat in grouped_hashtags_user:
        grouped_hashtags_user[cat].sort(key=lambda t: order_map_user.get(t, 999))
    grouped_hashtags_user = dict(sorted(
        grouped_hashtags_user.items(),
        key=lambda x: min(order_map_user.get(t, 999) for t in x[1]) if x[1] else 999
    ))

    ordered_tags = sorted(target_hashtags_all, key=lambda t: order_map_all.get(t, 999))
    ordered_tags_user = sorted(target_hashtags_user, key=lambda t: order_map_user.get(t, 999))

    new_reviews = []
    new_review_map = {}

    log_func("Подготовка папок...")
    output_dir.mkdir(parents=True, exist_ok=True)

    # Удаляем всё содержимое Gallery_Web, КРОМЕ папки .git
    for item in output_dir.iterdir():
        if item.name == '.git':
            continue
        if item.is_dir():
            shutil.rmtree(item, onerror=_remove_readonly)
        else:
            try:
                item.unlink()
            except PermissionError:
                try:
                    os.chmod(item, stat.S_IWRITE)
                    item.unlink()
                except Exception:
                    pass

    (output_dir / IMG_DIR_NAME).mkdir(exist_ok=True)

    static_src = Path(__file__).parent.parent / "static"
    if static_src.exists():
        static_dst = output_dir / "static"
        if static_dst.exists():
            shutil.rmtree(static_dst, onerror=_remove_readonly)
        shutil.copytree(static_src, static_dst)

    spisok_data = load_json_file(spisok_path)
    spisok_ids = {str(u.get('from_id', '')) for u in spisok_data}

    json_files = sorted(chats_root.rglob("*.json"))
    if not json_files:
        log_func(f"В папке {chats_root} не найдено JSON файлов!")
        return False

    log_func(f"Анализ {len(json_files)} файлов...")
    user_photos, potential_names = collect_user_data(
        json_files, target_hashtags_all_set, target_hashtags_user_set, new_review_map, new_reviews
    )

    unknown_users = []
    for fid in user_photos:
        if fid not in spisok_ids:
            if not fid.startswith('user'):
                continue
            if fid in ADMIN_IDS:
                continue
            max_time = max((p['time'] for p in user_photos[fid]), default=0)
            last_date_str = datetime.fromtimestamp(max_time).strftime("%d.%m.%Y") if max_time > 0 else "Неизвестно"
            unknown_users.append({
                "from_id": fid, "name": potential_names.get(fid, "Unknown"),
                "list_number": "?", "last_seen_date": last_date_str
            })

    if unknown_users:
        pending = load_json_file(PENDING_STUDENTS_JSON)
        pending_map = {p['from_id']: p for p in pending}
        for u in unknown_users:
            pending_map[u['from_id']] = u
        with open(PENDING_STUDENTS_JSON, "w", encoding="utf-8") as f:
            json.dump(list(pending_map.values()), f, ensure_ascii=False, indent=2)

    if include_inactive:
        main_users = [
            u for u in spisok_data
            if str(u.get('from_id', '')) not in ADMIN_IDS
            and str(u.get('from_id', '')).startswith('user')
        ]
    else:
        main_users = [
            u for u in spisok_data
            if str(u.get('from_id', '')) in user_photos
            and u.get('is_active', True)
            and str(u.get('from_id', '')) not in ADMIN_IDS
        ]

    main_users.sort(key=lambda x: int(x['list_number']) if str(x['list_number']).isdigit() else 999)
    all_to_gen = main_users + unknown_users

    new_count_by_user = {}
    for fid, items in user_photos.items():
        for it in items:
            if it["new_idx"] is not None:
                new_count_by_user.setdefault(fid, {}).setdefault(it["new_idx"], 0)
                new_count_by_user[fid][it["new_idx"]] += 1

    log_func("Генерация HTML-страниц...")

    site_texts = load_site_texts()
    page_title_list = esc(str(site_texts.get("title_list") or "Участники"))
    page_title_all = esc(str(site_texts.get("title_all") or "Общая выставка"))
    show_hashtags = bool(site_texts.get("show_hashtags", True))

    date_text = esc(get_russian_date())
    hashtags_body = ' '.join(esc(t) for t in target_hashtags_all)
    hashtags_line = f"Домашка: {hashtags_body}" if hashtags_body else ""

    index_html = renderer.render_index(
        main_users, unknown_users, new_count_by_user, new_reviews,
        page_title_list, date_text, hashtags_line, show_hashtags,
        grouped_hashtags_all,
    )

    with open(output_dir / "index.html", "w", encoding="utf-8") as f:
        f.write(index_html)

    for u in all_to_gen:
        fid = str(u['from_id'])
        safe_fid = safe_id(fid)
        if not safe_fid:
            continue

        u_dir = output_dir / IMG_DIR_NAME / safe_fid
        u_dir.mkdir(parents=True, exist_ok=True)

        u['photos_all'] = []
        u['photos_user'] = []
        u['photos_by_tag'] = {}
        u['photos_by_tag_user'] = {}

        all_user_photos = user_photos.get(fid, [])

        photos_all_filtered = filter_photos_by_mode(all_user_photos, target_hashtags_all_set, image_mode_all)
        photos_user_filtered = filter_photos_by_mode(all_user_photos, target_hashtags_user_set, image_mode_user)

        photos_all_filtered.sort(key=lambda x: order_map_all.get(x['tag'], 999))
        photos_user_filtered.sort(key=lambda x: order_map_user.get(x['tag'], 999))

        needed_paths = {p['path'] for p in photos_all_filtered} | {p['path'] for p in photos_user_filtered}

        path_to_web = {}
        for i, item in enumerate(all_user_photos):
            if item['path'] in needed_paths:
                src_p = item["path"]

                if compress_images:
                    try:
                        img = Image.open(src_p)
                        max_width = 1600
                        if img.width > max_width:
                            ratio = max_width / img.width
                            new_height = int(img.height * ratio)
                            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
                        if img.mode in ("RGBA", "P"):
                            img = img.convert("RGB")

                        fname = f"p_{i}.jpg"
                        img.save(u_dir / fname, "JPEG", quality=jpeg_quality, optimize=True)
                        path_to_web[src_p] = f"{IMG_DIR_NAME}/{safe_fid}/{fname}"
                    except Exception as e:
                        log_func(f"  [warn] Ошибка сжатия {src_p.name}: {e}")
                        fname = f"p_{i}{src_p.suffix}"
                        shutil.copy2(src_p, u_dir / fname)
                        path_to_web[src_p] = f"{IMG_DIR_NAME}/{safe_fid}/{fname}"
                else:
                    fname = f"p_{i}{src_p.suffix}"
                    shutil.copy2(src_p, u_dir / fname)
                    path_to_web[src_p] = f"{IMG_DIR_NAME}/{safe_fid}/{fname}"

        for item in photos_all_filtered:
            img_data = make_img_data(item, path_to_web[item['path']], u)
            u['photos_all'].append(img_data)
            u['photos_by_tag'].setdefault(item['tag'], []).append(img_data)

        for item in photos_user_filtered:
            img_data = make_img_data(item, path_to_web[item['path']], u)
            u['photos_user'].append(img_data)
            u['photos_by_tag_user'].setdefault(item['tag'], []).append(img_data)

    all_html = renderer.render_all_photos(
        all_to_gen, target_hashtags_all, new_reviews,
        page_title_all, date_text, hashtags_line, show_hashtags,
        grouped_hashtags_all, ordered_tags, show_empty_cells,
    )
    with open(output_dir / "all_photos.html", "w", encoding="utf-8") as f:
        f.write(all_html)

    for u in all_to_gen:
        u_html = renderer.render_user(
            u, target_hashtags_user, new_reviews, grouped_hashtags_user, ordered_tags_user
        )
        with open(output_dir / f"user_{safe_id(str(u['from_id']))}.html", "w", encoding="utf-8") as f:
            f.write(u_html)

    log_func("Готово! Сайт создан.")
    return True