# Bằng chứng token

RUN 2026-12-28 14:27:34 | Python 3.15.3 | mcp 1.30.0
TOKEN length=37 sha256=dd6f0a9bccd4 (value never written)

## Đầu vào có chứa token

| Đường lộ | Trước khi che |
|---|---|
| Người dùng dán token vào `search_issues.query` | tham số chính là token |
| Token nằm vắt qua mốc cắt 40 ký tự của audit | 20 ký tự đệm + token |
| Backend trả lỗi kèm header `Authorization` | lỗi gốc chứa token: True |

Lỗi gốc, đã thay token bằng `<TOKEN>` để ghi ra đây:

    502 from backend. Request headers: Authorization: Bearer <TOKEN>

## Kết quả quét đầu ra

| Nơi quét | Số ký tự | Token đầy đủ | Mảnh 8 ký tự | Số chỗ `[REDACTED]` |
|---|---|---|---|---|
| host trace | 2160 | 0 | 0 | 3 |
| audit.log | 973 | 0 | 0 | 2 |
| tool replies | 832 | 0 | 0 | 1 |
| server stderr | 561 | 0 | 0 | 0 |

## Các dòng đã bị che

```
audit.log: {"ts": 1798442855, "tool": "search_issues", "target": "[REDACTED]", "decision": "allow"}
audit.log: {"ts": 1798442855, "tool": "search_issues", "target": "xxxxxxxxxxxxxxxxxxxx[REDACTED]", "decision": "allow"}
tool replies: Error executing tool update_issue_status: 502 from backend. Request headers: Authorization: Bearer [REDACTED]
```
