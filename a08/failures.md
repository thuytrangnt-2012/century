# Phân loại lỗi

| loại lỗi | số lần | trace | ví dụ | ca đánh giá |
|---|---|---|---|---|
| budget_overrun | 1 | fcf8daff | used 10903 tokens with a limit of 3000 | `case_budget_overrun` |
| model_timeout | 1 | 5885b142 | model call failed with TimeoutExpired after 3051 ms | `case_model_timeout` |
| stopped_api_error | 1 | 5885b142 | stopped after 1 turns; without verdict: ['test_login', 'test_discount', 'test_products', 'test_stock'] | `case_model_timeout` |
| stopped_max_turns | 1 | 75fe61ff | stopped after 2 turns; without verdict: ['test_products', 'test_stock'] | `case_max_turns` |
| verdict_without_evidence | 4 | 75955174 | test_discount judged before any tool looked at it | `case_verdict_without_evidence` |
| wrong_verdict | 2 | 75955174 | test_products judged locator_outdated, expected ['api_error'] | `case_wrong_verdict` |
