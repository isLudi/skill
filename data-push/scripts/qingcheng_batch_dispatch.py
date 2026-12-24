"""Keep the original per-runner locks, audience paths and report verdicts."""
from importlib import import_module

from qingcheng_terminal import CLEAN


def dispatch(job):
    audience = {"transformation_dept": "dept", "transformation": "standard"}.get(job.name)
    runner = import_module("run_qingcheng_" + ("transformation" if audience else job.name))
    options = {"now": job.slot}
    accepted = CLEAN
    if audience:
        options.update(confirm_send=True, audience=audience)
        accepted = CLEAN | {"skipped_no_conversion_data", "skipped_not_in_window"}
        scope = runner.run_scope(runner.BATCH_CONFIG, job.name + "_batch", audience)
        lock = runner._single_instance(audience)
    else:
        if job.name == "process":
            options.update(confirm_send=True)
            config = runner.BATCH_CONFIG
        elif job.name == "special_process":
            config = runner.CONFIG
        else:
            config = runner.CONFIG_PATH
        scope = runner.run_scope(config, job.name + "_batch")
        lock = runner._single_instance()
    with scope as log:
        log.event("run_started", confirmed=True, slot=job.slot.isoformat())
        with lock:
            result = runner.run(**options)
        log.adopt(result)
        failed = not log.outcomes or any(item["status"] not in accepted for item in log.outcomes.values())
        log.exit_code = int(failed)
        log.event("run_needs_attention" if failed else "run_finished")
        return log.exit_code
