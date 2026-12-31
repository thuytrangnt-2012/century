# Bằng chứng cho các mục DoD còn "Một phần"

Kiểm offline 22/22: [test_gaps.py](test_gaps.py), [gaps_checks.log](gaps_checks.log). Lượt chạy thật có vết từng lần
gọi model trong [calls.jsonl](calls.jsonl) (model, token, chi phí ước tính theo giá API, thời gian).

| Mục | Code / tài liệu | Bằng chứng | Còn thiếu |
|---|---|---|---|
| PE 18 prompt có version | [templates.py](templates.py), [prompts/](prompts) | thiếu hoặc thừa biến thì lỗi, giá trị được escape; id, version, hash ghi ở mỗi lần gọi (dòng `rag` trong calls.jsonl) | mới áp dụng cho prompt RAG ở đây, prompt của bài cũ vẫn nằm trong code |
| S05 mức tự do | [S05_SCRIPTS.md](S05_SCRIPTS.md) | bảng từng script | lệnh cố tình né lọt qua hook |
| AG 04 hình dạng tool | [agent_loop.py](agent_loop.py) | mỗi việc một tool, phân trang 3 dòng, cắt chữ dài, id đọc được, khoá idempotency do code đặt, mỗi việc chỉ có tool cần | dữ liệu giả |
| AG 02 nhiều lối thoát | agent_loop.py | 7 lối thoát kiểm offline; chạy thật thấy completed, escalated, token_budget ([agent_loop.log](agent_loop.log)) | ngân sách chi phí tính bằng token |
| AG 05 ngân sách context | agent_loop.py | bỏ kết quả cũ, rút gọn khi gần 75%, system + tool cố định (hash in ra); đọc cache 8 632/22 655 token vào | rút gọn do code làm, ước theo ký tự; chỉ thấy trong kiểm offline |
| AG 09 checkpoint | agent_loop.py | cố ý làm sập ngay sau lượt ghi, chạy tiếp: `already_done`, đúng 4 ghi chú | một tiến trình, chưa thử hai tiến trình cùng lúc |
| So với một agent | [TOPOLOGY.md](TOPOLOGY.md) | 6/6 so với 5/6, token 3,5x | 6 ca, 1 lần |
| AG 13 topology | TOPOLOGY.md | lựa chọn và hệ số token | hai hệ số là ước, chưa đo |
| O02 ngân sách | [fanout.py](fanout.py), [fanout.log](fanout.log) | thời gian, bước, token, chi phí, số song song; vượt thì bỏ qua và nêu tên | ngân sách kiểm trước mỗi việc, việc đang chạy có thể vượt |
| AG 11 giới hạn fan-out | fanout.py | trần song song 2, timeout và trần bước mỗi worker, tóm tắt ngắn; cố ý cho một worker quá giờ, được nêu tên | |
| W02 chất lượng so chi phí | [compare.py](compare.py) | TOPOLOGY.md | như trên |
| W04 vận hành | [ops_report.py](ops_report.py), [ops_report.log](ops_report.log) | báo chi phí theo version, truy một lượt chạy theo id, không có chuỗi giống khoá trong log; công cụ W03 che bí mật và không dùng API key | chưa có "stack được duyệt" do mentor chỉ định: đang là CLI đã đăng nhập + GitHub |
| PE 15 prompt RAG | [rag_prompt.py](rag_prompt.py), [rag_prompt.log](rag_prompt.log) | id, tiêu đề, ngày; trích trước rồi trả lời; câu "không tìm thấy" cố định; tài liệu ở lượt user; hai bản mâu thuẫn thì lấy bản mới | ba tài liệu tự đặt ra để thử |

Chưa làm được: **AG 12** (cần 30–50 điểm do người thật chấm) và hai mục **"bằng lời của mình"** ở G8, G9 (người học tự viết).
