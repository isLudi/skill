"""Friday through Monday, with a separate 13:52 standard gate."""
from lark_delivery.common.batch_runner import Batch, main
from qingcheng_batch_dispatch import dispatch

BATCH = Batch("Codex-Lark-Qingcheng-Transformation", "qingcheng", (4, 5, 6, 0), {
    "13:50": (("transformation_dept", 0, 53), ("transformation", 2, 53)),
    "17:52": (("transformation", 0, 53),),
    "21:52": (("transformation", 0, 53),),
}, dispatch)

if __name__ == "__main__":
    raise SystemExit(main(BATCH))
