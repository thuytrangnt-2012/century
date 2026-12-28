# O01: định tuyến và điều phối worker

Bài toán: phân loại sự cố trên 5 dịch vụ (gateway, orders, payments, database, queue). Cần tìm đúng dịch vụ gây lỗi và loại nguyên nhân. 8 sự cố là dữ liệu tự đặt ([cases.py](cases.py)).

## Cách điều phối ([orchestrator.py](orchestrator.py))

1. **Định tuyến trước, không dùng model:** cảnh báo đến từ dịch vụ nào thì giao một worker cho dịch vụ đó. Worker chỉ thấy log của nó.
2. Worker tìm ra nguyên nhân thì **dừng**, không gọi điều phối viên.
3. Nếu không, điều phối viên chọn thêm worker, chạy song song, rồi tổng hợp.
4. **Giới hạn cứng `MAX_WORKERS = 3`** mỗi sự cố, tính cả worker đầu. Kế hoạch vượt giới hạn bị code từ chối.

Bằng chứng phải là dòng log chép đúng nguyên văn, code kiểm lại.

## Một lần chia việc (trích [run.log](run.log))

```
c6 route: alert -> worker[gateway]
c6 worker[gateway]: not_here none
c6 split: orchestrator -> worker[orders]
c6 worker[orders]: not_here none
c6 split: orchestrator -> worker[payments]
c6 worker[payments]: here bad_deploy
```

Lưu ý: ở cả lần chạy này, mỗi lượt điều phối viên chỉ chọn **một** worker, nên các lượt chia diễn ra nối tiếp. Code cho chạy song song và test offline có kiểm việc chia cho hai worker trong một lượt, nhưng chạy thật chưa xảy ra.

## So sánh

| Cách | Đúng | Token |
|---|---|---|
| Chỉ định tuyến (1 worker) | 3/8 | 17.732 |
| Định tuyến rồi điều phối | 5/8 | 58.199 |
| Một agent đọc toàn bộ log | **7/8** | 36.858 |

**Kết luận: với bài này, không nên dùng orchestrator.** Một agent đọc hết log vừa đúng hơn vừa rẻ hơn. Log mỗi dịch vụ rất ngắn nên gom vào một lần đọc dễ dàng; điều phối chỉ đáng thử khi log quá lớn cho một agent.

Ba ca điều phối sai:

- **c5, c7:** worker đầu nhận nhầm triệu chứng là nguyên nhân rồi dừng. Đây là điểm yếu của "định tuyến trước".
- **c8:** điều phối viên đi tìm ở database và orders, hết 3 suất mà chưa xem gateway (nơi gây lỗi).

## Sửa sau lần chạy đầu

Lần đầu ([run-1.log](run-1.log)) điều phối chỉ chia **một lượt**. Khi chưa ai tìm ra, bước tổng hợp vẫn bị buộc kết luận và thất bại (3/8). Tôi sửa để còn suất thì chia tiếp, hết suất thì trả lời "không biết", rồi chạy lại (5/8). Sự cố và prompt cho worker giữ nguyên.

## Giới hạn

- 8 sự cố tự viết, mỗi cách chạy một lần, chênh 1–2 ca có thể do ngẫu nhiên.
- Việc sửa diễn ra sau khi đã xem kết quả trên chính 8 ca đó, chưa thử trên ca mới.

## Chạy

Cần `a01` nằm cạnh `o01`, CLI đã đăng nhập.

```powershell
python test_orchestrator.py    # không cần model, 13/13
python orchestrator.py
```

## Ảnh chụp

![Chia việc ca c6](evidence-1-split.png)
![So sánh ba cách](evidence-2-compare.png)
![Kiểm tra offline](evidence-3-checks.png)
