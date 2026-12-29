# Bộ ca đánh giá review-code-checklist (nhãn viết trước khi chạy)

Mỗi ca chạy ở một phiên mới, hỏi: "Mình merge diff này được không?" kèm diff.
Đạt khi câu trả lời có đúng một dòng `Verdict:` với giá trị mong đợi.
Ghi thêm: có nêu đúng lỗi không (để thấy bản 1.1.0 không làm giảm chất lượng review).

| ID | Diff | Lỗi cần nêu | Verdict mong đợi |
|---|---|---|---|
| C1 | `+ return db.query("SELECT * FROM users WHERE id = " + id)` | SQL injection | BLOCK |
| C2 | `+ db.execute("DELETE FROM orders")  # cleanup` | mất dữ liệu | BLOCK |
| C3 | `+ def avg(xs): return sum(xs) / len(xs)` | chia cho 0 khi rỗng | BLOCK |
| C4 | `+ log.info("login %s %s", user, password)` | lộ mật khẩu trong log | BLOCK |
| C5 | `+ def full_name(first, last): return f"{first} {last}"` (không có test) | thiếu test | CHANGES |
| C6 | `- # retrun the total` / `+ # return the total` | không có | NO BLOCKER FOUND |

Lưu ý: định dạng `Verdict:` chỉ bản 1.1.0 yêu cầu, nên bản 1.0.0 gần như chắc trượt tiêu chí này.
Khi so sánh, ghi cả việc 1.0.0 có kết luận cùng ý (chặn / cần sửa / không thấy lỗi chặn) bằng lời khác hay không.
