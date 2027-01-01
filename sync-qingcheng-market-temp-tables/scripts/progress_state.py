"""Best-effort, runtime-only progress between the workflow and its event worker."""
from __future__ import annotations

import json
import logging
import os
import time
from pathlib import Path
from typing import Any


STAGE_LABELS = {
    "discover": "读取群消息并识别附件",
    "download": "下载来源附件",
    "validate_source": "读取工作簿并检查来源数据",
    "rebuild": "合并累计数据并生成工作簿",
    "recalculate": "Excel 公式重算",
    "validate_candidate": "校验候选工作簿",
    "apply_check": "核对来源及待写入工作簿",
    "apply_write": "备份、更新并校验本地工作簿",
    "upload_check": "核对上传来源与本地回执",
    "platform_import": "大航海上传流程（含登录与校验）",
    "upload_finalize": "核验导入结果并更新来源基线",
}


def write_progress(path: Path | None, stage: str, family_id: str | None = None) -> None:
    if path is None:
        return
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps({"stage": stage, "family_id": family_id,
                                         "epoch": time.time()}), encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        logging.getLogger(__name__).warning("Could not record workflow progress", exc_info=True)


def read_progress(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict) and value.get("stage") in STAGE_LABELS:
            return value
    except (OSError, ValueError):
        pass
    return None


def progress_label(value: dict[str, Any]) -> str:
    return STAGE_LABELS[value["stage"]]
