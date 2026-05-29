# Kế hoạch triển khai: Hệ thống Giám sát An ninh bằng Hình ảnh (Python + YOLOv8 Security Monitor)

Hệ thống này sẽ là một ứng dụng giám sát an ninh thông minh vượt trội, sử dụng **Python** làm backend xử lý hình ảnh với mô hình AI tiên tiến **YOLOv8** kết hợp với một **Web Dashboard** có giao diện cực kỳ hiện đại, cao cấp theo phong cách Glassmorphism (kính mờ) để người dùng theo dõi trực tiếp, xem lịch sử cảnh báo và cấu hình hệ thống.

Với cấu hình máy tính rất mạnh của bạn (Ryzen 7, 16GB RAM, RTX 4060), YOLOv8 (bản Nano hoặc Small) sẽ chạy **cực kỳ mượt mà** với tốc độ khung hình cao (FPS cao), đem lại độ chính xác nhận diện tuyệt vời (phân biệt rõ ràng người, xe cộ, động vật, v.v.).

---

## Ý tưởng thiết kế và Trải nghiệm người dùng (UX/UI)

1. **Giao diện Cao cấp (Premium Glassmorphism)**:
   - Sử dụng tông màu tối (Deep Dark Blue/Slate background) kết hợp với các hiệu ứng kính mờ (backdrop-filter: blur).
   - Nút nhấn, thẻ thông tin có viền phát sáng gradient, hiệu ứng hover mượt mà và chuyển cảnh sinh động.
   - Phông chữ hiện đại (Outfit hoặc Inter từ Google Fonts).
2. **Tính năng trực quan**:
   - **Live Stream**: Luồng video trực tiếp từ Webcam với khung nhận diện (Bounding Box) của YOLOv8 thời gian thực (được dán nhãn cụ thể như "Person", "Dog", v.v.).
   - **Real-time Event Log**: Danh sách các sự kiện được cập nhật liên tục (Server-Sent Events - SSE) hiển thị thời gian, loại cảnh báo (ví dụ: "Phát hiện Người", "Phát hiện Động vật") và ảnh chụp snapshot.
   - **Settings Control**: Cho phép bật/tắt camera, điều chỉnh độ nhạy/độ tin cậy nhận diện (Confidence Threshold) và bật/tắt chế độ chụp ảnh lưu trữ.
   - **Analytics Dashboard**: Thống kê số lượng cảnh báo trong ngày dưới dạng các thẻ chỉ số đẹp mắt.

---

## Kiến trúc Hệ thống & Công nghệ sử dụng

- **Backend (Python)**:
  - **Flask**: Web framework nhẹ để phục vụ web pages, REST API điều khiển và luồng video streaming (MJPEG).
  - **OpenCV (`opencv-python`)**: Xử lý camera, chụp hình và hiển thị luồng hình ảnh.
  - **Ultralytics (`ultralytics` - YOLOv8)**: Mô hình AI tiên tiến phát hiện vật thể thời gian thực. Bản YOLOv8 Nano (`yolov8n.pt`) chỉ nặng khoảng 6MB nhưng độ chính xác cực tốt và tốc độ xử lý siêu nhanh.
  - **SQLite / JSON Database**: Lưu trữ lịch sử sự kiện giám sát.
- **Frontend (Web Dashboard)**:
  - **HTML5 & Vanilla CSS**: Thiết kế responsive, bố cục CSS Grid/Flexbox hiện đại, sử dụng hiệu ứng chuyển động mịn màng.
  - **JavaScript (ES6)**: Kết nối API, điều khiển luồng camera, cập nhật danh sách sự kiện thời gian thực bằng SSE (Server-Sent Events) mà không cần reload trang.

---

## Cấu trúc thư mục dự án

Dự án sẽ được triển khai trực tiếp trong thư mục `c:/Users/ADMIN/OneDrive/Tài liệu/giám sát`:

```text
giám sát/
│
├── app.py                 # File chạy chính của ứng dụng Flask
├── camera.py              # Xử lý Camera, luồng hình ảnh & thuật toán phát hiện (OpenCV + YOLOv8)
├── database.py            # Lưu trữ và truy vấn danh sách sự kiện (SQLite)
├── config.py              # Cấu hình hệ thống (ngưỡng phát hiện, thư mục lưu trữ...)
│
├── database/              # Thư mục chứa file SQLite
│   └── security.db
│
├── captures/              # Thư mục lưu trữ ảnh chụp khi có cảnh báo
│
└── static/                # Tài nguyên giao diện Web
    ├── css/
    │   └── style.css      # CSS Glassmorphism cao cấp
    └── js/
        └── main.js        # Logic điều khiển, gọi API và SSE
```

