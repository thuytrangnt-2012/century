# A04: runtime và bộ tool cho agent

**Việc:** sửa test Playwright bị hỏng vì locator cũ. Đây là việc có rủi ro vì phải sửa file test.

## File

| File | Nội dung |
|---|---|
| [runtime.json](runtime.json) | cấu hình runtime: model, giới hạn, danh sách tool và lý do, hai chế độ |
| [runtime.py](runtime.py) | vòng lặp, kiểm tra cấu hình, chế độ plan và execute |
| [target](target) | hai test đang fail: một do locator, một do lỗi ứng dụng |
| [test_runtime.py](test_runtime.py), [test_run.log](test_run.log) | 17 kiểm tra offline, có chạy trình duyệt thật |
| [run.log](run.log) | lượt chạy với model thật |

## Chọn runtime: tự viết vòng lặp

| Tiêu chí | Tự viết | Harness có sẵn |
|---|---|---|
| Bộ tool | đúng 3 tool do mình khai báo | có sẵn nhiều tool đọc, ghi, chạy lệnh, phải tắt hoặc chặn |
| Dừng | giới hạn lượt, token, thời gian, lặp; mỗi lý do có tên | theo cơ chế của harness |
| Test offline | thay model bằng kịch bản | khó hơn |
| Công sức | phải tự viết và tự bảo trì | có sẵn quản lý context, phân quyền, phiên làm việc |

Chọn tự viết vì việc này hẹp: 3 tool, vài lượt, không cần quản lý context dài. Nếu việc phải đọc cả repo, sửa nhiều file và chạy lệnh thì nên dùng harness có sẵn, vì tự viết lại phần phân quyền dễ sai.

Model được gọi qua CLI đã đăng nhập với toàn bộ tool của CLI bị tắt. CLI chỉ trả về tool call dạng JSON, việc chạy tool là của `runtime.py`.

## Danh sách tool

| Tool | Quyền | Lý do có |
|---|---|---|
| `get_failure_details` | chỉ đọc | lỗi, network, HTML của trang là bằng chứng |
| `get_test_source` | chỉ đọc | kế hoạch phải chỉ đúng locator trong file |
| `submit_plan` | đề xuất | đầu ra duy nhất: ghi đề xuất, không đổi gì |

Không đưa cho model:

- **tool ghi file:** chế độ execute do code làm, nên model không cần;
- **chạy lệnh, mở URL:** việc này không cần;
- **retry_test** (có ở A01): lỗi locator xác định được từ HTML, không cần chạy lại.

`load_config` từ chối cấu hình đưa tool ghi vào chế độ plan, hoặc bỏ bước duyệt.

## Hai chế độ

| | plan | execute |
|---|---|---|
| Ai làm | model | code |
| Quyền | đọc và đề xuất | ghi một file trong `work/` |
| Điều kiện | không | người đọc kế hoạch và gõ `yes` |

Trước khi ghi, code kiểm tra:

1. kế hoạch đúng là bản đã duyệt (hash), và chỉ dùng được một lần;
2. file test không đổi từ lúc lập kế hoạch;
3. locator mới là `#id` có thật trên trang; locator cũ đúng là locator trong test, không phải giá trị mong đợi.

Sau khi sửa thì chạy lại test; còn fail thì trả file về như cũ.

## Kết quả với model thật (`claude-sonnet-5-6`)

| Test | Kế hoạch | Token |
|---|---|---|
| `test_login` | đổi `#login-button` thành `#sign-in-btn` | 4.583 |
| `test_discount` | `no_change`: ứng dụng giảm giá hai lần, không sửa test | 4.920 |

Duyệt và thực thi `test_login`: `applied: #login-button -> #sign-in-btn`, chạy lại `passed`, kết quả `fixed`.

## Ảnh kết quả

Kế hoạch:

![plan](evidence-1-plan.png)

Duyệt:

![approve](evidence-2-approve.png)

Thực thi:

![execute](evidence-4-execute.png)

Kiểm tra offline:

![tests](evidence-3-tests.png)

## Chạy

Cần thư mục `a01` nằm cạnh `a04` và Playwright Chromium.

```powershell
python test_runtime.py
python runtime.py plan test_login
python runtime.py approve test_login
python runtime.py execute test_login
python runtime.py reset
```

## Giới hạn

- Chỉ sửa được một loại lỗi, locator dạng `#id`.
- Bước duyệt dựa vào việc người chạy lệnh `approve`; không xác thực được người đó là ai.
- `execute` chạy file test trong cùng tiến trình, không có sandbox.
- Hai test thử đều nhỏ.
