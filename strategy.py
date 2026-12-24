"""同一关卡上的就近策略和递归路线枚举。"""

from itertools import product
from statistics import median
from time import perf_counter

import game
from levels import CLASSROOM, WALK_MINUTES

# 直达时间必须是下界，评分上界才能安全排除来不及的任务。
TRIANGLE_OK = all(
    game.walk_minutes(a, c) <= game.walk_minutes(a, b) + game.walk_minutes(b, c)
    for a, b, c in product(WALK_MINUTES, repeat=3)
)


def try_task(level, state, task_id):
    """试走一步。被拒绝或已超时的分支无法继续。"""
    candidate = game.copy_game(state)
    error = game.complete_task(level, candidate, task_id)
    return candidate if error is None and candidate["status"] == "playing" else None


def finish_route(level, state):
    candidate = game.copy_game(state)
    game.check_in(level, candidate)
    return candidate


def nearest_route(level):
    """选择走路最短且办完还能直接签到的任务，并列优先菜单顺序。"""
    state = game.new_game(level)
    while True:
        nearest, nearest_walk = None, float("inf")
        for task_id in level["tasks"]:
            candidate = try_task(level, state, task_id)
            if candidate is None:
                continue
            classroom_arrival = candidate["elapsed"] + game.minutes_to_classroom(candidate)
            if classroom_arrival > level["time_limit"]:
                continue
            walk = candidate["steps"][-1]["walk"]
            if walk < nearest_walk:
                nearest, nearest_walk = candidate, walk

        if nearest is None:
            return finish_route(level, state)
        state = nearest


def better_route(candidate, best):
    return best is None or (candidate["points"], -candidate["elapsed"]) > (best["points"], -best["elapsed"])


def score_bound(level, state):
    """单独做每件剩余任务，忽略前置和其他任务所占的时间。"""
    bound = state["points"]
    for task_id, task in level["tasks"].items():
        if task_id in state["completed"]:
            continue
        finish = game.plan_task(level, state, task_id)["finish"]
        window = task.get("window")
        if window is not None and finish > window[1]:
            continue
        if finish + game.walk_minutes(task["location"], CLASSROOM) <= level["time_limit"]:
            bound += max(0, task["points"])
    return bound


def search_routes(level, prune=True):
    """共享同一递归。开启剪枝时，以就近策略的可行解为初始最好成绩。"""
    stats = dict(expanded=0, dominated=0, bounded=0)
    arrivals = {}
    best = nearest_route(level) if prune else None
    if best is not None and best["status"] != "success":
        best = None

    def visit(state):
        nonlocal best
        if prune:
            key = (frozenset(state["completed"]), state["location"])
            elapsed = state["elapsed"]
            if elapsed >= arrivals.get(key, float("inf")):
                stats["dominated"] += 1
                return
            arrivals[key] = elapsed
            # 同分还可能更快，因此只剪上界严格较低的分支。
            if TRIANGLE_OK and best is not None and score_bound(level, state) < best["points"]:
                stats["bounded"] += 1
                return
        stats["expanded"] += 1
        direct = finish_route(level, state)
        if direct["status"] == "success" and better_route(direct, best):
            best = direct
        for task_id in level["tasks"]:
            candidate = try_task(level, state, task_id)
            if candidate is not None:
                visit(candidate)

    visit(game.new_game(level))
    return best, stats


def compare_routes(level, state):
    """按两个界面相同的顺序返回三条路线和搜索统计。"""
    best, stats = search_routes(level)
    routes = (("你的路线", state), ("就近策略", nearest_route(level)), ("剪枝最优", best))
    return routes, stats


def review(level, state, best):
    """只按成绩评级。参考路线不唯一，提示从哪一步开始尝试另一种走法。"""
    if best is None:
        return "本关无可行路线", "请检查签到时限。"
    points, elapsed = state["points"], state["elapsed"]
    goal, fastest = best["points"], best["elapsed"]
    if state["status"] != "success":
        title = f"超时  /  已用 {elapsed} 分钟，成绩无效"
    elif points == goal and elapsed == fastest:
        return f"S  完美接力    {points} 分  /  {elapsed} 分钟", "已达到最高分和最短用时。"
    else:
        grade = "B" if points * 5 >= goal * 4 else "C" if points * 5 >= goal * 3 else "D"
        if points == goal:
            grade = "A"
        title = f"{grade}  签到成功    {points} / {goal} 分  ·  {elapsed} 分钟"
    gap = f"还差 {goal - points} 分" if points < goal else f"可省 {elapsed - fastest} 分钟"
    if state["status"] != "success":
        gap = "下次留足签到时间"
    elif len(state["steps"]) > 1:
        # 从签到前的位置检查漏掉的限时任务，解释为什么最后一刻来不及补办。
        last = state["steps"][-2]
        before = dict(state, location=last["location"], elapsed=last["finish"])
        missed = best["completed"] - state["completed"]
        for key, task in level["tasks"].items():
            if key in missed and "window" in task and state["completed"].issuperset(task.get("requires", ())):
                plan = game.plan_task(level, before, key)
                if plan["status"] == "已截止":
                    gap = f'签到前再做任务 {key}，最快第 {plan["finish"]} 分钟完成，截止第 {task["window"][1]} 分钟'
                    break
    for i, (mine, ref) in enumerate(zip(state["steps"], best["steps"]), 1):
        if mine["name"] != ref["name"]:
            return title, f'{gap}。第 {i} 步可试「{ref["name"]}」。'
    return title, "查看最优路线，留足去教室的时间。"


def benchmark(levels):
    challenge = levels["4"]
    cases = [(f"第 {key} 关", level) for key, level in levels.items() if key != "4"]
    for size in (6, 8, 10, 12):
        tasks = dict(list(challenge["tasks"].items())[:size])
        cases.append((f"挑战 {size} 项", {**challenge, "tasks": tasks}))
    print("场景｜策略｜得分｜用时(分)｜访问｜展开｜支配剪枝｜上界剪枝｜中位耗时(ms)")
    for name, level in cases:
        nearby = nearest_route(level)
        print(f'{name}｜就近｜{nearby["points"]}｜{nearby["elapsed"]}｜-｜-｜-｜-｜-')
        for prune, method in ((False, "原始递归"), (True, "剪枝递归")):
            times = []
            for _ in range(5):
                start = perf_counter()
                best, stats = search_routes(level, prune)
                times.append((perf_counter() - start) * 1000)
            print(f'{name}｜{method}｜{best["points"]}｜{best["elapsed"]}｜{sum(stats.values())}｜'
                  f'{stats["expanded"]}｜{stats["dominated"]}｜{stats["bounded"]}｜{median(times):.3f}')
