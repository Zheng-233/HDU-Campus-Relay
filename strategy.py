"""同一关卡上的就近策略和递归路线枚举。"""

from itertools import product
from statistics import median
from time import perf_counter

import game
from levels import WALK_MINUTES

# 直达时间必须是下界，评分上界才能安全排除来不及的任务。
TRIANGLE_OK = all(
    game.walk_minutes(a, c) <= game.walk_minutes(a, b) + game.walk_minutes(b, c)
    for a, b, c in product(WALK_MINUTES, repeat=3)
)


def nearest_route(level):
    """选择走路最短且办完还能直接签到的任务，并列优先菜单顺序。"""
    state = game.new_game(level)
    while True:
        plans = game.task_plans(level, state, remaining_only=True)
        eligible = (k for k, p in plans.items() if not p["reason"] and p["on_time"])
        nearest = min(eligible, key=lambda k: plans[k]["walk"], default=None)
        if nearest is None:
            game.check_in(level, state)
            return state
        game.complete_task(level, state, nearest, plan=plans[nearest])


def score_bound(level, state, plans=None):
    """上界要包含尚未解锁的任务，不能按当前能否执行筛选。"""
    if plans is None:
        plans = game.task_plans(level, state, remaining_only=True)
    return state["points"] + sum(max(0, level["tasks"][k]["points"]) for k, plan in plans.items()
                                 if plan["on_time"] and k not in state["completed"])


def search_routes(level, prune=True, *, nearby=None):
    """共享同一递归。开启剪枝时，以就近策略的可行解为初始最好成绩。"""
    stats = dict(expanded=0, dominated=0, bounded=0)
    arrivals = {}
    best = None
    if prune:
        seed = nearby if nearby is not None else nearest_route(level)
        if seed["status"] == "success":
            best = game.copy_game(seed)

    def visit(state):
        nonlocal best
        if prune:
            key = (frozenset(state["completed"]), state["location"])
            elapsed = state["elapsed"]
            if elapsed >= arrivals.get(key, float("inf")):
                stats["dominated"] += 1
                return
            arrivals[key] = elapsed
        plans = game.task_plans(level, state, remaining_only=True)
        # 同分还可能更快，因此只剪上界严格较低的分支。
        if prune and TRIANGLE_OK and best and score_bound(level, state, plans) < best["points"]:
            stats["bounded"] += 1
            return
        stats["expanded"] += 1
        arrival = state["elapsed"] + game.minutes_to_classroom(state)
        score = (state["points"], -arrival)
        if arrival <= level["time_limit"] and (best is None or score > (best["points"], -best["elapsed"])):
            best = game.copy_game(state)
            game.check_in(level, best)
        for task_id, plan in plans.items():
            if plan["reason"] or plan["timeout"]:
                continue
            candidate = game.copy_game(state)
            game.complete_task(level, candidate, task_id, plan=plan)
            visit(candidate)

    visit(game.new_game(level))
    return best, stats


def compare_routes(level, state):
    """按两个界面相同的顺序返回三条路线和搜索统计。"""
    nearby = nearest_route(level)
    best, stats = search_routes(level, nearby=nearby)
    routes = (("你的路线", state), ("就近策略", nearby), ("剪枝最优", best))
    return routes, stats


def rating(level, state, best):
    """按得分优先、同分用时短优先的顺序，返回等级和最近一档的目标。"""
    if state["status"] != "success":
        return None, "下次留足签到时间"
    points, elapsed = state["points"], state["elapsed"]
    thresholds = {"S": (best["points"], best["elapsed"]), **level["grades"]}
    gap = "已达到最高分和最短用时。"
    for grade, (score, limit) in thresholds.items():
        if (points, -elapsed) >= (score, -limit):
            return grade, gap
        if points == score:
            gap = f"同分升到 {grade} 需快 {elapsed - limit} 分钟"
        else:
            gap = f"距 {grade} 线还差 {score - points} 分"
            if limit < level["time_limit"]:
                gap += f"（{score} 分需在 {limit} 分钟内签到）"
    return "D", gap


def review(level, state, best):
    """参考路线不唯一，提示从哪一步开始尝试另一种走法。"""
    if best is None:
        return "本关无可行路线", "请检查签到时限。"
    points, elapsed = state["points"], state["elapsed"]
    grade, gap = rating(level, state, best)
    if grade is None:
        title = f"超时  /  已用 {elapsed} 分钟，成绩无效"
    elif grade == "S":
        return f"S  完美接力    {points} 分  /  {elapsed} 分钟", gap
    else:
        title = f'{grade}  签到成功    {points} / {best["points"]} 分  ·  {elapsed} 分钟'
    if grade in ("B", "C", "D") and len(state["steps"]) > 1:
        # 从签到前的位置检查漏掉的限时任务，解释为什么最后一刻来不及补办。
        last = state["steps"][-2]
        before = dict(state, location=last["location"], elapsed=last["finish"])
        missed = best["completed"] - state["completed"]
        for key, task in level["tasks"].items():
            if key in missed and "window" in task and state["completed"].issuperset(task.get("requires", ())):
                plan = game.plan_task(level, before, key)
                if plan["status"] == "已截止":
                    gap += f'。任务 {key} 最早第 {plan["finish"]} 分钟补完，截止第 {task["window"][1]} 分钟'
                    break
    for i, (mine, ref) in enumerate(zip(state["steps"], best["steps"]), 1):
        if mine["name"] != ref["name"]:
            return title, f'{gap}。第 {i} 步可试「{ref["name"]}」。'
    return title, gap + "。可切换到最优路线查看每步用时。"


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
