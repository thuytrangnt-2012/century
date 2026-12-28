# M03: xử lý khi hai kết quả mâu thuẫn

Tiếp M02. Code gốc còn 4 test không đạt (mã giảm giá và hủy đơn). Hai agent sửa song song, không thấy nhau, với hai ưu tiên khác nhau:

- **A**: bảo vệ tiền và dữ liệu, nghi ngờ thì từ chối ([proposal_A.py](proposal_A.py), [lý do](proposal_A.md))
- **B**: dễ dãi với khách, chỉ từ chối khi test bắt buộc ([proposal_B.py](proposal_B.py), [lý do](proposal_B.md))

Cả hai đều đạt 21/21 test chung, nhưng chạy cùng thao tác lại cho kết quả khác nhau. Vậy test chung chưa đủ để chọn.

## Người tích hợp

Một agent tích hợp duy nhất chịu trách nhiệm bản gộp ([reconcile.py](reconcile.py)). Nó có: hai đề xuất, bảng mâu thuẫn ([conflicts.json](conflicts.json)), test chung và [RULES.md](RULES.md) (quy định của chủ shop). Mỗi quyết định phải dựa trên một câu trích đúng từ RULES.md, một test, hoặc ghi rõ là tự phán đoán.

Code kiểm lại: đủ một quyết định cho mỗi mâu thuẫn, câu trích có thật, bản gộp làm đúng theo bên đã chọn, test chung vẫn đạt, và mỗi test mới phải **không đạt trên đề xuất bị bỏ** ([test_checks.py](test_checks.py), 11/11, [checks.log](checks.log)).

## Quyết định

| Mâu thuẫn | A | B | Chọn | Căn cứ |
|---|---|---|---|---|
| Dùng một mã hai lần | báo lỗi | bỏ qua | A | R1 |
| Dùng hai mã khác nhau | báo lỗi | cộng dồn | A | R2 |
| Hủy đơn đã hủy | báo lỗi | bỏ qua | A | **phán đoán** |
| Mã viết thường | báo lỗi | chấp nhận | A | **phán đoán** |
| Sửa đơn trả về | đơn lưu không đổi | đơn lưu bị đổi | A | **phán đoán** |

Chi tiết: [decisions.json](decisions.json). Bản gộp: [merged/shop_api.py](merged/shop_api.py). Test mới: [test_reconciled.py](test_reconciled.py). Log: [run.log](run.log).

Kết quả: test chung đạt 21/21, test mới đều đạt.

## Chỗ còn yếu

- **Ba quyết định phán đoán cần chủ shop xác nhận.**
- **Code chỉ thấy mâu thuẫn mà nó đi thử.** Lần chạy đầu ([run-1.log](run-1.log)) chỉ thử 6 thao tác, ra 3 mâu thuẫn, và bỏ sót việc B nhận mã viết thường. Tôi thêm 2 phép thử (chọn sau khi đã đọc kết quả lần đầu) rồi chạy lại.
- Vẫn còn khác biệt **chưa được đối chiếu** đi vào bản gộp theo A: số lượng `2.0` bị từ chối, mã đơn không phải số nguyên báo `ValueError` thay vì `KeyError`, và cách làm tròn giảm giá đổi theo hướng lợi cho shop. Cần người xem trước khi dùng thật.
- Hai ưu tiên trái ngược là do tôi đặt ra để tạo mâu thuẫn, không phải xung đột tự nhiên.
- Tổng token lần chạy hai: 44.951 (A 14.630, B 6.658, tích hợp 23.663). Không so với một agent làm một mình, nên chưa biết cách này có đáng chi phí không.

## Chạy

Cần `a01` và `m02` nằm cạnh `m03`, CLI đã đăng nhập.

```powershell
python test_checks.py    # không cần model
python reconcile.py
```

## Ảnh chụp

![Mâu thuẫn và quyết định](evidence-1-conflicts.png)
![Lý do từng quyết định](evidence-2-decisions.png)
![Kiểm tra offline](evidence-3-checks.png)
