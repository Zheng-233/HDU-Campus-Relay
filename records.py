"""每关个人最佳成绩的本地保存和读取。"""

from contextlib import contextmanager
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


RECORDS_PATH = Path(__file__).resolve().with_name("records.json")


class RecordDataError(ValueError):
    """纪录文件存在，但内容无法作为合法的成绩表读取。"""


@contextmanager
def record_lock(path):
    # 两个游戏窗口同时打开时，串行执行纪录文件的读取和更新。
    lock_path = path.with_name(f".{path.name}.lock")
    with lock_path.open("a+b") as lock_file:
        if os.name == "nt":
            import msvcrt
            lock_file.seek(0)
            msvcrt.locking(lock_file.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        yield


def read_records(path):
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (json.JSONDecodeError, UnicodeError) as error:
        raise RecordDataError(f"{path.name} 不是可读取的 UTF-8 成绩文件") from error

    if not isinstance(saved, dict):
        raise RecordDataError(f"{path.name} 的成绩表格式有误")

    for level_id, record in saved.items():
        if not isinstance(record, dict):
            raise RecordDataError(f"第 {level_id} 关的纪录格式有误")
        points = record.get("points")
        elapsed = record.get("elapsed")
        if type(points) is not int or type(elapsed) is not int or points < 0 or elapsed < 0:
            raise RecordDataError(f"第 {level_id} 关的分数或用时无效")

    return saved


def load_records(path=RECORDS_PATH):
    with record_lock(path):
        return read_records(path)


def write_records(path, saved):
    # 先完整写好临时文件，再替换旧纪录，避免保存中断留下半份 JSON。
    temp = NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with temp:
            json.dump(saved, temp, ensure_ascii=False, indent=2)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def update_best(level_id, points, elapsed, path=RECORDS_PATH):
    """用本局成绩尝试刷新指定关卡的个人纪录。"""
    with record_lock(path):
        saved = read_records(path)
        best = saved.get(level_id)
        if best and (points, -elapsed) <= (best["points"], -best["elapsed"]):
            return False
        saved[level_id] = {"points": points, "elapsed": elapsed}
        write_records(path, saved)
        return True


def save_result(level_id, state):
    """只保存准时签到的成绩，返回是否刷新纪录和可能的错误信息。"""
    if state["status"] != "success":
        return False, None
    try:
        return update_best(level_id, state["points"], state["elapsed"]), None
    except (OSError, RecordDataError) as error:
        return False, str(error)
