"""《杭电课间接力》入口，默认打开地图，也可在终端游玩或对照算法。"""
from argparse import ArgumentParser

import game
import records
import strategy
from levels import LEVELS


def show_records():
    try:
        saved = records.load_records()
    except (OSError, records.RecordDataError) as error:
        print(f"读取个人纪录失败｜{error}")
        return
    for key, level in LEVELS.items():
        best = saved.get(key)
        result = f'{best["points"]} 分，用时 {best["elapsed"]} 分钟' if best else "暂无成绩"
        print(f'{key}. {level["title"]}｜{result}')


def show_turn(level, state, check_in):
    elapsed = state["elapsed"]
    print(f'\n{state["location"]}｜已用 {elapsed} 分钟｜剩余 {level["time_limit"] - elapsed} 分钟｜暂得 {state["points"]} 分')
    for key, plan in game.task_plans(level, state).items():
        task = level["tasks"][key]
        info = f'{key}. {task["name"]}｜{task["location"]}｜{task["points"]} 分｜{plan["status"]}'
        if "window" in task:
            start, end = task["window"]
            info += f'｜时段 {start}～{end}'
        if not plan["reason"]:
            info += f'｜步行 {plan["walk"]} 等待 {plan["wait"]} 办理 {plan["service"]}｜第 {plan["finish"]} 分钟办完'
            info += '，在教室外超时' if plan["timeout"] else f'，再签到第 {plan["check_in"]} 分钟到达'
        print(info, plan["reason"] or "")
    print(f'{check_in}. 去教室签到（第 {elapsed + game.minutes_to_classroom(state)} 分钟到达）  0. 返回主菜单')


def show_result(key, level, state):
    new_best, error = records.save_result(key, state)
    routes, result = strategy.recap(level, state)
    print(*result, sep="\n")
    if error:
        print("保存个人纪录失败", error)
    elif new_best:
        print("已刷新本关个人纪录。")
    for name, route, note in routes:
        if route is None:
            continue
        score = f'{route["points"]} 分' if route["status"] == "success" else "超时，无有效成绩"
        print(f'\n{name}｜{score}｜{route["elapsed"]} 分钟\n{note}')
        for i, step in enumerate(route["steps"], 1):
            print(f'  {i}. {step["name"]}（步行 {step["walk"]} 等待 {step["wait"]} 办理 {step["service"]}，'
                  f'累计 {step["finish"]} 分钟，+{step["points"]} 分）')


def play_level(key):
    level = LEVELS[key]
    state = game.new_game(level)
    check_in = str(len(level["tasks"]) + 1)
    print(level["title"], level["intro"])
    print("最高分中最快为 S，以下为各档最低分（恰好达线才看用时）\n" + game.grade_line(level))
    while state["status"] == "playing":
        show_turn(level, state, check_in)
        choice = input("下一步 > ").strip()
        if choice == "0":
            return
        if choice == check_in:
            game.check_in(level, state)
        else:
            error = game.complete_task(level, state, choice)
            if error:
                print(error)
    show_result(key, level, state)


def main():
    print(f"杭电课间接力 {game.VERSION}（路线与时间为游戏设定）")
    menu = "\n".join(f'{k}. {v["difficulty"]} · {v["title"]}' for k, v in LEVELS.items())
    try:
        while True:
            print(f"\n{menu}\n5. 查看个人纪录\n6. 查看玩法\n0. 退出")
            choice = input("请选择 > ").strip()
            if choice in LEVELS:
                play_level(choice)
            elif choice == "6":
                print(game.RULES)
            elif choice == "5":
                show_records()
            elif choice == "0":
                break
            else:
                print("请输入菜单中的编号。")
    except (EOFError, KeyboardInterrupt):
        pass
    print("游戏已退出。")


if __name__ == "__main__":
    parser = ArgumentParser(description="杭电课间接力")
    parser.add_argument("--version", action="version", version=f"杭电课间接力 {game.VERSION}")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--terminal", action="store_true", help="使用终端界面")
    modes.add_argument("--benchmark", action="store_true", help="对照两种递归搜索")
    options = parser.parse_args()
    if options.benchmark:
        strategy.benchmark(LEVELS)
    elif options.terminal:
        main()
    else:
        from ui import run
        run()
