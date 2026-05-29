# -*- coding: utf-8 -*-
"""
Quản lý cơ sở dữ liệu SQLite cho hệ thống an ninh.
"""

import sqlite3
import os
from datetime import datetime
import config

def get_db_connection():
    """Tạo kết nối an toàn với cơ sở dữ liệu"""
    conn = sqlite3.connect(config.DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Khởi tạo các bảng cơ sở dữ liệu nếu chưa tồn tại"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Bảng lưu lịch sử sự kiện cảnh báo
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            event_type TEXT NOT NULL,
            label TEXT,
            confidence REAL,
            image_path TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 2. Bảng lưu danh sách khuôn mặt người quen
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS known_faces (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            image_path TEXT NOT NULL,
            face_encoding BLOB,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # 3. Bảng lưu các cài đặt cấu hình động
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    # 4. Nâng cấp schema events từ phiên bản cũ nếu cần
    cursor.execute('PRAGMA table_info(events)')
    event_columns = {row[1] for row in cursor.fetchall()}

    if 'event_type' not in event_columns:
        if 'type' in event_columns:
            cursor.execute('ALTER TABLE events RENAME COLUMN type TO event_type')
        else:
            cursor.execute("ALTER TABLE events ADD COLUMN event_type TEXT")
            cursor.execute("UPDATE events SET event_type = 'object' WHERE event_type IS NULL OR event_type = ''")

    if 'label' not in event_columns:
        cursor.execute('ALTER TABLE events ADD COLUMN label TEXT')

    if 'confidence' not in event_columns:
        cursor.execute('ALTER TABLE events ADD COLUMN confidence REAL')

    if 'created_at' not in event_columns:
        cursor.execute('ALTER TABLE events ADD COLUMN created_at TEXT')
        cursor.execute("UPDATE events SET created_at = timestamp WHERE created_at IS NULL OR created_at = ''")
    
    conn.commit()
    conn.close()

# --- Quản lý Sự kiện (Events) ---

def add_event(timestamp, event_type, label, confidence, image_path):
    """Ghi nhận một sự kiện xâm nhập hoặc phát hiện mới"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO events (timestamp, event_type, label, confidence, image_path)
        VALUES (?, ?, ?, ?, ?)
    ''', (timestamp, event_type, label, confidence, image_path))
    event_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return event_id

def get_events(limit=50, event_type=None):
    """Lấy danh sách các sự kiện cảnh báo gần đây"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if event_type:
        cursor.execute('''
            SELECT * FROM events 
            WHERE event_type = ? 
            ORDER BY id DESC 
            LIMIT ?
        ''', (event_type, limit))
    else:
        cursor.execute('''
            SELECT * FROM events 
            ORDER BY id DESC 
            LIMIT ?
        ''', (limit,))
        
    rows = cursor.fetchall()
    conn.close()
    
    events = []
    for r in rows:
        events.append({
            'id': r['id'],
            'timestamp': r['timestamp'],
            'event_type': r['event_type'],
            'label': r['label'],
            'confidence': r['confidence'],
            'image_path': r['image_path'],
            'created_at': r['created_at']
        })
    return events

def get_events_count_today():
    """Đếm số sự kiện cảnh báo trong ngày hôm nay"""
    conn = get_db_connection()
    cursor = conn.cursor()
    today = datetime.now().strftime('%Y-%m-%d') + '%'
    cursor.execute('SELECT COUNT(*) FROM events WHERE timestamp LIKE ?', (today,))
    count = cursor.fetchone()[0]
    conn.close()
    return count

def get_total_events_count():
    """Lấy tổng số sự kiện từ trước tới nay"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM events')
    count = cursor.fetchone()[0]
    conn.close()
    return count

def clear_events():
    """Xóa sạch lịch sử sự kiện trong database"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM events')
    conn.commit()
    conn.close()

# --- Quản lý Người quen (Known Faces) ---

def add_known_face(name, image_path, face_encoding_bytes):
    """Thêm một khuôn mặt người quen mới vào CSDL"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO known_faces (name, image_path, face_encoding)
        VALUES (?, ?, ?)
    ''', (name, image_path, face_encoding_bytes))
    face_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return face_id

def get_known_faces():
    """Lấy toàn bộ danh sách người quen"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM known_faces ORDER BY id DESC')
    rows = cursor.fetchall()
    conn.close()
    
    faces = []
    for r in rows:
        faces.append({
            'id': r['id'],
            'name': r['name'],
            'image_path': r['image_path'],
            'face_encoding': r['face_encoding'],
            'created_at': r['created_at']
        })
    return faces

def get_known_face(face_id):
    """Lấy thông tin người quen theo ID"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM known_faces WHERE id = ?', (face_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {
            'id': row['id'],
            'name': row['name'],
            'image_path': row['image_path'],
            'face_encoding': row['face_encoding'],
            'created_at': row['created_at']
        }
    return None

def delete_known_face(face_id):
    """Xóa một người quen khỏi danh sách"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM known_faces WHERE id = ?', (face_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted

# --- Quản lý Cấu hình (Settings) ---

def get_setting(key, default=None):
    """Lấy giá trị cấu hình từ CSDL"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT value FROM settings WHERE key = ?', (key,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return row['value']
    return default

def set_setting(key, value):
    """Lưu giá trị cấu hình vào CSDL"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO settings (key, value)
        VALUES (?, ?)
    ''', (key, str(value)))
    conn.commit()
    conn.close()

# Khởi tạo cơ sở dữ liệu ngay khi tải module
init_db()
