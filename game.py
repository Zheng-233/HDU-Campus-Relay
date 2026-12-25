"""玩家与路线策略共用的计时、任务和结算规则。"""

from levels import CLASSROOM, LEVELS, WALK_MINUTES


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
    return {
        "location": level["start"],
        "elapsed": 0,
        "points": 0,
        "completed": set(),
        "steps": [],
        "status": "playing",
    }


def copy_game(state):
    """让策略尝试任务时拥有独立的已完成任务和路线记录。"""
    copy = state.copy()
    copy["completed"] = state["completed"].copy()
    copy["steps"] = state["steps"].copy()
    return copy


def walk_minutes(start, destination):
    return 0 if start == destination else WALK_MINUTES[start][destination]


def minutes_to_classroom(state):
    return walk_minutes(state["location"], CLASSROOM)


def plan_task(level, state, task_id):
    """算出任务的步行、等待和办理时间，供菜单和实际操作复用。"""
    task = level["tasks"][task_id]
    walk = walk_minutes(state["location"], task["location"])
    arrival = state["elapsed"] + walk
    window = task.get("window")
    opens_at = window[0] if window is not None else 0
    wait = max(0, opens_at - arrival)
    service = task["service_minutes"]
    finish = arrival + wait + service

    status, reason = "可办理", None
    required = task.get("requires", ())
    if task_id in state["completed"]:
        status, reason = "已完成", "本项已经计分，请选择其他任务。"
    elif window and finish > window[1]:
        status, reason = "已截止", f"最快第 {finish} 分钟办完，已赶不上第 {window[1]} 分钟的截止。"
    elif required and not state["completed"].issuperset(required):
        status = "未解锁"
        reason = "\n".join(f'{"已办" if k in state["completed"] else "待办"}　{k}  {level["tasks"][k]["name"]}'
                           for k in required)
    elif finish + walk_minutes(task["location"], CLASSROOM) > level["time_limit"]:
        status = "会迟到"
    return dict(walk=walk, wait=wait, service=service, finish=finish, reason=reason, status=status)


def record_step(state, name, walk, wait=0, service=0, points=0):
    """行动结束后，从当前状态读取实际位置和累计时间。"""
    state["steps"].append({
        "name": name, "location": state["location"],
        "walk": walk, "wait": wait, "service": service,
        "finish": state["elapsed"], "points": points,
    })


def complete_task(level, state, task_id):
    """执行一次任务。返回提示文字表示操作被拒绝，原状态不变。"""
    if state["status"] != "playing":
        return "本局已经结束。"
    if task_id not in level["tasks"]:
        return "请输入菜单中的编号。"

    plan = plan_task(level, state, task_id)
    if plan["reason"] is not None:
        return plan["reason"]

    task = level["tasks"][task_id]
    state["elapsed"] = plan["finish"]
    state["location"] = task["location"]
    awarded_points = 0
    # 所有任务点都在教室外。在任务点耗尽时间时，本局超时。
    if state["elapsed"] >= level["time_limit"]:
        state["status"] = "late"
    else:
        state["completed"].add(task_id)
        awarded_points = task["points"]
        state["points"] += awarded_points

    record_step(state, task["name"], plan["walk"], plan["wait"], plan["service"], awarded_points)
    return None


def check_in(level, state):
    """去教室签到，到达时间等于上课时间仍算成功。"""
    if state["status"] != "playing":
        return

    walk = minutes_to_classroom(state)
    state["elapsed"] += walk
    state["location"] = CLASSROOM
    state["status"] = "success" if state["elapsed"] <= level["time_limit"] else "late"
    record_step(state, "去教室签到", walk)
