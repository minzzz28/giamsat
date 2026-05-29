# -*- coding: utf-8 -*-
"""
Hệ thống gửi thông báo điện thoại thông minh (Zalo & Telegram) cho hệ thống an ninh.
"""

import threading
import requests
import urllib.parse
import os
import config
import database

class SecurityNotifier:
    def __init__(self):
        self.last_notification_time = 0
        self._load_config()
    
    def _load_config(self):
        """Đọc cấu hình từ database hoặc fallback về config mặc định"""
        self.enabled = database.get_setting('notification_enabled', str(config.NOTIFICATION_ENABLED)) == 'True'
        self.zalo_phone = database.get_setting('zalo_phone', config.ZALO_PHONE)
        self.zalo_api_key = database.get_setting('zalo_api_key', config.ZALO_API_KEY)
        self.telegram_bot_token = database.get_setting('telegram_token', config.TELEGRAM_BOT_TOKEN)
        self.telegram_chat_id = database.get_setting('telegram_chat_id', config.TELEGRAM_CHAT_ID)
        self.alert_cooldown = int(database.get_setting('alert_cooldown', config.ALERT_COOLDOWN))
        
    def reload_config(self):
        """Cập nhật lại các cài đặt thông báo mới"""
        self._load_config()
        
    def is_zalo_configured(self):
        """Kiểm tra xem thông tin Zalo đã điền đủ chưa"""
        return bool(self.zalo_phone and self.zalo_api_key)
        
    def is_telegram_configured(self):
        """Kiểm tra xem thông tin Telegram đã điền đủ chưa"""
        return bool(self.telegram_bot_token and self.telegram_chat_id)
        
    def send_alert(self, message, image_path=None):
        """Gửi cảnh báo bất đồng bộ để không gây đứng hình camera stream"""
        if not self.enabled:
            return
            
        # Gửi thông qua Thread riêng biệt trong background
        thread = threading.Thread(
            target=self._dispatch_notifications, 
            args=(message, image_path), 
            daemon=True
        )
        thread.start()
        
    def _dispatch_notifications(self, message, image_path=None):
        """Thực hiện các lệnh gọi API gửi thông báo trong luồng nền"""
        # 1. Gửi qua Zalo CallMeBot API
        if self.is_zalo_configured():
            try:
                # Định dạng text cho Zalo
                zalo_text = message.replace('🚨', '[CANH BAO]').replace('<b>', '').replace('</b>', '').replace('⚠️', '!').replace('🕐', 'Thoi gian:').replace('📊', 'Kha nang:')
                encoded_text = urllib.parse.quote(zalo_text)
                url = f"https://api.callmebot.com/zalo/send.php?phone={self.zalo_phone}&apikey={self.zalo_api_key}&text={encoded_text}"
                
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    print('[OK] Đã gửi thông báo cảnh báo qua Zalo thành công.')
                else:
                    print(f'[LỖI] Zalo API trả về lỗi: {resp.text}')
            except Exception as e:
                print(f'[LỖI] Gửi tin nhắn Zalo thất bại: {e}')
                
        # 2. Gửi qua Telegram Bot API (Hỗ trợ kèm cả ảnh chụp thực tế nếu có)
        if self.is_telegram_configured():
            try:
                if image_path and os.path.exists(image_path):
                    # Gửi ảnh kèm chú thích
                    url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendPhoto"
                    with open(image_path, 'rb') as photo:
                        data = {
                            'chat_id': self.telegram_chat_id,
                            'caption': message,
                            'parse_mode': 'HTML'
                        }
                        files = {'photo': photo}
                        requests.post(url, data=data, files=files, timeout=15)
                else:
                    # Chỉ gửi tin nhắn văn bản
                    url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage"
                    data = {
                        'chat_id': self.telegram_chat_id,
                        'text': message,
                        'parse_mode': 'HTML'
                    }
                    requests.post(url, data=data, timeout=10)
                print('[OK] Đã gửi thông báo cảnh báo qua Telegram thành công.')
            except Exception as e:
                print(f'[LỖI] Gửi tin nhắn Telegram thất bại: {e}')

    def test_zalo_connection(self):
        """Kiểm tra thử cấu hình Zalo. Trả về (success: bool, message: str)"""
        if not self.is_zalo_configured():
            return False, 'Vui lòng cấu hình Số điện thoại và API Key nhận từ CallMeBot.'
        try:
            test_text = urllib.parse.quote("🔔 Hệ thống an ninh:\nKết nối thử nghiệm Zalo thành công!")
            url = f"https://api.callmebot.com/zalo/send.php?phone={self.zalo_phone}&apikey={self.zalo_api_key}&text={test_text}"
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                return True, 'Đã gửi yêu cầu kiểm tra tới Zalo. Hãy kiểm tra điện thoại của bạn.'
            return False, f'Lỗi từ CallMeBot: {resp.text}'
        except Exception as e:
            return False, f'Lỗi kết nối: {str(e)}'

    def test_telegram_connection(self):
        """Kiểm tra thử cấu hình Telegram. Trả về (success: bool, message: str)"""
        if not self.is_telegram_configured():
            return False, 'Vui lòng cấu hình Telegram Bot Token và Chat ID.'
        try:
            url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage"
            data = {
                'chat_id': self.telegram_chat_id,
                'text': '🔔 <b>Hệ thống an ninh</b>\n\nKết nối thử nghiệm Telegram thành công!',
                'parse_mode': 'HTML'
            }
            resp = requests.post(url, data=data, timeout=10)
            result = resp.json()
            if resp.status_code == 200 and result.get('ok'):
                return True, 'Kết nối Telegram thành công! Tin nhắn mẫu đã được gửi.'
            return False, f"Lỗi Telegram: {result.get('description', 'Không xác định')}"
        except Exception as e:
            return False, f'Lỗi kết nối: {str(e)}'
