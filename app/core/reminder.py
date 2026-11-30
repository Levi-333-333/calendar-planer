"""
from datetime import datetime
from typing import Any


class Reminder:
    def __init__(self, events_list):
        self.events_list = [e for e in events_list if e["is_reminded"] == False]
        self.next_check: dict[str, Any] = {}

        self._find_next_check()

    def _shorter_time(self,
                      first: dict,
                      second: dict) -> bool:
        return datetime.strptime(first["time"], "%H:%M").time() < datetime.strptime(second["time"], "%H:%M").time()

    def _find_next_check(self):
        self.next_check = {}
        for event in self.events_list:
            if self.next_check == {}:
                self.next_check = event
                continue
            if self._shorter_time(event, self.next_check):
                self.next_check = event

    def remind(self) -> bool:
        return datetime.now().time() >= datetime.strptime(self.next_check["time"], "%H:%M").time()
"""

from datetime import datetime
import threading
from typing import Any, Callable, Optional


class Reminder:
    DATETIME_FORMAT = "%Y:%m:%d %H:%M"
    def __init__(
        self,
        events_list: list[dict[str, Any]],
        on_remind: Callable[[dict[str, Any], dict[str, Any]], None],
        interval: float = 1.0,
    ):
        self.events_list = [e for e in events_list if e["is_reminded"] ==  False]
        self.on_remind = on_remind
        self.interval = interval
        self.next_check: dict[str, Any] = {}

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._is_started = False  # Флаг, что таймер был запущен пользователем

        with self._lock:
            self._find_next_check()

    def _parse_datetime(self, event: dict) -> datetime:
        return datetime.strptime(f"{event['date']} {event['time']}", self.DATETIME_FORMAT)

    def _shorter_time(self, first: dict, second: dict) -> bool:
        t1 = datetime.strptime(first["time"], "%H:%M").time()
        t2 = datetime.strptime(second["time"], "%H:%M").time()
        return t1 < t2

    def _find_next_check(self):
        self.next_check = {}
        for event in self.events_list:
            if event["is_reminded"] == False:
                if not self.next_check or (self._parse_datetime(event) < self._parse_datetime(self.next_check)):
                    self.next_check = event

    def sync_events(self, events_list: list[dict[str, Any]]):
        with self._lock:
            self.events_list = [e for e in events_list if not e.get("is_reminded", False)]
            self._find_next_check()

        if self._is_started and (not self._thread or not self._thread.is_alive()):
            self._start_thread()

    def add_event(self, event: dict[str, Any]):
        if not event["is_reminded"] == False:
            return

        with self._lock:
            self.events_list.append(event)
            # Пересчитываем ближайшее событие (вдруг новое наступит раньше текущего)
            self._find_next_check()

        # Если класс уже был запущен, но поток завершился (список пустел) — запускаем снова
        if self._is_started and (not self._thread or not self._thread.is_alive()):
            self._start_thread()

    def remind(self) -> bool:
        with self._lock:
            if not self.next_check:
                return False
            target_dt = self._parse_datetime(self.next_check)
        return datetime.now() >= target_dt

    def start(self):
        self._is_started = True
        self._stop_event.clear()
        self._start_thread()

    def _start_thread(self):
        if self._thread and self._thread.is_alive():
            return
        with self._lock:
            if not self.next_check:
                return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        """Полностью останавливает фоновую проверку."""
        self._is_started = False
        self._stop_event.set()

    def _run(self):
        while not self._stop_event.is_set():
            with self._lock:
                if not self.next_check:
                    break

            if self.remind():
                with self._lock:
                    triggered_event = self.next_check
                    triggered_event["is_reminded"] = True
                    self._find_next_check()

                # Вызываем callback вне блокировки, чтобы не заморозить добавление новых событий
                self.on_remind(triggered_event, self.next_check)
            else:
                self._stop_event.wait(self.interval)
