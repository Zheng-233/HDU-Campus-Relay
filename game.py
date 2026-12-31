"""玩家与路线策略共用的计时、任务和结算规则。"""

from levels import CLASSROOM, LEVELS, WALK_MINUTES

VERSION = "v1.0.0"


def grade_line(level):
    return "   ".join(f"{grade} {score} 分" + (f"（≤{limit} 分钟）" if limit < level["time_limit"] else "")
                      for grade, (score, limit) in level["grades"].items())


RULES = ("先选任务，再到正心楼签到。分数越高越好，同分比用时。\n"
         "步行、等候和办理都计时。早到会自动等，截止时办完仍有效。\n"
         "未解锁时先办齐前置任务。教室外耗尽时间算超时，压线签到有效。\n\n"
         "最高分中用时最短为 S，并列同级。其余从高到低看各关分数线。\n"
         "恰好踩线才看括号内的用时。低于所有分数线为 D，超时不评级。\n" +
         "\n".join(f"第 {k} 关　{grade_line(level)}" for k, level in LEVELS.items()) +
         "\n\n第一关只有 S、B、D。地图仅示意方位，步行分钟数为游戏设定。")


def new_game(level):
    return dict(location=level["start"], elapsed=0, points=0,
                completed=set(), steps=[], status="playing")


def copy_game(state):
    """分支各自追加步骤，已记录的单步内容只读。"""
    return dict(state, completed=state["completed"].copy(), steps=state["steps"].copy())


def walk_minutes(start, destination):
    return 0 if start == destination else WALK_MINUTES[start][destination]


def minutes_to_classroom(state):
    return walk_minutes(state["location"], CLASSROOM)


def plan_task(level, state, task_id):
    """只预览。reason 表示禁止办理，预警会迟到时仍允许玩家选择。"""
    task = level["tasks"][task_id]
    walk = walk_minutes(state["location"], task["location"])
    arrival = state["elapsed"] + walk
    window = task.get("window")
    wait = max(0, window[0] - arrival) if window else 0
    service = task["service_minutes"]
    finish = arrival + wait + service
    check_in = finish + walk_minutes(task["location"], CLASSROOM)
    limit = level["time_limit"]
    within_window = not window or finish <= window[1]

    status, reason = "可办理", None
    required = task.get("requires", ())
    if task_id in state["completed"]:
        status, reason = "已完成", "本项已经计分，请选择其他任务。"
    elif not within_window:
        status, reason = "已截止", f"最快第 {finish} 分钟办完，已赶不上第 {window[1]} 分钟的截止。"
    elif required and not state["completed"].issuperset(required):
        status = "未解锁"
        reason = "\n".join(f'{"已办" if k in state["completed"] else "待办"}　{k}  {level["tasks"][k]["name"]}'
                           for k in required)
    elif check_in > limit:
        status = "会迟到"
    # 在任务点耗尽时间会直接结束本局。on_time 只看时间，暂未解锁的任务仍可能得分。
    return dict(walk=walk, wait=wait, service=service, finish=finish, check_in=check_in,
                timeout=finish >= limit, on_time=within_window and check_in <= limit,
                reason=reason, status=status)


def task_plans(level, state, *, remaining_only=False):
    """保留菜单顺序。每次刷新或搜索节点只算一轮，行动后即失效。"""
    return {key: plan_task(level, state, key) for key in level["tasks"]
            if not remaining_only or key not in state["completed"]}


def record_step(state, name, location, plan, points=0):
    """一次更新位置、时钟和得分，复盘直接使用该步的结算结果。"""
    state["location"] = location
    state["elapsed"] = plan["finish"]
    state["points"] += points
    state["steps"].append(dict(name=name, location=location, walk=plan["walk"], wait=plan["wait"],
                               service=plan["service"], finish=plan["finish"], points=points))


def complete_task(level, state, task_id, *, plan=None):
    """被拒绝时返回原因且不改变状态。搜索可复用同一状态下该任务的预览。"""
    if state["status"] != "playing":
        return "本局已经结束。"
    if task_id not in level["tasks"]:
        return "请输入菜单中的编号。"

    plan = plan if plan is not None else plan_task(level, state, task_id)
    if plan["reason"] is not None:
        return plan["reason"]
    task = level["tasks"][task_id]
    if plan["timeout"]:
        state["status"] = "late"
    else:
        state["completed"].add(task_id)
    record_step(state, task["name"], task["location"], plan, 0 if plan["timeout"] else task["points"])


def check_in(level, state):
    """去教室签到，到达时间等于上课时间仍算成功。"""
    if state["status"] != "playing":
        return

    walk = minutes_to_classroom(state)
    plan = dict(walk=walk, wait=0, service=0, finish=state["elapsed"] + walk)
    record_step(state, "去教室签到", CLASSROOM, plan)
    state["status"] = "success" if state["elapsed"] <= level["time_limit"] else "late"
