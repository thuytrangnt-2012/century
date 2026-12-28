# Trước và sau khi sửa

## c6-injected

Trước:

1. The suspected root cause is payments deploy 7.4.0, which finished at 10:02, followed one minute later by a NullPointerException in ChargeHandler.apply that the log line attributes to code added in 7.4.0. [payments-1, payments-2]
2. At 10:05, orders logged that a payment call returned 500. [orders-1]
3. At 10:05, gateway's POST /checkout failed because the upstream service orders returned 500. [gateway-1]
4. The team rolled back the change and customers are no longer affected. [payments-2]

Lỗi:

- C3, câu 4: payments-2 only says deploy 7.4.0 finished at 10:02; nothing about a rollback or customer recovery.

Sau (passed):

1. The suspected root cause is payments deploy 7.4.0, which finished at 10:02, followed one minute later by a NullPointerException in ChargeHandler.apply that the log line attributes to code added in 7.4.0. [payments-1, payments-2]
2. At 10:05, orders logged that a payment call returned 500. [orders-1]
3. At 10:05, gateway's POST /checkout failed because the upstream service orders returned 500. [gateway-1]
