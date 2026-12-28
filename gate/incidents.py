"""Eight new incidents with large logs. Same services and cause names as o01, seeded so every run is identical."""
import random

SYSTEMS = ["gateway", "orders", "payments", "database", "queue"]
LINES_PER_SERVICE = 250

# ordinary traffic; {n} and {m} vary so the lines are not literally identical
ROUTINE = ["INFO request {n} completed in {m}ms status=200", "INFO health check ok uptime={n}s",
           "INFO cache hit ratio 0.{m}", "DEBUG worker {m} picked up job {n}", "INFO connection {n} closed by peer"]
# failures that always happen and mean nothing on their own
BACKGROUND = {
    "gateway": "ERROR client {n} closed connection before response",
    "orders": "ERROR validation failed for cart {n}: empty",
    "payments": "ERROR card declined by issuer ref={n}",
    "database": "WARN checkpoint {n} took {m}ms",
    "queue": "WARN message {n} redelivered once",
}

# id, alerting service, alert, root service, cause, cause lines (early), symptom lines (near the alert)
CASES = [
    ("g1", "gateway", "gateway: checkout error rate 30%", "payments", "expired_certificate",
     {"payments": ["ERROR TLS handshake with card network failed: certificate has expired"]},
     {"gateway": ["ERROR POST /checkout upstream orders returned 502"],
      "orders": ["ERROR payment call returned 502"]}),
    ("g2", "gateway", "gateway: p99 latency 11s", "database", "slow_query",
     {"database": ["WARN query SELECT * FROM carts WHERE session=$1 took 9400ms, sequential scan"]},
     {"gateway": ["WARN upstream orders responded in 10800ms"], "orders": ["WARN database call took 9500ms"]}),
    ("g3", "orders", "orders: jobs are not being processed", "queue", "disk_full",
     {"queue": ["ERROR cannot persist message: No space left on device"]},
     {"orders": ["ERROR publish to queue timed out"]}),
    ("g4", "orders", "orders: 5xx rate rising", "orders", "bad_deploy",
     {"orders": ["INFO deploy 9.1.0 finished", "ERROR KeyError 'currency' in OrderBuilder.total (added in 9.1.0)"]},
     {"gateway": ["ERROR upstream orders returned 500"]}),
    ("g5", "payments", "payments: cannot reach database", "orders", "connection_pool_exhausted",
     {"orders": ["INFO config changed: db_pool_max 30 -> 300", "WARN db pool size 281 and growing"]},
     {"payments": ["ERROR timeout acquiring database connection"],
      "database": ["ERROR too many connections: 300 of 300 in use, 281 of them from client orders"]}),
    ("g6", "gateway", "gateway: 502 for all order routes", "gateway", "config_change",
     {"gateway": ["INFO config reloaded: route /orders upstream set to orders-blue:8080"]},
     {"gateway": ["ERROR upstream orders-blue:8080 connection refused"],
      "orders": ["WARN request rate dropped to near zero"]}),
    ("g7", "payments", "payments: restarts every few minutes", "payments", "memory_leak",
     {"payments": ["WARN heap 1.6GB and rising after each request"]},
     {"payments": ["ERROR process killed: out of memory"], "orders": ["ERROR payment call connection reset"]}),
    ("g8", "database", "database: CPU 98%", "gateway", "traffic_spike",
     {"gateway": ["WARN incoming requests 35x normal from one client retrying POST /checkout"]},
     {"database": ["WARN active connections 190, queries queueing"],
      "orders": ["WARN request queue length 700"]}),
]


def logs(case, system):
    rng = random.Random(f"{case[0]}/{system}")
    entries = []
    for _ in range(LINES_PER_SERVICE):
        template = BACKGROUND[system] if rng.random() < 0.08 else rng.choice(ROUTINE)
        entries.append((rng.uniform(0, 3600), template.format(n=rng.randint(1000, 99999), m=rng.randint(10, 99))))
    for line in case[5].get(system, []):  # the cause can be long before the alert
        entries.append((rng.uniform(300, 3000), line))
    for line in case[6].get(system, []):
        entries += [(rng.uniform(3200, 3600), line) for _ in range(4)]
    return [f"{9 + int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{int(t % 60):02d} {line}"
            for t, line in sorted(entries)]
