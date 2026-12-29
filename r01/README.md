# R01: trợ lý cho người mới vào dự án, trả lời có trích nguồn

Câu hỏi về dự án này được trả lời **chỉ** từ tài liệu trong repo, mỗi câu dẫn đoạn gốc (file và dòng).

```
8 tài liệu ─> cắt theo tiêu đề (giữ file:dòng) ─> chỉ mục BM25
câu hỏi ─> lấy 4 đoạn điểm cao nhất ─> model trả lời + trích nguyên văn ─> code kiểm trích dẫn ─> trả lời / "không tìm thấy"
```

- Code: [rag.py](rag.py)
- **3 câu trả lời có trích nguồn** (và 1 câu ngoài tài liệu): [answers.md](answers.md), dữ liệu: [answers.json](answers.json)
- 45 đoạn đã cắt: [chunks.json](chunks.json)
- Kiểm offline 13/13: [test_rag.py](test_rag.py), [checks.log](checks.log)

## Từng bước

| Bước | Làm gì |
|---|---|
| Kho được duyệt | Danh sách cố định 8 file trong `CORPUS`; file khác không được đọc |
| Cắt đoạn | Mỗi mục tiêu đề là một đoạn, mục dài cắt tiếp ở dòng trống (khoảng 900 ký tự); không cắt nhầm ở `#` trong khối code |
| Giữ nguồn | Id đoạn là `file:dòng đầu-dòng cuối`, kèm chuỗi tiêu đề; kiểm offline: nội dung đúng tại các dòng đó |
| Đánh chỉ mục | BM25 trên từ và cặp từ liền nhau (từ tiếng Việt thường hai âm tiết), tiêu đề được ghép vào đoạn |
| Truy xuất | 4 đoạn điểm cao nhất; lần chạy demo gửi 1,4k đến 3,2k ký tự trên tổng 22k |
| Trả lời | Model chỉ thấy các đoạn đó, mỗi câu phải có id và câu trích |
| Kiểm | Id phải thuộc các đoạn đã đưa, câu trích phải có thật trong đoạn; sai thì thử lại một lần, vẫn sai thì không trả lời |

## Giới hạn

- Chỉ có tìm theo từ khoá, **không có embedding**: hỏi bằng từ khác hẳn tài liệu thì dễ trượt.
- Không có ngưỡng điểm: câu ngoài tài liệu vẫn kéo về 4 đoạn; việc từ chối là do model.
- Code kiểm câu trích **có tồn tại**, không kiểm câu trích **có chứng minh** được câu trả lời. Phần đó thuộc R02.
- Kho nhỏ, do chính tôi viết; 4 câu chạy một lần, chưa phải bộ đánh giá.

## Chạy

```powershell
python rag.py search "Làm sao để rollback?"
python rag.py ask "Làm sao để rollback?"
python rag.py demo
```
