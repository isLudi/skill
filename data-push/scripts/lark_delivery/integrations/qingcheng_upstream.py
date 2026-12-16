"""Verify Qingcheng producer stage artifacts and Base write/readback evidence."""
import hashlib
import json
import re


def read_stage_log(directory, upstream, row, task_names):
    doc = json.loads((directory / "execution.json").read_text(encoding="utf-8"))
    scope = doc["scope"]
    if (any(scope.get(key) != upstream[key] for key in ("project_id", "menu_id", "task_id", "nezha_task_id"))
            or scope.get("execution_id") != row["id"]
            or doc["identity"].get("name") != upstream["owner"]
            or doc["diagnostic"].get("classification") != "execution_success"
            or doc["execution"].get("id") != row["id"]
            or doc["execution"].get("status") != 6
            or doc["execution_detail"].get("status") != 6
            or json.loads(doc["execution"]["runConfig"]).get("execFileId") != upstream["exec_file_id"]):
        raise ValueError("Tiangong2 execution identity, version/file or outcome differs")
    stages = doc["stages"]
    if (not stages or stages[-1]["metadata"].get("statusDesc") != "success"
            or any(stage["metadata"].get("statusDesc") not in {"failed", "success"}
                   or stage["metadata"].get("taskId") != upstream["nezha_task_id"] for stage in stages)):
        raise ValueError("Qingcheng upstream stages incomplete")
    stage = stages[-1]
    path = (directory / stage["log_file"]).resolve()
    suffixes = tuple(f"_{name}.log" for name in task_names)
    if not path.is_relative_to(directory.resolve()) or not path.name.endswith(suffixes):
        raise ValueError("Qingcheng stage log path or task differs")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != stage["log_sha256"]:
        raise ValueError("Qingcheng stage log Hash mismatch")
    log = raw.decode("utf-8").replace("\r\n", "\n")
    if not re.search(r"exit_code:\s+0\s*\Z", log):
        raise ValueError("Qingcheng stage exit_code is missing or nonzero")
    return log


def qingcheng_evidence(log, task_key, target):
    process = task_key == "qingcheng.process"
    prefix, supported_fields, label = ("process", (33, 50, 51, 56), "过程") if process else ("conversion", (31, 48, 49), "转化")
    manifests = [json.loads(row) for row in re.findall(r"^" + prefix + r"表快照清单：(\{[^\r\n]+\})$", log, re.M)]
    if not manifests or any(manifest != manifests[0] for manifest in manifests[1:]):
        raise ValueError("missing or inconsistent Qingcheng snapshot manifest")
    manifest = manifests[0]
    fields = manifest.get("field_count")
    if type(fields) is not int or fields not in supported_fields:
        raise ValueError("unreviewed Qingcheng snapshot field count")
    required = (
        f"目标字段校验通过：{fields}个字段",
        "写入前清空回读确认：0条",
        "新记录回读校验通过",
    )
    targets = re.findall(r"^目标多维表格校验通过：table_id=(\w+)\s*$", log, re.M)
    if (
        any(marker not in log for marker in required)
        or (process and targets != [target])
        or (targets and set(targets) != {target})
        or not re.search(r"^SUCCESS: 青橙项目部.*" + label + r"数据.*回读通过\s*$", log, re.M)
        or not re.search(r"exit_code:\s+0\s*\Z", log)
    ):
        raise ValueError("incomplete Qingcheng Base write/readback evidence")
    periods = manifest["periods"]
    total = manifest["row_count"]
    if (
        manifest.get("field_count") != fields
        or len(periods) != 2
        or type(total) is not int
        or total <= 0
        or sum(row["row_count"] for row in periods.values()) != total
        or any(
            not re.fullmatch(r"\d{8}期", name)
            or sum(row["channel_counts"].values()) != row["row_count"]
            or len(row["snapshots"]) != 1
            for name, row in periods.items()
        )
        or re.findall(r"^新记录创建完成：(\d+)条\s*$", log, re.M) != [str(total)]
        or re.findall(r"^最终回读校验通过：(\d+)条\s*$", log, re.M) != [str(total)]
    ):
        raise ValueError("Qingcheng snapshot and Base row counts disagree")
    return {"total": total, "periods": periods, "field_count": fields}
