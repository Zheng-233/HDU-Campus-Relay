"""《杭电课间接力》图形界面。地图和任务列表共用同一套计时规则。"""

import tkinter as tk
from collections import Counter
from math import hypot
from pathlib import Path
from tkinter import messagebox, ttk

import game
import records
import strategy
from levels import CANTEEN, CLASSROOM, DORM_2, DORM_4, LEVELS, PARCEL_STATION, PRINT_SHOP

FONT = "Microsoft YaHei UI"
PAPER, WHITE, INK, MUTED = "#f3f6f0", "#ffffff", "#18342c", "#536b61"
PINE, GREEN, MINT, LINE = "#11493b", "#12634d", "#e1f2e8", "#d8e4dc"
ORANGE, CREAM, RED = "#ae500e", "#fff0d8", "#ad3127"

# 校方交通图北朝左，这里转成北朝上。两家店在公寓西侧，错开图标方便点选。
MAP_POINTS = {
    DORM_4: (.81, .245, "绍信公寓 4 号楼", "dorm4"),
    DORM_2: (.60, .515, "绍信公寓 2 号楼", "dorm2"),
    PARCEL_STATION: (.28, .345, "菜鸟驿站", "parcel"),
    PRINT_SHOP: (.25, .655, "图文店", "print"),
    CANTEEN: (.815, .765, "绍味堂", "canteen"),
    CLASSROOM: (.415, .887, "正心楼 · 目标教室", "classroom"),
}
COLORS = {"已完成": MUTED, "未解锁": ORANGE, "已截止": RED, "会迟到": RED, "可办理": GREEN}


def label(parent, text="", size=14, color=INK, bold=False, bg=None, **options):
    return tk.Label(parent, text=text, bg=bg or parent["bg"], fg=color, justify="left",
                    font=(FONT, -size, "bold" if bold else "normal"), **options)


def button(parent, text, command, primary=False, **options):
    return tk.Button(parent, text=text, command=command, font=(FONT, -14, "bold"), cursor="hand2",
                     relief="flat", bd=0, padx=12, pady=6, bg=GREEN if primary else MINT,
                     fg=WHITE if primary else GREEN, activebackground=PINE, activeforeground=WHITE,
                     disabledforeground=MUTED, **options)


def help_dialog():
    messagebox.showinfo("玩法说明", "点地图或任务表预览，连点可切换同一地点的任务。\n"
                        "选好后点「办理任务」，最后点「直接签到」。\n\n" + game.RULES)


