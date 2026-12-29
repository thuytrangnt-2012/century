# W01: chaining có bước kiểm, router có nhánh dự phòng

Bài toán: từ một ticket hỗ trợ, phân loại rồi sinh test case. Không phải mọi ticket đều đi hết đường: router
(code, không phải model) quyết định nhánh, và một ticket không chắc hoặc không phải bug/feature bị đưa sang
nhánh dự phòng thay vì đoán tiếp.

## Các bước ([workflow.py](workflow.py))

```
route (phân loại) -> router (code) -> fallback (không chắc / câu hỏi)
                                    -> bug: extract_repro -> gen_tests
                                    -> feature: extract_ac -> gen_tests
```

Mỗi bước có schema và một hàm kiểm riêng; bước sau chỉ chạy khi bước trước qua kiểm:

| Bước | Kiểm bằng code |
|---|---|
| `route` | schema đóng (`category`, `confidence`) |
| `extract_repro` | `expected` và `actual` phải khác nhau (giống nhau nghĩa là chưa mô tả được lỗi) |
| `extract_ac` | mỗi tiêu chí phải đủ dài để kiểm được (không chấp nhận câu cụt) |
| `gen_tests` | id test không trùng nhau |

**Router (`route()` trong code, không hỏi model lần nữa):** `confidence == "low"` hoặc `category` không phải
`bug`/`feature` (tức `question`) → nhánh dự phòng, dừng lại, không sinh test. Việc này tách khỏi model: dù
model có tự tin trả treo "category: bug" cho một câu hỏi, logic này vẫn dựa trên giá trị đã được schema chốt
(`bug`/`feature`/`question`) để quyết định, không phải prompt lại.

## Kết quả chạy thật (`claude-sonnet-5-6`, 9 ticket, [cases.py](cases.py))

| Ticket | Nhãn trước | Model phân loại | Nhánh | Kết quả |
|---|---|---|---|---|
| K1 (trừ tiền hai lần) | bug | bug, high | bug | `completed` |
| K2 (crash lịch sử đơn) | bug | bug, high | bug | `completed` |
| K3 (lọc theo giá) | feature | feature, high | feature | `completed` |
| K4 (lưu địa chỉ) | feature | feature, high | feature | `completed` |
| K5 (mã giảm giá sai điều kiện) | bug | bug, high | bug | `completed` |
| K6 (hỏi vân tay) | question | question, high | **fallback** | `needs_human` |
| K7 (gửi email khi huỷ) | feature | feature, **medium** | feature | `completed` |
| K8 (hỏi cộng tác viên) | question | question, high | **fallback** | `needs_human` |
| K9 (giỏ hàng tính thiếu tiền) | bug | bug, high | bug | `completed` |

9/9 khớp nhãn đặt trước khi chạy. Hai ticket không phải bug/feature (K6, K8) bị router chặn trước khi tới
bước sinh test, đúng như thiết kế "nhánh dự phòng cho trường hợp không chắc". Log đầy đủ: [run.log](run.log),
dữ liệu từng bước: [results.json](results.json).

Lần chạy thật này không có ticket nào làm model trả sai schema ở bước giữa, nên không có ca dừng giữa chừng
từ dữ liệu thật — bằng chứng cho *"output sai ở bước giữa thì dừng ngay"* nằm ở phần kiểm offline dưới đây,
nơi lỗi được **cố ý cài vào** để chứng minh code thật sự dừng, không chỉ ghi chú trong tài liệu.

## Kiểm offline, có ca lỗi cố ý cài vào ([test_workflow.py](test_workflow.py), 10/10, [checks.log](checks.log))

Ca quan trọng nhất (`Q3`): bước `extract_repro` được cho trả lời `expected` và `actual` giống hệt nhau (lỗi
cố ý cài vào, mô phỏng model trả treo output sai) →

```
[Q3] route: OK
[Q3] router -> bug (category=bug, confidence=high)
[Q3] extract_repro: FAIL expected and actual must differ
```

`gen_tests` không được gọi sau đó (kiểm bằng `call.calls == [ROUTE_SYSTEM, REPRO_SYSTEM]`), trạng thái trả về
là `stopped_at_extract_repro`, không phải `completed`. Các ca còn lại: router đưa câu hỏi và ticket tự tin
thấp vào nhánh dự phòng (`Q1`, `Q2`), đường bug và đường feature mỗi đường hoàn tất đúng tool của mình
(`Q4`, `Q5`), và id test trùng nhau bị bắt ở bước cuối (`Q6`).

## Giới hạn

- 9 ticket tự viết, chạy một lần; chưa thử tải lớn hay ticket mơ hồ nằm giữa hai loại.
- Việc router "chặn đúng" ở K6/K8 phụ thuộc model tự báo `confidence` trung thực; chưa có cách kiểm độc lập
  xem model có tự tin đúng mức không.
- `extract_ac`/`extract_repro` chỉ kiểm hình thức (độ dài, có khác nhau), không kiểm nội dung có đúng với
  ticket hay không — việc đó vẫn cần người đọc.
- Chạy qua CLI (gói thuê bao), không qua API; mỗi bước một lệnh gọi riêng, không đo tổng token.

## Chạy

```powershell
python test_workflow.py   # 10 kiểm tra offline, không cần model
python workflow.py        # model thật qua CLI đã đăng nhập
```
