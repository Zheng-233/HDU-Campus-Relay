"""《杭电课间接力》的绍兴校区场景与关卡。"""

DORM_2 = "绍信学生公寓2号楼"
DORM_4 = "绍信学生公寓4号楼"
PRINT_SHOP = "图文店"
CANTEEN = "绍味堂"
PARCEL_STATION = "菜鸟驿站"
CLASSROOM = "正心楼·目标教室"

# 地点来自校园场景，点到点的步行分钟数为本游戏设定。
WALK_MINUTES = {
    DORM_2: {PRINT_SHOP: 1, CANTEEN: 3, DORM_4: 2, PARCEL_STATION: 1, CLASSROOM: 4},
    DORM_4: {DORM_2: 2, PRINT_SHOP: 3, CANTEEN: 1, PARCEL_STATION: 3, CLASSROOM: 3},
    PRINT_SHOP: {DORM_2: 1, CANTEEN: 4, DORM_4: 3, PARCEL_STATION: 1, CLASSROOM: 3},
    CANTEEN: {DORM_2: 3, PRINT_SHOP: 4, DORM_4: 1, PARCEL_STATION: 4, CLASSROOM: 2},
    PARCEL_STATION: {DORM_2: 1, PRINT_SHOP: 1, CANTEEN: 4, DORM_4: 3, CLASSROOM: 4},
    CLASSROOM: {DORM_2: 4, PRINT_SHOP: 3, CANTEEN: 2, DORM_4: 3, PARCEL_STATION: 4},
}


def make_task(name, location, minutes, points, window=None, requires=()):
    """用任务名、地点、办理分钟数和分值建任务，可选填开放时段和前置编号。"""
    task = {"name": name, "location": location, "service_minutes": minutes, "points": points}
    if window is not None:
        task["window"] = window
    if requires:
        task["requires"] = requires
    return task


# 各关按准时路线的分布设线，元组为（最低分，恰好达线时的最晚签到分钟）。
LEVELS = {
    "1": {
        "title": "铃响前取件",
        "difficulty": "入门",
        "grades": {"B": (2, 6)},
        "start": DORM_2,
        "time_limit": 6,
        "intro": "两项准备都能单独完成，挑一项后赶到教室签到。",
        "tasks": {
            "1": make_task("取小组打印稿", PRINT_SHOP, 1, 2),
            "2": make_task("和组员交接课堂材料", CANTEEN, 1, 5),
        },
    },
    "2": {
        "title": "班会前的十分钟",
        "difficulty": "基础",
        "grades": {"A": (9, 10), "B": (6, 8), "C": (5, 10)},
        "start": DORM_2,
        "time_limit": 10,
        "intro": "准备班会材料。有的同学稍后才到，有的只在前几分钟等你。",
        "tasks": {
            "1": make_task("取班会流程单", PRINT_SHOP, 1, 2),
            "2": make_task("与宣传组确认流程", CANTEEN, 2, 6, (4, 8)),
            "3": make_task("向同学领取活动签到表", DORM_4, 1, 4, (0, 5)),
            "4": make_task("取班会展示道具", PARCEL_STATION, 1, 3, (0, 4)),
        },
    },
    "3": {
        "title": "小组材料接力",
        "difficulty": "进阶",
        "grades": {"A": (10, 13), "B": (6, 10), "C": (4, 9)},
        "start": DORM_4,
        "time_limit": 13,
        "intro": "交接打印稿前得先取件。临时多接一个差事，可能错过同学等候的时段。",
        "tasks": {
            "1": make_task("取小组打印稿", PRINT_SHOP, 1, 2),
            "2": make_task("把打印稿交给组员", CANTEEN, 1, 7, (6, 11), requires=("1",)),
            "3": make_task("取小组展示道具", PARCEL_STATION, 1, 3, (0, 5)),
            "4": make_task("与同学核对讲解提纲", DORM_2, 2, 4, (3, 6)),
            "5": make_task("向联络同学领取签到卡", DORM_4, 1, 1),
        },
    },
    "4": {
        "title": "展示前的接力挑战",
        "difficulty": "挑战",
        "grades": {"A": (46, 28), "B": (41, 28), "C": (31, 28)},
        "start": DORM_2,
        "time_limit": 28,
        "intro": "取材料、装模型、做试讲。十二项准备可以取舍，先领走合练需要的材料。",
        "tasks": {
            "1": make_task("取展示转接线", DORM_2, 1, 2, (0, 9)),
            "2": make_task("取答辩讲稿", PRINT_SHOP, 2, 3, (0, 20)),
            "3": make_task("领取模型零件", PARCEL_STATION, 2, 4, (0, 21)),
            "4": make_task("向同学借签到夹", DORM_4, 1, 2, (0, 21)),
            "5": make_task("领取小组胸牌", CANTEEN, 1, 3, (1, 23)),
            "6": make_task("核对装订页码", PRINT_SHOP, 2, 5, (4, 23), requires=("2",)),
            "7": make_task("组装展示模型", DORM_4, 4, 8, (6, 26), requires=("3",)),
            "8": make_task("交接已装订讲稿", CANTEEN, 1, 7, (10, 28), requires=("6",)),
            "9": make_task("取备用充电宝", DORM_2, 1, 2, (0, 24)),
            "10": make_task("交回借用包装", PARCEL_STATION, 1, 3, (10, 26), requires=("3",)),
            "11": make_task("完成投影试讲", DORM_4, 3, 8, (13, 28), requires=("1", "7")),
            "12": make_task("合练展示衔接", CANTEEN, 3, 9, (16, 28), requires=("8",)),
        },
    },
}
