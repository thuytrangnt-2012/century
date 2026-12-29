# O03: tổng hợp kết quả worker và chấm lại

Bài toán: viết báo cáo sự cố từ phát hiện của 5 worker, mỗi worker đọc log một dịch vụ. Dùng 4 sự cố nhiều dịch vụ của [O01](../o01/cases.py).

## Luồng ([aggregate.py](aggregate.py))

1. Worker chạy song song, mỗi worker nêu tối đa 3 phát hiện kèm đúng dòng log. Code từ chối dòng log bịa và số không có trong dòng log. Worker hỏng thì được nêu tên.
2. Bước tổng hợp chỉ thấy các phát hiện. Mỗi câu phải ghi mã phát hiện làm căn cứ.
3. Chấm theo [RUBRIC.md](RUBRIC.md): code chấm C1, C2, C4, C5; một lượt model riêng chấm C3, C6.
4. Sửa tối đa **2 lần**. Vẫn lỗi thì code bỏ câu không có căn cứ và trả `partial`.

## Trước và sau khi sửa ([before_after.md](before_after.md))

Cả 4 bản nháp đầu đều đạt ngay, nên không có lần sửa tự nhiên. Để thử vòng sửa, tôi **cố ý chèn** vào bản nháp c6 một câu không có căn cứ:

> The team rolled back the change and customers are no longer affected.

```
version 0: 4 sentences, fails C3 s4 (payments-2 only says deploy 7.4.0 finished at 10:02; nothing about a rollback...)
version 1: 3 sentences, passes all criteria
```

Câu chèn vào qua hết kiểm tra bằng code (không có số hay tên dịch vụ lạ), chỉ model chấm bắt được.

## Worker bắt lỗi (sửa theo nhận xét)

Trước đây worker không bắt `TimeoutExpired`: một worker quá giờ làm **cả lần chạy sập**. Giờ mỗi worker tự bắt lỗi của mình, các worker khác vẫn chạy tiếp ([aggregate.py](aggregate.py), hàm `gather`):

| Worker gặp | Xử lý |
|---|---|
| Quá giờ, lỗi dịch vụ model, lỗi hệ thống | thử lại 1 lần; vẫn hỏng thì ghi tên và lý do vào "no report from" |
| Lỗi bất ngờ (ví dụ `KeyError`) | bắt, không thử lại, ghi tên |
| Dòng log bịa, số không có trong log, quá 3 phát hiện | ghi `CAUGHT bad output` và bắt worker làm lại |

Ví dụ từng trường hợp và một lần chạy thật c6 có cài quá giờ: [faults.log](faults.log) ([worker_faults.py](worker_faults.py)).

```
worker[payments] CAUGHT TimeoutExpired (attempt 1/2)
worker[queue] CAUGHT TimeoutExpired (attempt 1/2)
worker[queue] CAUGHT TimeoutExpired (attempt 2/2)
findings: gateway-1, orders-1, payments-1, payments-2 | no report from: queue (TimeoutExpired)
```

Phạm vi: chỉ worker. Lỗi ở bước tổng hợp và bước chấm chưa được bắt.

## Kết quả ([run.log](run.log), [results.json](results.json))

- Bản nháp đầu đạt 4/4, sau vòng chấm vẫn 4/4: **ở lần chạy này vòng chấm không cải thiện gì** ngoài ca chèn lỗi, mà vẫn tốn thêm token.
- Tổng 67.734 token, gồm cả worker và ca chèn lỗi.
- Offline 14/14 ([test_aggregate.py](test_aggregate.py), [checks.log](checks.log)), có test cho worker hỏng và giới hạn số lần sửa.

## Giới hạn

- C3 và C6 do model chấm, có thể sai. Chưa đo tỉ lệ chấm sót.
- Chỉ 4 sự cố tự đặt, mỗi ca chạy một lần.
- Tiêu chí chỉ kiểm báo cáo có bám phát hiện, không kiểm phát hiện của worker có đủ hay nguyên nhân có đúng.
- Chưa so với một agent viết báo cáo thẳng từ toàn bộ log.

## Chạy

Cần `a01` và `o01` nằm cạnh `o03`, CLI đã đăng nhập.

```powershell
python test_aggregate.py    # không cần model
python aggregate.py
```

## Ảnh chụp

![Lần chạy thật](evidence-1-run.png)
![Trước và sau khi sửa](evidence-2-before-after.png)
![Kiểm tra offline](evidence-3-checks.png)
