"""Market channel reports, including Zhu Doctor IP's weekend slots."""
from lark_delivery.common.batch_runner import Batch, main

CHANNELS = ("bstation_grade9_advisor", "bstation_grade9_supervisor", "douyin_advisor_bundle",
            "grade9_supervisor_bundle", "high_school_supervisor_bundle",
            "localization_advisor_bundle", "supervisor_chenruichun")
ZHU_IP = "supervisor_chenruichun"


class MarketChannelReportsBatch(Batch):
    def plan(self, at):
        return [job for job in super().plan(at)
                if job.name != ZHU_IP
                or job.slot.hour in ((14, 18, 22) if job.slot.weekday() >= 5 else (14, 19))]


def dispatch(job):
    from lark_delivery.cli import main as channel
    return channel(["run", "--confirm-send"], bound_channel="market_consultant/" + job.name)


BATCH = MarketChannelReportsBatch("Codex-Lark-Market-ChannelReports", "market_consultant", tuple(range(7)), {
    "14:00": [(name, 0, 51) for name in CHANNELS],
    "18:00": [(ZHU_IP, 0, 51)],
    "19:00": [(name, 0, 51) for name in CHANNELS],
    "22:00": [(ZHU_IP, 0, 51)],
}, dispatch)

if __name__ == "__main__":
    raise SystemExit(main(BATCH))
