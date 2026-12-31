# S05: quyền và mức tự do của từng script (skill safe-deploy)

Bổ sung cho [bản S05 đã nộp](https://docs.google.com/document/d/1pRA0gSa2xp7imc_-eQNpsfzLfNHB7Me36-nJbllSSJg/edit): bảng quyền đã có, còn thiếu mức tự do.

Mức tự do = agent được tự quyết bao nhiêu khi chạy: **thấp** (chỉ đúng một lệnh, đúng cờ), **vừa** (chọn tham số trong
danh sách đóng), **cao** (tự viết cách làm). Việc càng khó hoàn tác thì mức tự do càng thấp.

| Script / thao tác | Mức tự do của agent | Agent được tự chọn gì | Phạm vi quyền | Cưỡng chế bởi |
|---|---|---|---|---|
| `scripts/deploy.py` chỉ xem kế hoạch | vừa | `--env` trong `dev`, `staging`, `production` | allow, không thay đổi gì | hook + argparse |
| `scripts/deploy.py --apply` cho dev, staging | thấp | chỉ `--env`; phải xem kế hoạch trước | ask, người duyệt từng lần | hook + `permissions.ask` |
| `scripts/deploy.py --apply` cho production | không có | không gì cả, người tự chạy | deny | hook + script đòi terminal |
| `.claude/hooks/guard.py` | không có | agent không gọi và không sửa được | harness tự chạy trước mỗi lệnh Bash | `permissions.deny` cho `Edit(./.claude/**)` |
| Viết lệnh deploy riêng | không có | SKILL.md cấm | deny với lệnh chứa `deploy.py` sai mẫu | hook |

Hạn chế đã biết: lệnh cố tình né (`python dep*.py`) lọt qua hook; lúc đó còn hỏi quyền mặc định và kiểm tra terminal
của script.
