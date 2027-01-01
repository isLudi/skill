"""Default to a no-send preview. Additional commands: simulate, plan, ocr IMAGE.png."""
from datetime import datetime, timedelta
import os
from pathlib import Path
import sys

os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PYTHONUTF8"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lark_delivery.cli import main
from lark_delivery.common.runtime import ensure_console_streams
from lark_delivery.core import catalog
from lark_delivery.domains.market_consultant import douyin_after_refund as report
from lark_delivery.domains.market_consultant import douyin_slots as slots
from lark_delivery.domains.market_consultant.douyin_dashboard import TZ, current_period, friday, render


def run(argv):
    if Path(sys.executable).name.lower() != "pythonw.exe":
        print("请使用本机配置对应的 pythonw.exe")
        return 2
    config = catalog.load_channel(report.KEY)
    report.validate_definition(config)
    if argv in (["verify-history"], ["verify-local"], ["export-history", "--confirm-export"],
                ["import-history", "--confirm-import"]):
        from lark_delivery.domains.market_consultant.douyin_handoff import execute
        return execute(config, argv[0])
    if argv == ["check-host"]:
        from lark_delivery.domains.market_consultant.douyin_handoff import check_host
        return check_host(config)
    if argv in (["task-plan"], ["register-disabled", "--confirm-register"],
                ["enable", "--confirm-enable", "--confirm-source-stopped"]):
        from lark_delivery.domains.market_consultant.douyin_task import task
        return task(config, Path(__file__).resolve(), argv[0])
    if argv == ["simulate"]:
        return report.simulate(config)
    if argv == ["plan"]:
        for i in range(7):
            day = datetime.now(TZ).date() + timedelta(days=i)
            times = slots.draw(config, day)
            if times:
                print(day, friday(day), "模拟时刻", *(t.strftime("%H:%M") for t in times))
        return 0
    if len(argv) == 2 and argv[0] == "ocr":
        from lark_delivery.domains.market_consultant.douyin_ocr import read_image
        period = current_period()
        print(render(config, period, read_image(argv[1], config, period)))
        return 0
    if argv and argv[0] not in ("preview", "describe", "dry-run", "preflight", "run", "preflight-now", "send-now"):
        print("可用命令为 preview、describe、dry-run、ocr PNG、plan、simulate、task-plan、preflight、run、"
              "preflight-now、send-now、verify-history、verify-local、export-history、import-history")
        return 2
    return main(argv or ["preview"], bound_channel="market_consultant/douyin_after_refund")


if __name__ == "__main__":
    ensure_console_streams()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        raise SystemExit(run(sys.argv[1:]))
    except Exception as error:
        print(str(error) if isinstance(error, report.ReportError) else type(error).__name__, file=sys.stderr)
        raise SystemExit(1)
