# AG 13 và so với một agent: chọn topology

## Đo được ([compare.py](compare.py), [compare.log](compare.log), [compare.json](compare.json))

Sáu thay đổi code có nhãn của W02, cùng model, mỗi ca một lần. Bên A: một người review. Bên B: hai người review song
song (đúng/test và bảo mật) rồi một bước chấm và gộp.

| | Một agent | Hai nhánh + chấm | Tỉ lệ |
|---|---|---|---|
| Kết luận đúng nhãn | 5/6 | 6/6 | +1 ca |
| Tìm được lỗi cài sẵn | 6/6 | 6/6 | bằng nhau |
| Lượt gọi model | 6 | 18 | 3x |
| Token | 15 034 | 52 307 | 3,5x |
| Chi phí ước tính theo giá API | $0,067 | $0,196 | 2,9x |
| Tổng thời gian | 36,5 s | 77,9 s | 2,1x |

Phần hơn duy nhất: ca C6 (code đã ổn), một agent đòi sửa, hai nhánh có bước chấm thì loại được báo động thừa.

## Chọn

| Topology | Dự kiến hệ số token | Dùng khi | Ở dự án này |
|---|---|---|---|
| Một agent | 1x | mặc định | **chọn** cho thay đổi nhỏ |
| Hai nhánh song song + chấm | khoảng 3,5x (đã đo) | báo nhầm hoặc bỏ sót tốn hơn tiền model | chọn cho thay đổi rủi ro cao (xác thực, SQL, tiền) |
| Supervisor / orchestrator-workers | khoảng 4–6x (ước, chưa đo) | việc con không biết trước | chỉ khi số việc con thay đổi theo đầu vào (O01) |
| Hierarchical | hơn 6x (ước) | nhiều nhóm việc con | không dùng |
| Handoffs | khoảng 1–2x (ước) | chuyển hẳn sang chuyên gia khác | không dùng |

Giới hạn: sáu ca, một lần chạy, lỗi cài sẵn dễ; chênh một ca chưa đủ để kết luận bên B tốt hơn nói chung.
