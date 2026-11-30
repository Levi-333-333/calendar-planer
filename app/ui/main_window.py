import tkinter as tk
from tkinter import ttk
from tkinter import messagebox
from tkinter import filedialog
from tkcalendar import Calendar
from pathlib import Path
import datetime
from app import config
from app.core import Storage, Reminder
from .dialogs import EventDialog


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Планировщик задач")
        self.geometry("800x600")

        self.current_year = datetime.date.today().year
        self.current_month = datetime.date.today().month
        self.calendar = None
        self.events_list = Storage.load_events()
        self.selected_date = None
        self.reminder = Reminder(self.events_list, self.on_remind)
        self.entry_var = tk.StringVar()

        self.context_menu = self.init_context_menu()
        self.create_events_list()
        self.draw_window()
        self.reminder.start()
        self.entry_var.trace_add('write', self.on_entry_changed)
        self.create_menu()

    def draw_window(self):
        if self.calendar is not None:
            self.calendar.destroy()
            
        self.calendar = Calendar(
            self, 
            selectmode="day", 
            year=self.current_year, 
            month=self.current_month, 
            firstweekday="monday", 
            locale="ru_RU",
            date_pattern="yyyy:mm:dd"
        )
        
        self.calendar._l_month.pack_forget()
        self.calendar._r_month.pack_forget()
        self.calendar._l_year.pack_forget()
        self.calendar._r_year.pack_forget()

        self.calendar.bind("<<CalendarSelected>>", self.update_events_list)

        # --- Привязка к каждому дню через _calendar ---
        print(f"DEBUG: _calendar содержит {len(self.calendar._calendar)} строк")
        bound_count = 0
        for week in self.calendar._calendar:
            for day_label in week:
                day_label.bind("<Button-3>", self.draw_context_menu)
                bound_count += 1
        print(f"DEBUG: Привязано событий к {bound_count} ярлыкам")
        # -----------------------------------------------

        self.colloring_events()

        prev_month_button = tk.Button(self, text="<", command=self.prev_month)
        next_month_button = tk.Button(self, text=">", command=self.next_month)

        self.search_bar = ttk.Entry(self, textvariable=self.entry_var)

        self.update_events_list()

        prev_month_button.grid(row=0, column=1, padx=5, pady=5)
        self.calendar.grid(row=0, column=2, rowspan=5, columnspan=5, padx=5, pady=5)
        next_month_button.grid(row=0, column=8, padx=5, pady=5)
        self.search_bar.grid(row=0, column=9, columnspan=5, padx=5, pady=5, sticky="nsew")

    def init_context_menu(self) -> tk.Menu:
        context_menu = tk.Menu(self, tearoff=0)
        context_menu.add_command(label="➕ Добавить событие", command=self.add_event)
        context_menu.add_command(label="✏️ Редактировать", command=self.edit_event)
        context_menu.add_command(label="❌ Удалить", command=self.delete_event)
        return context_menu

    def draw_context_menu(self, event):
        widget = event.widget
        print(f"\n=== DEBUG: ПКМ по виджету: {widget} ===")
        
        # Проверяем, что клик пришелся именно по дню (по числу)
        try:
            text = widget.cget("text")
            print(f"DEBUG: Текст виджета: '{text}'")
            if not text.isdigit():
                print("DEBUG: Это не число (шапка), выходим")
                return
        except Exception as e:
            print(f"DEBUG: Ошибка получения текста: {e}")
            return

        # Симулируем левый клик, чтобы tkcalendar обновил выбор
        try:
            widget.event_generate("<ButtonPress-1>")
            widget.event_generate("<ButtonRelease-1>")
            self.update_idletasks()  # Ждем, пока tkcalendar обновит состояние
            print("DEBUG: Симуляция левого клика выполнена")
        except Exception as e:
            print(f"DEBUG: Ошибка симуляции клика: {e}")

        # get_date() должен вернуть дату нажатого дня
        selected_date = self.calendar.get_date()
        print(f"DEBUG: get_date() вернул: {selected_date}")
        self.selected_date = selected_date

        # Проверяем наличие событий
        try:
            has_events = any(e["date"] == selected_date for e in self.events_list)
        except (TypeError, KeyError):
            has_events = any(e.date == selected_date for e in self.events_list)
        print(f"DEBUG: Событий на эту дату: {has_events}")

        if has_events:
            self.context_menu.entryconfig("✏️ Редактировать", state="normal")
            self.context_menu.entryconfig("❌ Удалить", state="normal")
        else:
            self.context_menu.entryconfig("✏️ Редактировать", state="disabled")
            self.context_menu.entryconfig("❌ Удалить", state="disabled")

        try:
            self.context_menu.tk_popup(event.x_root, event.y_root)
            print("DEBUG: Меню вызвано!")
        finally:
            self.context_menu.grab_release()

    def create_events_list(self):
        columns = ("time", "title", "priority")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse")

        self.tree.heading("time", text="Время")
        self.tree.heading("title", text="Название")
        self.tree.heading("priority", text="Приоритет")

        self.tree.column("time", width=60, anchor=tk.CENTER)
        self.tree.column("title", width=250, anchor=tk.W)
        self.tree.column("priority", width=90, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)

        self.tree.grid(row=1, column=9, rowspan=4, columnspan=5, padx=5, pady=5)
        scrollbar.grid(row=1, column=15, rowspan=4, pady=5)

    def clear_tree(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        print("DEBUG: Удалены элементы в дереве")

    def update_events_list(self, event=None):
        print("DEBUG: Вызвана функция update_events_list")

        self.clear_tree()

        self.selected_date = self.calendar.get_date()

        events_on_day = [e for e in self.events_list if e["date"] == self.selected_date and self.entry_var.get().lower() in e["title"].lower()]
        print("DEBUG: Составлен список событий. Длинна:", len(events_on_day))

        for e in events_on_day:
            self.tree.insert("", tk.END, values=(e["time"], e["title"], e["priority"]))
        print("DEBUG: Дерево заполнено")

    def create_menu(self):
        main_menu = tk.Menu(self)
        self.config(menu=main_menu)

        file_menu = tk.Menu(main_menu, tearoff=0)
        main_menu.add_cascade(label="Файл", menu=file_menu)

        export_menu = tk.Menu(file_menu)
        file_menu.add_cascade(label="Экспортировать как ...", menu=export_menu)

        export_menu.add_command(label=".txt", command=lambda: self.export(Storage.export_to_txt))

    def export(self, export_func):
        file_path = filedialog.askdirectory(title="Выберите папку для сохранения", initialdir=(Path(__file__).resolve().parents[2] / "data"))
        if not file_path:
            return
        export_func(f"{self.current_year}:{self.current_month:02d}", file_path)

    def colloring_events(self):
        def colloring(arr: set, tag_name: str):
            try:
                for date_str in arr:
                    date_obj = datetime.datetime.strptime(date_str, "%Y:%m:%d").date()
                    self.calendar.calevent_create(date_obj, "", tags=tag_name)
            except ValueError:
                print("DEBUG: Не удалось распарсить дату:", date_str)

        print("DEBUG: Вызвана colloring_events")
        self.calendar.tag_config("low_event", background=config.GREEN, foreground="#000000")
        self.calendar.tag_config("medium_event", background=config.YELLOW, foreground="#000000")
        self.calendar.tag_config("high_event", background=config.RED, foreground="#000000")

        low_events_days = set(e["date"] for e in self.events_list if e["priority"] == "Low")
        medium_events_days = set(e["date"] for e in self.events_list if e["priority"] == "Medium")
        high_events_days = set(e["date"] for e in self.events_list if e["priority"] == "High")

        colloring(low_events_days, "low_event")
        colloring(medium_events_days, "medium_event")
        colloring(high_events_days, "high_event")

    def prev_month(self):
        self.current_month -= 1
        if self.current_month < 1:
            self.current_month = 12
            self.current_year -= 1
        self.draw_window()

    def next_month(self):
        self.current_month += 1
        if self.current_month > 12:
            self.current_month = 1
            self.current_year += 1
        self.draw_window()

    def on_remind(self, event: dict, old_data: dict):
        self.after(0, lambda: self.handle_remind(event, old_data))

    def handle_remind(self, event: dict, old_data: dict):
        self.on_event_save(event, old_data)
        messagebox.showinfo(f"Напоминание уровня {event["priority"]}", f"Не забудьте про событие {event["title"]} в {event["time"]}!")

    def on_entry_changed(self, *args):
        print("DEBUG: Принял изменения из Entry")
        self.update_events_list()

    def on_event_save(self, new_data, old_data):
        if old_data is None:
            self.events_list.append(new_data)
        else:
            index = self.events_list.index(old_data)
            self.events_list[index] = new_data

        Storage.save_events(self.events_list)
        self.reminder.sync_events(self.events_list)
        self.draw_window()

    def add_event(self):
        print(f"Добавление события на {self.selected_date}")
        EventDialog(self, self.on_event_save, "Создание события", self.selected_date)

    def edit_event(self):
        print(f"Редактирование события на {self.selected_date}")

        events_on_day = [e for e in self.events_list if e["date"] == self.selected_date]
        if not events_on_day:
            return

        event_to_edit = events_on_day[0]
        EventDialog(self, self.on_event_save, "Редактирование события", self.selected_date, event_data=event_to_edit)

    def delete_event(self):
        print(f"Удаление события на {self.selected_date}")

        events_on_day = [e for e in self.events_list if e["date"] == self.selected_date]
        if not events_on_day:
            return

        self.events_list.remove(events_on_day[0])
        Storage.save_events(self.events_list)
        self.reminder.sync_events(self.events_list)

        self.update_events_list()
