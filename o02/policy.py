"""Retry and budget rules. The code enforces them; the model only sees the final result of each call."""
import random
import time


class Transient(Exception):
    """May work if tried again: timeout, 503, rate limit."""

    def __init__(self, code, retry_after=0.0):
        super().__init__(code)
        self.code, self.retry_after = code, retry_after


class Permanent(Exception):
    """Will fail the same way every time: not found, invalid input, forbidden."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class NotYet(Exception):
    """Refused only because an earlier step is missing: do not retry now, allow it after that step."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


class Budget:
    def __init__(self, tool_calls, tokens, seconds, clock=time.monotonic):
        self.max_calls, self.max_tokens, self.clock = tool_calls, tokens, clock
        self.calls = self.tokens = 0
        self.deadline = clock() + seconds

    def exhausted(self):
        if self.calls >= self.max_calls:
            return f"tool calls {self.calls}/{self.max_calls}"
        if self.tokens >= self.max_tokens:
            return f"tokens {self.tokens}/{self.max_tokens}"
        if self.clock() >= self.deadline:
            return "time limit reached"
        return None


class Executor:
    """Runs tool calls: bounded retry with backoff, one idempotency key per effect, a breaker per tool."""

    TRIES = 3
    BREAKER = 2  # calls of one tool that used up all their tries before the tool is left alone

    def __init__(self, service, budget, log, base=0.5, sleep=time.sleep, rand=random.random):
        self.service, self.budget, self.log = service, budget, log
        self.base, self.sleep, self.rand = base, sleep, rand
        self.permanent, self.gave_up, self.delays = {}, {}, []
        self.unconfirmed = {}  # calls that used up their tries: maybe done, maybe not

    def call(self, name, args):
        order_id = str(args.get("order_id", ""))
        label = f"{name}({order_id})"
        key = f"{name}:{order_id}"  # made by code, so a repeat from the model or a retry reuses it
        if key in self.permanent:
            self.log(f"{label}: not sent, it already failed permanently")
            return {"ok": False, "kind": "permanent", "code": self.permanent[key]}
        if self.gave_up.get(name, 0) >= self.BREAKER:
            self.log(f"{label}: not sent, breaker open for {name}")
            return {"ok": False, "kind": "unavailable", "code": "breaker_open"}
        for attempt in range(1, self.TRIES + 1):
            reason = self.budget.exhausted()
            if reason:
                self.log(f"{label}: not sent, budget exhausted: {reason}")
                return {"ok": False, "kind": "budget", "code": reason}
            self.budget.calls += 1
            try:
                data = self.service.run(name, args, key)
            except Transient as error:
                self.log(f"{label} attempt {attempt}/{self.TRIES}: TRANSIENT {error.code}")
                if attempt == self.TRIES:
                    break
                delay = max(self.base * 2 ** (attempt - 1) + self.rand() * self.base / 2, error.retry_after)
                if self.budget.clock() + delay >= self.budget.deadline:
                    self.log(f"{label}: no retry, waiting {delay:.2f}s would pass the time limit")
                    self.unconfirmed[key] = "time_limit"
                    return {"ok": False, "kind": "budget", "code": "time limit"}
                self.log(f"{label}: wait {delay:.2f}s, then retry with the same key {key}")
                self.delays.append(delay)
                self.sleep(delay)
            except NotYet as error:
                self.log(f"{label} attempt {attempt}: NOT YET {error.code}, no retry now, allowed later")
                return {"ok": False, "kind": "not_yet", "code": error.code}
            except Exception as error:  # anything unknown is not retried
                code = getattr(error, "code", type(error).__name__)
                self.log(f"{label} attempt {attempt}: PERMANENT {code}, no retry")
                self.permanent[key] = code
                return {"ok": False, "kind": "permanent", "code": code}
            else:
                self.log(f"{label} attempt {attempt}: ok{' (already done, no second effect)' if data.get('replayed') else ''}")
                self.unconfirmed.pop(key, None)
                return {"ok": True, "data": data}
        self.gave_up[name] = self.gave_up.get(name, 0) + 1
        self.unconfirmed[key] = "retries_used_up"
        self.log(f"{label}: gave up, outcome not confirmed")
        return {"ok": False, "kind": "transient", "code": "retries_used_up"}
