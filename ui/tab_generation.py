import webbrowser
from pathlib import Path
from nicegui import ui, run
from core.generator import run_generation
from core.hashtag_manager import load_hashtags, save_hashtags
from core.student_manager import load_students
from core.scanner import run_scan_and_save # <-- Импортируем сканер

CATEGORIES = [
    ("Живопись", "Живопись"), 
    ("Рисунок", "Рисунок"), 
    ("Композиция", "Композиция"), 
    ("Декоративная живопись и композиция", "Декоративка"), 
    ("Пленэр", "Пленэр")
]

def render_tab():
    hashtags_data = load_hashtags()
    
    for item in hashtags_data:
        if 'is_active_user' not in item:
            item['is_active_user'] = item.get('is_active', False)
    save_hashtags(hashtags_data)

    sync_mode = ui.switch('Синхронизировать хештеги', value=True).classes('text-lg font-bold text-blue-600')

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
        ui.label('Набор для Общей выставки').classes('text-lg font-bold text-gray-700 mt-2 mb-1')
        create_row('is_active')

    @ui.refreshable
    def render_row_user():
        ui.label('Набор для Страниц авторов').classes('text-lg font-bold text-gray-700 mt-2 mb-1')
        create_row('is_active_user')

    def refresh_all_rows():
        render_row_all.refresh()
        render_row_user.refresh()

    def on_sync_change():
        if sync_mode.value:
            for item in hashtags_data:
                item['is_active_user'] = item.get('is_active', False)
            save_hashtags(hashtags_data)
            refresh_all_rows()

    def update_user_block_state():
        if sync_mode.value:
            user_container.classes(add='opacity-40 pointer-events-none')
        else:
            user_container.classes(remove='opacity-40 pointer-events-none')

    sync_mode.on_value_change(on_sync_change)
    sync_mode.on_value_change(update_user_block_state)

    # --- Сборка интерфейса ---
    
    render_row_all()

    with ui.row().classes('w-full justify-center my-2'):
        sync_mode.move()

    user_container = ui.column().classes('w-full transition-opacity duration-300 mt-2')
    with user_container:
        render_row_user()
        
    update_user_block_state()

    # === Блок настройки нескольких фото ===
    with ui.row().classes('w-full items-center gap-4 mt-4 mb-2 bg-gray-50 p-3 rounded-md border border-gray-200'):
        ui.label('Если у автора несколько работ с одним хештегом:').classes('font-bold text-gray-700')
        image_mode = ui.radio(
            {'all': 'Все работы', 'first': 'Только первую', 'last': 'Только последнюю'}, 
            value='all'
        ).props('inline color="blue"')

    # === ПЛАШКА С КОЛИЧЕСТВОМ УЧЕНИКОВ ===
    students = load_students()
    active_students_count = sum(1 for s in students if s.get('is_active', True))
    total_students_count = len(students)
    
    with ui.row().classes('w-full items-center gap-2 mt-2 mb-2 bg-blue-50 p-3 rounded-md border border-blue-200'):
        ui.icon('info', color='blue').classes('text-xl')
        ui.label(f'Активных учеников в базе: {active_students_count}').classes('text-lg font-bold text-blue-800')
        ui.label(f'(Всего в базе: {total_students_count})').classes('text-gray-500 text-sm')
        ui.label('⚠️ На сайт попадут только те, у кого есть работы по выбранным хештегам.').classes('text-sm text-gray-600 ml-4 italic')

    # --- Блок с кнопками действий ---
    with ui.row().classes('mb-4 gap-4 items-center mt-2'):
        
        generate_btn = ui.button('Сгенерировать сайт', icon='play_arrow').classes('bg-blue-500 text-white font-bold px-6 py-2 rounded-md hover:bg-blue-600 transition-colors shadow-none')
        
        def open_site():
            path = Path(r"D:\PRJ_Python\01_HudClub_Gallery\Gallery_Web\index.html")
            if path.exists():
                webbrowser.open(path.as_uri())
            else:
                ui.notify('Сайт еще не сгенерирован!', type='warning')

        ui.button('Открыть сайт', icon='open_in_new').classes('bg-green-500 text-white font-bold px-6 py-2 rounded-md hover:bg-green-600 transition-colors shadow-none').on('click', open_site)
        
        ui.button('Опубликовать сайт', icon='cloud_upload').classes('bg-gray-400 text-white font-bold px-6 py-2 rounded-md hover:bg-gray-500 transition-colors shadow-none').on('click', lambda: ui.notify('Функционал публикации в разработке', type='info'))
        
        spinner = ui.spinner(size='lg', color='blue').classes('hidden')

    ui.label('Лог выполнения:').classes('mt-2 font-bold text-gray-500')
    log_area = ui.log(max_lines=100).classes('w-full h-48 font-mono text-sm bg-gray-900 text-green-400 border border-gray-700 rounded-md')

    async def start_generation():
        tags_all = [item['hashtag'] for item in hashtags_data if item.get('is_active')]
        tags_user = [item['hashtag'] for item in hashtags_data if item.get('is_active_user')]
        
        if not tags_all and not tags_user:
            ui.notify('Выберите хотя бы один хештег!', type='warning')
            return
        
        generate_btn.disable()
        spinner.classes(remove='hidden')
        log_area.clear()
        
        try:
            # === ШАГ 1: СКАНИРОВАНИЕ НОВЫХ ХЕШТЕГОВ ===
            log_area.push("Поиск новых хештегов в чатах...")
            
            def run_scan():
                return run_scan_and_save()
                
            new_tags_count = await run.io_bound(run_scan)
            
            if (new_tags_count or 0) > 0:
                ui.notify(f'Найдено {new_tags_count} новых хештегов! Загляните в "Базу хештегов".', type='warning', classes='text-lg')
                log_area.push(f"⚠️ Внимание: найдено {new_tags_count} новых хештегов (см. вкладку База хештегов).")
            else:
                log_area.push("Новых хештегов не найдено.")

            # === ШАГ 2: ГЕНЕРАЦИЯ САЙТА ===
            log_area.push("Запуск генерации...")
            
            def gui_log(message):
                print(message)
                log_area.push(message)
            
            success = await run.io_bound(run_generation, tags_all, tags_user, image_mode.value, gui_log)
            
            if success:
                log_area.push("\n✅ САЙТ УСПЕШНО СГЕНЕРИРОВАН!")
                ui.notify('Генерация завершена!', type='positive')
            else:
                log_area.push("\n❌ ОШИБКА ПРИ ГЕНЕРАЦИИ (см. лог)")
                ui.notify('Произошла ошибка, проверьте лог', type='negative')
                
        except Exception as e:
            log_area.push(f"\n❌ КРИТИЧЕСКАЯ ОШИБКА: {str(e)}")
            ui.notify('Критическая ошибка!', type='negative')
        finally:
            generate_btn.enable()
            spinner.classes(add='hidden')

    generate_btn.on_click(start_generation)