class RelayWindow:
    def __init__(self, root):
        self.root = root
        root.title("杭电课间接力")
        root.geometry("1120x720")
        root.minsize(960, 640)
        self.art = {}
        for path in Path(__file__).with_name("assets").glob("*.png"):
            try:
                self.art[path.stem] = tk.PhotoImage(file=str(path))
            except tk.TclError:
                pass  # 单张插画损坏时，仍可点地图上的地名。
        if "campus" in self.art:
            self.art["small"] = self.art["campus"].subsample(2)
        style = ttk.Style()
        style.configure("Tasks.Treeview", font=(FONT, -13), rowheight=22, borderwidth=0)
        style.configure("Short.Tasks.Treeview", font=(FONT, -14), rowheight=36)
        style.map("Tasks.Treeview", background=[("selected", PINE)], foreground=[("selected", WHITE)])
        self.show_home()

    def page(self, title, subtitle, home=False):
        for child in self.root.winfo_children():
            child.destroy()
        bar = tk.Frame(self.root, bg=PINE, padx=20, pady=10)
        bar.pack(fill="x")
        label(bar, "HDU", 14, PINE, True, bg="#f6da86", padx=6, pady=4).pack(side="left")
        label(bar, "杭电课间接力", 19, WHITE, True).pack(side="left", padx=10)
        label(bar, "绍兴校区", 14, "#c8e4d7").pack(side="left")
        if not home:
            button(bar, "返回选关", self.show_home).pack(side="right", padx=(10, 0))
        button(bar, "玩法说明", help_dialog, True).pack(side="right")
        page = tk.Frame(self.root, bg=PAPER, padx=18, pady=14)
        page.pack(fill="both", expand=True)
        header = tk.Frame(page, bg=PAPER)
        header.pack(fill="x", pady=(0, 12))
        self.status = label(header, "", 17, GREEN, True)
        self.status.pack(side="right")
        if not home:
            number = label(header, self.level_id.zfill(2), 22, GREEN, True, bg=MINT, padx=11, pady=7)
            number.pack(side="left", padx=(0, 10))
        label(header, title, 22, INK, True).pack(anchor="w")
        label(header, subtitle, 14, MUTED, wraplength=670).pack(anchor="w")
        return page

    def show_home(self):
        page = self.page("选择关卡", "从绍信公寓出发。先点地图预览，再办理任务，别忘了留时间去正心楼签到。", home=True)
        try:
            saved = records.load_records()
            info = "个人纪录优先保留高分，同分时保留用时较短的一局。"
        except (OSError, records.RecordDataError) as error:
            saved, info = {}, f"个人纪录暂不可读取｜{error}"
        label(page, info, 13, MUTED, wraplength=880).pack(side="bottom", anchor="w", pady=(9, 0))
        grid = tk.Frame(page, bg=PAPER)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure((0, 1), weight=1, uniform="cards")
        grid.rowconfigure((0, 1), weight=1, uniform="rows")
        for i, (key, level) in enumerate(LEVELS.items()):
            card = tk.Frame(grid, bg=WHITE, padx=19, pady=16, highlightbackground=LINE, highlightthickness=1)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            footer = tk.Frame(card, bg=WHITE)
            footer.pack(side="bottom", fill="x")
            button(footer, "开始挑战  →", lambda k=key: self.start_level(k), True).pack(side="right")
            best = saved.get(key)
            score = f'{best["points"]} 分  /  {best["elapsed"]} 分钟' if best else "暂无成绩"
            label(footer, "个人最佳   " + score, 13, MUTED).pack(side="left")
            label(card, key.zfill(2) + "    " + level["title"], 19, GREEN, True).pack(anchor="w")
            pic = ("print", "parcel", "canteen", "classroom")[i]
            label(card, image=self.art.get(pic, "")).pack(side="right")
            meta = f'{level["difficulty"]}   ·   {level["time_limit"]} 分钟   ·   {len(level["tasks"])} 项任务'
            label(card, meta, 15, INK, True).pack(anchor="w", pady=(12, 3))
            label(card, level["intro"], 13, MUTED, wraplength=234).pack(anchor="w")

    def layout_map(self, page):
        panel = tk.Frame(page, bg=WHITE, width=354, padx=15, pady=12)
        panel.pack(side="right", fill="y", padx=(14, 0))
        panel.pack_propagate(False)
        legend = tk.Frame(page, bg=WHITE, padx=14, pady=10)
        legend.pack(side="bottom", fill="x")
        self.location = label(legend, "", 14, GREEN, True)
        self.location.pack(side="left")
        if self.routes is None:
            label(legend, "┄┄  下一步", 13, ORANGE).pack(side="right", padx=(13, 0))
        label(legend, "━━  " + ("已走路线" if self.routes is None else "所选路线    数字对应右侧步骤"), 13, GREEN).pack(side="right")
        self.canvas = tk.Canvas(page, bg="#dfedcc", highlightthickness=0, width=1, height=1)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", self.draw_map)
        if self.routes is None:
            self.canvas.tag_bind("place", "<Button-1>", self.pick_on_map)
            self.canvas.tag_bind("place", "<Enter>", lambda e: self.canvas.configure(cursor="hand2"))
            self.canvas.tag_bind("place", "<Leave>", lambda e: self.canvas.configure(cursor=""))
        return panel

    def start_level(self, level_id):
        self.level_id, self.level = level_id, LEVELS[level_id]
        self.state = game.new_game(self.level)
        self.selected = self.routes = self.target = None
        page = self.page(self.level["title"], self.level["intro"])
        panel = self.layout_map(page)
        actions = tk.Frame(panel, bg=WHITE)
        actions.pack(side="bottom", fill="x", pady=(9, 0))
        self.execute = button(actions, "办理任务", self.execute_task, True, width=1)
        self.execute.pack(side="left", fill="both", expand=True, padx=(0, 7))
        self.sign_in = button(actions, "", self.finish_level, width=1)
        self.sign_in.pack(side="right", fill="both", expand=True)
        self.eta = label(panel, "", 14, GREEN, True, anchor="w", padx=9, pady=7)
        self.eta.pack(side="bottom", fill="x")
        title = tk.Frame(panel, bg=WHITE)
        title.pack(fill="x", pady=(0, 5))
        label(title, "本关任务", 17, INK, True).pack(side="left")
        self.count = label(title, "", 13, MUTED)
        self.count.pack(side="right")
        self.plan_title = label(panel, "", 14, GREEN, True)
        self.details = label(panel, "", 14, INK, wraplength=315, anchor="w", height=4)
        self.details.pack(side="bottom", fill="x")
        self.plan_title.pack(side="bottom", anchor="w", pady=(7, 0))
        table = self.table = ttk.Treeview(panel, columns=("task", "points", "status"), show="",
                                          selectmode="browse", style="Tasks.Treeview" if len(self.level["tasks"]) > 5 else "Short.Tasks.Treeview")
        for col, width in zip(table["columns"], (174, 48, 64)):
            table.column(col, width=width, minwidth=width, stretch=col == "task")
        for status, color in COLORS.items():
            table.tag_configure(status, foreground=color)
        for key in self.level["tasks"]:
            table.insert("", "end", iid=key)
        if len(self.level["tasks"]) > 5:
            table.bind("<Configure>", lambda e: table.see(self.selected) if self.selected else None)
            bar = ttk.Scrollbar(panel, command=table.yview)
            bar.pack(side="right", fill="y")
            table.configure(yscrollcommand=bar.set)
        table.pack(fill="both", expand=True)
        table.bind("<<TreeviewSelect>>", self.on_select)
        self.refresh_turn()

    def on_select(self, event):
        selection = self.table.selection()
        if selection and selection[0] != self.selected:
            self.select_task(selection[0])

    def select_task(self, task_id):
        self.selected, self.target = task_id, self.level["tasks"][task_id]["location"]
        self.refresh_turn()

    def pick_on_map(self, event):
        tags = self.canvas.gettags("current")
        here = [key for key, task in self.level["tasks"].items() if f'place:{task["location"]}' in tags]
        if here:
            index = here.index(self.selected) + 1 if self.selected in here else 0
            self.select_task(here[index % len(here)])
        elif f"place:{CLASSROOM}" in tags:
            self.selected, self.target = None, CLASSROOM
            self.refresh_turn("已选目标教室。点击「直接签到」结束本局。")
            self.sign_in.focus_set()
        else:
            self.selected = self.target = None
            self.refresh_turn("这里没有本关任务，请选择其他地点。")

    def update_table(self, plans):
        for key, plan in plans.items():
            task, status = self.level["tasks"][key], plan["status"]
            row = (f'{key:>2}   {task["name"]}', f'+{task["points"]} 分', status)
            self.table.item(key, values=row, tags=(status,))
        if self.selected:
            if self.table.selection() != (self.selected,):
                self.table.selection_set(self.selected)
            self.table.focus(self.selected)
            self.table.see(self.selected)
        elif self.table.selection():
            self.table.selection_remove(*self.table.selection())

    def refresh_turn(self, message=""):
        elapsed, done = self.state["elapsed"], self.state["completed"]
        limit, tasks = self.level["time_limit"], self.level["tasks"]
        self.status.configure(text=f'剩余  {limit - elapsed} 分钟     暂得  {self.state["points"]} 分')
        self.count.configure(text=f"已用 {elapsed} / {limit} 分钟    ·    已完成 {len(done)} / {len(tasks)}")
        plans = game.task_plans(self.level, self.state)
        self.update_table(plans)
        self.update_preview(plans, message)
        self.draw_map()

    def update_preview(self, plans, message):
        plan = plans.get(self.selected)
        elapsed, limit = self.state["elapsed"], self.level["time_limit"]
        walk = game.minutes_to_classroom(self.state)
        caption, arrival = "直接签到", elapsed + walk
        points = self.state["points"]
        direct = f"直接签到 · {points} 分" if arrival <= limit else "签到会迟到"
        self.sign_in.configure(text=f"{direct}\n第 {arrival} 分钟到达", fg=RED if arrival > limit else GREEN)
        self.execute.configure(state="disabled", bg=PAPER, text="办理任务\n请选择任务")
        if plan is None:
            title = f"当前位置到教室还需步行 {walk} 分钟"
            detail = message or "点建筑或任务预览，不扣时间。连点可切换。\n对比两种到达时间，再决定办事还是签到。"
            if self.level_id == "1" and not self.state["completed"] and not message:
                detail = "先点图文店，再点绍味堂，预览不扣时间。\n比较得分和到达时间，选一项办理后签到。"
            can_continue = any(p["on_time"] and not p["reason"] for p in plans.values())
            if self.target is None and arrival <= limit and not can_continue:
                detail = detail.splitlines()[0] + "\n再办任务会迟到，建议现在直接签到。"
        else:
            task = self.level["tasks"][self.selected]
            title = MAP_POINTS[self.target][2] + f'   {task["points"]} 分'
            if "window" in task:
                start, end = task["window"]
                title += f"    ·    第 {start}～{end} 分钟"
            if plan["reason"]:
                detail = f'步行 {plan["walk"]} 分钟    等待 {plan["wait"]} 分钟    办理 {plan["service"]} 分钟\n'
                detail += plan["reason"]
                self.execute.configure(text=plan["status"])
            else:
                finish = plan["finish"]
                arrival = plan["check_in"]
                caption = f'办完再签到 · {points + task["points"]} 分' if plan["on_time"] else "办完再签到"
                detail = (f'步行      {plan["walk"]} 分钟          第 {elapsed + plan["walk"]} 分钟到达\n'
                          f'等待      {plan["wait"]} 分钟          第 {finish - plan["service"]} 分钟开始\n'
                          f'办理      {plan["service"]} 分钟          第 {finish} 分钟办完\n'
                          f'步行      {arrival - finish} 分钟          前往目标教室')
                action, color = ("办理任务", GREEN) if plan["on_time"] else ("仍要办理", RED)
                self.execute.configure(state="normal", bg=color, text=f"{action}\n第 {finish} 分钟办完")
        self.plan_title.configure(text=title)
        self.details.configure(text=detail)
        if plan and not plan["reason"] and plan["timeout"]:
            self.eta.configure(text=f'第 {plan["finish"]} 分钟仍在教室外，办理后本局超时', fg=RED, bg=CREAM)
            return
        margin = limit - arrival
        note = f"余 {margin} 分钟" if margin > 0 else "压线" if margin == 0 else f"迟到 {-margin} 分钟"
        self.eta.configure(text=f"{caption}    第 {arrival} 分钟  ·  {note}", bg=MINT if margin > 0 else CREAM,
                           fg=GREEN if margin > 0 else ORANGE if margin == 0 else RED)

    def execute_task(self):
        if self.selected is None:
            return
        error = game.complete_task(self.level, self.state, self.selected)
        if error:
            self.refresh_turn(error)
        elif self.state["status"] == "playing":
            name = self.level["tasks"][self.selected]["name"]
            self.selected = self.target = None
            self.refresh_turn(f"已完成「{name}」。\n可以继续选任务，或点「直接签到」去教室。")
        else:
            self.show_recap()

    def finish_level(self):
        game.check_in(self.level, self.state)
        self.show_recap()

    def show_recap(self):
        new_best, error = records.save_result(self.level_id, self.state)
        self.routes, (summary, hint) = strategy.recap(self.level, self.state)
        if error:
            hint += "  纪录保存失败，请检查文件。"
        elif new_best:
            summary += "    新纪录"
        self.route_index = 0
        page = self.page(summary, hint)
        self.status.configure(text="赛后路线对比")
        choices = tk.Frame(page, bg=PAPER)
        choices.pack(fill="x", pady=(0, 12))
        self.route_buttons = []
        for index, (name, route, _) in enumerate(self.routes):
            score = "无有效成绩"
            if route and route["status"] == "success":
                score = f'{route["points"]} 分   /   {route["elapsed"]} 分钟'
            tab = button(choices, f"{name}     {score}", lambda k=index: self.select_route(k), width=1)
            tab.pack(side="left", padx=(0 if not index else 9, 0), fill="both", expand=True, ipady=5)
            self.route_buttons.append(tab)

        panel = self.layout_map(page)
        actions = tk.Frame(panel, bg=WHITE)
        actions.pack(side="bottom", fill="x")
        button(actions, "重玩本关", lambda: self.start_level(self.level_id)).pack(side="left", fill="x", expand=True)
        next_id = str(int(self.level_id) + 1)
        if next_id in LEVELS:
            button(actions, "下一关  →", lambda: self.start_level(next_id), True).pack(side="right", fill="x", expand=True, padx=(8, 0))
        self.route_note = label(panel, size=13, color=GREEN, bg=MINT, anchor="w", wraplength=300, padx=8, pady=6)
        self.route_note.pack(side="bottom", fill="x", pady=8)
        self.route_title = label(panel, "", 17, GREEN, True)
        self.route_title.pack(anchor="w", pady=(0, 10))
        scrollbar = ttk.Scrollbar(panel)
        scrollbar.pack(side="right", fill="y")
        self.route_details = tk.Text(panel, width=1, height=1, font=(FONT, -14), bg=WHITE, fg=INK, bd=0,
                                     highlightthickness=0, yscrollcommand=scrollbar.set, spacing1=3)
        scrollbar.configure(command=self.route_details.yview)
        self.route_details.pack(fill="both", expand=True)
        self.route_details.tag_configure("time", foreground=MUTED, font=(FONT, -13), spacing3=12)
        self.select_route(0)

    def select_route(self, index):
        self.route_index = index
        for number, tab in enumerate(self.route_buttons):
            tab.configure(bg=GREEN if number == index else WHITE, fg=WHITE if number == index else GREEN)
        name, route, note = self.routes[index]
        self.route_note.configure(text=note)
        log = self.route_details
        log.configure(state="normal")
        log.delete("1.0", "end")
        steps = route["steps"] if route else []
        self.route_title.configure(text=f"{name}    ·    {len(steps)} 步")
        for i, step in enumerate(steps, 1):
            log.insert("end", f'{i:02}   {step["name"]}    +{step["points"]} 分\n')
            log.insert("end", f'       步行 {step["walk"]}   等待 {step["wait"]}   办理 {step["service"]}'
                       f'   /   累计 {step["finish"]} 分钟\n', "time")
        log.yview_moveto(0)
        log.configure(state="disabled")
        self.draw_map()

    def draw_route(self, points, walked, target):
        """把同一路段的往返箭头沿固定法线错开，预览也占一条线。"""
        canvas = self.canvas
        legs = list(zip(walked, walked[1:]))
        if target:
            legs.append((walked[-1], target))
        counts = Counter(frozenset(pair) for pair in legs)
        lanes = {edge: (1 - count) / 2 for edge, count in counts.items()}
        for i, (start, end) in enumerate(legs):
            if start == end:
                continue
            preview = target and i == len(legs) - 1
            x, y = points[start]
            u, v = points[end]
            edge = frozenset((start, end))
            shift = lanes[edge] * (12 if (x, y) < (u, v) else -12) / hypot(u - x, v - y)
            lanes[edge] += 1
            dx, dy = (y - v) * shift, (u - x) * shift
            x, y, u, v = x + dx, y + dy, u + dx, v + dy
            middle = (x + (u - x) * .54, y + (v - y) * .54)
            color = "#d96518" if preview else GREEN
            style = dict(fill=color, width=4, dash=(7, 6) if preview else (), tags="preview" if preview else "route")
            canvas.create_line(x, y, u, v, width=8, fill=WHITE)
            canvas.create_line(x, y, *middle, arrow="last", arrowshape=(10, 13, 5), **style)
            canvas.create_line(*middle, u, v, **style)

    def draw_map(self, event=None):
        canvas = self.canvas
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if width <= 1 or height <= 1:
            return
        canvas.delete("all")
        campus = self.art.get("small" if width <= 768 and height <= 520 else "campus")
        if campus:
            canvas.create_image(width / 2, height / 2, image=campus)
        points = {name: (width * x, height * y) for name, (x, y, _, _) in MAP_POINTS.items()}
        route = self.state if self.routes is None else self.routes[self.route_index][1]
        walked = [self.level["start"]]
        if route:
            walked.extend(step["location"] for step in route["steps"])
        target = self.target if self.routes is None else None
        self.draw_route(points, walked, target)

        for name, (x, y) in points.items():
            _, _, short, pic = MAP_POINTS[name]
            if self.routes is not None:
                visits = [str(i) for i, stop in enumerate(walked[1:], 1) if stop == name]
                if visits:
                    short = "·".join(visits) + "  " + short
            tags = ("place", f"place:{name}")
            canvas.create_image(x, y + 6, image=self.art.get(pic, ""), anchor="s", tags=tags)
            active = name == walked[-1]
            bg, fg = (PINE, WHITE) if active else (WHITE, INK)
            if name == target:
                bg, fg = CREAM, ORANGE
            text = canvas.create_text(x, y + 15, text=short, fill=fg, font=(FONT, -13, "bold"), tags=tags)
            a, b, c, d = canvas.bbox(text)
            box = canvas.create_rectangle(a-8, b-4, c+8, d+4, fill=bg, outline=fg if name == target else LINE, tags=tags)
            canvas.tag_raise(text, box)
        self.location.configure(text=("当前" if self.routes is None else "终点") + "  ·  " + MAP_POINTS[walked[-1]][2])
        canvas.create_rectangle(10, 10, 170, 39, fill=WHITE, outline="")
        canvas.create_text(90, 24, text="↑ 北    绍兴校区局部示意", fill=PINE, font=(FONT, -13, "bold"))


def run():
    root = tk.Tk()
    RelayWindow(root)
    root.mainloop()
