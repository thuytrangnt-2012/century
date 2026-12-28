# Điều kiện qua module Orchestrator: điều phối có thắng cách đơn giản không?

**Trả lời: không.** Trên log lớn hơn ngân sách, điều phối đúng 4/8, một agent với log đã gộp đúng 7/8 và tốn khoảng một phần ba token.

Luật viết trước khi chạy: [PROTOCOL.md](PROTOCOL.md). Code: [evaluate.py](evaluate.py), dữ liệu: [incidents.py](incidents.py).

## Kết quả (ngân sách 9.000 token log, log đầy đủ khoảng 14.400) ([run.log](run.log))

| Cách | Đúng | Token thật | Lượt gọi model |
|---|---|---|---|
| Một agent, đọc dòng mới nhất (`tail`) | 5/8 | 463.054 | 23 |
| Một agent, code gộp dòng giống nhau (`dedupe`) | **7/8** | 80.551 | 24 |
| Điều phối (3 worker, chạy song song) | 4/8 | 245.987 | 44 |

## Vì sao điều phối thua

- g1, g8: điều phối viên chọn dịch vụ theo chuỗi phụ thuộc và **không bao giờ xem dịch vụ gây lỗi**.
- g6: worker đọc đúng dịch vụ gây lỗi nhưng không nhận ra dòng đổi cấu hình nằm xa thời điểm báo động.
- g5: đúng dịch vụ, sai loại nguyên nhân (`dedupe` cũng sai ca này).

Một bước code đơn giản (gộp dòng giống nhau) giải quyết được "log quá lớn" tốt hơn là chia cho nhiều agent. Điều này đúng với dữ liệu ở đây, nơi log nền lặp lại nhiều.

## Gây lỗi ([run.log](run.log), cuối file)

| Thử | Kết quả |
|---|---|
| Mọi worker hỏng (g2) | `fallback` sang `dedupe`, trả lời đúng |
| Worker payments hỏng (g1) | **không thử được**: điều phối viên không chọn payments; hệ vẫn `fallback` vì không worker nào tìm ra |

Trường hợp một worker hỏng được kiểm ở test offline ([test_evaluate.py](test_evaluate.py), 11/11).

## Lỗi trong bài đánh giá này

1. **Lần đầu đặt ngân sách sai** (13.000, gần bằng cả log), nên chưa thử đúng câu hỏi. Giữ lại ở [run-1.log](run-1.log): `tail` 7/8, `dedupe` 6/8, điều phối 4/8. Đổi còn 9.000 rồi chạy lại một lần.
2. **Quy tắc trích dẫn không được nói cho model.** Code đòi mọi dòng bằng chứng thuộc dịch vụ gốc; model trích thêm dòng dịch vụ khác nên bị từ chối (đã gọi thử một ca và thấy đúng như vậy). Vì thế hai cách một-agent tốn khoảng 3 lượt mỗi ca, và một số "unknown" của chúng có thể do lỗi này. Con số token và điểm của chúng là **thấp hơn khả năng thật**. Điều phối không mất ca nào vì lỗi này, nên kết luận không đổi.
3. Ngân sách tính theo ước lượng 4 ký tự = 1 token; token thật cao hơn.

## Giới hạn

8 sự cố tự viết, mỗi lần chạy một lượt; chênh 1–2 ca có thể do ngẫu nhiên. Chỉ thử một thiết kế điều phối.

## Chạy

Cần `a01` và `o01` nằm cạnh thư mục này, CLI đã đăng nhập.

```powershell
python test_evaluate.py    # không cần model
python evaluate.py
```
