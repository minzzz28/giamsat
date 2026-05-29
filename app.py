# -*- coding: utf-8 -*-
"""
Điểm điều phối máy chủ Flask (REST API, SSE, Video streaming).
"""

import os
import json
import time
import threading
from queue import Queue, Empty
from flask import Flask, render_template, Response, request, jsonify, send_from_directory
import config
import database
from camera import SecurityCamera
from notifier import SecurityNotifier

app = Flask(__name__, template_folder='templates', static_folder='static')

# Khởi tạo CSDL và bộ phát thông báo điện thoại
database.init_db()
notifier = SecurityNotifier()

# Hàng đợi SSE lắng nghe sự kiện thời gian thực từ trình duyệt
sse_clients = []
sse_lock = threading.Lock()

def broadcast_event(event_data):
    """Callback lưu trữ sự kiện vào CSDL và gửi truyền phát tới mọi tab trình duyệt đang mở"""
    # 1. Lưu trữ vào CSDL SQLite
    database.add_event(
        event_data['timestamp'],
        event_data['event_type'],
        event_data['label'],
        event_data['confidence'],
        event_data['image_path']
    )
    
    # 2. Đẩy qua SSE tới Client trình duyệt
    with sse_lock:
        dead_clients = []
        for q in sse_clients:
            try:
                q.put(event_data, block=False)
            except:
                dead_clients.append(q)
        for q in dead_clients:
            if q in sse_clients:
                sse_clients.remove(q)

# Khởi động camera và cấp luồng phân tích nền
camera = SecurityCamera(event_callback=broadcast_event, notifier=notifier)
camera.start()

# --- Các Trang Web ---

@app.route('/')
def dashboard():
    """Tải giao diện giám sát an ninh tổng hợp"""
    return render_template('index.html')

# --- Video Stream ---

@app.route('/video_feed')
def video_feed():
    """Kênh truyền hình ảnh camera phân tích trực tiếp"""
    return Response(camera.generate_mjpeg(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# --- Đẩy Dữ Liệu Thời Gian Thực SSE ---

@app.route('/api/events/stream')
def events_stream():
    """Cung cấp đường ống Server-Sent Events (SSE) cập nhật giao diện không cần reload"""
    def generate():
        q = Queue(maxsize=50)
        with sse_lock:
            sse_clients.append(q)
        try:
            # Gửi tín hiệu ban đầu để xác nhận kết nối thành công
            yield f"data: {json.dumps({'status': 'connected'})}\n\n"
            while True:
                try:
                    event = q.get(timeout=20)
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
                except Empty:
                    yield ": keepalive\n\n"
        except GeneratorExit:
            with sse_lock:
                if q in sse_clients:
                    sse_clients.remove(q)
                    
    return Response(generate(), mimetype='text/event-stream',
                    headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})

# --- Các REST API sự kiện ---

@app.route('/api/events', methods=['GET', 'DELETE'])
def api_events():
    """Lấy danh sách hoặc xóa lịch sử sự kiện cảnh báo"""
    if request.method == 'GET':
        event_type = request.args.get('type', None)
        limit = request.args.get('limit', 50, type=int)
        events = database.get_events(limit=limit, event_type=event_type)
        return jsonify(events)
        
    elif request.method == 'DELETE':
        database.clear_events()
        # Xóa các file ảnh chụp sự kiện vật lý để giải phóng ổ cứng
        try:
            for f in os.listdir(config.CAPTURES_DIR):
                fp = os.path.join(config.CAPTURES_DIR, f)
                if os.path.isfile(fp):
                    os.remove(fp)
        except Exception as e:
            print(f'[CẢNH BÁO] Không thể làm sạch các tệp ảnh chụp captures: {e}')
            
        return jsonify({'success': True, 'message': 'Đã xóa toàn bộ lịch sử cảnh báo thành công.'})

@app.route('/api/events/stats')
def api_events_stats():
    """Lấy trạng thái vận hành của hệ thống"""
    return jsonify({
        'today_count': database.get_events_count_today(),
        'total_count': database.get_total_events_count(),
        'alarm_active': camera.alarm_active,
        'monitoring': camera.monitoring_enabled,
        'fps': round(camera.fps, 1),
        'camera_connected': camera.cap is not None and camera.cap.isOpened()
    })

# --- Các REST API quản lý người quen ---

@app.route('/api/faces', methods=['GET', 'POST'])
def api_faces():
    """Lấy danh sách hoặc thêm khuôn mặt người quen mới"""
    if request.method == 'GET':
        faces = database.get_known_faces()
        # Chỉ trả về đường dẫn ảnh và tên, loại bỏ blob mã hóa nặng để nhẹ băng thông
        response_data = []
        for face in faces:
            response_data.append({
                'id': face['id'],
                'name': face['name'],
                'image_path': face['image_path'],
                'created_at': face['created_at']
            })
        return jsonify(response_data)
        
    elif request.method == 'POST':
        name = request.form.get('name', '').strip()
        if not name:
            return jsonify({'success': False, 'message': 'Tên người quen không được để trống.'}), 400
            
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': 'Thiếu file ảnh chân dung.'}), 400
            
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'message': 'Chưa chọn tệp ảnh tải lên.'}), 400
            
        # Lưu ảnh tạm thời
        temp_path = os.path.join(config.CAPTURES_DIR, f"temp_face_{int(time.time())}.jpg")
        file.save(temp_path)
        
        # Đăng ký vào hệ thống
        success, message, face_id = camera.face_manager.register_face(name, image_path=temp_path)
        
        # Dọn dẹp tệp ảnh tạm
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except:
                pass
                
        if success:
            face = database.get_known_face(face_id)
            return jsonify({
                'success': True, 
                'message': message, 
                'face': {
                    'id': face['id'],
                    'name': face['name'],
                    'image_path': face['image_path'],
                    'created_at': face['created_at']
                }
            })
        else:
            return jsonify({'success': False, 'message': message}), 400

