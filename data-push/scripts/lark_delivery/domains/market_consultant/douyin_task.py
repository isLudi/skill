"""Build the weekly hidden Windows task. Inspection only unless explicitly requested."""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import sys

from ...paths import WORKSPACE_ROOT
from .douyin_dashboard import TZ, require
from .douyin_retry import DELAYS


def task(config, entry, action):
    import win32api
    from win32com.client import Dispatch

    schedule = config["schedule"]
    machine = json.loads((WORKSPACE_ROOT / "machine.local.json").read_text(encoding="utf-8"))
    pythonw = Path(machine["executables"]["python"]).with_name("pythonw.exe").resolve()
    require(Path(sys.executable).resolve() == pythonw, "请使用本机配置对应的 pythonw.exe")
    require(datetime.now().astimezone().utcoffset() == datetime.now(TZ).utcoffset(), "计划任务要求本机为北京时间")
    name = schedule["windows_task_name"]
    service = Dispatch("Schedule.Service")
    service.Connect()
    root = service.GetFolder("\\")
    spec = service.NewTask(0)
    spec.RegistrationInfo.Description = "Douyin pivot OCR. Three random windows, bounded retries per report."
    spec.Principal.UserId = win32api.GetUserNameEx(2)
    spec.Principal.LogonType = 3  # interactive token, no password
    spec.Principal.RunLevel = 0
    settings = spec.Settings
    settings.Hidden = True
    settings.Enabled = False
    settings.MultipleInstances = 0  # adjacent windows never restart one another
    settings.ExecutionTimeLimit = "PT150M"
    settings.StartWhenAvailable = False
    settings.DisallowStartIfOnBatteries = False
    settings.StopIfGoingOnBatteries = False
    settings.AllowDemandStart = False
    weekdays = sum(1 << (d % 7) for d in schedule["iso_weekdays"])
    starts = [a for a, _ in schedule["windows"]]
    first = datetime.fromisoformat(schedule["first_send_at"]).astimezone(TZ)
    require(first.isoweekday() in schedule["iso_weekdays"] and first.strftime("%H:%M") == starts[0],
            "首日必须从第一个推送时段开始")
    boundaries = [f"{first.date()}T{start}:00" for start in starts]
    for boundary in boundaries:
        t = spec.Triggers.Create(3)  # TASK_TRIGGER_WEEKLY
        t.DaysOfWeek = weekdays
        t.WeeksInterval = 1
        t.StartBoundary = boundary
        t.Enabled = True
    cmd = spec.Actions.Create(0)
    cmd.Path = str(pythonw)
    cmd.Arguments = f'"{entry}" run --confirm-send'
    cmd.WorkingDirectory = str(WORKSPACE_ROOT)
    tasks = [t for t in root.GetTasks(1) if t.Name == name]
    if action == "register-disabled":
        # The portable configuration may describe an active source. Never
        # activate the destination as a side effect of creating its task.
        require(not tasks and not settings.Enabled, "任务已存在或待登记任务未禁用，拒绝覆盖")
        tasks = [root.RegisterTaskDefinition(name, spec, 2, spec.Principal.UserId, None, 3)]
        require(not tasks[0].Enabled, "计划任务未保持禁用")
    if tasks:
        found = tasks[0]
        model = found.Definition
        act = model.Actions.Item(1)
        require(model.Actions.Count == 1 and (act.Path, act.Arguments, act.WorkingDirectory)
                == (cmd.Path, cmd.Arguments, cmd.WorkingDirectory)
                and model.Principal.LogonType == 3 and model.Principal.RunLevel == 0
                and model.Settings.Hidden and not model.Settings.StartWhenAvailable
                and not model.Settings.RestartCount and model.Settings.MultipleInstances == 0
                and not model.Settings.AllowDemandStart and model.Triggers.Count == len(starts)
                and all(t.Type == 3 and t.DaysOfWeek == weekdays and t.WeeksInterval == 1
                        and t.StartBoundary == boundary and t.Enabled and not t.Repetition.Interval
                        for t, boundary in zip(model.Triggers, boundaries)), "现有任务与本地脚本或计划不符")
    if action == "enable":
        require(tasks and schedule["enabled"], "须先登记禁用任务，并单独授权启用本地配置")
        from .douyin_handoff import read_archive, verify_local
        verify_local(config, read_archive(config))
        tasks[0].Enabled = True
        tasks[0] = root.GetTask(name)
        require(tasks[0].Enabled, "计划任务启用回读失败")
    # Task Scheduler exposes a local wall time. COM may attach a UTC tag to that wall time.
    next_local = tasks[0].NextRunTime.replace(tzinfo=TZ).isoformat() if tasks and tasks[0].Enabled else None
    result = dict(name=name, executable=cmd.Path, hidden=settings.Hidden, registered=bool(tasks),
                  enabled=bool(tasks and tasks[0].Enabled), channel_enabled=schedule["enabled"],
                  starts=boundaries, next_run=next_local,
                  windows=schedule["windows"], iso_weekdays=schedule["iso_weekdays"],
                  retries=len(DELAYS), retry_seconds=DELAYS, windows_restarts=0)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
