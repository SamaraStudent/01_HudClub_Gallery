import os
import asyncio
import subprocess
import threading
import queue
from pathlib import Path
from datetime import datetime

# Путь к .bat в корне проекта
BAT_PATH = Path(__file__).parent.parent / "publish_site.bat"


async def publish_site_async(log_func=print):
    """
    Запускает publish_site.bat и стримит его вывод в log_func в реальном времени.
    Возвращает True, если .bat завершился с кодом 0.
    """
    if not BAT_PATH.exists():
        log_func(f"❌ Файл .bat не найден: {BAT_PATH}")
        return False

    log_func(f"🌐 Запуск публикации: {BAT_PATH.name}")
    log_func(f"   {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}")

    log_queue: queue.Queue = queue.Queue()
    state = {"done": False, "code": -1}

    def run_bat():
        env = os.environ.copy()
        env["PUBLISH_NO_PAUSE"] = "1"

        try:
            proc = subprocess.Popen(
                ["cmd", "/c", str(BAT_PATH)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                cwd=str(BAT_PATH.parent),
                env=env,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except Exception as e:
            log_queue.put(f"❌ Не удалось запустить .bat: {e}")
            state["done"] = True
            return

        try:
            if proc.stdout:
                for line in proc.stdout:
                    log_queue.put(line.rstrip())
        except Exception as e:
            log_queue.put(f"⚠ Ошибка чтения вывода: {e}")

        try:
            code = proc.wait()
        except Exception:
            code = -1

        state["code"] = code
        state["done"] = True

    threading.Thread(target=run_bat, daemon=True).start()

    # Ждём завершения, попутно дренируя очередь в лог
    while not state["done"]:
        try:
            while True:
                line = log_queue.get_nowait()
                if line:
                    log_func(line)
        except queue.Empty:
            pass
        await asyncio.sleep(0.25)

    # Дренаж остатка после завершения
    while not log_queue.empty():
        try:
            line = log_queue.get_nowait()
            if line:
                log_func(line)
        except queue.Empty:
            break

    if state["code"] == 0:
        log_func("✅ Публикация завершена (exit code 0)")
        return True
    else:
        log_func(f"❌ Публикация завершилась с кодом {state['code']}")
        return False