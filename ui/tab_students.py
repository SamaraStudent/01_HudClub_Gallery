import json
from pathlib import Path
from nicegui import ui
from core.student_manager import load_students, save_students, merge_new_students
from config import PENDING_STUDENTS_JSON

AI_PROMPT = """Ты — мой ассистент по ведению базы учеников. 
Твоя задача — сопоставить людей со скриншотов с моим текущим списком в формате JSON и выдать итоговый список.

ПРАВИЛА:
1. Исключи администраторов, владельцев и ботов (например: "Олег Зак Бизнес", "Tribute", "Владимир Юсупов").
2. Сопоставляй людей, даже если ники немного отличаются (например, "Ilya ☸" на скриншоте и "Ilya" в JSON — это один человек). Если человек найден, используй его данные (имя и from_id) ИЗ МОЕГО JSON.
3. Если человека нет на скриншотах, НЕ добавляй его в итоговый ответ (моя программа скроет его сама).
4. Если человек есть на скриншоте, но его нет в моем JSON, добавь его как нового с пустым полем "from_id": "".

ФОРМАТ ОТВЕТА:
Верни СТРОГО валидный JSON-массив (без markdown-разметки ```json). 
Каждый объект должен содержать поля "name" и "from_id".

Вот мой текущий JSON:
{current_json}
"""

