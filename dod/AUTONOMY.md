# AG 01: mức tự chủ và vì sao chọn agent thay vì workflow cố định

Áp dụng cho agent phân tích lỗi test ở [a01](../a01) (vòng lặp đọc kết quả Playwright, quyết định tool, kết luận nguyên nhân).

## Thang mức tự chủ

| Mức | Agent tự làm gì | Người làm gì | Ví dụ trong các bài đã nộp |
|---|---|---|---|
| L0 assist | Không có vòng lặp, chỉ trả lời một câu hỏi | Người đọc và tự quyết định mọi bước | Hỏi "lỗi này do đâu" một lần, không tool |
| L1 suggest | Agent đề xuất một hành động | Người duyệt từng hành động trước khi chạy | [A04](../a04): agent chỉ đề xuất đổi locator (`submit_plan`), người gõ `approve` rồi mới ghi file |
| L2 bounded loop | Agent tự chọn nhiều bước, nhưng trong khuôn khổ cứng (tool cố định, giới hạn lượt/token/thời gian) | Người đọc kết quả cuối, không can thiệp giữa chừng | **[A01](../a01)** (bài này): tối đa 10 lượt, 80.000 token, tool chỉ đọc hoặc chạy lại test, dừng theo `stop_reason` |
| L3 bounded loop + ghi | Như L2, cộng thêm quyền ghi dữ liệu thật, có cổng duyệt cho hành động không thể hoàn tác | Người duyệt đúng điểm rủi ro ([A06](../a06): `delete_file` ở mức `ask`) | A06, A04 (bước execute) |
| L4 background | Agent tự chạy không có người theo dõi từng lượt, chỉ báo cáo khi xong hoặc khi cần quyết định | Người chỉ xem báo cáo sau | Chưa làm bài nào ở mức này; cần thêm giám sát và cổng escalate trước khi an toàn |

**A01 ở mức L2 (bounded loop, không ghi gì).** Không tool nào trong A01 sửa mã hay dữ liệu (`get_failure_details`, `get_test_source`, `retry_test`, `submit_verdict` đều chỉ đọc hoặc chỉ đề xuất), nên rủi ro khi agent tự chạy nhiều bước là thấp: sai nhất cũng chỉ ra kết luận sai, không phá dữ liệu. Giới hạn cứng (lượt, token, thời gian, `no_progress`) giữ nó không chạy mãi.

## Vì sao chọn agent, không chọn workflow cố định (code chạy theo kịch bản biết trước)

Việc cần làm: với 4 test fail, mỗi test có thể do 1 trong 6 nguyên nhân (`app_bug`, `locator_outdated`, `api_error`, `network_timeout`, `flaky`, `unknown`), và bằng chứng cần xem (`get_failure_details`, `get_test_source`, chạy lại) khác nhau tuỳ triệu chứng ban đầu.

| Tiêu chí | Workflow cố định (nếu A -> làm B) | Agent (model chọn bước) |
|---|---|---|
| Số nhánh cần viết trước | Phải liệt kê trước mọi tổ hợp triệu chứng -> bằng chứng cần xem. Với 4 test x nhiều kiểu lỗi, số nhánh tăng nhanh | Model tự quyết định bằng chứng nào cần xem tiếp, không cần liệt kê hết trước |
| Việc mới, chưa gặp (ví dụ một dạng lỗi lạ) | Không có nhánh sẵn -> workflow không chạy được hoặc phải sửa code | Model suy luận từ bằng chứng đọc được, không cần code mới cho từng dạng lỗi |
| Chi phí kiểm thử | Rẻ hơn: đường đi cố định, dễ test hết nhánh | Đắt hơn: phải kiểm bằng pass@k/pass^k ([A03](../a03)) vì model có thể trả lời khác nhau giữa các lần |
| Độ tin cậy | Cao: luôn làm đúng như đã viết | Thấp hơn, cần ngân sách và cổng dừng để bù ([A01](../a01) giới hạn lượt/token/thời gian; [A03](../a03) đo pass^3 = 100% cho `claude-sonnet-5-6` trước khi dùng) |

**Kết luận cho bài này:** việc có nhiều triệu chứng và bằng chứng không cố định một đường, nên một workflow if/else sẽ phải liệt kê trước gần hết các ca mà chưa chắc đủ (xem [O01](../o01): log ngắn, một agent đọc hết còn rẻ và đúng hơn điều phối). A01 không rơi vào đó vì bằng chứng của từng test chỉ vài trăm dòng nhưng *loại* bằng chứng cần xem khác nhau theo từng test, nên code viết sẵn cho hết trường hợp sẽ phức tạp hơn để model tự chọn công cụ đọc. Vẫn phải trả giá: không tool nào ghi dữ liệu (để sai không tốn kém), có giới hạn cứng, và có bộ đánh giá pass^k trước khi tin kết quả.
