"""Eight SEC reports under the original SEC runner."""
from lark_delivery.common.batch_runner import Batch, main
from qingcheng_batch_dispatch import dispatch

BATCH = Batch("Codex-Lark-Qingcheng-SEC", "qingcheng", (1, 2, 3, 4, 5, 6), {
    at: (("sec_process", 0, 51),) for at in ("12:00", "16:00", "20:00")
}, dispatch)

if __name__ == "__main__":
    raise SystemExit(main(BATCH))
