# Telegram Conversation Summarizer

Bot Telegram tóm tắt hội thoại đã dán/chuyển tiếp và bản ghi âm bằng Google Gemini. Bot chỉ hoạt động trong chat riêng và sẽ gom các tin nhắn trong vài giây trước khi tạo bản tóm tắt.

## Tính năng

- Tóm tắt nhiều tin nhắn được dán hoặc chuyển tiếp.
- Tự gom tin nhắn sau khoảng thời gian chờ cấu hình.
- Tóm tắt voice, audio và file ghi âm từ Telegram.
- Hỗ trợ MP3, WAV, OGG, M4A, AAC và FLAC.
- Tự chuyển M4A/MP4 sang MP3 bằng FFmpeg được cung cấp bởi `imageio-ffmpeg`.
- Chia bản tóm tắt dài thành nhiều tin Telegram.
- Tách theo từng cuộc trò chuyện Telegram để tránh trộn dữ liệu.

## Kết quả tóm tắt

Gemini trả kết quả theo bốn mục:

- `Chủ đề`
- `Diễn biến`
- `Việc cần làm`
- `Điểm chưa rõ`

## Yêu cầu

- Python 3.12 được khuyến nghị.
- Bot Telegram do [BotFather](https://t.me/BotFather) tạo.
- Google Gemini API key.
- Kết nối Internet.

## Cài đặt trên Windows

1. Mở terminal tại thư mục dự án.

2. Tạo và kích hoạt môi trường Python:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

3. Cài thư viện:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

4. Tạo file cấu hình:

```powershell
Copy-Item .env.example .env
```

5. Điền giá trị vào `.env`:

```dotenv
TELEGRAM_BOT_TOKEN=
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.5-flash
```

`GEMINI_MODEL` có thể thay đổi theo model Gemini có quyền truy cập. Các tên secret chỉ nên lưu trong `.env`; file này đã được thêm vào `.gitignore`.

## Chạy bot

```powershell
python -m sumbot
```

Bot bắt đầu chạy ở chế độ polling. Nếu cấu hình thiếu, chương trình sẽ dừng và báo tên biến môi trường còn thiếu.

## Lệnh Telegram

Trong chat riêng với bot:

| Lệnh | Chức năng |
|---|---|
| `/start` hoặc `/help` | Hiển thị hướng dẫn |
| `/sum` | Tóm tắt ngay các tin đang gom |
| `/clear` | Hủy các tin đang gom |

Bot cũng tự tóm tắt sau vài giây kể từ tin cuối cùng. Thời gian chờ mặc định là 4 giây.

## Gửi nội dung

### Hội thoại dạng chữ

Dán hoặc chuyển tiếp các tin nhắn vào chat riêng. Bot ghi nhận tên người gửi, thời gian và nhãn chuyển tiếp khi dữ liệu có sẵn.

### Voice hoặc file ghi âm

Gửi voice hoặc file audio trong Telegram. Kích thước tối đa mặc định là 20 MB.

- File đã hỗ trợ được gửi trực tiếp sang Gemini.
- File M4A/MP4 được chuyển thành MP3 trước.
- Có thể thêm chú thích bằng cách gắn phần mô tả vào file audio.

## Cấu trúc thư mục

```text
sumbot/
  __main__.py       Điểm khởi động bot
  bot.py            Lệnh, handler và quy trình gom tin
  config.py         Đọc cấu hình .env
  summarizer.py     Gọi Google Gemini cho text và audio
  convert.py        Chuyển M4A/MP4 sang MP3 bằng FFmpeg
  textutil.py       Format tin nhắn, MIME và chia text
tests/
  test_convert.py   Kiểm tra nhận diện và chuyển đổi M4A
  test_textutil.py  Kiểm tra format, MIME và chia text
```

## Kiểm thử

Chạy toàn bộ test:

```powershell
python -m pytest
```

Test chuyển đổi audio sẽ tạo file M4A/MP3 tạm và tự dọn sau khi kết thúc.

## Giới hạn

- Bot chỉ nhận tin nhắn trong chat riêng.
- Chỉ xử lý text, voice và file audio.
- Nội dung được gửi tới Telegram và Google Gemini để xử lý.
- Chất lượng voice-to-summary phụ thuộc model Gemini và chất lượng bản ghi.
- Không lưu lịch sử hội thoại lâu dài; dữ liệu đang gom chỉ nằm trong bộ nhớ của tiến trình.

## Bảo mật

- Không commit hoặc gửi `.env` lên Git.
- Không đặt API key hoặc bot token trực tiếp trong source code.
- Nếu token/key từng được chia sẻ hoặc commit ngoài ý muốn, hãy thu hồi và tạo credential mới ngay.