@app.route('/api/faces/capture', methods=['POST'])
def api_faces_capture():
    """Chụp trực tiếp từ Webcam hiện tại để đăng ký làm người quen"""
    data = request.get_json() or {}
    name = data.get('name', '').strip()
    if not name:
        return jsonify({'success': False, 'message': 'Vui lòng điền tên người quen trước khi chụp.'}), 400
        
    frame = camera.get_raw_frame()
    if frame is None:
        return jsonify({'success': False, 'message': 'Không lấy được tín hiệu từ camera. Hãy chắc chắn camera đang hoạt động.'}), 400
        
    success, message, face_id = camera.face_manager.register_face(name, frame=frame)
    if success:
        face = database.get_known_face(face_id)
        return jsonify({
            'success': True,
            'message': message,
            'face': {
                'id': face['id'],
                'name': face['name'],
                'image_path': face['image_path'],
                'created_at': face['created_at']
            }
        })
    else:
        return jsonify({'success': False, 'message': message}), 400

@app.route('/api/faces/<int:face_id>', methods=['DELETE'])
def api_delete_face(face_id):
    """Xóa một người quen khỏi danh sách nhận dạng"""
    success = camera.face_manager.remove_face(face_id)
    return jsonify({'success': success, 'message': 'Đã xóa người quen thành công.' if success else 'Xóa thất bại.'})

# --- REST API Điều khiển Báo động ---

@app.route('/api/control/monitoring', methods=['POST'])
def api_toggle_monitoring():
    """Bật/tắt chế độ giám sát, phân tích camera"""
    data = request.get_json() or {}
    enabled = data.get('enabled', True)
    camera.monitoring_enabled = enabled
    return jsonify({'success': True, 'monitoring': camera.monitoring_enabled})

@app.route('/api/control/alarm-stop', methods=['POST'])
def api_stop_alarm():
    """Tắt còi báo động trực tiếp từ màn hình điều khiển"""
    camera.stop_alarm()
    return jsonify({'success': True})

