# -*- coding: utf-8 -*-
"""
Trái tim xử lý phân tích hình ảnh (OpenCV + YOLOv8) tích hợp Nhận dạng khuôn mặt.
"""

import cv2
import numpy as np
import time
import os
import threading
from datetime import datetime
from ultralytics import YOLO
import config
import database
from face_manager import FaceManager

class SecurityCamera:
    def __init__(self, event_callback=None, notifier=None):
        self.cap = None
        self.model = None
        self.face_manager = FaceManager()
        self.event_callback = event_callback  # Hàm callback khi phát hiện sự kiện
        self.notifier = notifier
        self.is_running = False
        
        # Trạng thái điều khiển
        self.monitoring_enabled = True        # Bật/tắt phân tích hình ảnh
        self.alarm_active = False              # Kích hoạt báo động còi hú
        
        # Frame đệm
        self.current_frame = None
        self.lock = threading.Lock()
        
        # Quản lý cooldown chống spam cảnh báo
        self.last_alerts = {}  # key: label -> val: timestamp
        
        # Chỉ số hiệu năng
        self.fps = 0
        self._fps_counter = 0
        self._fps_time = time.time()
        
        self._init_camera()
        self._init_model()
        
    def _init_camera(self):
        """Khởi tạo camera kết nối webcam vật lý"""
        try:
            if self.cap is not None:
                self.cap.release()
                self.cap = None

            backends = [('ANY', cv2.CAP_ANY)]
            if os.name == 'nt':
                # Trên Windows, DirectShow thường ổn định hơn MSMF cho webcam USB
                backends = [('DSHOW', cv2.CAP_DSHOW), ('MSMF', cv2.CAP_MSMF), ('ANY', cv2.CAP_ANY)]

            for backend_name, backend in backends:
                cap = cv2.VideoCapture(config.CAMERA_INDEX, backend)
                if not cap.isOpened():
                    cap.release()
                    continue

                cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
                # Đặt kích thước buffer nhỏ nhất để giảm độ trễ
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

                # Đọc thử vài frame để xác nhận backend hoạt động thực sự
                ok = False
                for _ in range(8):
                    ret, _ = cap.read()
                    if ret:
                        ok = True
                        break
                    time.sleep(0.05)

                if ok:
                    self.cap = cap
                    print(f'[OK] Kết nối thành công tới Camera index: {config.CAMERA_INDEX} (backend={backend_name})')
                    return

                cap.release()

            print(f'[LỖI] Không thể đọc hình từ Camera index: {config.CAMERA_INDEX}. Hãy kiểm tra quyền truy cập hoặc thiết bị camera.')
        except Exception as e:
            print(f'[LỖI] Có lỗi khi mở kết nối Camera: {e}')
            
    def _init_model(self):
        """Tải mô hình phân tích YOLOv8"""
        try:
            self.model = YOLO(config.YOLO_MODEL)
            print(f'[OK] Mô hình phân tích {config.YOLO_MODEL} đã sẵn sàng.')
        except Exception as e:
            print(f'[LỖI] Tải mô hình nhận dạng thất bại: {e}')
            
    def get_frame(self):
        """Lấy frame hình đã qua phân tích vẽ bounding box dưới dạng bytes JPG"""
        with self.lock:
            if self.current_frame is not None:
                ret, jpeg = cv2.imencode('.jpg', self.current_frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if ret:
                    return jpeg.tobytes()
        return None
        
    def get_raw_frame(self):
        """Lấy frame thô chưa qua phân tích vẽ (Dùng để chụp đăng ký người quen)"""
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret:
                return frame
        return None
        
    def _should_alert(self, label):
        """Kiểm tra thời gian chờ cooldown để tránh spam thông báo liên tiếp"""
        now = time.time()
        last = self.last_alerts.get(label, 0)
        cooldown = int(database.get_setting('alert_cooldown', config.ALERT_COOLDOWN))
        if now - last >= cooldown:
            self.last_alerts[label] = now
            return True
        return False
        
    def _save_capture(self, frame):
        """Lưu ảnh chụp sự kiện"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f'event_{timestamp}.jpg'
        filepath = os.path.join(config.CAPTURES_DIR, filename)
        cv2.imwrite(filepath, frame)
        return filename, filepath
        
    def _process_frame(self, frame):
        """Xử lý khung hình: Phân tích vật thể (YOLO) + Nhận diện người quen"""
        if not self.monitoring_enabled or self.model is None:
            return frame
            
        display_frame = frame.copy()
        
        # 1. Chạy mô hình phát hiện đối tượng YOLOv8
        conf_thresh = float(database.get_setting('confidence', config.CONFIDENCE_THRESHOLD))
        results = self.model(frame, conf=conf_thresh, verbose=False)
        
        persons_detected = []
        
        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue
            for box in boxes:
                cls_id = int(box.cls[0])
                conf = float(box.conf[0])
                
                # Chỉ lọc những lớp nằm trong cấu hình TARGET_CLASSES
                if cls_id not in config.TARGET_CLASSES:
                    continue
                    
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                
                if cls_id == 0:  # Lớp Người
                    persons_detected.append((x1, y1, x2, y2, conf))
                else:
                    # Các vật thể khác (Chó, mèo, xe cộ)
                    label = config.TARGET_CLASSES[cls_id]
                    color = (255, 165, 0)  # Màu cam chuyên nghiệp cho vật thể
                    cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 2)
                    text = f"{label} {conf:.0%}"
                    self._draw_label(display_frame, text, x1, y1, color)
                    
                    # Kích hoạt sự kiện phát hiện vật thể
                    if self._should_alert(f'object_{label}'):
                        filename, filepath = self._save_capture(frame)
                        event = {
                            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                            'event_type': 'object',
                            'label': label,
                            'confidence': conf,
                            'image_path': filename
                        }
                        if self.event_callback:
                            self.event_callback(event)
                            
        # 2. Xử lý nhận dạng khuôn mặt cho toàn bộ người được phát hiện
        for (x1, y1, x2, y2, conf) in persons_detected:
            # Cắt phân vùng người để nhận diện khuôn mặt
            # Mở rộng vùng biên một chút để lấy trọn mặt đầu
            h, w, _ = frame.shape
            crop_y1 = max(0, y1 - int((y2-y1)*0.1))
            crop_y2 = min(h, y2)
            crop_x1 = max(0, x1 - int((x2-x1)*0.1))
            crop_x2 = min(w, x2)
            
            person_crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]
            
            # Thực hiện nhận dạng xem là ai
            name, match_score = self.face_manager.recognize_face(person_crop)
            
            if name:
                # 2a. Đã nhận diện đúng NGƯỜI QUEN
                color = (46, 204, 113)  # Màu xanh lục ngọc chuyên nghiệp
                cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 2)
                text = f"{name} ({match_score:.0%})"
                self._draw_label(display_frame, text, x1, y1, color)
                
                if self._should_alert(f'known_{name}'):
                    filename, filepath = self._save_capture(frame)
                    event = {
                        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'event_type': 'person_known',
                        'label': name,
                        'confidence': match_score,
                        'image_path': filename
                    }
                    if self.event_callback:
                        self.event_callback(event)
            else:
                # 2b. NGƯỜI LẠ XÂM NHẬP -> Kích hoạt BÁO ĐỘNG ĐỎ
                color = (231, 76, 60)  # Màu đỏ cảnh báo
                cv2.rectangle(display_frame, (x1, y1), (x2, y2), color, 3)
                text = f"NGUOI LA ({conf:.0%})"
                self._draw_label(display_frame, text, x1, y1, color)
                
                # Bật trạng thái còi hú nếu được phép
                alarm_enabled = database.get_setting('alarm_enabled', str(config.ALARM_ENABLED)) == 'True'
                if alarm_enabled:
                    self.alarm_active = True
                    
                if self._should_alert('unknown_person'):
                    filename, filepath = self._save_capture(frame)
                    event = {
                        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                        'event_type': 'person_unknown',
                        'label': 'Người lạ',
                        'confidence': conf,
                        'image_path': filename
                    }
                    if self.event_callback:
                        self.event_callback(event)
                        
                    # Gửi cảnh báo điện thoại
                    if self.notifier:
                        alert_msg = (
                            f"🚨 <b>CẢNH BÁO XÂM NHẬP</b>\n\n"
                            f"⚠️ Phát hiện NGƯỜI LẠ trước camera!\n"
                            f"🕐 Thời gian: {event['timestamp']}\n"
                            f"📊 Độ tin cậy: {conf:.0%}\n"
                            f"📍 Hãy kiểm tra hệ thống giám sát ngay."
                        )
                        self.notifier.send_alert(alert_msg, filepath)
                        
        return display_frame
        
    def _draw_label(self, frame, text, x, y, color):
        """Vẽ nhãn văn bản tiếng Việt tinh tế có nền màu sắc mờ"""
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.5
        thickness = 1
        (w, h), _ = cv2.getTextSize(text, font, font_scale, thickness)
        
        # Đảm bảo nhãn không bị vẽ tràn mép trên khung hình
        label_y = max(y, h + 15)
        
        # Vẽ hộp nền chữ mờ
        cv2.rectangle(frame, (x, label_y - h - 10), (x + w + 10, label_y), color, -1)
        # Vẽ text màu trắng trên nền hộp màu
        cv2.putText(frame, text, (x + 5, label_y - 5), font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)
        
    def _generate_error_frame(self):
        """Tạo khung hình báo lỗi thẩm mỹ khi mất tín hiệu camera"""
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        # Tạo hiệu ứng nhấp nháy đỏ dịu
        pulse = int(127 + 128 * np.sin(time.time() * 3))
        cv2.rectangle(frame, (5, 5), (635, 475), (0, 0, pulse), 2)
        
        cv2.putText(frame, 'MAT KET NOI CAMERA', (160, 230),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 230), 2, cv2.LINE_AA)
        cv2.putText(frame, 'Vui long kiem tra camera USB hoac Webcam', (110, 270),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (120, 120, 120), 1, cv2.LINE_AA)
        return frame
        
    def run(self):
        """Vòng lặp chính đọc và phân tích khung hình camera"""
        self.is_running = True
        read_failures = 0
        while self.is_running:
            if self.cap is None or not self.cap.isOpened():
                with self.lock:
                    self.current_frame = self._generate_error_frame()
                time.sleep(1.0)
                self._init_camera()
                read_failures = 0
                continue
                
            ret, frame = self.cap.read()
            if not ret:
                read_failures += 1
                with self.lock:
                    self.current_frame = self._generate_error_frame()
                if read_failures >= 10:
                    if self.cap is not None:
                        self.cap.release()
                        self.cap = None
                    time.sleep(0.5)
                else:
                    time.sleep(0.1)
                continue
            read_failures = 0
                
            # Xử lý và phân tích hình ảnh
            processed = self._process_frame(frame)
            
            # Tính toán FPS
            self._fps_counter += 1
            elapsed = time.time() - self._fps_time
            if elapsed >= 1.0:
                self.fps = self._fps_counter / elapsed
                self._fps_counter = 0
                self._fps_time = time.time()
                
            # Ghi FPS
            cv2.putText(processed, f"FPS: {self.fps:.1f}", (10, 25),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (46, 204, 113), 1, cv2.LINE_AA)
            
            # Ghi đồng hồ hệ thống góc phải bên dưới
            clock_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cv2.putText(processed, clock_str, (processed.shape[1] - 180, processed.shape[0] - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1, cv2.LINE_AA)
            
            with self.lock:
                self.current_frame = processed
                
            time.sleep(0.03)  # Giới hạn ~30 FPS để tiết kiệm năng lượng CPU
            
    def start(self):
        """Khởi động luồng chạy nền camera"""
        thread = threading.Thread(target=self.run, daemon=True)
        thread.start()
        
    def stop(self):
        """Dừng thu hình"""
        self.is_running = False
        if self.cap:
            self.cap.release()
            
    def stop_alarm(self):
        """Tắt chuông báo động"""
        self.alarm_active = False
        
    def generate_mjpeg(self):
        """Sinh ra luồng dữ liệu truyền phát MJPEG cho Flask route"""
        while True:
            frame_bytes = self.get_frame()
            if frame_bytes:
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            else:
                time.sleep(0.1)
