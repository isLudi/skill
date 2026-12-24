"""Daily KOC and afternoon volume."""
from lark_delivery.common.batch_runner import Batch, main
from lark_delivery.paths import CONFIG_ROOT

KOC = {"self_incubated_koc_5": "scheduled_push.json",
       "business_koc_math": "business_koc_math_scheduled_push.json"}
VOLUME = ("app_volume", "outbound_volume")


def dispatch(job):
    if job.name in KOC:
        from lark_delivery.domains.market_consultant import scheduler
        cfg = scheduler.load_config(CONFIG_ROOT / KOC[job.name])
        if cfg["channel_id"] != job.name:
            raise ValueError("KOC schedule points at another channel")
        return scheduler.run_logged(cfg)
    from lark_delivery.cli import main as channel
    return channel(["run", "--confirm-send"], bound_channel="market_consultant/" + job.name)


BATCH = Batch("Codex-Lark-Market-KOC-Volume", "market_consultant", tuple(range(7)), {
    "13:20": [(name, 0, 31) for name in KOC],
    "17:20": [(name, 0, 31) for name in (*KOC, *VOLUME)],
}, dispatch)

if __name__ == "__main__":
    raise SystemExit(main(BATCH))
