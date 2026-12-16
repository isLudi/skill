"""Independent channel retry and snapshot policies for one market slot."""
from ...common.push_errors import permanent_error


class StoppedChannels(dict):
    def __init__(self, slot, emit):
        super().__init__()
        self.slot = slot
        self.emit = emit
        self.reloaded = False

    def replacement(self, reason, cfg, resolve):
        """Allow one already-approved local rotation. Never poll the old binding."""
        if not self.reloaded and permanent_error(reason) == "release_mismatch":
            self.reloaded = True
            try:
                latest = resolve(cfg, self.slot)
            except (OSError, ValueError, KeyError, TypeError):
                return None
            if latest != cfg:
                return latest
        return None

    def check(self, reason, channel):
        category = permanent_error(reason)
        if category:
            self[channel] = category
            self.emit("retry_stopped", category=category, channel=channel, slot=self.slot.isoformat())
        return bool(category)


def rev_consensus(contexts):
    """Split prepared contexts into the consistent majority and the deviants.

    Every channel in one group must describe the same Base snapshot, so a
    channel whose read disagrees is not safe to send next to the others. The
    former behaviour aborted the whole round; the group is now held to the
    revision shared by the most channels (the first prepared channel breaks a
    tie) and only the deviants are dropped.
    """
    grouped = {}
    for context in contexts:
        grouped.setdefault(context["raw_read_audit"]["rev"], []).append(context)
    if len(grouped) < 2:
        return list(contexts), []
    top = max(len(items) for items in grouped.values())
    winners = [rev for rev, items in grouped.items() if len(items) == top]
    keep = contexts[0]["raw_read_audit"]["rev"] if len(winners) > 1 else winners[0]
    agreed = [c for c in contexts if c["raw_read_audit"]["rev"] == keep]
    deviant = [c for c in contexts if c["raw_read_audit"]["rev"] != keep]
    return agreed, deviant
