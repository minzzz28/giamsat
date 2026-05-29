# -*- coding: utf-8 -*-
"""
Bộ quản lý nhận dạng khuôn mặt (Face Recognition Manager) cho người quen.
Hỗ trợ cơ chế tự động chuyển sang chế độ dự phòng nếu thư viện dlib/face_recognition bị thiếu.
"""

import os
import pickle
import numpy as np
import cv2
from datetime import datetime
import config
import database

try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
    print('[OK] Đã tải thư viện face_recognition thành công.')
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    print('[CẢNH BÁO] Thư viện face_recognition hoặc dlib chưa được cài đặt.')
    print('          Chức năng nhận diện khuôn mặt người quen sẽ hoạt động ở chế độ dự phòng.')

class FaceManager:
    def __init__(self):
        self.known_encodings = []  # Danh sách numpy arrays chứa vector đặc trưng
        self.known_names = []      # Danh sách tên tương ứng
        self.known_ids = []        # Danh sách ID trong CSDL
        self.load_known_faces()
    
    def load_known_faces(self):
        """Tải toàn bộ dữ liệu khuôn mặt người quen đã đăng ký vào bộ nhớ RAM"""
        self.known_encodings = []
        self.known_names = []
        self.known_ids = []
        
        if not FACE_RECOGNITION_AVAILABLE:
            return
            
        faces = database.get_known_faces()
        for face in faces:
            if face['face_encoding']:
                try:
                    encoding = pickle.loads(face['face_encoding'])
                    self.known_encodings.append(encoding)
                    self.known_names.append(face['name'])
                    self.known_ids.append(face['id'])
                except Exception as e:
                    print(f'[LỖI] Không thể giải mã khuôn mặt ID {face["id"]}: {e}')
                    
        print(f'[OK] Đã tải {len(self.known_encodings)} khuôn mặt người quen vào cache.')
    
    def register_face(self, name, image_path=None, frame=None):
        """
        Đăng ký một khuôn mặt người quen mới.
        Nhận vào đường dẫn file ảnh hoặc frame hình OpenCV.
        Trả về: (success: bool, message: str, face_id: int hoặc None)
        """
        if not FACE_RECOGNITION_AVAILABLE:
            return False, 'Không khả dụng: Thư viện face-recognition chưa được cài đặt trên thiết bị này.', None
            
        try:
            if image_path:
                image = face_recognition.load_image_file(image_path)
            elif frame is not None:
                image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            else:
                return False, 'Không tìm thấy dữ liệu ảnh đầu vào.', None
                
            # Phát hiện vị trí khuôn mặt
            face_locations = face_recognition.face_locations(image)
            if not face_locations:
                return False, 'Không phát hiện thấy bất kỳ khuôn mặt nào trong ảnh.', None
            if len(face_locations) > 1:
                return False, f'Phát hiện {len(face_locations)} khuôn mặt. Vui lòng sử dụng ảnh chỉ chứa duy nhất 1 người.', None
                
            # Trích xuất vector đặc trưng khuôn mặt (encoding)
            encodings = face_recognition.face_encodings(image, face_locations)
            if not encodings:
                return False, 'Không thể mã hóa các đặc trưng trên khuôn mặt này.', None
                
            encoding = encodings[0]
            encoding_bytes = pickle.dumps(encoding)
            
            # Lưu ảnh chân dung gốc vào thư mục known_faces
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f'face_{timestamp}_{name.replace(" ", "_")}.jpg'
            save_path = os.path.join(config.KNOWN_FACES_DIR, filename)
            
            if image_path:
                img = cv2.imread(image_path)
                if img is not None:
                    cv2.imwrite(save_path, img)
            elif frame is not None:
                cv2.imwrite(save_path, frame)
                
            # Lưu thông tin vào database
            face_id = database.add_known_face(name, filename, encoding_bytes)
            
            # Cập nhật cache cục bộ trong bộ nhớ RAM
            self.known_encodings.append(encoding)
            self.known_names.append(name)
            self.known_ids.append(face_id)
            
            return True, f'Đã đăng ký thành công người quen: {name}', face_id
            
        except Exception as e:
            return False, f'Có lỗi xảy ra khi xử lý khuôn mặt: {str(e)}', None
            
    def recognize_face(self, frame, face_location=None):
        """
        Nhận dạng một khuôn mặt xuất hiện trong một khung hình.
        Trả về: (name: str hoặc None, score: float)
        Nếu nhận dạng ra người quen -> Trả về (tên_người_quen, độ_khớp)
        Nếu là người lạ -> Trả về (None, 0.0)
        """
        if not FACE_RECOGNITION_AVAILABLE or not self.known_encodings:
            return None, 0.0
            
        try:
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Nếu đã có vị trí sẵn (bounding box), chỉ trích xuất tại vị trí đó
            if face_location:
                face_locations = [face_location]
            else:
                face_locations = face_recognition.face_locations(rgb_frame)
                
            if not face_locations:
                return None, 0.0
                
            encodings = face_recognition.face_encodings(rgb_frame, face_locations)
            if not encodings:
                return None, 0.0
                
            face_encoding = encodings[0]
            
            # So sánh khoảng cách Euclid giữa khuôn mặt hiện tại và các khuôn mặt đã lưu
            # Khoảng cách càng nhỏ = độ tương đồng càng cao
            distances = face_recognition.face_distance(self.known_encodings, face_encoding)
            if len(distances) == 0:
                return None, 0.0
                
            best_match_idx = np.argmin(distances)
            best_distance = distances[best_match_idx]
            
            # Lấy giá trị ngưỡng sai số nhận diện động từ database hoặc config
            tolerance = float(database.get_setting('face_tolerance', config.FACE_MATCH_TOLERANCE))
            
            if best_distance <= tolerance:
                confidence = 1.0 - best_distance
                return self.known_names[best_match_idx], confidence
                
            return None, 0.0
            
        except Exception as e:
            print(f'[LỖI] Nhận dạng khuôn mặt thất bại: {e}')
            return None, 0.0
            
    def remove_face(self, face_id):
        """Xóa khuôn mặt khỏi hệ thống an ninh"""
        face = database.get_known_face(face_id)
        if face:
            # Xóa file ảnh chân dung vật lý
            image_path = os.path.join(config.KNOWN_FACES_DIR, face['image_path'])
            if os.path.exists(image_path):
                try:
                    os.remove(image_path)
                except Exception as e:
                    print(f'[CẢNH BÁO] Không thể xóa file ảnh {image_path}: {e}')
            
            # Xóa trong database
            database.delete_known_face(face_id)
            
            # Tải lại bộ nhớ cache
            self.load_known_faces()
            return True
        return False
