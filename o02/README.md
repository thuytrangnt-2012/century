# O02: retry và ngân sách

Bài toán: agent hoàn tiền cho các đơn bị trừ hai lần (O1, O2, O4; O3 không tồn tại) rồi báo khách, trong khi tool bị lỗi. Cửa hàng là giả lập ([service.py](service.py)), lỗi được cài sẵn.

## Quy tắc (code thực thi, [policy.py](policy.py))

| Loại lỗi | Ví dụ | Xử lý |
|---|---|---|
| Tạm thời | 503, timeout, 429 | thử tối đa 3 lần, chờ tăng gấp đôi có jitter, tôn trọng retry-after |
| Vĩnh viễn (và lỗi lạ) | không có đơn, sai số tiền | không thử lại, gọi lại cũng không gửi |

- **Không lặp tác dụng phụ:** mỗi việc có một khóa do code tạo (`refund:O2`). Thử lại dùng đúng khóa đó.
- **Ngắt mạch:** một tool hết lượt thử 2 lần thì không gọi nữa.
- **Ngân sách:** số lần gọi tool (tính cả retry), token, thời gian. Hết thì dừng và trả phần đã làm kèm trạng thái. Báo cáo do code lập từ sổ của cửa hàng, không lấy lời model.
- Gọi model bị lỗi tạm thời cũng được thử lại có giới hạn ([agent.py](agent.py)).

## Ví dụ cụ thể từng loại lỗi (sửa theo nhận xét) ([examples.log](examples.log))

| Loại | Ví dụ | Code làm gì | Trả về cho model |
|---|---|---|---|
| Tạm thời | `503 unavailable` | chờ rồi thử lại, lần 2 được | `ok` |
| Tạm thời | `429`, server bảo chờ 1s | chờ đúng 1.00s rồi thử lại | `ok` |
| Tạm thời | mất phản hồi **sau khi đã hoàn tiền** | thử lại cùng khóa, không hoàn lần hai | `ok`, `replayed` |
| Vĩnh viễn | đơn `O3` không tồn tại | không thử lại | `permanent: order_not_found` |
| Vĩnh viễn | hoàn 999 thay vì 30 | không thử lại | `permanent: wrong_amount` |
| Vĩnh viễn | gọi tool `delete_order` không có | không thử lại | `permanent: unknown_tool` |
| Chưa đến lượt | báo khách khi chưa hoàn tiền | không thử lại ngay, **được gọi lại sau khi hoàn** | `not_yet` |

Trước đây trường hợp cuối bị xếp vào vĩnh viễn, nên hoàn tiền xong vẫn không báo khách được. Đã sửa.

## Kết quả tốt nhất kèm trạng thái ([examples.log](examples.log), phần 2)

Mỗi đơn ghi: đã hoàn mấy lần, đã báo chưa, **còn phải làm gì**, lỗi gì.

| Trường hợp | Trạng thái | Phần trả về |
|---|---|---|
| Không lỗi, chỉ 3 đơn có thật | `done` | 3 đơn xong |
| Có đơn không tồn tại | `done_with_failures` | 3 đơn xong, O3 không làm được |
| Dịch vụ hoàn tiền sập | `incomplete` | O1, O2, O4: hoàn rồi báo |
| Một đơn hoàn mãi không được | `incomplete` | O1, O4 xong, còn O2 |
| Hết lượt gọi tool | `budget_exhausted` | O1 xong, O2 chỉ còn báo khách, O4 chưa làm |
| Hết token | `budget_exhausted` | O1 xong, O2, O4 chưa làm |
| Hết thời gian | `budget_exhausted` | cả 3 đơn còn chờ |
| Model hỏng giữa chừng | `model_unavailable` | O1 xong |
| Hết số lượt cho phép | `turn_limit` | O1 xong |

Trước đây hết thời gian bị báo là `incomplete`. Đã sửa. Phần này dùng lệnh gọi viết sẵn thay cho model để chạy lặp lại được; code retry và ngân sách là code thật.

## Chạy thật 3 tình huống ([run.log](run.log), [results.json](results.json))

| Tình huống | Lỗi cài vào | Kết quả |
|---|---|---|
| recover | 503, mất phản hồi sau khi đã hoàn tiền, 429 | `done_with_failures`: 3 đơn xong, O3 không làm được, mỗi đơn hoàn đúng 1 lần |
| outage | dịch vụ hoàn tiền sập | `incomplete`: O1, O2, O4 còn chờ, không hoàn đồng nào |
| tight_budget | chỉ cho 6 lần gọi tool | `budget_exhausted`: O1 đã hoàn tiền nhưng chưa báo khách, còn O1, O2, O4 |

Trích log mất phản hồi:

```
refund(O2) attempt 1/3: TRANSIENT timeout_no_reply
refund(O2): wait 0.66s, then retry with the same key refund:O2
refund(O2) attempt 2: ok (already done, no second effect)
```

## Kiểm tra offline ([test_retry.py](test_retry.py), 17/17, [checks.log](checks.log))

Dùng đồng hồ giả. Có một test đối chứng: bỏ khóa đi thì cùng kịch bản đó hoàn tiền **hai lần**.

## Giới hạn

- Chống trùng cần dịch vụ thật hỗ trợ khóa idempotency. Không có thì phải hỏi lại trạng thái trước khi thử.
- Khi hết lượt thử, kết quả là "chưa xác nhận". Báo cáo đọc được sổ của cửa hàng giả, hệ thống thật cần một lệnh tra cứu.
- Token được cộng sau mỗi lần gọi model nên có thể vượt hạn mức một lượt. Giới hạn thời gian không cắt ngang một lần gọi đang chạy.
- Khóa và trạng thái ngắt mạch chỉ sống trong một lần chạy, chưa lưu xuống đĩa.

## Chạy

Cần `a01` nằm cạnh `o02`, CLI đã đăng nhập.

```powershell
python test_retry.py    # không cần model
python examples.py     # không cần model
python agent.py
```

## Ảnh chụp

![Lỗi rồi phục hồi](evidence-1-recover.png)
![Dịch vụ sập và hết ngân sách](evidence-2-outage-budget.png)
![Kiểm tra offline](evidence-3-checks.png)

Log chạy thật và ảnh chụp được tạo trước lần sửa này (lúc đó 15/15 test). Ba tình huống đó không đi qua hai nhánh đã sửa.
