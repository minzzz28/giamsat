# -*- coding: utf-8 -*-
"""
Cấu hình hệ thống an ninh (Security Monitoring System)
Tập tin chứa tất cả các thông số cấu hình cho hệ thống giám sát.
"""

import os

# Đường dẫn gốc của dự án
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ============================================================
# CẤU HÌNH CAMERA
# ============================================================
CAMERA_INDEX = 0          # Chỉ số camera (0 = webcam mặc định)
CAMERA_WIDTH = 1280       # Chiều rộng khung hình
CAMERA_HEIGHT = 720       # Chiều cao khung hình

# ============================================================
# CẤU HÌNH MÔ HÌNH NHẬN DIỆN
# ============================================================
YOLO_MODEL = 'yolov8n.pt'          # Tên mô hình phân tích hình ảnh (nano - nhanh nhẹ)
CONFIDENCE_THRESHOLD = 0.5         # Ngưỡng độ tin cậy mặc định (50%)

# ============================================================
# CÁC ĐỐI TƯỢNG CẦN PHÂN TÍCH
# Ánh xạ class_id của COCO sang nhãn tiếng Việt
# ============================================================
TARGET_CLASSES = {
    0: 'Người',       # person
    1: 'Xe đạp',      # bicycle
    2: 'Ô tô',        # car
    3: 'Xe máy',      # motorcycle
    5: 'Xe buýt',     # bus
    7: 'Xe tải',      # truck
    15: 'Mèo',        # cat
    16: 'Chó',        # dog
}

# ============================================================
# ĐƯỜNG DẪN THƯ MỤC VÀ CƠ SỞ DỮ LIỆU
# ============================================================
CAPTURES_DIR = os.path.join(BASE_DIR, 'captures')           # Thư mục lưu ảnh sự kiện
DATABASE_DIR = os.path.join(BASE_DIR, 'database')           # Thư mục chứa file database
DATABASE_PATH = os.path.join(DATABASE_DIR, 'security.db')    # Đường dẫn SQLite
KNOWN_FACES_DIR = os.path.join(BASE_DIR, 'known_faces')     # Thư mục lưu khuôn mặt người quen

# ============================================================
# NHẬN DẠNG NGƯỜI QUEN & CẢNH BÁO
# ============================================================
ALERT_COOLDOWN = 15            # Thời gian chờ giữa các cảnh báo trùng lặp (giây)
FACE_MATCH_TOLERANCE = 0.45    # Sai số nhận diện khuôn mặt (thấp = càng nghiêm ngặt)
ALARM_ENABLED = True           # Mặc định bật âm thanh cảnh báo còi hú

# ============================================================
# THÔNG BÁO ĐIỆN THOẠI (ZALO & TELEGRAM)
# ============================================================
NOTIFICATION_ENABLED = False    # Bật/tắt thông báo điện thoại
ZALO_PHONE = ''                # Số điện thoại đăng ký nhận Zalo CallMeBot
ZALO_API_KEY = ''              # API Key Zalo CallMeBot
TELEGRAM_BOT_TOKEN = ''        # Token bot Telegram (nếu có)
TELEGRAM_CHAT_ID = ''          # Chat ID Telegram (nếu có)

# Đảm bảo các thư mục tồn tại
for d in [CAPTURES_DIR, DATABASE_DIR, KNOWN_FACES_DIR]:
    os.makedirs(d, exist_ok=True)
