# Telegram Music Downloader 🎵

**Telegram Music Downloader** là ứng dụng Python chạy trên dòng lệnh (CLI), giúp người dùng kết nối tài khoản Telegram và lựa chọn nhóm hoặc siêu nhóm để thực hiện quy trình tải nhạc.

Dự án sử dụng **Telethon** để kết nối với Telegram. Giao diện terminal hiển thị trạng thái kết nối và danh sách nhóm dễ theo dõi.

## Giao diện minh họa

Khi chạy `main.py`, chương trình hiển thị thông báo kết nối thành công, tài khoản đã đăng nhập và bảng nhóm/siêu nhóm có thể lựa chọn.

```text
Connected
Logged in as <Telegram account>

Available groups and supergroups
┌────┬───────────────────────────┬────────────┬───────┐
│ #  │ Title                     │ ID         │ Forum │
├────┼───────────────────────────┼────────────┼───────┤
│ 1  │ Music Group A             │ ...        │ No    │
│ 2  │ Music Group B             │ ...        │ Yes   │
└────┴───────────────────────────┴────────────┴───────┘

Select a group or supergroup (1):
```

> Ảnh chụp hiện tại xác nhận các bước đăng nhập, liệt kê nhóm và yêu cầu chọn nhóm. Các bước tải, lọc định dạng, lưu tệp và xử lý trùng lặp cần được kiểm tra thêm trong mã nguồn để mô tả chính xác.

## Chức năng được thể hiện

- **Kết nối Telegram:** thiết lập kết nối qua Telethon và thông báo trạng thái.
- **Đăng nhập tài khoản:** hiển thị tài khoản Telegram đã xác thực.
- **Liệt kê nhóm:** hiển thị nhóm và siêu nhóm mà tài khoản có thể truy cập.
- **Thông tin nhóm:** bảng có số thứ tự (`#`), tên (`Title`), mã định danh (`ID`) và trạng thái nhóm dạng diễn đàn (`Forum`).
- **Chọn nhóm để tiếp tục:** nhập số thứ tự tại dòng `Select a group or supergroup`.
- **Log hoạt động:** ghi thời gian, mức độ log và thành phần xử lý để thuận tiện theo dõi.

## Yêu cầu

- Python 3 và `pip`.
- Kết nối Internet.
- Tài khoản Telegram có quyền truy cập vào nhóm muốn sử dụng.
- Thông tin xác thực Telegram API theo cấu hình của dự án (nếu được yêu cầu).

## Cài đặt và chạy trên Windows

### 1. Mở thư mục dự án

Mở **Command Prompt** hoặc **Windows Terminal**, rồi chuyển tới thư mục chứa `main.py`:

```bat
cd /d "C:\duong-dan\toi\telegram_music_downloader"
```

### 2. Tạo môi trường ảo (khuyến nghị)

```bat
py -m venv .venv
.venv\Scripts\activate
```

### 3. Cài thư viện

Nếu dự án có `requirements.txt`, chạy:

```bat
py -m pip install -r requirements.txt
```

Nếu không có tệp này, cần tham khảo các thư viện và phiên bản được khai báo trong mã nguồn. Ảnh minh họa cho thấy dự án dùng **Telethon**, nhưng chưa đủ để xác định toàn bộ phụ thuộc.

### 4. Cấu hình Telegram

Thiết lập thông tin xác thực theo hướng dẫn hoặc tệp cấu hình thực tế của dự án. **Không đăng công khai `api_hash`, mã OTP hoặc tệp session** lên GitHub.

### 5. Khởi chạy

```bat
py main.py
```

Khi chương trình hiện bảng nhóm, nhập số tương ứng rồi nhấn **Enter**. Ví dụ, nhập `1` để chọn nhóm đầu tiên. Các thao tác sau khi chọn nhóm phụ thuộc vào cách `main.py` được triển khai.

## Các cột trong bảng nhóm

| Cột | Ý nghĩa |
| --- | --- |
| `#` | Số thứ tự để chọn nhóm |
| `Title` | Tên nhóm hoặc siêu nhóm Telegram |
| `ID` | Mã định danh của nhóm |
| `Forum` | `Yes`: có chế độ chủ đề (forum); `No`: không có |

## Lưu ý bảo mật và sử dụng

- Chỉ truy cập và tải nội dung mà bạn có quyền sử dụng; tuân thủ điều khoản Telegram và quyền tác giả.
- Giữ kín thông tin API, tệp `.session`, mã đăng nhập và dữ liệu tài khoản.
- Không đưa thông tin đăng nhập vào ảnh chụp màn hình hoặc commit Git.
- Tốc độ và số lượng nội dung có thể tải phụ thuộc vào quyền truy cập, mạng và giới hạn của Telegram.

## Công nghệ

- **Python:** ngôn ngữ chính của chương trình.
- **Telethon:** thư viện kết nối Telegram API.
- **CLI / Terminal:** giao diện thao tác.

## Trạng thái tài liệu

README này được soạn dựa trên **ảnh chụp màn hình lúc chương trình đang chạy**, chưa dựa trên toàn bộ mã nguồn. Để hoàn thiện tài liệu kỹ thuật, cần đối chiếu `main.py`, cấu trúc thư mục, tệp phụ thuộc và cách lưu nhạc thực tế.
