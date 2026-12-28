# A05: context engineering và memory

Phân tích 8 test hỏng (lấy từ [a03](../a03)), đo token trước và sau khi dọn ngữ cảnh.

## Số token trước và sau (`claude-haiku-5-5`)

| Cách | Lượt gọi | Token đầu vào, tổng | Token, lượt lớn nhất | Ký tự ngữ cảnh, tổng | Ký tự, lượt lớn nhất | Đúng |
|---|---|---|---|---|---|---|
| **Trước:** A nạp sẵn tất cả | 9 | 381.684 | 63.509 | 474.770 | 62.735 | 7/8 |
| B nạp khi cần, vẫn giữ lịch sử | 16 | 496.774 | 60.520 | 506.721 | 63.669 | 8/8 |
| **Sau:** C nạp khi cần, bỏ kết quả cũ, quyết định lưu file | 16 | 103.155 | 11.721 | 57.955 | 7.208 | 8/8 |

So với A, cách C dùng ít hơn **73% token** (ít hơn 88% ký tự ngữ cảnh), lượt lớn nhất nhỏ hơn 5 lần.

Chỉ nạp khi cần (B) **không** tiết kiệm: tốn thêm một lượt cho mỗi test và kết quả tool cũ vẫn chồng lên. Phần tiết kiệm đến từ việc bỏ kết quả cũ.

Bảng theo từng bước: [results.md](results.md).

## Cách làm ở C

- Đầu vào mỗi test chỉ có tên test và dòng lỗi. Bằng chứng nạp bằng tool khi cần.
- Xong một test thì bỏ cả hội thoại của nó.
- Kết luận ghi vào [decisions.jsonl](decisions.jsonl) (ghi nguyên tử). Lượt sau đọc lại từ file, mỗi test một dòng.
- Dừng giữa chừng (`--stop-after 4`) rồi chạy lại thì tiếp tục từ test 5, vì trạng thái nằm trong file.

## File

| File | Nội dung |
|---|---|
| [context.py](context.py) | ba cách dựng ngữ cảnh và báo cáo |
| `calls-A/B/C.jsonl` | token và ký tự của từng lượt gọi |
| `verdicts-A/B/C.json` | kết luận và đúng/sai |
| [test_context.py](test_context.py), [test_run.log](test_run.log) | 14 kiểm tra offline |

## Ảnh kết quả

Bảng token trước và sau:

![tokens](evidence-2-tokens.png)

Dừng ở test 4 rồi chạy tiếp từ file:

![resume](evidence-1-resume.png)

Kiểm tra offline:

![tests](evidence-3-tests.png)

## Chạy

Cần `a01` và `a03` nằm cạnh `a05`.

```powershell
python test_context.py
$env:AGENT_MODEL='claude-haiku-5-5'
python context.py A
python context.py B
python context.py C --reset --stop-after 4
python context.py C
python context.py report
```

## Giới hạn

- HTML menu và 30 dòng network trong bằng chứng là **dữ liệu độn tự tạo**, giống nhau mỗi lần chạy, để mô phỏng trang thật. Tỉ lệ tiết kiệm phụ thuộc lượng độn này.
- Mỗi cách chạy một lần, trên một model. 7/8 so với 8/8 chưa đủ để kết luận về độ đúng.
- Token do dịch vụ model báo gồm cả phần cố định của CLI và có lượt CLI gọi model nhiều hơn một lần, nên dao động giữa các bước. Ký tự ngữ cảnh là số đo phần chương trình kiểm soát được.
- C giả định các test độc lập. Nếu test sau cần bằng chứng của test trước thì phải lưu thêm vào file.
