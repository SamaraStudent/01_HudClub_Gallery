import os
import webbrowser
from pathlib import Path
from nicegui import ui, run
from core.generator import run_generation
from core.hashtag_manager import load_hashtags, save_hashtags
from core.student_manager import load_students
from core.scanner import run_scan_and_save
from config import PENDING_STUDENTS_JSON, WWW_ROOT

CATEGORIES = [
    ("Живопись", "Живопись"), 
    ("Рисунок", "Рисунок"), 
    ("Композиция", "Композиция"), 
    ("Декоративная живопись и композиция", "Декоративка"), 
    ("Пленэр", "Пленэр")
]

def get_dir_size_mb(start_path):
    total_size = 0
    if not start_path.exists(): return 0
    for dirpath, dirnames, filenames in os.walk(start_path):
        for f in filenames:
            fp = os.path.join(dirpath, f)
            if not os.path.islink(fp):
                total_size += os.path.getsize(fp)
    return total_size / (1024 * 1024)

def render_tab():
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
        
        with ui.dialog() as dialog, ui.card().classes('w-[500px]'):
            ui.label(title).classes('text-xl font-bold mb-4')
            ui.label('Используйте стрелки для изменения порядка.').classes('text-sm text-gray-500 mb-4')
            
            def update_orders():
                for new_idx, t in enumerate(active_tags):
                    t[field_prefix] = new_idx
                    if sync_mode.value:
                        other_field = 'order_user' if field_prefix == 'order' else 'order'
                        t[other_field] = new_idx
                save_hashtags(hashtags_data)

            @ui.refreshable
            def render_order_list():
                with ui.column().classes('w-full max-h-[60vh] overflow-y-auto'):
                    for i, tag in enumerate(active_tags):
                        with ui.row().classes('w-full items-center justify-between bg-gray-50 p-2 rounded border border-gray-200'):
                            ui.label(tag['hashtag']).classes('font-mono')
                            with ui.row().classes('gap-1'):
                                def move_up(idx=i):
                                    if idx > 0:
                                        active_tags[idx], active_tags[idx-1] = active_tags[idx-1], active_tags[idx]
                                        update_orders()
                                        render_order_list.refresh()
                                def move_down(idx=i):
                                    if idx < len(active_tags) - 1:
                                        active_tags[idx], active_tags[idx+1] = active_tags[idx+1], active_tags[idx]
                                        update_orders()
                                        render_order_list.refresh()
                                ui.button(icon='arrow_upward', on_click=move_up).props('flat dense').set_enabled(i > 0)
                                ui.button(icon='arrow_downward', on_click=move_down).props('flat dense').set_enabled(i < len(active_tags) - 1)

            render_order_list()
            ui.button('Готово', on_click=dialog.close).classes('w-full mt-4 bg-blue-500 text-white')
        dialog.open()

    def get_cat_items(cat_name):
        return [item for item in hashtags_data if item.get('category') == cat_name]

    def update_main_icon(m_btn, c_items, field):
        act = sum(1 for i in c_items if i.get(field))
        if act == len(c_items) and act > 0: m_btn.props('icon="check_box"')
        elif act == 0: m_btn.props('icon="check_box_outline_blank"')
        else: m_btn.props('icon="indeterminate_check_box"')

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
                                        if f == 'is_active': render_row_user.refresh()
                                        else: render_row_all.refresh()
                                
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
                                for cb in m_cbs: cb.value = target_val
                                update_main_icon(m_btn, c_items, f)
                                if sync_mode.value:
                                    if f == 'is_active': render_row_user.refresh()
                                    else: render_row_all.refresh()

                            main_btn.on('click.stop', on_main_click)
                    
                    def on_menu_toggle(e, ic=icon):
                        if e.value: ic.classes(add='rotate-180')
                        else: ic.classes(remove='rotate-180')
                    menu.on_value_change(on_menu_toggle)
                    
                    def open_menu(m=menu):
                        for m_ref in menu_refs:
                            if m_ref != m: m_ref.close()
                        m.open()
                    header.on('click', open_menu)

    @ui.refreshable
    def render_row_all():
        with ui.row().classes('w-full items-center justify-between mt-2 mb-1'):
            ui.label('Набор для Общей выставки').classes('text-lg font-bold text-gray-700')
            def clear_all():
                for item in hashtags_data:
                    item['is_active'] = False
                    if sync_mode.value: item['is_active_user'] = False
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

    # 1. Набор хештегов для общей выставки
    render_row_all()

    # 2. НАСТРОЙКА ДУБЛЕЙ — СРАЗУ ПОД ВЫБОРОМ ХЕШТЕГОВ ДЛЯ ОБЩЕЙ ВЫСТАВКИ
    with ui.row().classes('w-full items-center gap-4 mt-1 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        ui.label('Общая выставка (all_photos.html): если у автора несколько работ с одним хештегом:').classes('font-bold text-gray-700')
        image_mode_all = ui.radio(
            {'all': 'Все работы', 'first': 'Только первую', 'last': 'Только последнюю'}, value='all'
        ).props('inline color="blue"')

    # 3. Переключатель синхронизации + кнопки порядка
    with ui.row().classes('w-full justify-center my-2 items-center gap-4'):
        sync_mode.move()
        render_order_buttons()

    # 4. Набор хештегов для страниц авторов
    user_container = ui.column().classes('w-full transition-opacity duration-300 mt-2')
    with user_container:
        render_row_user()
        
    update_user_block_state()

    # 5. Настройка дублей для страниц авторов — сразу под их набором хештегов
    with ui.row().classes('w-full items-center gap-4 mt-1 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        ui.label('Страницы авторов (user_*.html): если у автора несколько работ с одним хештегом:').classes('font-bold text-gray-700')
        image_mode_user = ui.radio(
            {'all': 'Все работы', 'first': 'Только первую', 'last': 'Только последнюю'}, value='all'
        ).props('inline color="blue"')

    # 6. Остальные настройки
    with ui.row().classes('w-full items-center gap-4 mt-2 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        show_all_students = ui.checkbox('Показывать всех студентов (включая неактивных)').classes('font-bold text-gray-700')

    # === БЛОК: СЖАТИЕ И РАЗМЕР ===
    with ui.row().classes('w-full items-center gap-6 mt-2 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        with ui.row().classes('items-center gap-2'):
            compress_checkbox = ui.checkbox('Пересжимать картинки', value=True).classes('font-bold text-gray-700')
            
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

    # --- Кнопки ---
    with ui.row().classes('mb-4 gap-4 items-center mt-2'):
        generate_btn = ui.button('Сгенерировать сайт', icon='play_arrow').classes('bg-blue-500 text-white font-bold px-6 py-2 rounded-md hover:bg-blue-600 shadow-none')
        
        def open_site():
            path = Path(r"D:\PRJ_Python\01_HudClub_Gallery\Gallery_Web\index.html")
            if path.exists(): webbrowser.open(path.as_uri())
            else: ui.notify('Сайт еще не сгенерирован!', type='warning')

        ui.button('Открыть сайт', icon='open_in_new').classes('bg-green-500 text-white font-bold px-6 py-2 rounded-md hover:bg-green-600 shadow-none').on('click', open_site)
        ui.button('Опубликовать сайт', icon='cloud_upload').classes('bg-gray-400 text-white font-bold px-6 py-2 rounded-md hover:bg-gray-500 shadow-none').on('click', lambda: ui.notify('В разработке', type='info'))
        spinner = ui.spinner(size='lg', color='blue').classes('hidden')

    ui.label('Лог выполнения:').classes('mt-2 font-bold text-gray-500')
    log_area = ui.log(max_lines=100).classes('w-full h-48 font-mono text-sm bg-gray-900 text-green-400 border border-gray-700 rounded-md')

    async def start_generation():
        tags_all = [item['hashtag'] for item in hashtags_data if item.get('is_active')]
        tags_user = [item['hashtag'] for item in hashtags_data if item.get('is_active_user')]
        
        if sync_mode.value:
            tags_user = tags_all

        if not tags_all and not tags_user:
            ui.notify('Выберите хотя бы один хештег!', type='warning')
            return
        
        generate_btn.disable()
        spinner.classes(remove='hidden')
        log_area.clear()
        size_label.text = 'Размер сайта: генерация...'
        size_label.classes(replace='text-md font-bold text-blue-500 animate-pulse')
        
        try:
            log_area.push("Поиск новых хештегов в чатах...")
            def run_scan(): return run_scan_and_save()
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
            spinner.classes(add='hidden')

    generate_btn.on_click(start_generation)