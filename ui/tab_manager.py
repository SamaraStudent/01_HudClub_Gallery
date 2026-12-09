import json
from datetime import datetime
from nicegui import ui
from core.hashtag_manager import load_hashtags, save_hashtags
from core.scanner import add_to_ignored, remove_from_pending
from config import PENDING_HASHTAGS_JSON

CATEGORIES = ["Живопись", "Рисунок", "Композиция", "Декоративная живопись и композиция", "Пленэр", "Разное"]

def render_tab():
    editing_id = None

    def reset_form():
        nonlocal editing_id
        editing_id = None
        form_title.text = 'Добавить новый хештег'
        new_tag.value = ''
        new_desc.value = ''
        new_tg.value = ''
        btn_save.text = 'Добавить'
        btn_save.classes(replace='w-full bg-green-600 text-white')

    @ui.refreshable
    def render_table():
        current_data = load_hashtags()
        sorted_data = sorted(current_data, key=lambda x: x.get('id', 0), reverse=True)
        
        rows = []
        for h in sorted_data:
            links = h.get('links', {})
            rows.append({
                'id': h.get('id'), 'tag': h.get('hashtag'), 'cat': h.get('category'),
                'desc': h.get('description', ''), 'date': h.get('first_seen_date', ''),
                'tg': links.get('telegram', ''), 'boosty': links.get('boosty', '')
            })
        
        columns = [
            {'name': 'actions', 'label': 'Удалить', 'field': 'id', 'align': 'center'},
            {'name': 'id', 'label': 'ID', 'field': 'id', 'align': 'left', 'sortable': True},
            {'name': 'tag', 'label': 'Хештег', 'field': 'tag', 'align': 'left'},
            {'name': 'cat', 'label': 'Категория', 'field': 'cat', 'align': 'left'},
            {'name': 'desc', 'label': 'Описание', 'field': 'desc', 'align': 'left'},
            {'name': 'date', 'label': 'Дата', 'field': 'date', 'align': 'left'},
            {'name': 'links', 'label': 'Ссылки', 'field': 'tg', 'align': 'left'},
        ]
        
        table = ui.table(columns=columns, rows=rows, row_key='id').classes('w-full').props('wrap-cells')
        table.add_slot('body-cell-links', '''
            <q-td :props="props">
                <div v-if="props.row.tg" class="mb-1"><a :href="props.row.tg" target="_blank" class="text-blue-500 hover:text-blue-400 font-bold">TG</a></div>
                <div v-if="props.row.boosty"><a :href="props.row.boosty" target="_blank" class="text-orange-500 hover:text-orange-400 font-bold">Boosty</a></div>
            </q-td>
        ''')
        table.add_slot('body-cell-actions', '''
            <q-td :props="props">
                <q-btn icon="delete" color="red" flat dense @click.stop="$parent.$emit('delete', props.row.id)" />
            </q-td>
        ''')
        
        def on_row_click(e):
            nonlocal editing_id
            row = e.args[1]
            editing_id = row['id']
            form_title.text = f'Редактировать (ID: {editing_id})'
            new_tag.value = row['tag']
            new_cat.value = row['cat']
            new_desc.value = row['desc']
            new_date.value = row['date']
            new_tg.value = row['tg']
            new_boosty.value = row['boosty']
            btn_save.text = 'Сохранить изменения'
            btn_save.classes(replace='w-full bg-orange-500 text-white')
            
        table.on('rowClick', on_row_click)
        
        def handle_delete(e):
            nonlocal editing_id
            item_id = e.args
            current_data = load_hashtags()
            new_data = [h for h in current_data if h.get('id') != item_id]
            save_hashtags(new_data)
            render_table.refresh()
            if editing_id == item_id:
                reset_form()
            ui.notify(f'Хештег с ID {item_id} удален', type='info')
        
        table.on('delete', handle_delete)

    @ui.refreshable
    def render_pending():
        if not PENDING_HASHTAGS_JSON.exists():
            return
            
        with open(PENDING_HASHTAGS_JSON, "r", encoding="utf-8") as f:
            pending = json.load(f)
            
        if not pending:
            return

        with ui.card().classes('w-full bg-yellow-50 border border-yellow-300 shadow-sm mb-6'):
            ui.label(f'⚠️ Найдены новые хештеги ({len(pending)})').classes('text-xl font-bold text-yellow-700 mb-2')
            ui.label('Эти хештеги встречаются в сообщениях, но отсутствуют в вашей базе.').classes('text-sm text-gray-600 mb-4')
            
            for item in pending:
                with ui.row().classes('w-full items-center justify-between bg-white p-2 rounded mb-1 shadow-sm'):
                    with ui.column().classes('gap-0'):
                        ui.label(item['hashtag']).classes('font-bold text-lg')
                        ui.label(f'Впервые замечен: {item["first_seen_date"]}').classes('text-xs text-gray-500')
                    
                    with ui.row().classes('gap-2'):
                        def make_add_handler(tag, date):
                            def handler():
                                with ui.dialog() as dialog, ui.card():
                                    ui.label(f'Добавление {tag}').classes('text-lg font-bold')
                                    cat_select = ui.select(CATEGORIES, label='Категория', value=CATEGORIES[0]).classes('w-full mb-4')
                                    desc_input = ui.input('Описание').classes('w-full mb-4')
                                    
                                    def save():
                                        db = load_hashtags()
                                        max_id = max([h.get('id', 0) for h in db]) if db else 0
                                        max_order = max([h.get('order', 0) for h in db] + [0])
                                        max_order_user = max([h.get('order_user', 0) for h in db] + [0])
                                        
                                        db.append({
                                            "id": max_id + 1, "hashtag": tag, "category": cat_select.value,
                                            "description": desc_input.value or "", "first_seen_date": date,
                                            "links": {"telegram": "", "boosty": ""}, 
                                            "is_active": False, "is_active_user": False,
                                            "order": max_order + 1, "order_user": max_order_user + 1
                                        })
                                        save_hashtags(db)
                                        remove_from_pending(tag)
                                        render_pending.refresh()
                                        render_table.refresh()
                                        dialog.close()
                                        ui.notify(f'Хештег {tag} добавлен!', type='positive')

                                    with ui.row().classes('w-full justify-end'):
                                        ui.button('Отмена', on_click=dialog.close).props('flat')
                                        ui.button('Добавить', on_click=save).classes('bg-green-600 text-white')
                                dialog.open()
                            return handler

                        def make_ignore_handler(tag):
                            def handler():
                                add_to_ignored(tag)
                                remove_from_pending(tag)
                                render_pending.refresh()
                                ui.notify(f'Хештег {tag} проигнорирован', type='info')
                            return handler

                        ui.button('В базу', icon='add', on_click=make_add_handler(item['hashtag'], item['first_seen_date'])).classes('bg-green-600 text-white').props('dense')
                        ui.button('Игнор', icon='delete', on_click=make_ignore_handler(item['hashtag'])).classes('bg-gray-400 text-white').props('dense')

    render_pending()

    with ui.row().classes('w-full gap-6 items-start flex-nowrap'):
        with ui.card().classes('w-80 shrink-0 shadow-sm'):
            form_title = ui.label('Добавить новый хештег').classes('text-xl font-bold mb-4')
            
            new_tag = ui.input('Хештег (с решеткой)').classes('w-full mb-2')
            new_cat = ui.select(CATEGORIES, label='Категория', value=CATEGORIES[0]).classes('w-full mb-2')
            new_desc = ui.input('Описание').classes('w-full mb-2')
            today_str = datetime.now().strftime("%d.%m.%Y")
            new_date = ui.input('Дата появления', value=today_str).classes('w-full mb-2')
            new_tg = ui.input('Ссылка Telegram').classes('w-full mb-2')
            new_boosty = ui.input('Ссылка Boosty', value="https://boosty.to/kanalhudogka").classes('w-full mb-4')
            
            def save_item():
                nonlocal editing_id
                tag_val = str(new_tag.value or "").strip().lower()
                if not tag_val:
                    ui.notify('Введите хештег!', type='warning')
                    return
                if not tag_val.startswith('#'): tag_val = '#' + tag_val
                
                current_data = load_hashtags()
                
                if editing_id is None:
                    if any(h.get('hashtag') == tag_val for h in current_data):
                        ui.notify('Такой хештег уже существует!', type='negative')
                        return
                    
                    max_id = max([h.get('id', 0) for h in current_data]) if current_data else 0
                    max_order = max([h.get('order', 0) for h in current_data] + [0])
                    max_order_user = max([h.get('order_user', 0) for h in current_data] + [0])
                    
                    current_data.append({
                        "id": max_id + 1, "hashtag": tag_val, "category": str(new_cat.value or "Разное"),
                        "description": str(new_desc.value or "").strip(), "first_seen_date": str(new_date.value or "").strip(),
                        "links": {"telegram": str(new_tg.value or "").strip(), "boosty": str(new_boosty.value or "").strip()},
                        "is_active": False, "is_active_user": False,
                        "order": max_order + 1, "order_user": max_order_user + 1
                    })
                    ui.notify(f'Хештег {tag_val} добавлен!', type='positive')
                else:
                    if any(h.get('hashtag') == tag_val and h.get('id') != editing_id for h in current_data):
                        ui.notify('Такой хештег уже есть у другого ID!', type='negative')
                        return
                    for h in current_data:
                        if h.get('id') == editing_id:
                            h['hashtag'] = tag_val
                            h['category'] = str(new_cat.value or "Разное")
                            h['description'] = str(new_desc.value or "").strip()
                            h['first_seen_date'] = str(new_date.value or "").strip()
                            h['links'] = {"telegram": str(new_tg.value or "").strip(), "boosty": str(new_boosty.value or "").strip()}
                            break
                    ui.notify(f'Хештег {tag_val} обновлен!', type='positive')
                
                save_hashtags(current_data)
                reset_form()
                render_table.refresh()

            btn_save = ui.button('Добавить', on_click=save_item).classes('w-full bg-green-600 text-white')
            ui.button('Отмена', on_click=reset_form).props('flat').classes('w-full mt-2 text-gray-500')
            
        with ui.card().classes('flex-grow shadow-sm overflow-hidden'):
            with ui.row().classes('w-full justify-between items-center mb-4'):
                ui.label('Существующие хештеги').classes('text-xl font-bold')
                ui.button(icon='refresh', on_click=lambda: (render_table.refresh(), render_pending.refresh())).props('flat')
            
            render_table()