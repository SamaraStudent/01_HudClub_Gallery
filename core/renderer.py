from jinja2 import Environment, FileSystemLoader
from pathlib import Path

env = Environment(loader=FileSystemLoader('templates'))


def make_nav_buttons(all_active: bool, list_active: bool) -> str:
    if all_active:
        all_btn = '<span class="btn btn-active">🖼️ Все</span>'
    else:
        all_btn = '<a href="all_photos.html" class="btn">🖼️ Все</a>'

    if list_active:
        list_btn = '<span class="btn btn-active" id="navListBtn">📋 Список</span>'
    else:
        list_btn = '<a href="index.html" class="btn" id="navListBtn">📋 Список</a>'

    return all_btn + list_btn


def render_index(main_users, unknown_users, new_count_by_user, new_reviews,
                 page_title, date_text, hashtags_line, show_hashtags,
                 grouped_hashtags):
    template = env.get_template('index.html')
    return template.render(
        title=page_title,
        nav_buttons=make_nav_buttons(all_active=False, list_active=True),
        main_users=main_users,
        unknown_users=unknown_users,
        new_count_by_user=new_count_by_user,
        new_reviews=new_reviews,
        page_title=page_title,
        date_text=date_text,
        hashtags_line=hashtags_line,
        show_hashtags=show_hashtags,
        grouped_hashtags=grouped_hashtags,
    )


def render_all_photos(all_to_gen, target_hashtags, new_reviews,
                      page_title, date_text, hashtags_line, show_hashtags,
                      grouped_hashtags, ordered_tags, show_empty_cells):
    template = env.get_template('all_photos.html')
    return template.render(
        title=page_title,
        nav_buttons=make_nav_buttons(all_active=True, list_active=False),
        all_to_gen=all_to_gen,
        target_hashtags=target_hashtags,
        new_reviews=new_reviews,
        page_title=page_title,
        date_text=date_text,
        hashtags_line=hashtags_line,
        show_hashtags=show_hashtags,
        grouped_hashtags=grouped_hashtags,
        ordered_tags=ordered_tags,
        show_empty_cells=show_empty_cells,
    )


def render_user(user, target_hashtags, new_reviews, grouped_hashtags, ordered_tags_user):
    template = env.get_template('user.html')
    return template.render(
        title=f"{user['list_number']}. {user['name']}",
        nav_buttons=make_nav_buttons(all_active=False, list_active=False),
        user=user,
        target_hashtags=target_hashtags,
        new_reviews=new_reviews,
        grouped_hashtags=grouped_hashtags,
        ordered_tags_user=ordered_tags_user,
    )