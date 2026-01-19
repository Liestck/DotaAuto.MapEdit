from PIL import Image, ImageTk, ImageGrab, ImageDraw
import tkinter as tk
from tkinter import ttk
import json, os
from datetime import datetime

from core import DotaAuto
from utils.MapEdit.points.config import CATEGORY_POINTS, OBLIGATORY_POINTS


MAP_LOCATION = (1362, 892, 1592, 662)
MAP_IMAGE = os.path.join(os.path.dirname(__file__), "map_overlay.png")

# =========================
# MapEdit App
# =========================
class MapEditApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("DotaAuto. Редактирование точек")
        self.root.configure(bg="#222222")
        self.root.resizable(False, False)

        # ===== Иконка =====
        icon_path = os.path.join(os.path.dirname(__file__), "icon.png")
        if os.path.exists(icon_path):
            icon_img = tk.PhotoImage(file=icon_path)
            self.root.iconphoto(True, icon_img)

        # Горячие клавиши Undo | Redo
        self.root.bind_all("<Control-z>", self._undo)
        self.root.bind_all("<Control-y>", self._redo)
        self.root.bind_all("<Control-Z>", self._undo)
        self.root.bind_all("<Control-Y>", self._redo)

        # Загружаем точки
        self.points_file = os.path.join(os.path.dirname(__file__), "map_points.json")
        self.points = self._load_points()
        self.obligatory_points = OBLIGATORY_POINTS

        # Переменные для drag & drop
        self.dragging_point = None
        self.was_dragging = False

        # История действий для Undo/Redo
        self.history = []
        self.history_index = -1
        self._save_history()  # сохраняем начальное состояние

        # Основной фрейм
        self.main_frame = tk.Frame(self.root, bg="#222222")
        self.main_frame.pack(fill="both", expand=True)

        # Загружаем карту
        self._load_map()

        # Интерфейс справа
        self._build_ui()

        self.root.mainloop()

    # =========================
    # Загрузка карты
    # =========================
    def _load_map(self):
        if not os.path.exists(MAP_IMAGE):
            raise FileNotFoundError(f"{MAP_IMAGE} не найден")

        self.map_image = Image.open(MAP_IMAGE)
        map_w, map_h = self.map_image.size
        canvas_w = int(map_w * 1.5)
        canvas_h = int(map_h * 1.5)

        self.tk_map_image = ImageTk.PhotoImage(
            self.map_image.resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)
        )

        self.map_canvas = tk.Canvas(
            self.main_frame,
            width=canvas_w,
            height=canvas_h,
            bg="#333333",
            highlightthickness=0
        )
        self.map_canvas.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.map_canvas.create_image(0, 0, anchor="nw", image=self.tk_map_image)

        self.map_canvas.bind("<ButtonPress-1>", self._start_drag)
        self.map_canvas.bind("<B1-Motion>", self._drag_point)
        self.map_canvas.bind("<ButtonRelease-1>", self._on_map_release)

        self.main_frame.columnconfigure(0, weight=4)
        self.main_frame.columnconfigure(1, weight=6)
        self.main_frame.rowconfigure(0, weight=1)

        map_left, map_top, map_right, map_bottom = MAP_LOCATION
        self.map_scale_x = canvas_w / (map_right - map_left)
        self.map_scale_y = canvas_h / (map_bottom - map_top)

        self._draw_points_on_map()

    # =========================
    # Построение интерфейса справа
    # =========================
    def _build_ui(self):
        self.ui_frame = tk.Frame(self.main_frame, bg="#2b2b2b")
        self.ui_frame.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)

        # Вкладки
        self.tab_frame = tk.Frame(self.ui_frame, bg="#2b2b2b")
        self.tab_frame.pack(fill="x")
        self.tabs = {}
        for name in ["Точки", "Маршруты"]:
            btn = tk.Button(
                self.tab_frame, text=name, relief="flat",
                bg="#2b2b2b", fg="white", activebackground="#444444",
                command=lambda n=name: self._switch_tab(n)
            )
            btn.pack(side="left", padx=2, pady=2, ipadx=5, ipady=2)
            self.tabs[name] = btn

        # Контейнер для контента вкладок
        self.tab_content = tk.Frame(self.ui_frame, bg="#2b2b2b")
        self.tab_content.pack(fill="both", expand=True)

        self._switch_tab("Точки")

    # =========================
    # Переключение вкладок
    # =========================
    def _switch_tab(self, name):
    # Очищаем содержимое вкладок
        for widget in self.tab_content.winfo_children():
            widget.destroy()

        # Подсветка активной вкладки
        for t_name, btn in self.tabs.items():
            btn.config(bg="#444444" if t_name == name else "#2b2b2b")

        # Изменяем заголовок в зависимости от вкладки
        if name == "Точки":
            self.root.title("DotaAuto. Редактирование точек")
            self._build_lists()
        elif name == "Маршруты":
            self.root.title("DotaAuto. Редактирование маршрутов")

    # =========================
    # Списки точек
    # =========================
    def _build_lists(self):
        lists_frame = tk.Frame(self.tab_content, bg="#2b2b2b")
        lists_frame.pack(fill="both", expand=True)

        # Список выставленных точек
        left_frame = tk.Frame(lists_frame, bg="#2b2b2b")
        left_frame.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        tk.Label(left_frame, text="Добавленные точки", bg="#2b2b2b", fg="white").pack()
        self.listbox_points = tk.Listbox(left_frame, bg="#333333", fg="white")
        self.listbox_points.pack(fill="both", expand=True)
        self.listbox_points.bind("<Double-Button-1>", self._on_edit_point_from_list)
        btn_frame = tk.Frame(left_frame, bg="#2b2b2b")
        btn_frame.pack(fill="x", pady=6)

        tk.Button(btn_frame, text="↺", bg="#444444", fg="white",
                command=self._undo).pack(side="left", padx=5)
        tk.Button(btn_frame, text="↻", bg="#444444", fg="white",
                command=self._redo).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Дебаг", command=self._debug, bg="#555555", fg="white").pack(side="left", padx=2)

        # Список обязательных точек
        right_frame = tk.Frame(lists_frame, bg="#2b2b2b")
        right_frame.pack(side="left", fill="both", expand=True, padx=5, pady=5)
        tk.Label(right_frame, text="Обязательные точки", bg="#2b2b2b", fg="white").pack()
        self.obligatory_listbox = tk.Listbox(right_frame, bg="#333333", fg="white")
        self.obligatory_listbox.pack(fill="both", expand=True)
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(right_frame, variable=self.progress_var, maximum=100)
        self.progress_bar.pack(fill="x", pady=5)

        self._update_listboxes()

    # =========================
    # Обновление списков
    # =========================
    def _update_listboxes(self):
        self.listbox_points.delete(0, tk.END)
        self.obligatory_listbox.delete(0, tk.END)

        # =========================
        # Добавленные точки
        # =========================
        for name, data in self.points.items():
            self.listbox_points.insert(tk.END, name)
            idx = self.listbox_points.get(0, tk.END).index(name)

            cat_id = data.get("category")
            cat_data = CATEGORY_POINTS.get(cat_id)
            if cat_data:
                self.listbox_points.itemconfig(idx, fg=cat_data["color"])

        # =========================
        # Обязательные точки
        # =========================
        for name, data in self.obligatory_points.items():
            self.obligatory_listbox.insert(tk.END, name)
            idx = self.obligatory_listbox.get(0, tk.END).index(name)

            # если точка выставлена — приглушённый цвет
            if name in self.points:
                self.obligatory_listbox.itemconfig(idx, fg="#555555")
            else:
                cat_id = data.get("category")
                cat_data = CATEGORY_POINTS.get(cat_id)
                if cat_data:
                    self.obligatory_listbox.itemconfig(idx, fg=cat_data["color"])

        total = len(self.obligatory_points)
        filled = sum(1 for n in self.obligatory_points if n in self.points)
        self.progress_var.set(filled / total * 100)

    # =========================
    # Drag & Drop для точек
    # =========================
    def _start_drag(self, event):
        self.was_dragging = False
        self.dragging_point = None

        items = self.map_canvas.find_overlapping(
            event.x-5, event.y-5, event.x+5, event.y+5
        )

        map_top, map_bottom = MAP_LOCATION[1], MAP_LOCATION[3]

        for item in items:
            if "point" in self.map_canvas.gettags(item):
                for name, data in self.points.items():
                    px = int((data["point"]["x"] - MAP_LOCATION[0]) * self.map_scale_x)
                    py = int((map_bottom - data["point"]["y"]) * self.map_scale_y)
                    if abs(px - event.x) <= 6 and abs(py - event.y) <= 6:
                        self.dragging_point = name
                        return

    def _drag_point(self, event):
        if not self.dragging_point:
            return

        self.was_dragging = True
        map_top, map_bottom = MAP_LOCATION[1], MAP_LOCATION[3]

        # Пересчет координат canvas -> координаты карты
        new_x = int(event.x / self.map_scale_x + MAP_LOCATION[0])
        new_y = int(map_bottom - event.y / self.map_scale_y)  # инвертируем Y обратно в координаты карты

        self.points[self.dragging_point]["point"]["x"] = new_x
        self.points[self.dragging_point]["point"]["y"] = new_y

        self._save_history()
        self._draw_points_on_map()

    def _stop_drag(self, event):
        if self.dragging_point:
            self._save_points()
            self._update_listboxes()

        self.dragging_point = None

    # =========================
    # Клик по карте
    # =========================
    def _on_map_release(self, event):
        if self.was_dragging:
            self.was_dragging = False
            self.dragging_point = None
            self._save_points()
            return

        items = self.map_canvas.find_overlapping(
            event.x-5, event.y-5, event.x+5, event.y+5
        )
        if any("point" in self.map_canvas.gettags(i) for i in items):
            return

        map_top, map_bottom = MAP_LOCATION[1], MAP_LOCATION[3]
        x = int(event.x / self.map_scale_x + MAP_LOCATION[0])
        y = int(map_bottom - event.y / self.map_scale_y)  # инвертируем Y при создании новой точки

        self._open_point_window(x, y, mode="create")

    # =========================
    # Окно создания/редактирования точки
    # =========================
    def _open_point_window(self, x, y, mode="create", point_name=None):
        window = tk.Toplevel(self.root)
        window.configure(bg="#2b2b2b")
        window.overrideredirect(False)
        window.attributes("-topmost", True)
        window.title("Создание точки" if mode=="create" else "Редактирование точки")

        # Позиция окна рядом с курсором
        screen_x = self.root.winfo_pointerx() + 20
        screen_y = self.root.winfo_pointery() + 20
        window.geometry(f"+{screen_x}+{screen_y}")
        padding = 10

        # =====================
        # Имя точки с автоподсказкой
        # =====================
        name_frame = tk.Frame(window, bg="#2b2b2b")
        name_frame.pack(fill="x", padx=padding, pady=(padding,0))
        tk.Label(name_frame, text="Имя точки", bg="#2b2b2b", fg="white").pack(side="top", anchor="nw")

        # Список ещё не выставленных обязательных точек
        self.available_points = [name for name in self.obligatory_points if name not in self.points]

        name_entry_var = tk.StringVar()
        name_entry = tk.Entry(name_frame, textvariable=name_entry_var)
        name_entry.pack(side="left", fill="x", expand=True, padx=5)

        # Если редактирование точки, вставляем текущее имя
        if point_name:
            name_entry_var.set(point_name)

        # Функция фильтрации автоподсказок при вводе
        def update_suggestions(event):
            typed = name_entry_var.get()
            filtered = [p for p in self.available_points if p.startswith(typed)]
            # создаём или обновляем список подсказок
            if hasattr(self, "_suggestion_listbox") and self._suggestion_listbox.winfo_exists():
                self._suggestion_listbox.destroy()
            if filtered:
                self._suggestion_listbox = tk.Listbox(name_frame, height=min(5, len(filtered)))
                for f in filtered:
                    self._suggestion_listbox.insert(tk.END, f)
                self._suggestion_listbox.pack(side="bottom", fill="x", padx=5)
                # клик по элементу списка
                self._suggestion_listbox.bind("<ButtonRelease-1>", lambda e: select_suggestion())
        
        def select_suggestion():
            if hasattr(self, "_suggestion_listbox") and self._suggestion_listbox.winfo_exists():
                selection = self._suggestion_listbox.curselection()
                if selection:
                    selected_name = self._suggestion_listbox.get(selection[0])
                    name_entry_var.set(selected_name)

                    # --- новый код: подтягиваем категорию ---
                    if selected_name in self.obligatory_points:
                        cat_id = self.obligatory_points[selected_name]["category"]
                        if cat_id in CATEGORY_POINTS:
                            category_var.set(CATEGORY_POINTS[cat_id]["category"])

                self._suggestion_listbox.destroy()


        name_entry.bind("<KeyRelease>", update_suggestions)

        # =====================
        # Категория
        # =====================
        category_frame = tk.Frame(window, bg="#2b2b2b")
        category_frame.pack(fill="x", padx=padding, pady=(padding,0))
        tk.Label(category_frame, text="Категория", bg="#2b2b2b", fg="white").pack(side="top", anchor="nw")
        category_var = tk.StringVar(value="Строение")
        category_menu = ttk.Combobox(category_frame, textvariable=category_var, values=[v["category"] for v in CATEGORY_POINTS.values()])
        category_menu.pack(side="left", fill="x", expand=True, padx=5)

        if point_name and point_name in self.points:
            category_id = self.points[point_name]["category"]
            category_var.set(CATEGORY_POINTS[category_id]["category"])


        # =====================
        # Координаты
        # =====================
        coord_frame = tk.Frame(window, bg="#2b2b2b")
        coord_frame.pack(fill="x", expand=True, padx=padding, pady=(padding,0))
        tk.Label(coord_frame, text="Координаты", bg="#2b2b2b", fg="white").pack(side="top", anchor="nw")
        tk.Label(coord_frame, text="X:", bg="#2b2b2b", fg="white").pack(side="left")
        x_entry = tk.Entry(coord_frame)
        x_entry.pack(side="left", padx=(5,10))
        tk.Label(coord_frame, text="Y:", bg="#2b2b2b", fg="white").pack(side="left")
        y_entry = tk.Entry(coord_frame)
        y_entry.pack(side="left", padx=5)

        if mode == "create":
            x_entry.insert(0, str(x))
            y_entry.insert(0, str(y))
        elif mode == "edit" and point_name in self.points:
            point = self.points[point_name]["point"]
            x_entry.insert(0, str(point["x"]))
            y_entry.insert(0, str(point["y"]))

        # =====================
        # Кнопки
        # =====================
        btn_frame = tk.Frame(window, bg="#2b2b2b")
        btn_frame.pack(fill="x", padx=padding, pady=(padding+10, padding))

        if mode == "create":
            tk.Button(btn_frame, text="Создать", bg="#4a7a8c", fg="white",
                    command=lambda: self._create_point(window, name_entry.get(),
                                                        int(x_entry.get()), int(y_entry.get()),
                                                        category_var.get())).pack(side="left", padx=5)
        else:
            tk.Button(btn_frame, text="Изменить", bg="#4a7a8c", fg="white",
                    command=lambda: self._edit_point(window, point_name, name_entry.get(),
                                                    int(x_entry.get()), int(y_entry.get()),
                                                    category_var.get())).pack(side="left", padx=5)
            tk.Button(btn_frame, text="Удалить", bg="#aa4444", fg="white",
                    command=lambda: self._delete_point(window, point_name)).pack(side="left", padx=5)

        tk.Button(btn_frame, text="Отмена", command=window.destroy).pack(side="left", padx=5)

    # =========================
    # Создание точки
    # =========================
    def _create_point(self, window, name, x, y, category):
        category_id = next(
            cid for cid, data in CATEGORY_POINTS.items()
            if data["category"] == category
        )

        category_id = next((i for i, v in CATEGORY_POINTS.items() if v["category"] == category), None)
        if category_id is None:
            tk.messagebox.showerror("Ошибка", f"Категория '{category}' не найдена!")
            return

        self.points[name] = {"point": {"x": x, "y": y}, "category": category_id}
        self._save_history()
        self._draw_points_on_map()
        self._update_listboxes()
        self._save_points()
        window.destroy()

    # =========================
    # Редактирование точки
    # =========================
    def _edit_point(self, window, old_name, new_name, x, y, category):
        # Если имя изменилось, удаляем старую запись только если она существует
        if old_name != new_name and old_name in self.points:
            self.points.pop(old_name)

        # Получаем ID категории по названию
        category_id = next((i for i, v in CATEGORY_POINTS.items() if v["category"] == category), None)
        if category_id is None:
            tk.messagebox.showerror("Ошибка", f"Категория '{category}' не найдена!")
            return

        # Сохраняем новую/обновлённую точку
        self.points[new_name] = {"point": {"x": x, "y": y}, "category": category_id}

        # Сохраняем состояние истории для Undo/Redo
        self._save_history()

        # Обновляем карту и списки
        self._draw_points_on_map()
        self._update_listboxes()
        self._save_points()

        window.destroy()


    # =========================
    # Удаление точки
    # =========================
    def _delete_point(self, window, point_name):
        if point_name in self.points:
            self.points.pop(point_name)
            self._save_history()
            self._draw_points_on_map()
            self._update_listboxes()
            self._save_points()
        window.destroy()

    # =========================
    # Редактирование точки из списка
    # =========================
    def _on_edit_point_from_list(self, event):
        selection = self.listbox_points.curselection()
        if selection:
            name = self.listbox_points.get(selection[0])
            point = self.points[name]["point"]
            self._open_point_window(point["x"], point["y"], mode="edit", point_name=name)

    # =========================
    # Отрисовка точек на карте
    # =========================
    def _draw_points_on_map(self):
        self.map_canvas.delete("point")
        map_top, map_bottom = MAP_LOCATION[1], MAP_LOCATION[3]

        for name, data in self.points.items():
            # Пересчет координат в canvas
            px = int((data["point"]["x"] - MAP_LOCATION[0]) * self.map_scale_x)
            py = int((map_bottom - data["point"]["y"]) * self.map_scale_y)  # инвертируем Y для отображения

            color = CATEGORY_POINTS[data["category"]]["color"] if isinstance(data["category"], int) else "#FFFFFF"

            # Круг точки
            oval = self.map_canvas.create_oval(
                px-5, py-5, px+5, py+5,
                fill=color, outline="black", width=2,
                tags=("point",)
            )

            # Текст чуть выше точки
            text_font = ("Arial", 8)
            text_y = py - 12

            offsets = [(-1,-1), (-1,1), (1,-1), (1,1)]
            for ox, oy in offsets:
                self.map_canvas.create_text(px+ox, text_y+oy, text=name, fill="black", font=text_font, tags=("point",))

            self.map_canvas.create_text(px, text_y, text=name, fill="white", font=text_font, tags=("point",))

            # Двойной клик для редактирования
            for item in (oval,):
                self.map_canvas.tag_bind(item, "<Double-Button-1>", lambda e, n=name: self._open_point_window(
                    data["point"]["x"], data["point"]["y"], mode="edit", point_name=n))

    # =========================
    # Загрузка точек
    # =========================
    def _load_points(self):
        if os.path.exists(self.points_file):
            with open(self.points_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
                else:
                    print("map_points.json имеет неверный формат, создаётся пустой словарь.")
                    return {}
        return {}

    # =========================
    # Сохранение точек
    # =========================
    def _save_points(self):
        with open(self.points_file, "w", encoding="utf-8") as f:
            json.dump(self.points, f, indent=2, ensure_ascii=False)

    # =========================
    # UNDO | REDO
    # =========================
    # Сохраняем текущее состояние точек в историю
    def _save_history(self):
        # Обрезаем историю, если делали Undo и потом новое действие
        self.history = self.history[:self.history_index+1]
        self.history.append(json.loads(json.dumps(self.points)))
        self.history_index += 1

    # Undo — откат на предыдущую позицию
    def _undo(self, event=None):
        if self.history_index > 0:
            self.history_index -= 1
            self.points = json.loads(json.dumps(self.history[self.history_index]))
            self._draw_points_on_map()
            self._update_listboxes()
            self._save_points()

    # Redo — возвращение вперед
    def _redo(self, event=None):
        if self.history_index < len(self.history)-1:
            self.history_index += 1
            self.points = json.loads(json.dumps(self.history[self.history_index]))
            self._draw_points_on_map()
            self._update_listboxes()
            self._save_points()

    # =========================
    # DEBUG
    # =========================
    def _debug(self):
        # Папка для сохранения
        debug_dir = os.path.join(os.path.dirname(__file__), "points", "debug")
        os.makedirs(debug_dir, exist_ok=True)

        # Получаем окно Dota 2
        win = DotaAuto.window._get_dota_window()
        DotaAuto.window.bring_to_top(win._hWnd)
        DotaAuto.window.focus()

        # Скриншот всего окна
        bbox = (win.left, win.top, win.right, win.bottom)
        screenshot = ImageGrab.grab(bbox=bbox)

        draw = ImageDraw.Draw(screenshot)

        # =========================
        # Рисуем рамку по MAP_LOCATION
        # =========================
        # Убедимся, что left < right, top < bottom
        left = min(MAP_LOCATION[0], MAP_LOCATION[2])
        right = max(MAP_LOCATION[0], MAP_LOCATION[2])
        top = min(MAP_LOCATION[1], MAP_LOCATION[3])
        bottom = max(MAP_LOCATION[1], MAP_LOCATION[3])

        # Смещаем относительно окна
        frame_left = left
        frame_top = top
        frame_right = right
        frame_bottom = bottom

        # Толщина рамки 3 пикселя
        for offset in range(3):
            draw.rectangle(
                [frame_left - offset, frame_top - offset, frame_right + offset, frame_bottom + offset],
                outline="red"
            )

        # =========================
        # Рисуем точки из map_points.json
        # =========================
        points_file = os.path.join(os.path.dirname(__file__), "map_points.json")
        if os.path.exists(points_file):
            with open(points_file, "r", encoding="utf-8") as f:
                points = json.load(f)
        else:
            points = {}

        for name, data in points.items():
            px = data["point"]["x"]
            py = data["point"]["y"]

            # Цвет категории
            cat_id = data.get("category")
            color = CATEGORY_POINTS.get(cat_id, {}).get("color", "#FFFFFF")

            # Круг точки
            r = 5
            draw.ellipse([px-r, py-r, px+r, py+r], fill=color, outline="black", width=2)

            # Текст над точкой
            text_y = py - 12
            text_font = ("Arial", 8)
            # Обводка текста (чёрная)
            offsets = [(-1,-1), (-1,1), (1,-1), (1,1)]
            for ox, oy in offsets:
                draw.text((px+ox, text_y+oy), name, fill="black")
            # Белый текст сверху
            draw.text((px, text_y), name, fill="white")

        # =========================
        # Сохраняем с именем debug_мм.дд.гг_час.минута.png
        # =========================
        timestamp = datetime.now().strftime("%m.%d.%y_%H.%M")
        filename = f"debug_{timestamp}.png"
        path = os.path.join(debug_dir, filename)
        screenshot.save(path)
        screenshot.show()


# =========================
# MAIN
# =========================
def main():
    MapEditApp()


if __name__ == "__main__":
    main()
