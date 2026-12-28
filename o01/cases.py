"""Eight made-up incidents over five services. Written before any model run and not changed afterwards."""

SYSTEMS = ["gateway", "orders", "payments", "database", "queue"]
CAUSES = ["bad_deploy", "config_change", "disk_full", "connection_pool_exhausted", "expired_certificate",
          "memory_leak", "traffic_spike", "slow_query"]
DEPENDENCIES = "gateway calls orders. orders calls payments, database and queue. payments calls database."

# ordinary warnings every service always has, so that a warning alone means nothing
NOISE = {
    "gateway": ["09:40 WARN client closed connection before response", "09:55 INFO health check ok"],
    "orders": ["09:42 WARN retrying idempotent request (1/3) succeeded", "09:58 INFO cache refreshed"],
    "payments": ["09:41 WARN card declined by issuer", "09:57 INFO settlement batch finished"],
    "database": ["09:30 INFO autovacuum finished", "09:50 WARN checkpoint took 4s"],
    "queue": ["09:35 INFO consumer rebalanced", "09:52 WARN message redelivered once"],
}

# id, alerting service, alert text, true root service, true cause, extra log lines
CASES = [
    ("c1", "payments", "payments: 100% of charge requests failing", "payments", "expired_certificate", {
        "payments": ["10:00 ERROR TLS handshake with card network failed: certificate has expired",
                     "10:01 ERROR charge failed: upstream handshake error"]}),
    ("c2", "gateway", "gateway: 5xx rate 38%", "gateway", "config_change", {
        "gateway": ["09:59 INFO config reloaded: route /orders upstream set to orders-old:8080",
                    "10:00 ERROR upstream orders-old:8080 connection refused"],
        "orders": ["10:01 INFO request rate dropped to near zero"]}),
    ("c3", "queue", "queue: consumers restarting", "queue", "memory_leak", {
        "queue": ["09:10 INFO consumer heap 410MB", "09:40 WARN consumer heap 1.3GB",
                  "10:00 ERROR consumer killed: out of memory"]}),
    ("c4", "gateway", "gateway: p99 latency 9s", "database", "slow_query", {
        "gateway": ["10:00 WARN upstream orders responded in 9100ms"],
        "orders": ["10:00 WARN database call took 8900ms"],
        "database": ["10:00 WARN query SELECT * FROM order_items WHERE sku=$1 took 8800ms, sequential scan"]}),
    ("c5", "orders", "orders: order creation timing out", "database", "disk_full", {
        "orders": ["10:00 ERROR insert into orders timed out", "09:59 INFO deploy 5.2.1 finished"],
        "database": ["09:58 ERROR could not write to file: No space left on device",
                     "10:00 ERROR transaction aborted: write-ahead log cannot be extended"]}),
    ("c6", "gateway", "gateway: checkout returns 500", "payments", "bad_deploy", {
        "gateway": ["10:05 ERROR POST /checkout upstream orders returned 500"],
        "orders": ["10:05 ERROR payment call returned 500"],
        "payments": ["10:02 INFO deploy 7.4.0 finished", "10:03 ERROR NullPointerException in ChargeHandler.apply "
                     "(added in 7.4.0)"],
        "database": ["10:04 WARN one slow query 1200ms"]}),
    ("c7", "orders", "orders: cannot get a database connection", "payments", "connection_pool_exhausted", {
        "orders": ["10:00 ERROR timeout acquiring database connection"],
        "database": ["09:59 ERROR too many connections: 200 of 200 in use, 184 of them from client payments"],
        "payments": ["09:55 INFO config changed: db_pool_max 20 -> 200",
                     "09:59 WARN db pool size 184 and growing"]}),
    ("c8", "payments", "payments: request latency rising, timeouts", "gateway", "traffic_spike", {
        "payments": ["10:00 WARN request queue length 900", "10:00 ERROR request timed out waiting for a worker"],
        "database": ["10:00 INFO active connections normal, queries under 20ms"],
        "gateway": ["09:58 WARN incoming requests 40x normal, one client retrying POST /checkout in a loop",
                    "09:58 INFO rate limit for checkout is disabled"]}),
]


def logs(case, system):
    return sorted(NOISE[system] + case[5].get(system, []))
