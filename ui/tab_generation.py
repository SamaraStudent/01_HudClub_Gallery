import json
import os
import webbrowser
from pathlib import Path
from nicegui import ui, run
from core.generator import run_generation
from core.hashtag_manager import load_hashtags, save_hashtags
from core.student_manager import load_students
from core.scanner import run_scan_and_save
from core.preset_manager import load_presets, save_presets, create_preset, apply_preset_to_hashtags
from core.publisher import publish_site_async
from core.exporter import export_works
from config import PENDING_STUDENTS_JSON, WWW_ROOT
from core.site_texts import load_site_texts, save_site_texts

CATEGORIES = [
    ("Живопись", "Живопись"), 
    ("Рисунок", "Рисунок"), 
    ("Композиция", "Композиция"), 
    ("Декоративная живопись и композиция", "Декоративка"), 
    ("Пленэр", "Пленэр")
]


def get_dir_size_mb(start_path):
    total_size = 0
    if not start_path.exists():
        return 0
    for dirpath, dirnames, filenames in os.walk(start_path):
        if '.git' in dirnames:
            dirnames.remove('.git')
        for f in filenames:
            fp = os.path.join(dirpath, f)
            if not os.path.islink(fp):
                total_size += os.path.getsize(fp)
    return total_size / (1024 * 1024)