# --- REST API Cài đặt Hệ thống ---

@app.route('/api/settings', methods=['GET', 'POST'])
def api_settings():
    """Đọc và cập nhật các cấu hình hệ thống"""
    if request.method == 'GET':
        return jsonify({
            'confidence': float(database.get_setting('confidence', config.CONFIDENCE_THRESHOLD)),
            'alarm_enabled': database.get_setting('alarm_enabled', str(config.ALARM_ENABLED)) == 'True',
            'notification_enabled': database.get_setting('notification_enabled', str(config.NOTIFICATION_ENABLED)) == 'True',
            'zalo_phone': database.get_setting('zalo_phone', config.ZALO_PHONE),
            'zalo_api_key': database.get_setting('zalo_api_key', config.ZALO_API_KEY),
            'telegram_token': database.get_setting('telegram_token', config.TELEGRAM_BOT_TOKEN),
            'telegram_chat_id': database.get_setting('telegram_chat_id', config.TELEGRAM_CHAT_ID),
            'face_tolerance': float(database.get_setting('face_tolerance', config.FACE_MATCH_TOLERANCE)),
            'alert_cooldown': int(database.get_setting('alert_cooldown', config.ALERT_COOLDOWN))
        })
        
    elif request.method == 'POST':
        data = request.get_json() or {}
        
        # Lưu các giá trị vào cơ sở dữ liệu để bảo toàn sau khi tắt máy
        if 'confidence' in data:
            database.set_setting('confidence', str(data['confidence']))
        if 'alarm_enabled' in data:
            database.set_setting('alarm_enabled', str(data['alarm_enabled']))
        if 'notification_enabled' in data:
            database.set_setting('notification_enabled', str(data['notification_enabled']))
        if 'zalo_phone' in data:
            database.set_setting('zalo_phone', str(data['zalo_phone']).strip())
        if 'zalo_api_key' in data:
            database.set_setting('zalo_api_key', str(data['zalo_api_key']).strip())
        if 'telegram_token' in data:
            database.set_setting('telegram_token', str(data['telegram_token']).strip())
        if 'telegram_chat_id' in data:
            database.set_setting('telegram_chat_id', str(data['telegram_chat_id']).strip())
        if 'face_tolerance' in data:
            database.set_setting('face_tolerance', str(data['face_tolerance']))
        if 'alert_cooldown' in data:
            database.set_setting('alert_cooldown', str(data['alert_cooldown']))
            
        # Đồng bộ cấu hình lập tức xuống bộ phát thông báo
        notifier.reload_config()
        
        return jsonify({'success': True, 'message': 'Đã lưu cấu hình cài đặt hệ thống thành công.'})

@app.route('/api/settings/test-zalo', methods=['POST'])
def api_test_zalo():
    """Gửi thử tin nhắn kiểm tra Zalo"""
    notifier.reload_config()
    success, message = notifier.test_zalo_connection()
    return jsonify({'success': success, 'message': message})

@app.route('/api/settings/test-telegram', methods=['POST'])
def api_test_telegram():
    """Gửi thử tin nhắn kiểm tra Telegram"""
    notifier.reload_config()
    success, message = notifier.test_telegram_connection()
    return jsonify({'success': success, 'message': message})

# --- Phục vụ file ảnh tĩnh ---

@app.route('/captures/<path:filename>')
def serve_capture(filename):
    """Trả về hình ảnh chụp cảnh báo"""
    return send_from_directory(config.CAPTURES_DIR, filename)

@app.route('/known_faces/<path:filename>')
def serve_known_face(filename):
    """Trả về hình ảnh chân dung người quen"""
    return send_from_directory(config.KNOWN_FACES_DIR, filename)

# --- Khởi chạy server ---

if __name__ == '__main__':
    print('\n' + '='*60)
    print('  HE THONG AN NINH - Security Monitoring Dashboard')
    print('  Giao dien giam sat: http://localhost:5000')
    print('='*60 + '\n')
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
