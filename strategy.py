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
        eligible = [task_id for task_id, plan in plans.items() if not plan["reason"] and plan["on_time"]]
        nearest = min(eligible, key=lambda task_id: plans[task_id]["walk"], default=None)
        if nearest is None:
            game.check_in(level, state)
            return state
        game.complete_task(level, state, nearest, plan=plans[nearest])


def score_bound(level, state, plans=None):
    """乐观估分。单独考虑各项，暂时忽略前置要求和任务之间的时间冲突。"""
    if plans is None:
        plans = game.task_plans(level, state, remaining_only=True)
    bound = state["points"]
    for task_id, plan in plans.items():
        if task_id not in state["completed"] and plan["on_time"]:
            bound += max(0, level["tasks"][task_id]["points"])
    return bound


def search_routes(level, prune=True, *, nearby=None):
    """深度优先搜索。关闭剪枝可用同一套规则枚举路线，核对最优成绩。"""
    stats = dict(expanded=0, dominated=0, bounded=0)
    earliest = {}
    best = None
    if prune and nearby is None:
        nearby = nearest_route(level)
    if prune and nearby["status"] == "success":
        best = game.copy_game(nearby)

    def visit(state):
        nonlocal best
        # 支配剪枝。已办任务相同就同分，地点也相同时，先到者能等到后到者出发。
        if prune:
            key = (frozenset(state["completed"]), state["location"])
            elapsed = state["elapsed"]
            if key in earliest and elapsed >= earliest[key]:
                stats["dominated"] += 1
                return
            earliest[key] = elapsed

        # 上界剪枝。总分上界相等时仍可能更快，所以只剪严格低于最佳分的分支。
        plans = game.task_plans(level, state, remaining_only=True)
        if prune and TRIANGLE_OK and best is not None:
            if score_bound(level, state, plans) < best["points"]:
                stats["bounded"] += 1
                return

        # 选择一，立即签到。元组先比较得分，同分时负用时越大，签到越早。
        stats["expanded"] += 1
        arrival = state["elapsed"] + game.minutes_to_classroom(state)
        improves = best is None or (state["points"], -arrival) > (best["points"], -best["elapsed"])
        if arrival <= level["time_limit"] and improves:
            best = game.copy_game(state)
            game.check_in(level, best)

        # 选择二，再办一项。在副本上试走，递归结束后原状态还能尝试下一项。
        for task_id, plan in plans.items():
            if plan["reason"] or plan["timeout"]:
                continue
            next_state = game.copy_game(state)
            game.complete_task(level, next_state, task_id, plan=plan)
            visit(next_state)

    visit(game.new_game(level))
    return best, stats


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


def missed_deadline(level, route, best):
    """从签到前的最后一个任务点出发，检查能否补办最优路线中的限时任务。"""
    if not best or route["status"] != "success" or len(route["steps"]) < 2:
        return ""
    last = route["steps"][-2]
    before = dict(route, location=last["location"], elapsed=last["finish"])
    missed = best["completed"] - route["completed"]
    for task_id, task in level["tasks"].items():
        unlocked = route["completed"].issuperset(task.get("requires", ()))
        if task_id not in missed or "window" not in task or not unlocked:
            continue
        finish = game.plan_task(level, before, task_id)["finish"]
        delay = finish - task["window"][1]
        if delay > 0:
            return f'「{task["name"]}」最早第 {finish} 分钟，晚 {delay} 分钟'
    return ""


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
    missed = missed_deadline(level, state, best)
    if missed and grade in ("B", "C", "D"):
        gap += "。" + missed
    for i, (mine, ref) in enumerate(zip(state["steps"], best["steps"]), 1):
        if mine["name"] != ref["name"]:
            return title, f'{gap}。第 {i} 步可试「{ref["name"]}」。'
    return title, gap + "。可切换到最优路线查看每步用时。"


def recap(level, player):
    """两种界面共用复盘结果，每条路线附上自己的说明。"""
    def comparison(route):
        if player["status"] != "success" or not route or route["status"] != "success":
            return ""
        points = route["points"] - player["points"]
        minutes = route["elapsed"] - player["elapsed"]
        score = "与你同分" if not points else f'比你{"多" if points > 0 else "少"} {abs(points)} 分'
        time = "同时签到" if not minutes else f'{"晚" if minutes > 0 else "早"} {abs(minutes)} 分钟签到'
        return f"{score}，{time}\n"

    nearby = nearest_route(level)
    best, stats = search_routes(level, nearby=nearby)
    walk = sum(step["walk"] for step in player["steps"])
    wait = sum(step["wait"] for step in player["steps"])
    service = sum(step["service"] for step in player["steps"])
    timing = f'本局用时 {player["elapsed"]} 分钟\n步行 {walk} 分钟　等待 {wait} 分钟　办理 {service} 分钟'
    missed = missed_deadline(level, nearby, best)
    greedy = comparison(nearby) + (missed or "在能准时签到的任务中选最近的，同距按编号。")
    search = (comparison(best) + f'搜索访问 {sum(stats.values())} 次　展开 {stats["expanded"]} 次\n'
              f'支配剪枝 {stats["dominated"]} 次　上界剪枝 {stats["bounded"]} 次')
    routes = (("你的路线", player, timing), ("就近策略", nearby, greedy), ("剪枝最优", best, search))
    return routes, review(level, player, best)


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
