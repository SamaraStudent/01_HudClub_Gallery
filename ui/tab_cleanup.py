import json
import re
import asyncio
from nicegui import ui, run
from core.telegram_parser import fetch_participants_from_groups, get_user_groups
from config import TELEGRAM_GROUPS_CACHE_JSON


def parse_ids(text):
    """Вытаскивает userID из строк. Поддерживает формат 'user123 Имя @ник' и просто числа."""
    ids = set()
    for line in (text or '').split('\n'):
        match = re.search(r'user\d+', line)
        if match:
            ids.add(match.group(0))
        else:
            m2 = re.search(r'\b\d{5,}\b', line)
            if m2:
                ids.add('user' + m2.group(0))
    return ids


def format_student_line(s):
    """Формирует строку: 'user123 Имя @ник' (ник, если есть)."""
    uid = s.get('from_id', '').strip()
    name = s.get('name', '').strip()
    uname = s.get('username', '').strip()

    parts = []
    if uid:
        parts.append(uid)
    if name:
        parts.append(name)
    if uname:
        parts.append(f"@{uname}")

    return ' '.join(parts)


def render_tab():
    # Загружаем сохранённый список групп из кэша
    cached_groups = []
    if TELEGRAM_GROUPS_CACHE_JSON.exists() and TELEGRAM_GROUPS_CACHE_JSON.stat().st_size > 0:
        try:
            cached_groups = json.loads(TELEGRAM_GROUPS_CACHE_JSON.read_text(encoding="utf-8"))
        except Exception:
            cached_groups = []

    initial_options = {g["id"]: g["name"] for g in cached_groups if g.get("id") is not None}

    # Ссылки на селекты, чтобы обновлять их все сразу
    selects = []

    async def load_groups_into_all():
        ui.notify('Загрузка списка групп...', type='info')
        try:
            groups = await run.io_bound(lambda: asyncio.run(get_user_groups()))
            if groups is None:
                return

            # Сохраняем в кэш
            try:
                TELEGRAM_GROUPS_CACHE_JSON.write_text(
                    json.dumps(groups, ensure_ascii=False, indent=2),
                    encoding="utf-8"
                )
            except Exception as e:
                ui.notify(f'Не удалось сохранить кэш групп: {e}', type='warning')

            new_options = {g['id']: g['name'] for g in groups}
            for sel in selects:
                sel.options = new_options
                sel.value = []
                sel.update()
            ui.notify(f'Загружено групп: {len(groups)}. Список сохранён.', type='positive')
        except Exception as ex:
            ui.notify(f'Ошибка: {str(ex)}', type='negative')

    async def load_participants_to_textarea(sel, textarea):
        selected_ids = sel.value
        if not selected_ids:
            ui.notify('Выберите группу из списка!', type='warning')
            return

        ui.notify('Скачиваем участников...', type='info')

        def process():
            data = asyncio.run(fetch_participants_from_groups(selected_ids))
            return data['students']

        try:
            students = await run.io_bound(process)
            lines = [format_student_line(s) for s in students]
            textarea.value = '\n'.join(lines)
            ui.notify(f'Загружено: {len(students)} чел.', type='positive')
        except Exception as e:
            ui.notify(f'Ошибка: {e}', type='negative')

    def create_list_column(title, placeholder_label):
        with ui.column().classes('flex-1 min-w-[280px]'):
            ui.label(title).classes('font-bold mb-1')

            textarea = ui.textarea(placeholder=placeholder_label).classes('w-full h-64 font-mono text-xs')

            # Выпадающий список групп
            sel = ui.select(
                initial_options,
                label='Выберите группы',
                multiple=True
            ).classes('w-full mt-2')
            selects.append(sel)

            # Кнопка 1: Загрузить список групп
            ui.button(
                '1. ЗАГРУЗИТЬ СПИСОК МОИХ ГРУПП',
                icon='refresh',
                on_click=load_groups_into_all
            ).classes('w-full bg-blue-500 text-white mt-2')

            ui.separator().classes('my-2')

            # Кнопка 2: Загрузить участников в этот список
            ui.button(
                '2. ЗАГРУЗИТЬ УЧАСТНИКОВ',
                icon='sync',
                on_click=lambda s=sel, t=textarea: load_participants_to_textarea(s, t)
            ).classes('w-full bg-blue-500 text-white')

            # Кнопка очистки
            ui.button(
                'Очистить список',
                icon='delete_sweep',
                on_click=lambda t=textarea: t.set_value('')
            ).props('flat').classes('w-full mt-2 text-gray-600')

            return textarea

    # --- Интерфейс ---
    ui.label('Чистка групп').classes('text-2xl font-bold mb-2')
    ui.label(
        'Загрузите списки активных учеников (ХудКлуб, ХудКлуб Видео) и список проверяемой группы (Библиотека / Болталка). '
        'Нажмите «Найти лишних» — в третьем списке останутся только те, кого нет среди учеников.'
    ).classes('text-sm text-gray-600 mb-4')

    with ui.row().classes('w-full gap-4 items-start flex-nowrap'):
        list1 = create_list_column('1. ХудКлуб', 'Участники ХудКлуба...')
        list2 = create_list_column('2. ХудКлуб Видео', 'Участники ХудКлуб Видео...')
        list3 = create_list_column('3. Библиотека / Болталка', 'Участники проверяемой группы...')

    # Кнопка "Найти лишних"
    def find_leftover():
        ids1 = parse_ids(list1.value or '')
        ids2 = parse_ids(list2.value or '')
        active = ids1 | ids2

        if not active:
            ui.notify('Заполните хотя бы один из первых двух списков', type='warning')
            return

        lines = (list3.value or '').split('\n')
        result = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            match = re.search(r'user\d+', stripped)
            uid = match.group(0) if match else None
            if not uid:
                m2 = re.search(r'\b\d{5,}\b', stripped)
                if m2:
                    uid = 'user' + m2.group(0)
            if uid and uid not in active:
                result.append(stripped)

        list3.value = '\n'.join(result)
        ui.notify(f'Оставлено в 3-м списке: {len(result)} чел.', type='positive')

    with ui.row().classes('w-full justify-center mt-6'):
        ui.button(
            'НАЙТИ ЛИШНИХ (ОСТАВИТЬ В 3-М СПИСКЕ)',
            icon='filter_alt',
            on_click=find_leftover
        ).classes('bg-red-500 text-white font-bold px-6 py-3')