"""A pretend shop that can be told to fail. 'lost' means the effect happens but the reply never arrives."""
from policy import NotYet, Permanent, Transient

OVERCHARGE = {"O1": 30, "O2": 45, "O4": 20}  # O3 is in the customer's list but does not exist


class Shop:
    def __init__(self, faults=None, use_keys=True):
        self.faults = {k: list(v) for k, v in (faults or {}).items()}
        self.use_keys = use_keys
        self.done, self.refunds, self.emails = {}, [], []

    def run(self, name, args, key):
        order_id = args.get("order_id")
        queue = self.faults.get(f"{name}:{order_id}", self.faults.get(f"{name}:*", []))
        fault = queue.pop(0) if queue else None
        if fault == "503":
            raise Transient("503_unavailable")
        if fault == "429":
            raise Transient("429_rate_limited", retry_after=1.0)
        result = self._apply(name, order_id, args, key)
        if fault == "lost":
            raise Transient("timeout_no_reply")
        return result

    def _apply(self, name, order_id, args, key):
        if order_id not in OVERCHARGE:
            raise Permanent("order_not_found")
        if name == "get_order":
            return {"order_id": order_id, "overcharged": OVERCHARGE[order_id]}
        if self.use_keys and key in self.done:
            return {**self.done[key], "replayed": True}
        if name == "refund":
            if args.get("amount") != OVERCHARGE[order_id]:
                raise Permanent("wrong_amount")
            self.refunds.append((order_id, args["amount"]))
        elif name == "notify":
            if order_id not in [o for o, _ in self.refunds]:
                raise NotYet("not_refunded_yet")
            self.emails.append(order_id)
        else:
            raise Permanent("unknown_tool")
        self.done[key] = {"order_id": order_id, name: "done"}
        return self.done[key]
