import json

from diff_rmqa import compare
from prepare_rmqa import ROOT, load_export


SNAPSHOT = ROOT / "data/rmqa_2027_published.json"
PROGRESS = ROOT / "data/rmqa_2027_history.json"


def history_batch(snapshot, next_id):
    if type(next_id) is not int or not 0 <= next_id <= 490:
        raise ValueError("历史答疑 next_id 必须是 0 到 490 的整数")
    if not next_id:
        return {}, 0

    remaining = max(0, next_id - 30)
    batch = {}
    for number in range(next_id, remaining, -1):
        key = str(number)
        if key not in snapshot:
            raise ValueError(f"发布快照缺少 QA{key}，停止回补以免跳过答疑")
        batch[key] = snapshot[key]
    return batch, remaining


def load_history():
    state = json.loads(PROGRESS.read_text(encoding="utf-8"))
    batch, remaining = history_batch(load_export(SNAPSHOT), state["next_id"])
    return compare({}, batch), remaining