---

## Các bước triển khai chi tiết

### Bước 1: Chuẩn bị môi trường & Cài đặt thư viện
- Tạo môi trường ảo Python (`venv`).
- Cài đặt các thư viện cần thiết: `Flask`, `opencv-python`, `numpy`, `ultralytics`.

### Bước 2: Viết Module Xử lý hình ảnh (`camera.py`)
- Định nghĩa class `VideoCamera` để kết nối Webcam máy tính.
- Tải mô hình YOLOv8 Nano (`yolov8n.pt`). Trong lần đầu chạy, `ultralytics` sẽ tự động tải model này về (rất nhẹ, ~6MB).
- Thực hiện nhận diện vật thể trên từng khung hình từ camera. Nếu phát hiện đối tượng mục tiêu (như người `person`, hoặc các vật thể cấu hình trước), hệ thống sẽ vẽ bounding box và nhãn tên trực tiếp lên luồng video.
- Tạo hàm sinh luồng dữ liệu hình ảnh (mjpeg streaming) để Flask truyền tải trực tiếp lên trình duyệt.
- Chụp và lưu ảnh vào thư mục `captures/` khi phát hiện sự kiện đáng ngờ.

### Bước 3: Cơ sở dữ liệu sự kiện (`database.py`)
- Khởi tạo SQLite database chứa bảng `events` (id, timestamp, type, image_path).
- Viết các hàm thêm sự kiện mới và lấy danh sách các sự kiện gần đây để hiển thị lên UI.

### Bước 4: Viết Server Backend (`app.py`)
- Định nghĩa các Route:
  - `/`: Trang chủ Dashboard.
  - `/video_feed`: Stream video trực tiếp từ `camera.py`.
  - `/api/events`: Lấy danh sách sự kiện dưới dạng JSON.
  - `/api/settings`: Đọc/ghi các thiết lập cấu hình hệ thống (ví dụ: Thay đổi độ tin cậy nhận diện `conf_threshold`).
  - `/api/events/stream`: Server-Sent Events (SSE) để đẩy sự kiện mới tức thời xuống giao diện web.
  - Phục vụ file tĩnh (ảnh chụp sự kiện từ thư mục `captures/`).

### Bước 5: Thiết kế Giao diện Web Dashboard (`style.css` & `index.html`)
- Thiết kế layout responsive với Sidebar điều khiển và khu vực hiển thị Live Stream chính.
- Sử dụng bảng màu tối sang trọng: nền gradient từ xanh đậm đen `#0d1117` sang `#161b22`, các card bằng kính mờ với viền phát sáng neon `#00f2fe` và `#4facfe`.
- Bảng nhật ký sự kiện có ảnh thumbnail đi kèm, nhấp vào để phóng to xem chi tiết ảnh chụp bằng lightbox đẹp mắt.

### Bước 6: Lập trình Logic JS Frontend (`main.js`)
- Kết nối tới SSE endpoint để nhận cảnh báo ngay khi phát hiện xâm nhập và chèn thẻ sự kiện vào đầu danh sách với hiệu ứng fade-in mượt mà.
- Thiết lập các nút điều khiển: Bật/Tắt giám sát, thay đổi độ nhạy (Confidence Threshold) qua Fetch API.

---

## Kế hoạch kiểm thử & Xác minh (Verification Plan)

### Kiểm thử Tự động & Thủ công
1. **Khởi chạy ứng dụng**: Chạy lệnh `python app.py` và truy cập vào `http://localhost:5000` để kiểm tra khả năng hiển thị giao diện.
2. **Kiểm tra Live Stream**: Xác minh camera hoạt động, khung hình chuyển động mượt mà.
3. **Thử nghiệm Phát hiện (Detection)**:
   - Di chuyển trước webcam để kiểm tra xem hệ thống có nhận diện "person" và vẽ khung bao quanh hay không.
   - Kiểm tra xem ảnh chụp có được lưu vào thư mục `captures/` hay không.
   - Xác minh xem nhật ký sự kiện trên Web UI có tự động cập nhật thời gian thực không.
4. **Kiểm tra tùy chỉnh cấu hình**: Thay đổi độ tin cậy nhận diện trên Web UI và kiểm tra xem backend có áp dụng cấu hình mới ngay lập tức không.
