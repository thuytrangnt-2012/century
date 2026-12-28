# M02: bản giao việc cho agent con

Tiếp bài M01: API đặt hàng có 21 test, 7 test không đạt. Hai việc được giao cho hai agent con, mỗi agent chỉ nhận đúng một bản giao việc.

## Bản giao việc

| | [fix-quantity](contract-fix-quantity.json) | [audit-codes](contract-audit-codes.json) |
|---|---|---|
| Mục tiêu | chặn số lượng không hợp lệ | mã giảm giá có áp được nhiều lần hoặc sau khi trả tiền không |
| Phạm vi | chỉ ghi `shop_api.py` | chỉ đọc |
| Input | `shop_api.py`, `test_shop_api.py`, bối cảnh | như bên trái |
| Tool | `read_file`, `write_file`, `run_tests`, `submit` | không có `write_file` |
| Output | `status`, `summary`, `evidence` (file, dòng, trích dẫn), `tests_fixed` | như bên trái |
| Điều kiện dừng | tối đa 8 lượt; xong hoặc `blocked` | tối đa 6 lượt; xong hoặc `blocked` |

Thiếu một trong sáu mục thì code không giao việc ([delegate.py](delegate.py)).

## Bằng chứng được kiểm tra bằng code

Khi agent con gọi `submit`, code tự kiểm tra, không tin lời khai:

- mỗi trích dẫn phải đúng nguyên văn ở đúng dòng;
- tự chạy lại test: danh sách `tests_fixed` phải khớp, không test nào đang đạt bị hỏng;
- file ngoài phạm vi phải còn nguyên.

Sai điểm nào thì trả lại kèm lý do. [test_contracts.py](test_contracts.py): 17/17 ([contract-tests.log](contract-tests.log)).

## Kết quả chạy thật (`claude-sonnet-5-6`)

Log: [run.log](run.log).

| Việc | Lượt | Test trước → sau | Kết quả trả về |
|---|---|---|---|
| fix-quantity | 3 | 14/21 → 17/21 | [result-fix-quantity.json](result-fix-quantity.json), [diff](diff-fix-quantity.diff) |
| audit-codes | 3 | 14/21 → 14/21 | [result-audit-codes.json](result-audit-codes.json) |

Cả hai được nhận ở lần `submit` đầu. 4 test còn lại thuộc việc khác, agent sửa lỗi không đụng tới.

## Chỗ còn yếu

- Code kiểm tra trích dẫn **có thật**, không kiểm tra trích dẫn **có chứng minh** kết luận. Phần đó vẫn cần người đọc.
- `run_tests` chỉ trả 3.000 ký tự cuối, nên agent audit không thấy kết quả của một test; nó có nói rõ điều này.
- "Số nguyên" không được định nghĩa trong bản giao việc: agent tự chọn từ chối cả `2.0` và `True`, và nêu ra trong tóm tắt. Bản giao việc nên ghi rõ.
- Chưa có lần nào bị trả lại khi chạy thật; việc trả lại chỉ được kiểm tra bằng test không model.
- `shop_api.py` trong thư mục này là bản gốc (input); bản sửa nằm ở diff.

## Ảnh kết quả

Bản giao việc:

![contract](evidence-1-contract.png)

Kết quả agent con trả về:

![result](evidence-2-result.png)

Kiểm tra không cần model:

![tests](evidence-3-tests.png)

## Chạy

Cần thư mục `a01` nằm cạnh `m02`, CLI đã đăng nhập.

```powershell
python test_contracts.py   # không cần model
python delegate.py
```