def choose_folder():
    """Открывает системный диалог выбора папки (Windows)."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        path = filedialog.askdirectory(title='Выберите папку для сохранения работ')
        root.destroy()
        return path
    except Exception:
        return ''


def render_tab():
    preset_container = ui.column().classes('w-full')

    hashtags_data = load_hashtags()

    for i, item in enumerate(hashtags_data):
        if 'order' not in item: item['order'] = i
        if 'order_user' not in item: item['order_user'] = i
        if 'is_active_user' not in item: item['is_active_user'] = item.get('is_active', False)

    sync_mode = ui.switch('Синхронизировать хештеги', value=True).classes('text-lg font-bold text-blue-600')

    if sync_mode.value:
        for item in hashtags_data:
            item['is_active_user'] = item.get('is_active', False)
    save_hashtags(hashtags_data)

    def open_order_dialog(field_prefix, title):
        active_field = 'is_active' if field_prefix == 'order' else 'is_active_user'
        active_tags = [t for t in hashtags_data if t.get(active_field)]
        active_tags.sort(key=lambda x: x.get(field_prefix, 999))

        selected_set = set()

        def _row_id(hashtag):
            return 'order-row-' + str(abs(hash(hashtag)))

        with ui.dialog() as dialog, ui.card().classes('w-[520px]'):
            ui.label(title).classes('text-xl font-bold mb-4')
            ui.label(
                'Кликните на строку, чтобы выделить (можно несколько). '
                'Стрелки ↑/↓ двигают выделенную группу как единый блок (как слои в After Effects).'
            ).classes('text-sm text-gray-500 mb-4')

            with ui.row().classes('w-full items-center gap-2 mb-2'):
                search_input = ui.input(placeholder='🔍 Поиск хештега...').classes('flex-grow')
                selected_count_label = ui.label('Выделено: 0').classes('text-sm text-gray-600')

                def clear_selection():
                    selected_set.clear()
                    render_order_list.refresh()

                ui.button('Снять выделение', on_click=clear_selection).props('flat dense')

            with ui.column().classes('w-full max-h-[60vh] overflow-y-auto order-scroll-container'):

                @ui.refreshable
                def render_order_list():
                    selected_count_label.text = f'Выделено: {len(selected_set)}'
                    q = (search_input.value or '').strip().lower()

                    if q and not any(q in t['hashtag'].lower() for t in active_tags):
                        ui.label(f'Ничего не найдено по запросу «{q}»').classes('text-gray-500 italic p-4')
                        return

                    for i, tag in enumerate(active_tags):
                        if q and q not in tag['hashtag'].lower():
                            continue

                        is_selected = tag['hashtag'] in selected_set
                        base = 'w-full flex items-center justify-between p-2 rounded transition-colors cursor-pointer'
                        if is_selected:
                            classes = base + ' bg-yellow-100 border-2 border-yellow-500'
                        else:
                            classes = base + ' bg-gray-50 border border-gray-200 hover:bg-gray-100'

                        with ui.element('div').classes(classes).props(f'id="{_row_id(tag["hashtag"])}"') as row:
                            row.on('click', lambda t=tag['hashtag']: toggle_selection(t))

                            ui.label(tag['hashtag']).classes('font-mono flex-grow')

                            with ui.row().classes('gap-1 items-center'):
                                up_btn = ui.button(icon='arrow_upward').props('flat dense').set_enabled(i > 0)
                                up_btn.on('click.stop', lambda idx=i, t=tag['hashtag']: move_up(idx, t))

                                down_btn = ui.button(icon='arrow_downward').props('flat dense').set_enabled(i < len(active_tags) - 1)
                                down_btn.on('click.stop', lambda idx=i, t=tag['hashtag']: move_down(idx, t))

                render_order_list()

            def toggle_selection(hashtag):
                if hashtag in selected_set:
                    selected_set.remove(hashtag)
                else:
                    selected_set.add(hashtag)
                render_order_list.refresh()

            def update_orders():
                for new_idx, t in enumerate(active_tags):
                    t[field_prefix] = new_idx
                    if sync_mode.value:
                        other_field = 'order_user' if field_prefix == 'order' else 'order'
                        t[other_field] = new_idx
                save_hashtags(hashtags_data)

            def scroll_to_row(hashtag):
                row_id_js = json.dumps(_row_id(hashtag))
                ui.run_javascript(f'''
                    setTimeout(function() {{
                        const el = document.getElementById({row_id_js});
                        if (el) el.scrollIntoView({{block: 'nearest', behavior: 'smooth'}});
                    }}, 80);
                ''')

            def try_move_group(direction):
                selected_indices = sorted([i for i, t in enumerate(active_tags) if t['hashtag'] in selected_set])
                if not selected_indices:
                    return False

                for i in selected_indices:
                    new_i = i + direction
                    if new_i < 0 or new_i >= len(active_tags):
                        ui.notify('Группа достигла края — движение невозможно', type='warning')
                        return False

                if direction == -1:
                    for i in selected_indices:
                        active_tags[i], active_tags[i - 1] = active_tags[i - 1], active_tags[i]
                else:
                    for i in reversed(selected_indices):
                        active_tags[i], active_tags[i + 1] = active_tags[i + 1], active_tags[i]

                return True

            def move_up(idx, anchor_hashtag):
                q = (search_input.value or '').strip().lower()
                if q:
                    prev_idx = None
                    for j in range(idx - 1, -1, -1):
                        if q in active_tags[j]['hashtag'].lower():
                            prev_idx = j
                            break
                    if prev_idx is None:
                        return
                    moved = active_tags.pop(idx)
                    active_tags.insert(prev_idx, moved)
                else:
                    if anchor_hashtag in selected_set and len(selected_set) > 1:
                        if not try_move_group(-1):
                            return
                    else:
                        if idx == 0:
                            return
                        active_tags[idx], active_tags[idx - 1] = active_tags[idx - 1], active_tags[idx]

                update_orders()
                render_order_list.refresh()
                scroll_to_row(anchor_hashtag)

            def move_down(idx, anchor_hashtag):
                q = (search_input.value or '').strip().lower()
                if q:
                    next_idx = None
                    for j in range(idx + 1, len(active_tags)):
                        if q in active_tags[j]['hashtag'].lower():
                            next_idx = j
                            break
                    if next_idx is None:
                        return
                    moved = active_tags.pop(idx)
                    active_tags.insert(next_idx, moved)
                else:
                    if anchor_hashtag in selected_set and len(selected_set) > 1:
                        if not try_move_group(1):
                            return
                    else:
                        if idx == len(active_tags) - 1:
                            return
                        active_tags[idx], active_tags[idx + 1] = active_tags[idx + 1], active_tags[idx]

                update_orders()
                render_order_list.refresh()
                scroll_to_row(anchor_hashtag)

            search_input.on_value_change(lambda e: render_order_list.refresh())

            ui.button('Готово', on_click=dialog.close).classes('w-full mt-4 bg-blue-500 text-white')

        dialog.open()

    def get_cat_items(cat_name):
        return [item for item in hashtags_data if item.get('category') == cat_name]

    def update_main_icon(m_btn, c_items, field):
        act = sum(1 for i in c_items if i.get(field))
        if act == len(c_items) and act > 0:
            m_btn.props('icon="check_box"')
        elif act == 0:
            m_btn.props('icon="check_box_outline_blank"')
        else:
            m_btn.props('icon="indeterminate_check_box"')

    def create_row(field):
        menu_refs = []
        with ui.row().classes('w-full items-start justify-start gap-4 mb-2 flex-nowrap'):
            for json_cat_name, display_name in CATEGORIES:
                cat_items = get_cat_items(json_cat_name)

                with ui.column().classes('w-64 shrink-0 relative'):
                    with ui.row().classes('bg-blue-500 text-white p-2 rounded-md w-full items-center no-wrap cursor-pointer hover:bg-blue-600 transition-colors') as header:
                        main_btn = ui.button().props('flat dense color="white"').classes('p-0 min-h-0')
                        update_main_icon(main_btn, cat_items, field)
                        lbl = ui.label(display_name).classes('font-bold ml-2 flex-grow')
                        icon = ui.icon('expand_more').classes('text-white/80 transition-transform duration-200')

                    with ui.menu().classes('p-0 w-64 shadow-lg border border-gray-200 rounded-md') as menu:
                        menu_refs.append(menu)
                        with ui.column().classes('p-2 max-h-[400px] overflow-y-auto gap-1 bg-white w-full'):
                            menu_cbs = []
                            for item in cat_items:
                                cb = ui.checkbox(item['hashtag'], value=item.get(field, False))
                                menu_cbs.append(cb)

                                def on_child_change(e, it=item, m_btn=main_btn, c_items=cat_items, f=field):
                                    it[f] = e.value
                                    if sync_mode.value:
                                        it['is_active'] = e.value
                                        it['is_active_user'] = e.value
                                    save_hashtags(hashtags_data)
                                    update_main_icon(m_btn, c_items, f)
                                    if sync_mode.value:
                                        if f == 'is_active':
                                            render_row_user.refresh()
                                        else:
                                            render_row_all.refresh()

                                cb.on_value_change(on_child_change)

                            def on_main_click(m_btn=main_btn, c_items=cat_items, m_cbs=menu_cbs, f=field):
                                act = sum(1 for i in c_items if i.get(f))
                                target_val = not (act == len(c_items) and act > 0)
                                for it in c_items:
                                    it[f] = target_val
                                    if sync_mode.value:
                                        it['is_active'] = target_val
                                        it['is_active_user'] = target_val
                                save_hashtags(hashtags_data)
                                for cb in m_cbs:
                                    cb.value = target_val
                                update_main_icon(m_btn, c_items, f)
                                if sync_mode.value:
                                    if f == 'is_active':
                                        render_row_user.refresh()
                                    else:
                                        render_row_all.refresh()

                            main_btn.on('click.stop', on_main_click)

                    def on_menu_toggle(e, ic=icon):
                        if e.value:
                            ic.classes(add='rotate-180')
                        else:
                            ic.classes(remove='rotate-180')
                    menu.on_value_change(on_menu_toggle)

                    def open_menu(m=menu):
                        for m_ref in menu_refs:
                            if m_ref != m:
                                m_ref.close()
                        m.open()
                    header.on('click', open_menu)

    @ui.refreshable
    def render_row_all():
        with ui.row().classes('w-full items-center justify-between mt-2 mb-1'):
            ui.label('Набор для Общей выставки').classes('text-lg font-bold text-gray-700')

            def clear_all():
                for item in hashtags_data:
                    item['is_active'] = False
                    if sync_mode.value:
                        item['is_active_user'] = False
                save_hashtags(hashtags_data)
                refresh_all_rows()
            ui.button('Очистить', icon='delete_sweep', on_click=clear_all).props('flat dense color=grey')
        create_row('is_active')

    @ui.refreshable
    def render_row_user():
        with ui.row().classes('w-full items-center justify-between mt-2 mb-1'):
            ui.label('Набор для Страниц авторов').classes('text-lg font-bold text-gray-700')

            def clear_all_user():
                for item in hashtags_data:
                    item['is_active_user'] = False
                save_hashtags(hashtags_data)
                refresh_all_rows()
            ui.button('Очистить', icon='delete_sweep', on_click=clear_all_user).props('flat dense color=grey')
        create_row('is_active_user')

    def refresh_all_rows():
        render_row_all.refresh()
        render_row_user.refresh()

    @ui.refreshable
    def render_order_buttons():
        if sync_mode.value:
            ui.button('⚙️ Настроить порядок', on_click=lambda: open_order_dialog('order', 'Порядок (Синхронно)')).props('flat dense color=blue')
        else:
            ui.button('⚙️ Порядок (Общая)', on_click=lambda: open_order_dialog('order', 'Порядок для общей выставки')).props('flat dense color=blue')
            ui.button('⚙️ Порядок (Авторы)', on_click=lambda: open_order_dialog('order_user', 'Порядок для страниц авторов')).props('flat dense color=blue')

    def on_sync_change():
        if sync_mode.value:
            for item in hashtags_data:
                item['is_active_user'] = item.get('is_active', False)
            save_hashtags(hashtags_data)
            refresh_all_rows()
        render_order_buttons.refresh()

    def update_user_block_state():
        if sync_mode.value:
            user_container.classes(add='opacity-40 pointer-events-none')
        else:
            user_container.classes(remove='opacity-40 pointer-events-none')

    sync_mode.on_value_change(on_sync_change)
    sync_mode.on_value_change(update_user_block_state)

    # --- Сборка интерфейса ---
    render_row_all()

    with ui.row().classes('w-full items-center gap-4 mt-1 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        ui.label('Общая выставка (all_photos.html): если у автора несколько работ с одним хештегом:').classes('font-bold text-gray-700')
        image_mode_all = ui.radio(
            {'all': 'Все работы', 'first': 'Только первую', 'last': 'Только последнюю'}, value='all'
        ).props('inline color="blue"')

    with ui.row().classes('w-full justify-center my-2 items-center gap-4'):
        sync_mode.move()
        render_order_buttons()

    user_container = ui.column().classes('w-full transition-opacity duration-300 mt-2')
    with user_container:
        render_row_user()

    update_user_block_state()

    with ui.row().classes('w-full items-center gap-4 mt-1 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        ui.label('Страницы авторов (user_*.html): если у автора несколько работ с одним хештегом:').classes('font-bold text-gray-700')
        image_mode_user = ui.radio(
            {'all': 'Все работы', 'first': 'Только первую', 'last': 'Только последнюю'}, value='all'
        ).props('inline color="blue"')

    with ui.row().classes('w-full items-center gap-4 mt-2 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        show_all_students = ui.checkbox('Показывать всех студентов (включая неактивных)').classes('font-bold text-gray-700')

    site_texts_now = load_site_texts()

    with ui.row().classes('w-full items-start gap-6 mt-2 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        with ui.column().classes('gap-2'):
            ui.label('Заголовок страницы «Список» (index.html):').classes('font-bold text-gray-700')
            title_list_input = ui.input(
                value=site_texts_now.get('title_list', 'Участники')
            ).classes('w-72')

            ui.label('Заголовок страницы «Все» (all_photos.html):').classes('font-bold text-gray-700')
            title_all_input = ui.input(
                value=site_texts_now.get('title_all', 'Общая выставка')
            ).classes('w-72')

        ui.separator().props('vertical').classes('h-28')

        with ui.column().classes('gap-2 justify-center'):
            show_hashtags_cb = ui.checkbox(
                'Показать хештеги',
                value=bool(site_texts_now.get('show_hashtags', True)),
            ).classes('font-bold text-gray-700')

    def save_site_texts_from_ui():
        save_site_texts({
            'title_list': (title_list_input.value or '').strip() or 'Участники',
            'title_all': (title_all_input.value or '').strip() or 'Общая выставка',
            'show_hashtags': bool(show_hashtags_cb.value),
        })

    title_list_input.on_value_change(lambda e: save_site_texts_from_ui())
    title_all_input.on_value_change(lambda e: save_site_texts_from_ui())
    show_hashtags_cb.on_value_change(lambda e: save_site_texts_from_ui())


    with ui.row().classes('w-full items-center gap-6 mt-2 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        with ui.row().classes('items-center gap-2'):
            compress_checkbox = ui.checkbox('Пересжимать картинки', value=False).classes('font-bold text-gray-700')

            ui.label('Качество JPG:').classes('font-bold text-gray-700 ml-4')
            quality_slider = ui.slider(min=50, max=95, value=85).classes('w-48')
            quality_slider.bind_enabled_from(compress_checkbox, 'value')

            quality_label = ui.label('85%').classes('text-md font-bold text-blue-600 w-12')
            quality_label.bind_visibility_from(compress_checkbox, 'value')

            def update_quality_label():
                quality_label.text = f"{quality_slider.value}%"
            quality_slider.on_value_change(update_quality_label)

        ui.separator().props('vertical').classes('h-8')

        size_label = ui.label('Размер сайта: не сгенерирован').classes('text-md font-bold text-gray-500')

    # === БЛОК ПРЕСЕТОВ ===
    with preset_container:
        presets_now = load_presets()
        preset_names = [p['name'] for p in presets_now]

        with ui.row().classes('w-full items-center gap-3 bg-green-50 p-3 rounded-md border border-green-300'):
            ui.label('🎯 Пресет настроек:').classes('font-bold text-green-800 text-lg')

            preset_select = ui.select(
                preset_names,
                label='Выберите пресет',
                value=None
            ).classes('w-72')

            def apply_preset(name):
                if not name:
                    return
                presets = load_presets()
                p = next((x for x in presets if x['name'] == name), None)
                if not p:
                    ui.notify('Пресет не найден', type='warning')
                    return

                apply_preset_to_hashtags(p, hashtags_data)

                sync_mode.value = bool(p.get('sync_mode', True))
                image_mode_all.value = p.get('image_mode_all', 'all')
                image_mode_user.value = p.get('image_mode_user', 'all')
                show_all_students.value = bool(p.get('show_all_students', False))
                compress_checkbox.value = bool(p.get('compress', False))
                quality_slider.value = int(p.get('quality', 85))
                title_list_input.value = p.get('title_list', 'Участники')
                title_all_input.value = p.get('title_all', 'Общая выставка')
                show_hashtags_cb.value = bool(p.get('show_hashtags', True))


                save_hashtags(hashtags_data)
                save_site_texts_from_ui()
                refresh_all_rows()
                render_order_buttons.refresh()
                update_user_block_state()

                ui.notify(f'Пресет «{name}» применён', type='positive')

            def open_save_dialog():
                with ui.dialog() as dialog, ui.card().classes('w-96'):
                    ui.label('💾 Сохранить настройки как пресет').classes('text-lg font-bold mb-2')
                    ui.label('Все текущие галочки, порядок и переключатели сохранятся под этим именем.').classes('text-xs text-gray-500 mb-4')
                    name_input = ui.input('Название (например, "Годовая развеска")').classes('w-full mb-4')

                    def save():
                        name = str(name_input.value or '').strip()
                        if not name:
                            ui.notify('Введите название', type='warning')
                            return

                        presets = load_presets()
                        new_preset = create_preset(
                            name,
                            hashtags_data,
                            bool(sync_mode.value),
                            str(image_mode_all.value or 'all'),
                            str(image_mode_user.value or 'all'),
                            True,
                            bool(show_all_students.value),
                            bool(compress_checkbox.value),
                            int(quality_slider.value or 85),
                            title_list=(title_list_input.value or '').strip() or 'Участники',
                            title_all=(title_all_input.value or '').strip() or 'Общая выставка',
                            show_hashtags=bool(show_hashtags_cb.value),
                        )
                        presets = [x for x in presets if x['name'] != name]
                        presets.append(new_preset)
                        save_presets(presets)

                        preset_select.options = [x['name'] for x in presets]
                        preset_select.value = name
                        preset_select.update()

                        dialog.close()
                        ui.notify(f'Пресет «{name}» сохранён', type='positive')

                    with ui.row().classes('w-full justify-end'):
                        ui.button('Отмена', on_click=dialog.close).props('flat')
                        ui.button('Сохранить', on_click=save).classes('bg-green-600 text-white')
                dialog.open()

            ui.button('💾 Сохранить как пресет', on_click=open_save_dialog).classes('bg-green-600 text-white')

            def delete_current():
                if not preset_select.value:
                    ui.notify('Выберите пресет для удаления', type='warning')
                    return
                presets = load_presets()
                presets = [x for x in presets if x['name'] != preset_select.value]
                save_presets(presets)
                preset_select.options = [x['name'] for x in presets]
                preset_select.value = None
                preset_select.update()
                ui.notify('Пресет удалён', type='info')

            ui.button('🗑 Удалить', on_click=delete_current).classes('bg-red-500 text-white')

            def apply_current():
                apply_preset(preset_select.value)

            ui.button('Применить', on_click=apply_current).classes('bg-blue-500 text-white')

    # --- Кнопки ---
    with ui.row().classes('mb-4 gap-4 items-center mt-2'):
        generate_btn = ui.button('Сгенерировать сайт', icon='play_arrow').classes('bg-blue-500 text-white font-bold px-6 py-2 rounded-md hover:bg-blue-600 shadow-none')

        def open_site():
            path = Path(r"D:\PRJ_Python\01_HudClub_Gallery\Gallery_Web\index.html")
            if path.exists():
                webbrowser.open(path.as_uri())
            else:
                ui.notify('Сайт еще не сгенерирован!', type='warning')

        ui.button('Открыть сайт', icon='open_in_new').classes('bg-green-500 text-white font-bold px-6 py-2 rounded-md hover:bg-green-600 shadow-none').on('click', open_site)

        publish_btn = ui.button('Опубликовать сайт', icon='cloud_upload').classes('bg-indigo-600 text-white font-bold px-6 py-2 rounded-md hover:bg-indigo-700 shadow-none')

        download_btn = ui.button('Скачать работы', icon='download').classes('bg-teal-600 text-white font-bold px-6 py-2 rounded-md hover:bg-teal-700 shadow-none')

        spinner = ui.spinner(size='lg', color='blue').classes('hidden')

    ui.label('Лог выполнения:').classes('mt-2 font-bold text-gray-500')
    log_area = ui.log(max_lines=200).classes('w-full h-64 font-mono text-sm bg-gray-900 text-green-400 border border-gray-700 rounded-md')

    async def start_generation():
        tags_all = [item['hashtag'] for item in hashtags_data if item.get('is_active')]
        tags_user = [item['hashtag'] for item in hashtags_data if item.get('is_active_user')]

        if sync_mode.value:
            tags_user = tags_all

        if not tags_all and not tags_user:
            ui.notify('Выберите хотя бы один хештег!', type='warning')
            return

        generate_btn.disable()
        publish_btn.disable()
        download_btn.disable()
        spinner.classes(remove='hidden')
        log_area.clear()
        size_label.text = 'Размер сайта: генерация...'
        size_label.classes(replace='text-md font-bold text-blue-500 animate-pulse')

        try:
            log_area.push("Поиск новых хештегов в чатах...")

            def run_scan():
                return run_scan_and_save()
            new_tags_count = await run.io_bound(run_scan)

            if (new_tags_count or 0) > 0:
                ui.notify(f'Найдено {new_tags_count} новых хештегов!', type='warning', classes='text-lg')
                log_area.push(f"⚠️ Найдено {new_tags_count} новых хештегов.")

            log_area.push("Запуск генерации...")

            def gui_log(message):
                print(message)
                log_area.push(message)

            safe_quality = int(quality_slider.value or 85)
            do_compress = bool(compress_checkbox.value)

            success = await run.io_bound(
                run_generation,
                tags_all,
                tags_user,
                str(image_mode_all.value or 'all'),
                str(image_mode_user.value or 'all'),
                bool(show_all_students.value),
                safe_quality,
                do_compress,
                True,
                gui_log
            )

            if success:
                log_area.push("\n✅ САЙТ УСПЕШНО СГЕНЕРИРОВАН!")
                ui.notify('Генерация завершена!', type='positive')

                size_mb = get_dir_size_mb(WWW_ROOT)
                size_label.text = f'Размер сайта: {size_mb:.1f} МБ'
                size_label.classes(replace='text-md font-bold text-green-600')
            else:
                log_area.push("\n❌ ОШИБКА ПРИ ГЕНЕРАЦИИ (см. лог)")
                ui.notify('Произошла ошибка, проверьте лог', type='negative')
                size_label.text = 'Размер сайта: ошибка'
                size_label.classes(replace='text-md font-bold text-red-500')

        except Exception as e:
            log_area.push(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {str(e)}")
            ui.notify('Критическая ошибка!', type='negative')
            size_label.text = 'Размер сайта: ошибка'
            size_label.classes(replace='text-md font-bold text-red-500')
        finally:
            generate_btn.enable()
            publish_btn.enable()
            download_btn.enable()
            spinner.classes(add='hidden')

    generate_btn.on_click(start_generation)

    async def start_publish():
        if not Path(WWW_ROOT).exists() or not (Path(WWW_ROOT) / "index.html").exists():
            ui.notify('Сначала сгенерируйте сайт!', type='warning')
            return

        publish_btn.disable()
        generate_btn.disable()
        download_btn.disable()
        spinner.classes(remove='hidden')
        log_area.clear()

        def gui_log(message):
            print(message)
            log_area.push(message)

        try:
            success = await publish_site_async(gui_log)
            if success:
                log_area.push("\n✅ САЙТ ОПУБЛИКОВАН НА GITHUB!")
                ui.notify('Публикация завершена!', type='positive')
            else:
                log_area.push("\n❌ ОШИБКА ПУБЛИКАЦИИ (см. лог)")
                ui.notify('Ошибка публикации, проверьте лог', type='negative')
        except Exception as e:
            log_area.push(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {str(e)}")
            ui.notify('Критическая ошибка!', type='negative')
        finally:
            publish_btn.enable()
            generate_btn.enable()
            download_btn.enable()
            spinner.classes(add='hidden')

    publish_btn.on_click(start_publish)

    async def start_download():
        tags_all = [item['hashtag'] for item in hashtags_data if item.get('is_active')]
        tags_user = [item['hashtag'] for item in hashtags_data if item.get('is_active_user')]

        if sync_mode.value:
            tags_user = tags_all

        target_tags = list(set(tags_all) | set(tags_user))
        if not target_tags:
            ui.notify('Выберите хотя бы один хештег для экспорта!', type='warning')
            return

        # Выбор папки через системный диалог
        dest_path = await run.io_bound(choose_folder)
        if not dest_path:
            ui.notify('Папка не выбрана — экспорт отменён', type='warning')
            return

        download_btn.disable()
        generate_btn.disable()
        publish_btn.disable()
        spinner.classes(remove='hidden')
        log_area.clear()

        def gui_log(message):
            print(message)
            log_area.push(message)

        try:
            success = await run.io_bound(export_works, dest_path, target_tags, gui_log)
            if success:
                log_area.push("\n✅ ЭКСПОРТ РАБОТ ЗАВЕРШЁН!")
                ui.notify('Работы успешно скопированы!', type='positive')
            else:
                log_area.push("\n❌ ОШИБКА ЭКСПОРТА (см. лог)")
                ui.notify('Ошибка экспорта, проверьте лог', type='negative')
        except Exception as e:
            log_area.push(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {str(e)}")
            ui.notify('Критическая ошибка!', type='negative')
        finally:
            download_btn.enable()
            generate_btn.enable()
            publish_btn.enable()
            spinner.classes(add='hidden')

    download_btn.on_click(start_download)