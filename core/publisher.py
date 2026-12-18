import os
import asyncio
import subprocess
import threading
import queue
from pathlib import Path
from datetime import datetime

BAT_PATH = Path(__file__).parent.parent / "publish_site.bat"


async def publish_site_async(log_func=print):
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
        env["GIT_TERMINAL_PROMPT"] = "0"

        try:
            proc = subprocess.Popen(
                ["cmd", "/c", str(BAT_PATH)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                cwd=str(BAT_PATH.parent),
                env=env,
            )
        except Exception as e:
            log_queue.put(("line", f"❌ Не удалось запустить .bat: {e}"))
            state["done"] = True
            return

        stdout_stream = proc.stdout
        if stdout_stream is None:
            log_queue.put(("line", "❌ Не удалось открыть поток вывода .bat"))
            state["done"] = True
            return

        # Читаем бинарный поток и режем по \r и \n, иначе прогресс-строки склеиваются
        buf = b""
        try:
            while True:
                chunk = stdout_stream.read(1024)
                if not chunk:
                    break
                buf += chunk
                parts = buf.replace(b"\r\n", b"\n").replace(b"\r", b"\n").split(b"\n")
                buf = parts[-1]
                for part in parts[:-1]:
                    text = part.decode("utf-8", errors="replace").rstrip()
                    if text:
                        log_queue.put(("line", text))
            if buf:
                text = buf.decode("utf-8", errors="replace").rstrip()
                if text:
                    log_queue.put(("line", text))
        except Exception as e:
            log_queue.put(("line", f"⚠ Ошибка чтения вывода: {e}"))

        try:
            code = proc.wait()
        except Exception:
            code = -1

        state["code"] = code
        state["done"] = True

    threading.Thread(target=run_bat, daemon=True).start()

    while not state["done"]:
        try:
            while True:
                _, line = log_queue.get_nowait()
                log_func(line)
        except queue.Empty:
            pass
        await asyncio.sleep(0.15)

    while not log_queue.empty():
        try:
            _, line = log_queue.get_nowait()
            log_func(line)
        except queue.Empty:
            break

    if state["code"] == 0:
        log_func("✅ Публикация завершена (exit code 0)")
        return True
    else:
        log_func(f"❌ Публикация завершилась с кодом {state['code']}")
        return False