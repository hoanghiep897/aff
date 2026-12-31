# AFF — Video Research

Công cụ cá nhân để tìm kiếm video tham khảo từ nhiều nền tảng, lưu link gốc, xem số liệu công khai và tìm ý tưởng sản phẩm. Không tải hoặc đăng lại video; có thể xem bằng trình phát nhúng chính thức của nền tảng.

## Chạy miễn phí trên Mac / Linux

Cần Python 3.10+, Node.js 22.22.2+ (nhánh 22), 24.15.0+ (nhánh 24) hoặc 26+, npm và curl (thường có sẵn trên macOS).

```bash
git clone https://github.com/hoanghiep897/aff.git
cd aff
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
npm install --no-audit --no-fund --prefix .tools catbus-cli@0.3.0
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Mở http://127.0.0.1:8000. YouTube và Bilibili không cần cài Catbus. Không cần dịch vụ cloud, API trả phí hoặc API key. Không mở backend ra Internet vì app được thiết kế cho sử dụng cá nhân, chưa có hệ thống xác thực người dùng.

## Các nguồn

| Nguồn | Connector | Tình trạng kiểm thử |
|---|---|---|
| YouTube / Shorts | Đọc metadata trang tìm kiếm công khai YouTube bằng curl | Đã trả về video thực tế, không cần login |
| Douyin | Catbus CLI | Cần phiên đăng nhập |
| Xiaohongshu (RedNote) | Catbus CLI | Cần phiên đăng nhập |
| Kuaishou | Catbus CLI | Cần phiên đăng nhập |
| Bilibili | API WBI công khai (tham khảo MyDouyin) | Đã trả 8 video thật từ truy vấn tiếng Trung, không dùng tài khoản; có thể gặp HTTP 412/CAPTCHA |
| TikTok | Catbus CLI | Cần phiên đăng nhập |

Các nguồn Catbus đã được thử với bản 0.3.0 và đều trả mã AUTH_REQUIRED ở môi trường chưa đăng nhập. Chưa xác nhận truy vấn thành công sau đăng nhập. Nếu nền tảng chặn hoặc có CAPTCHA, app báo trạng thái và đưa link tìm ngay trên nguồn; không tự động vượt hạn chế. Connector YouTube đọc cấu trúc HTML công khai, có thể cần cập nhật nếu giao diện thay đổi.

## Đăng nhập nguồn bằng tài khoản của chính bạn

Đăng nhập trong terminal (không nhập mật khẩu/cookie vào web AFF). Hãy dùng cùng tài khoản hệ điều hành chạy backend. Thực hiện theo hướng dẫn QR của Catbus:

```bash
.tools/node_modules/.bin/catbus douyin auth login
.tools/node_modules/.bin/catbus xhs auth login
.tools/node_modules/.bin/catbus kuaishou auth login
.tools/node_modules/.bin/catbus bilibili auth login
```

TikTok bản CLI hiện tại chỉ hỗ trợ nhập cookie từ phiên hợp lệ của chính bạn. Tham khảo tài liệu upstream; không gửi cookie cho người khác hoặc lưu vào Git. Có thể bỏ chọn TikTok nếu không muốn cấu hình.

Catbus CLI cũng có thể được cài sẵn trong PATH; đặt biến AFF_CATBUS để chỉ định đường dẫn khác.

## Sử dụng

- Tìm từ khóa tiếng Việt, chỉnh từ khóa tiếng Trung/Anh theo từng nhóm nền tảng.
- Từ điển gợi ý từ khóa chạy offline; không phải công cụ dịch tự động mọi câu. Từ chưa có trong từ điển giữ nguyên.
- Chọn tối đa sáu nguồn và 5–20 video mỗi nguồn. Backend xử lý đồng thời tối đa ba nguồn, cache thành công trong 5 phút, tạm ngừng khi nguồn báo giới hạn.
- Xem ảnh bìa, tác giả, lượt thích, lượt xem, bình luận (nếu nguồn cung cấp). Dấu ~ cho biết số lượt xem ước lượng từ nhãn rút gọn YouTube. Không giả định số liệu thiếu bằng 0.
- Sắp xếp theo tương tác hoặc ngày đăng (chỉ khi có dữ liệu ngày chính xác), lưu link bằng dấu sao, xuất JSON. Link đã lưu chỉ nằm trong localStorage trình duyệt.
- Mở video gốc hoặc trang kết quả của từng nguồn nếu connector chưa hoạt động.

## Phát triển

```bash
python -m unittest discover -s tests -v
```

FastAPI + HTML/CSS/JS thuần; không cần build frontend. API: GET /api/health, GET /api/keywords?q=..., POST /api/search.

Catbus: https://github.com/cv-cat/catbus (xem package https://www.npmjs.com/package/catbus-cli và tài liệu upstream tương ứng).
Catbus là phần mềm mã nguồn mở phục vụ học tập/nghiên cứu; tuân thủ yêu cầu và điều khoản của từng nền tảng. Dự án này chỉ phục vụ việc xem và nghiên cứu video cá nhân.

## Dịch từ khóa tự động (Việt → Trung giản thể / Anh)

- Từ điển sản phẩm cung cấp các từ khóa tìm kiếm phổ biến ngay lập tức.
- Nếu Chrome hỗ trợ Translator API, AFF tự dịch trên thiết bị; lần đầu Chrome có thể cần tải mô hình và thao tác người dùng. Không cần key hay phí API.
- MyMemory (https://mymemory.translated.net/doc/spec.php) là API miễn phí dự phòng cho trình duyệt không hỗ trợ hoặc không tải được mô hình. Hạn mức 5.000 ký tự/ngày cho truy cập ẩn danh và có thể bị chia sẻ theo IP server. Bản dịch được cache; nếu hết lượt không tự gửi lại liên tục.
- Có thể cấu hình Azure Translator (gói F0 miễn phí, tự tạo tài nguyên Azure và lưu key ở biến môi trường phía server, không lưu Git) bằng `AFF_AZURE_TRANSLATOR_KEY` và `AFF_AZURE_TRANSLATOR_REGION` (nếu tài nguyên yêu cầu region). Khi có key, API server ưu tiên Azure trước MyMemory cho từ khóa mới.
- Không bắt buộc cấu hình dịch vụ trả phí. Nếu không dịch được, ô dịch bị bỏ trống để người dùng chỉnh tay, không giả vờ đã dịch.
- Khi dùng MyMemory/Azure, từ khóa được gửi tới dịch vụ dịch. Chrome dịch trên thiết bị. Không nhập dữ liệu nhạy cảm vào ô từ khóa.

## Kết nối các nguồn với Vercel miễn phí

Ứng dụng Vercel chạy Python serverless, không có Catbus/phiên đăng nhập.
Để tìm dữ liệu **Douyin, Xiaohongshu, Kuaishou, Bilibili và TikTok** từ cùng giao diện Vercel,
chạy bridge trên Mac của bạn. Không dùng VPS, tunnel, hoặc lưu cookie vào Vercel.

1. Clone repo (nếu chưa có) và vào thư mục:

   ```bash
   git clone https://github.com/hoanghiep897/aff.git
   cd aff
   ```

   Nếu đã clone, dùng `git pull`.

2. Cài và đăng nhập nguồn bằng các lệnh sau (chạy một lần cho từng nguồn, quét QR):

   ```bash
   bash scripts/companion.sh login douyin
   bash scripts/companion.sh login xhs
   bash scripts/companion.sh login kuaishou
   bash scripts/companion.sh login bilibili
   ```

   TikTok: Catbus chỉ hỗ trợ nhập phiên hợp lệ của chính bạn; xem hướng dẫn
   tại https://github.com/cv-cat/catbus. Không dán cookie lên AFF.

3. Khởi động cầu nối:

   ```bash
   bash scripts/companion.sh
   ```

4. Mở https://aff-eta-cyan.vercel.app bằng Chrome, bấm **Kết nối nguồn khác**, nhập mã
   ghép nối in trong terminal. Chấp thuận quyền mạng cục bộ của Chrome nếu trình duyệt hỏi.
   Mã chỉ dùng trong bộ nhớ tab; tải lại trang hoặc mở tab mới cần kết nối lại.
   Giữ terminal chạy trong lúc tìm. Khi tắt terminal, website vẫn tìm YouTube.
   Mã mới sinh khi khởi động lại.

Cầu nối lắng nghe duy nhất ở `127.0.0.1:8766`, chỉ cho phép hai origin AFF chính thức,
yêu cầu mã ngẫu nhiên, kiểm tra danh sách nguồn và tham số, trả metadata video và link.
Không truyền cookie, không chuyển tiếp token đăng nhập, không tự động vượt CAPTCHA.
Nếu trình duyệt chặn kết nối mạng cục bộ, dùng toàn bộ app trên máy bằng:

```bash
bash scripts/companion.sh local
```

và mở http://127.0.0.1:8000. Các nguồn chỉ tìm được video sau khi đăng nhập thành công,
và có thể bị nền tảng hạn chế theo điều khoản/phiên truy cập.

## Tìm link công khai không cần tài khoản nền tảng

Nếu chưa có Catbus hoặc tài khoản nguồn, website mặc định dùng Tavily Search
trong chế độ keyless chính thức (https://docs.tavily.com/documentation/keyless)
để tìm các link video/bài đăng công khai đã được lập chỉ mục trên web.
YouTube và Bilibili tìm trực tiếp; Bilibili chỉ dùng chỉ mục web dự phòng khi API công khai không trả video. Giới hạn: không thể bảo đảm đủ video, kết
quả mới nhất, ảnh bìa hay số liệu tương tác; Xiaohongshu có thể trả bài đăng
ảnh, được ghi rõ là chưa xác nhận video. Khi mở link, nền tảng vẫn có thể
yêu cầu xác thực. Không tải media hoặc vượt CAPTCHA.

Một tìm kiếm nhóm tiếng Trung và một tìm kiếm tiếng Anh (nếu có chọn TikTok)
giúp giảm số lượt gọi; chọn riêng một nguồn để cải thiện độ phủ. Backend cache
kết quả 10 phút và dừng gọi khi API báo giới hạn. Nút "Tìm trên Google" luôn
chuyển tới truy vấn giới hạn đúng tên miền nguồn.

Tavily keyless miễn phí, có giới hạn IP. Khi hết lượt, có thể tạo API key
ở https://app.tavily.com (1.000 credits miễn phí mỗi tháng, không yêu cầu
thẻ theo tài liệu), lưu biến môi trường `AFF_TAVILY_API_KEY` phía server.
Không cần tài khoản Douyin, Xiaohongshu, Bilibili, Kuaishou hoặc TikTok.
Không gửi key ở chat, không lưu Git. Nếu không muốn gọi, đặt
`AFF_WEB_INDEX_DISABLED=1`. Không bật gói trả phí mặc định.

## Bilibili công khai (không cần tài khoản)

Connector `bilibili_guest.py` tham khảo giao thức WBI và các trường dữ liệu do
[MyDouyin](https://github.com/margbug01/MyDouyin) cung cấp (Apache-2.0).
Nó chỉ truy vấn metadata tìm kiếm công khai, không gửi cookie, không tạo giả thiết bị,
không tải video hoặc vượt xác minh. Khi có 412, 429 hoặc voucher xác minh, AFF
dừng gọi nguồn trong thời gian cooldown và có thể dùng link đã được lập chỉ mục.
Không nhầm số danmaku với số bình luận. Trường số liệu không có được hiển thị —.

Kiểm tra 31/12/2026: tìm `春节装饰彩灯串` đã trả 8 link video thật trên môi trường thử nghiệm.
Chất lượng từ khóa có thể khác theo cách dịch. XHS trả HTML công khai nhưng không
chứa kết quả tìm kiếm ở lần kiểm tra; chưa tích hợp plugin XHS. Douyin v5
không hỗ trợ tìm video theo từ khóa cho khách, nên chưa thay connector đó.


## Xem trực tiếp trong AFF

Bấm **Xem ngay** trên ảnh bìa video Bilibili hoặc YouTube để mở trình phát
nhúng chính thức ngay trên ô kết quả, không mở popup. Ô video mở rộng để
điều khiển dễ hơn; các kết quả khác vẫn cuộn bình thường. Chỉ nạp một iframe
khi người dùng bấm xem, không tải video về AFF và không tự động phát. Bấm
**Thu nhỏ** hoặc chọn video khác sẽ dừng trình phát cũ.
Video bị giới hạn khu vực, đăng nhập hoặc không cho phép nhúng vẫn phải mở
ở trang gốc. Các nguồn chưa có trình phát nhúng được hỗ trợ giữ liên kết gốc.

Tài liệu: https://player.bilibili.com/ và
https://developers.google.com/youtube/player_parameters.