def render_tab():
    students_data = load_students()

    # === БЛОК НОВЫХ УЧЕНИКОВ ===
    @ui.refreshable
    def render_pending_students():
        if not PENDING_STUDENTS_JSON.exists():
            return
            
        with open(PENDING_STUDENTS_JSON, "r", encoding="utf-8") as f:
            pending = json.load(f)
            
        if not pending:
            return

        with ui.card().classes('w-full bg-yellow-50 border border-yellow-300 shadow-sm mb-6'):
            ui.label(f'⚠️ Найдены новые ученики ({len(pending)})').classes('text-xl font-bold text-yellow-700 mb-2')
            ui.label('Эти пользователи прислали работы, но отсутствуют в вашей базе.').classes('text-sm text-gray-600 mb-4')
            
            for item in pending:
                with ui.row().classes('w-full items-center justify-between bg-white p-2 rounded mb-1 shadow-sm'):
                    with ui.column().classes('gap-0'):
                        ui.label(item.get('name', 'Unknown')).classes('font-bold text-lg')
                        ui.label(f'ID: {item.get("from_id", "")}').classes('text-xs text-gray-500')
                    
                    with ui.row().classes('gap-2'):
                        def make_add_handler(student_item):
                            def handler():
                                with ui.dialog() as dialog, ui.card():
                                    ui.label(f'Добавление {student_item.get("name", "")}').classes('text-lg font-bold')
                                    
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
                                            
                                        # Проверка, нет ли уже такого ID в базе
                                        if any(s.get('from_id') == f_id for s in students_data):
                                            ui.notify('Ученик с таким Telegram ID уже есть в базе!', type='negative')
                                            return
                                            
                                        max_num = max([int(s.get('list_number', 0)) for s in students_data if str(s.get('list_number')).isdigit()] + [0])
                                        
                                        students_data.append({
                                            "name": name,
                                            "from_id": f_id,
                                            "list_number": str(max_num + 1).zfill(2),
                                            "is_active": True,
                                            "class_name": str(class_input.value or "").strip() or "Основной"
                                        })
                                        save_students(students_data)
                                        
                                        # Удаляем из pending
                                        current_pending = json.loads(PENDING_STUDENTS_JSON.read_text(encoding="utf-8"))
                                        new_pending = [x for x in current_pending if x.get('from_id') != student_item.get('from_id')]
                                        PENDING_STUDENTS_JSON.write_text(json.dumps(new_pending, ensure_ascii=False, indent=2), encoding="utf-8")
                                            
                                        render_pending_students.refresh()
                                        render_table.refresh()
                                        dialog.close()
                                        ui.notify(f'Ученик {name} добавлен!', type='positive')

                                    with ui.row().classes('w-full justify-end'):
                                        ui.button('Отмена', on_click=dialog.close).props('flat')
                                        ui.button('Добавить', on_click=save).classes('bg-green-600 text-white')
                                dialog.open()
                            return handler

                        def make_ignore_handler(f_id):
                            def handler():
                                current_pending = json.loads(PENDING_STUDENTS_JSON.read_text(encoding="utf-8"))
                                new_pending = [x for x in current_pending if x.get('from_id') != f_id]
                                PENDING_STUDENTS_JSON.write_text(json.dumps(new_pending, ensure_ascii=False, indent=2), encoding="utf-8")
                                render_pending_students.refresh()
                                ui.notify('Пользователь проигнорирован', type='info')
                            return handler

                        ui.button('В базу', icon='add', on_click=make_add_handler(item)).classes('bg-green-600 text-white').props('dense')
                        ui.button('Игнор', icon='delete', on_click=make_ignore_handler(item.get('from_id', ''))).classes('bg-gray-400 text-white').props('dense')

    # === ОСНОВНАЯ ТАБЛИЦА ===
    @ui.refreshable
    def render_table():
        filtered_data = students_data if show_all.value else [s for s in students_data if s.get('is_active', True)]
        filtered_data = sorted(filtered_data, key=lambda x: int(x.get('list_number', 0)) if str(x.get('list_number')).isdigit() else 999)
        
        rows = []
        for s in filtered_data:
            rows.append({
                'list_number': s.get('list_number', '?'),
                'name': s.get('name', ''),
                'from_id': s.get('from_id', ''),
                'is_active': s.get('is_active', True),
                'class_name': s.get('class_name', 'Основной')
            })

        columns = [
            {'name': 'list_number', 'label': '№', 'field': 'list_number', 'align': 'left'},
            {'name': 'name', 'label': 'Имя', 'field': 'name', 'align': 'left'},
            {'name': 'from_id', 'label': 'Telegram ID', 'field': 'from_id', 'align': 'left', 'editable': True},
            {'name': 'class_name', 'label': 'Класс', 'field': 'class_name', 'align': 'left', 'editable': True},
            {'name': 'is_active', 'label': 'Статус', 'field': 'is_active', 'align': 'center'},
        ]

        table = ui.table(columns=columns, rows=rows, row_key='list_number').classes('w-full').props('flat bordered')
        
        table.add_slot('body-cell-is_active', '''
            <q-td :props="props">
                <q-icon v-if="props.row.is_active" name="check_circle" color="green" size="24px" />
                <q-icon v-else name="cancel" color="grey" size="24px" />
            </q-td>
        ''')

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

    # --- Сборка интерфейса ---
    
    # 1. Плашка новых учеников
    render_pending_students()

    # 2. Заголовок и переключатель
    with ui.row().classes('w-full justify-between items-center mb-4'):
        ui.label('Список учеников').classes('text-2xl font-bold')
        show_all = ui.switch('Показать скрытых (ушедших)', value=False, on_change=lambda: render_table.refresh()).classes('text-gray-600')

    # 3. Таблица и инструменты
    with ui.row().classes('w-full gap-6 items-start flex-nowrap'):
        
        with ui.card().classes('flex-grow shadow-sm'):
            render_table()

        with ui.card().classes('w-96 shrink-0 shadow-sm'):
            with ui.tabs().classes('w-full') as tool_tabs:
                t_ai = ui.tab('Импорт от ИИ', icon='smart_toy')
                t_manual = ui.tab('Добавить вручную', icon='person_add')
                
            with ui.tab_panels(tool_tabs, value=t_ai).classes('w-full'):
                
                with ui.tab_panel(t_ai):
                    ui.label('Инструкция:').classes('font-bold text-gray-700 mb-1')
                    ui.label('1. Нажмите кнопку, чтобы скопировать Промпт + ваш текущий JSON.').classes('text-sm text-gray-600 mb-2')
                    
                    def copy_super_prompt():
                        active_json = [{"name": s["name"], "from_id": s.get("from_id", "")} for s in students_data if s.get('is_active')]
                        json_str = json.dumps(active_json, ensure_ascii=False, indent=2)
                        full_prompt = AI_PROMPT.replace("{current_json}", json_str)
                        ui.clipboard.write(full_prompt)
                        ui.notify('Промпт с JSON скопирован!', type='positive')

                    ui.button('Скопировать Промпт + JSON', icon='content_copy', on_click=copy_super_prompt).classes('w-full bg-blue-600 text-white mb-4')
                    
                    ui.label('2. Отправьте промпт в ИИ и прикрепите скриншоты.').classes('text-sm text-gray-600 mb-2')
                    ui.label('3. Вставьте полученный JSON сюда:').classes('text-sm text-gray-600 mb-2')
                    
                    names_input = ui.textarea(placeholder='[\n  {"name": "ieva", "from_id": "user1400016793"}\n]').classes('w-full h-32 font-mono text-xs mb-2')
                    
                    def do_import():
                        nonlocal students_data
                        raw_text = names_input.value or ""
                        if not raw_text.strip():
                            ui.notify('Вставьте JSON!', type='warning')
                            return
                        
                        try:
                            clean_text = raw_text.strip()
                            if clean_text.startswith("```"):
                                lines = clean_text.split('\n')
                                if len(lines) > 2:
                                    clean_text = '\n'.join(lines[1:-1])
                            
                            new_students_list = json.loads(clean_text)
                            if not isinstance(new_students_list, list):
                                ui.notify('Ожидается массив JSON [...]', type='negative')
                                return
                                
                            students_data = merge_new_students(new_students_list)
                            render_table.refresh()
                            names_input.value = ''
                            
                            new_active = sum(1 for s in students_data if s.get('is_active'))
                            msg = f'Синхронизация завершена!\nВ списке сейчас: {new_active} чел.\nВсего в базе: {len(students_data)} записей.'
                            ui.notify(msg, type='positive', multi_line=True, classes='text-lg')
                            
                        except json.JSONDecodeError as e:
                            ui.notify(f'Ошибка формата JSON: {str(e)}', type='negative', multi_line=True)
                        except Exception as e:
                            ui.notify(f'Ошибка: {str(e)}', type='negative')

                    ui.button('Актуализировать список', icon='sync', on_click=do_import).classes('w-full bg-green-600 text-white')
                
                with ui.tab_panel(t_manual):
                    ui.label('Добавление одного ученика').classes('font-bold mb-2')
                    man_name = ui.input('Имя').classes('w-full')
                    man_id = ui.input('Telegram ID (если есть)').classes('w-full')
                    man_class = ui.input('Класс', value="Основной").classes('w-full')
                    
                    def manual_add():
                        nonlocal students_data
                        name = str(man_name.value or "").strip()
                        if not name:
                            ui.notify('Введите имя!', type='warning')
                            return
                            
                        max_num = max([int(s['list_number']) for s in students_data if str(s.get('list_number')).isdigit()] + [0])
                        
                        students_data.append({
                            "name": name,
                            "from_id": str(man_id.value or "").strip(),
                            "list_number": str(max_num + 1).zfill(2),
                            "is_active": True,
                            "class_name": str(man_class.value or "").strip() or "Основной"
                        })
                        save_students(students_data)
                        render_table.refresh()
                        man_name.value = ''
                        man_id.value = ''
                        ui.notify(f'Ученик {name} добавлен!', type='positive')

                    ui.button('Добавить', on_click=manual_add).classes('w-full bg-blue-500 text-white mt-2')