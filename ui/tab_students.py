import json
import asyncio
from pathlib import Path
from nicegui import ui, run
from core.student_manager import load_students, save_students, sync_with_telegram
from core.telegram_parser import fetch_participants_from_groups, get_user_groups
from config import PENDING_STUDENTS_JSON, TELEGRAM_GROUPS_CACHE_JSON

def render_tab():
    students_data = load_students()

    @ui.refreshable
    def render_pending_students():
        if not PENDING_STUDENTS_JSON.exists() or PENDING_STUDENTS_JSON.stat().st_size == 0: 
            return
        try:
            with open(PENDING_STUDENTS_JSON, "r", encoding="utf-8") as f:
                pending = json.load(f)
        except json.JSONDecodeError:
            return
            
        if not pending: return

        with ui.card().classes('w-full bg-yellow-50 border border-yellow-300 shadow-sm mb-6'):
            ui.label(f'⚠️ Найдены новые ученики ({len(pending)})').classes('text-xl font-bold text-yellow-700 mb-2')
            ui.label('Эти пользователи есть в Telegram, но отсутствуют в вашей базе.').classes('text-sm text-gray-600 mb-4')
            
            for item in pending:
                with ui.row().classes('w-full items-center justify-between bg-white p-2 rounded mb-1 shadow-sm'):
                    with ui.column().classes('gap-0'):
                        ui.label(item.get('name', 'Unknown')).classes('font-bold text-lg')
                        last_date = item.get('last_seen_date', 'Неизвестно')
                        ui.label(f'ID: {item.get("from_id", "")} | {last_date}').classes('text-xs text-gray-500')
                    
                    with ui.row().classes('gap-2'):
                        # --- Обработчик ДОБАВЛЕНИЯ ---
                        def make_add_handler(student_item):
                            def handler():
                                with ui.dialog() as dialog, ui.card():
                                    name_input = ui.input('Имя', value=student_item.get('name', '')).classes('w-full mb-2')
                                    id_input = ui.input('Telegram ID', value=student_item.get('from_id', '')).classes('w-full mb-2')
                                    class_input = ui.input('Класс', value="Основной").classes('w-full mb-4')
                                    
                                    def save():
                                        nonlocal students_data
                                        name = str(name_input.value or "").strip()
                                        f_id = str(id_input.value or "").strip()
                                        
                                        if not name or not f_id:
                                            ui.notify('Заполните имя и ID!', type='warning')
                                            return
                                            
                                        if any(s.get('from_id') == f_id for s in students_data):
                                            ui.notify('Ученик с таким Telegram ID уже есть в базе!', type='negative')
                                            return
                                            
                                        max_num = 0
                                        for s in students_data:
                                            num_str = str(s.get('list_number', '0'))
                                            if num_str.isdigit():
                                                max_num = max(max_num, int(num_str))
                                        
                                        students_data.append({
                                            "name": name,
                                            "from_id": f_id,
                                            "list_number": str(max_num + 1).zfill(2),
                                            "is_active": True,
                                            "class_name": str(class_input.value or "").strip() or "Основной"
                                        })
                                        save_students(students_data)
                                        
                                        cur_pending = json.loads(PENDING_STUDENTS_JSON.read_text(encoding="utf-8"))
                                        new_pending = [x for x in cur_pending if x.get('from_id') != student_item.get('from_id')]
                                        PENDING_STUDENTS_JSON.write_text(json.dumps(new_pending, ensure_ascii=False, indent=2), encoding="utf-8")
                                            
                                        refresh_ui()
                                        dialog.close()
                                        ui.notify(f'Ученик {name} добавлен!', type='positive')

                                    with ui.row().classes('w-full justify-end'):
                                        ui.button('Отмена', on_click=dialog.close).props('flat')
                                        ui.button('Добавить', on_click=save).classes('bg-green-600 text-white')
                                dialog.open()
                            return handler

                        # --- Обработчик ИГНОРА ---
                        def make_ignore_handler(f_id):
                            def handler():
                                cur_pending = json.loads(PENDING_STUDENTS_JSON.read_text(encoding="utf-8"))
                                new_pending = [x for x in cur_pending if x.get('from_id') != f_id]
                                PENDING_STUDENTS_JSON.write_text(json.dumps(new_pending, ensure_ascii=False, indent=2), encoding="utf-8")
                                refresh_ui()
                                ui.notify('Запись удалена из плашки', type='info')
                            return handler

                        ui.button('В базу', icon='add', on_click=make_add_handler(item)).classes('bg-green-600 text-white').props('dense')
                        ui.button('Игнор', icon='delete', on_click=make_ignore_handler(item.get('from_id', ''))).classes('bg-gray-400 text-white').props('dense')

    @ui.refreshable
    def render_table():
        filtered_data = students_data if show_all.value else [s for s in students_data if s.get('is_active', True)]
        filtered_data = sorted(filtered_data, key=lambda x: int(x.get('list_number', 0)) if str(x.get('list_number')).isdigit() else 999)
        
        rows = [{'list_number': s.get('list_number', '?'), 'name': s.get('name', ''), 'from_id': s.get('from_id', ''), 'is_active': s.get('is_active', True), 'class_name': s.get('class_name', 'Основной')} for s in filtered_data]
        columns = [
            {'name': 'list_number', 'label': '№', 'field': 'list_number', 'align': 'left'},
            {'name': 'name', 'label': 'Имя', 'field': 'name', 'align': 'left'},
            {'name': 'from_id', 'label': 'Telegram ID', 'field': 'from_id', 'align': 'left'},
            {'name': 'class_name', 'label': 'Класс', 'field': 'class_name', 'align': 'left'},
            {'name': 'is_active', 'label': 'Статус', 'field': 'is_active', 'align': 'center'},
        ]
        table = ui.table(columns=columns, rows=rows, row_key='list_number').classes('w-full').props('flat bordered')
        table.add_slot('body-cell-is_active', '<q-td :props="props"><q-icon v-if="props.row.is_active" name="check_circle" color="green" size="24px" /><q-icon v-else name="cancel" color="grey" size="24px" /></q-td>')

        def handle_edit(e):
            if e.args['action'] == 'edit':
                row = e.args['data']
                for s in students_data:
                    if s['list_number'] == row['list_number']:
                        s['from_id'] = row['from_id']
                        s['class_name'] = row['class_name']
                        break
                save_students(students_data)
                ui.notify('Данные обновлены', type='info')

        table.on('edit', handle_edit)

    def refresh_ui():
        render_table.refresh()
        render_pending_students.refresh()

    # --- Загрузка кэша групп ---
    cached_groups = []
    if TELEGRAM_GROUPS_CACHE_JSON.exists() and TELEGRAM_GROUPS_CACHE_JSON.stat().st_size > 0:
        try:
            cached_groups = json.loads(TELEGRAM_GROUPS_CACHE_JSON.read_text(encoding="utf-8"))
        except Exception:
            cached_groups = []

    cached_options = {g["id"]: g["name"] for g in cached_groups if g.get("id") is not None}

    # --- Сборка интерфейса ---
    render_pending_students()

    with ui.row().classes('w-full justify-between items-center mb-4'):
        ui.label('Список учеников').classes('text-2xl font-bold')
        show_all = ui.switch('Показать скрытых', value=False, on_change=lambda: render_table.refresh()).classes('text-gray-600')

    with ui.row().classes('w-full gap-6 items-start flex-nowrap'):
        with ui.card().classes('flex-grow shadow-sm'):
            render_table()

        with ui.card().classes('w-96 shrink-0 shadow-sm'):
            with ui.tabs().classes('w-full') as tool_tabs:
                t_telegram = ui.tab('Telegram (Актуализация)', icon='telegram')
                t_manual = ui.tab('Вручную', icon='person_add')
                
            with ui.tab_panels(tool_tabs, value=t_telegram).classes('w-full'):
                
                # === ВКЛАДКА TELEGRAM ===
                with ui.tab_panel(t_telegram):
                    ui.label('Актуализация списка из Telegram').classes('font-bold text-gray-700 mb-2')
                    ui.label('Выберите группы, в которых состоят ваши ученики. Программа выключит тех, кого там нет.').classes('text-sm text-gray-600 mb-4')
                    
                    group_select = ui.select(cached_options, label='Выберите группы', multiple=True).classes('w-full mb-4')
                    
                    async def load_groups():
                        ui.notify('Загрузка списка групп...', type='info')
                        try:
                            groups = await run.io_bound(lambda: asyncio.run(get_user_groups()))
                            if groups is None: return

                            # Сохраняем в кэш
                            try:
                                TELEGRAM_GROUPS_CACHE_JSON.write_text(
                                    json.dumps(groups, ensure_ascii=False, indent=2),
                                    encoding="utf-8"
                                )
                            except Exception as e:
                                ui.notify(f'Не удалось сохранить кэш групп: {e}', type='warning')

                            options = {g['id']: g['name'] for g in groups}
                            group_select.options = options
                            group_select.value = [] # Ничего не выбрано по умолчанию
                            group_select.update()
                            ui.notify(f'Загружено групп: {len(groups)}. Список сохранён.', type='positive')
                        except Exception as ex:
                            ui.notify(f'Ошибка: {str(ex)}', type='negative')

                    ui.button('1. Загрузить список моих групп', icon='refresh', on_click=load_groups).classes('w-full bg-gray-500 text-white mb-4')
                    
                    ui.separator()
                    
                    async def handle_tg_sync():
                        selected_ids = group_select.value
                        if not selected_ids:
                            ui.notify('Выберите хотя бы одну группу!', type='warning')
                            return
                            
                        ui.notify('Скачиваем участников...', type='info')
                        
                        def process():
                            try:
                                data = asyncio.run(fetch_participants_from_groups(selected_ids))
                                updated = sync_with_telegram(data["students"])
                                return (updated, data["metadata"]["total_count"], None)
                            except Exception as ex:
                                return (None, 0, str(ex))

                        res = await run.io_bound(process)
                        if res is None: return
                        
                        updated_data, count, err = res
                        
                        if err:
                            ui.notify(f'Ошибка: {err}', type='negative', multi_line=True)
                        else:
                            nonlocal students_data
                            if updated_data: students_data = updated_data
                            refresh_ui()
                            ui.notify(f'Успешно! Найдено в Telegram: {count} чел. Список обновлен.', type='positive')

                    ui.button('2. Обновить список учеников', icon='sync', on_click=handle_tg_sync).classes('w-full bg-blue-500 text-white mt-4 py-3')
                
                # === ВКЛАДКА РУЧНОГО ДОБАВЛЕНИЯ ===
                with ui.tab_panel(t_manual):
                    ui.label('Добавление одного ученика').classes('font-bold mb-2')
                    man_name = ui.input('Имя').classes('w-full mb-2')
                    man_id = ui.input('Telegram ID (user...)').classes('w-full mb-2')
                    man_class = ui.input('Класс', value="Основной").classes('w-full mb-4')
                    
                    def manual_add():
                        nonlocal students_data
                        name = str(man_name.value or "").strip()
                        f_id = str(man_id.value or "").strip()
                        if not name or not f_id:
                            ui.notify('Заполните имя и ID!', type='warning')
                            return
                        
                        max_num = 0
                        for s in students_data:
                            if str(s.get('list_number', '0')).isdigit():
                                max_num = max(max_num, int(s.get('list_number')))
                                
                        students_data.append({
                            "name": name, 
                            "from_id": f_id, 
                            "list_number": str(max_num + 1).zfill(2), 
                            "is_active": True, 
                            "class_name": man_class.value
                        })
                        save_students(students_data)
                        refresh_ui()
                        man_name.value = ''; man_id.value = ''
                        ui.notify('Ученик добавлен!', type='positive')

                    ui.button('Добавить', on_click=manual_add).classes('w-full bg-green-600 text-white')