"""Tuesday to Thursday, with the special reports at lunch only."""
from lark_delivery.common.batch_runner import Batch, main
from qingcheng_batch_dispatch import dispatch

REGULAR = (("process", 0, 51), ("partner_process", 0, 51))
BATCH = Batch("Codex-Lark-Qingcheng-Process", "qingcheng", (1, 2, 3), {
    "13:50": (*REGULAR, ("special_process", 0, 51)),
    "17:50": REGULAR,
    "21:50": REGULAR,
}, dispatch)

if __name__ == "__main__":
    raise SystemExit(main(BATCH))
