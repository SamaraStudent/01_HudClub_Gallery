import json
from config import SITE_TEXTS_JSON

DEFAULTS = {
    "title_list": "Участники",
    "title_all": "Общая выставка",
    "show_hashtags": True,
}


def load_site_texts() -> dict:
    data = dict(DEFAULTS)
    if SITE_TEXTS_JSON.exists() and SITE_TEXTS_JSON.stat().st_size > 0:
        try:
            loaded = json.loads(SITE_TEXTS_JSON.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data.update(loaded)
        except Exception:
            pass
    return data


def save_site_texts(data: dict) -> None:
    SITE_TEXTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    merged = dict(DEFAULTS)
    if isinstance(data, dict):
        merged.update(data)
    SITE_TEXTS_JSON.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )