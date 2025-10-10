import time
import threading
from flask import Flask, jsonify, request, Response, make_response
from flask_cors import CORS
import cv2
import mediapipe as mp
import sys
from threading import Lock
import base64
import json
from datetime import datetime, timedelta
import numpy as np
import os
from collections import deque

# Import your modules
from posture import PostureWatcher
from eye_tracker import EyeTracker
from emotion_tracker import EmotionTracker  

app = Flask(__name__)
CORS(app)

# Global variables for frame streaming
latest_frame_encoded = None
frame_lock = threading.Lock()

class CaptainPosture:
    def __init__(self):
        self.pw = PostureWatcher()
        self.eye_tracker = EyeTracker(break_interval=3600)
        self.emotion_tracker = EmotionTracker()
        self.running = False
        self.cap = None
        self.latest_frame = None
        self.shared_data = {
            "base_posture_set": False,
            "monitoring_active": False,
            "frame_count": 0,
            "posture_deviation": 0,
            "posture_issues": [],
            "eye_alerts": [],
            "current_emotion": "neutral",
            "eye_status": "active",
            "screen_usage_min": 0,
            "next_break_min": 0,
            "timestamp": time.time(),
            "daily_summary": {"avg_deviation": 0, "break_count": 0, "total_time": 0},
            "skeleton_enabled": False,
            "good_posture_time": 0, 
            "bad_posture_time": 0,  
            "good_posture_percentage": 0 
        }
        self.data_lock = Lock()
        self.session_start = time.time()
        self.break_interval = 1800
        self.last_update = 0
        self.daily_summary = {"avg_deviation": 0, "break_count": 0, "total_time": 0}
        self.frame_count = 0
        self.camera_initialized = False
        self.show_skeleton = False
        
        # Posture time tracking
        self.good_posture_time = 0
        self.bad_posture_time = 0
        self.last_posture_check = time.time()
        self.current_posture_state = "good"
        self.posture_state_start = time.time()

        # Statistics tracking
        self.historical_stats = []
        self.last_stats_save = time.time()
        self.total_breaks_today = 0
        self.last_break_time = 0
        
        # Daily goals and achievements
        self.daily_goals = {
            "good_posture_time": 7200,  # 2 hours in seconds
            "breaks_taken": 8,
            "screen_time_limit": 28800  # 8 hours in seconds
        }
        self.achievements = {
            "posture_streak": 0,
            "break_consistency": 0,
            "weekly_goal_days": 0
        }

        # Notifications system
        self.notifications_history = []
        self.last_notification_id = 0
        self.last_notification_check = 0
        self.notification_settings = {
            "posture_alerts": True,
            "eye_alerts": True,
            "break_alerts": True,
            "achievement_alerts": True,
            "sound_alerts": False
        }
        self.advanced_settings = {
            "break_interval": 3600,
            "posture_alert_threshold": 40,
            "eye_break_interval": 1800,
            "notification_frequency": "medium",
            "posture_check_frequency": 10,
            "sensitivity_level": "medium"
        }
        
        # Performance optimization
        self.processing_fps = 15
        self.frame_skip = 2
        self.processed_frames = 0
        
        # Data persistence
        self.data_file = "user_data.json"
        self.load_user_data()
        
        print("🚀 Captain Posture - Smart Posture Monitoring System")
        print("📷 AI-Powered Posture and Health Monitoring")
        print("🔧 System initialized successfully")

    def load_user_data(self):
        """โหลดข้อมูลผู้ใช้จากไฟล์"""
        try:
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.daily_goals = data.get('daily_goals', self.daily_goals)
                    self.achievements = data.get('achievements', self.achievements)
                    self.historical_stats = data.get('historical_stats', [])
                    
                    session_state = data.get('session_state', {})
                    if session_state.get('start'):
                        self.session_start = session_state['start']
                        self.good_posture_time = session_state.get('good_time', 0)
                        self.bad_posture_time = session_state.get('bad_time', 0)
                        self.total_breaks_today = session_state.get('breaks', 0)
                        print("✅ Session time metrics restored from file.")
                        
                print("✅ User data loaded successfully")
        except Exception as e:
            print(f"❌ Error loading user data: {e}")

    def save_user_data(self):
        """บันทึกข้อมูลผู้ใช้ลงไฟล์ (Final save on exit)"""
        try:
            data = {
                'daily_goals': self.daily_goals,
                'achievements': self.achievements,
                'historical_stats': self.historical_stats[-1000:], 
                'last_save': time.time(),
                'session_state': {
                    'start': self.session_start if self.running else time.time(), 
                    'good_time': self.good_posture_time,
                    'bad_time': self.bad_posture_time,
                    'breaks': self.total_breaks_today
                }
            }
            with open(self.data_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print("💾 User data saved to local file.")
        except Exception as e:
            print(f"❌ Error saving user data: {e}")

    def initialize_camera(self):
        """เริ่มต้นการทำงานของกล้อง"""
        print("🔄 Initializing camera...")
        
        for camera_index in [0, 1, 2]:
            print(f"📷 Trying camera index {camera_index}...")
            try:
                self.cap = cv2.VideoCapture(camera_index)
                if self.cap.isOpened():
                    self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                    self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                    self.cap.set(cv2.CAP_PROP_FPS, 30)
                    self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    
                    for i in range(5):
                        ret, test_frame = self.cap.read()
                        if ret and test_frame is not None:
                            print(f"✅ Camera {camera_index} initialized successfully")
                            self.camera_initialized = True
                            return True
                        time.sleep(0.1)
                    
                    self.cap.release()
                    self.cap = None
                    
            except Exception as e:
                print(f"❌ Camera {camera_index} error: {e}")
                if self.cap:
                    self.cap.release()
                    self.cap = None
        
        print("❌ No usable camera found")
        return False

    def start_monitoring(self):
        """เริ่มการตรวจสอบ"""
        if self.running:
            return True
            
        print("🔄 Starting posture monitoring...")
        
        if not self.initialize_camera():
            print("❌ Failed to initialize camera")
            return False
            
        self.running = True
        
        if self.good_posture_time + self.bad_posture_time == 0:
            self.session_start = time.time()
            self.total_breaks_today = 0
            
        self.last_posture_check = time.time()
        self.current_posture_state = "good"
        self.posture_state_start = time.time()
        
        self.add_notification(
            'system',
            'เริ่มการตรวจสอบท่าทาง',
            'ระบบเริ่มตรวจสอบท่าทางการนั่งและสุขภาพของคุณแล้ว',
            'success'
        )
        
        threading.Thread(target=self.webcam_loop, daemon=True).start()
        
        with self.data_lock:
            self.shared_data["monitoring_active"] = True
            
        return True

    def stop_monitoring(self):
        """หยุดการตรวจสอบ"""
        print("🛑 Stopping posture monitoring...")
        self.running = False
        time.sleep(0.5)
        
        if self.cap:
            self.cap.release()
            self.cap = None
            
        self.camera_initialized = False
        
        self.save_user_data()
        
        session_duration = time.time() - self.session_start
        hours = int(session_duration // 3600)
        minutes = int((session_duration % 3600) // 60)
        
        self.add_notification(
            'system',
            'หยุดการตรวจสอบ',
            f'ระบบหยุดการตรวจสอบแล้ว คุณใช้งานเป็นเวลา {hours} ชม. {minutes} นาที',
            'info'
        )
        
        with self.data_lock:
            self.shared_data["monitoring_active"] = False
            
        print("✅ Monitoring stopped successfully")

    def set_base_posture(self):
        """ตั้งค่าท่าทางพื้นฐาน"""
        if self.latest_frame is None:
            return False
            
        with self.data_lock:
            try:
                frame_rgb = cv2.cvtColor(self.latest_frame, cv2.COLOR_BGR2RGB)
                success = self.pw.set_base_posture(frame_rgb)
                
                if success:
                    self.shared_data["base_posture_set"] = True
                    self.add_notification(
                        'system',
                        'ตั้งท่าทางพื้นฐานแล้ว',
                        'ระบบบันทึกท่าทางการนั่งพื้นฐานของคุณแล้ว',
                        'success'
                    )
                    return True
                else:
                    return False
                    
            except Exception as e:
                print(f"❌ Base posture error: {e}")
                return False

    def clear_base_posture(self):
        """ลบท่าทางพื้นฐาน"""
        self.pw.base_posture = None
        with self.data_lock:
            self.shared_data["base_posture_set"] = False
        
        self.add_notification(
            'system',
            'ลบท่าทางพื้นฐาน',
            'ท่าทางพื้นฐานถูกลบแล้ว กรุณาตั้งค่าใหม่',
            'warning'
        )

    def draw_skeleton_on_frame(self, frame):
        """วาดโครงกระดูกบนเฟรม"""
        try:
            if self.pw.detector.results and self.pw.detector.results.pose_landmarks:
                frame_bgr = frame.copy()
                
                mp.solutions.drawing_utils.draw_landmarks(
                    frame_bgr,
                    self.pw.detector.results.pose_landmarks,
                    mp.solutions.pose.POSE_CONNECTIONS,
                    mp.solutions.drawing_styles.get_default_pose_landmarks_style()
                )
                
                cv2.putText(frame_bgr, "SKELETON: ON", (10, 30), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                
                return frame_bgr
            else:
                cv2.putText(frame, "NO POSE DETECTED", (10, 30), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            
            return frame
            
        except Exception as e:
            return frame

    def update_posture_time_tracking(self, posture_deviation):
        """อัปเดตการติดตามเวลาท่าทาง"""
        current_time = time.time()
        time_since_last_check = current_time - self.last_posture_check
        
        new_posture_state = "bad" if posture_deviation > 25 else "good"
        
        if new_posture_state != self.current_posture_state:
            time_in_previous_state = current_time - self.posture_state_start
            
            if self.current_posture_state == "good":
                self.good_posture_time += time_in_previous_state
            else:
                self.bad_posture_time += time_in_previous_state
            
            self.current_posture_state = new_posture_state
            self.posture_state_start = current_time
        
        self.last_posture_check = current_time

    def calculate_good_posture_percentage(self):
        """คำนวณเปอร์เซ็นต์ท่าทางที่ดี"""
        total_time = self.good_posture_time + self.bad_posture_time
        if total_time > 0:
            return (self.good_posture_time / total_time) * 100
        return 0

    def check_for_breaks(self, alerts):
        """ตรวจสอบการแจ้งเตือนพักเบรกจาก EyeTracker"""
        if any("Break" in alert for alert in alerts):
            if time.time() - self.last_break_time > 300: # Check if this is a new break (5 mins cooldown)
                self.total_breaks_today += 1
                self.last_break_time = time.time()
                self.shared_data["daily_summary"]["break_count"] = self.total_breaks_today
                self.add_notification('break', 'พักสายตาด่วน!', 'คุณจ้องหน้าจอติดต่อกันมานานแล้ว', 'warning')

    def save_current_stats(self):
        """บันทึกสถิติปัจจุบัน (ทุก 1 นาที)"""
        stats = {
            'timestamp': time.time(),
            'posture_deviation': self.shared_data.get("posture_deviation", 0),
            'good_posture_time': self.good_posture_time,
            'bad_posture_time': self.bad_posture_time,
            'screen_usage_min': self.shared_data.get("screen_usage_min", 0),
            'breaks_taken': self.total_breaks_today
        }
        self.historical_stats.append(stats)
        
        if len(self.historical_stats) > 1440:
            self.historical_stats.pop(0)


    # ระบบการแจ้งเตือน
    def add_notification(self, notification_type, title, description, severity="info"):
        """เพิ่มการแจ้งเตือนใหม่"""
        if notification_type == 'posture' and not self.notification_settings['posture_alerts']:
            return None
        
        notification = {
            'id': self.last_notification_id,
            'type': notification_type,
            'title': title,
            'description': description,
            'severity': severity,
            'timestamp': time.time(),
            'read': False,
            'action_taken': False
        }
        
        self.notifications_history.append(notification)
        self.last_notification_id += 1
        
        if len(self.notifications_history) > 100:
            self.notifications_history.pop(0)
        
        print(f"🔔 Notification: {title}")
        return notification

    def generate_real_time_notifications(self):
        """สร้างการแจ้งเตือนแบบ real-time"""
        current_time = time.time()
        
        if current_time - self.last_notification_check < 10:
            return
        
        self.last_notification_check = current_time
        
        with self.data_lock:
            posture_deviation = self.shared_data.get("posture_deviation", 0)
            posture_issues = self.shared_data.get("posture_issues", [])
            screen_usage_min = self.shared_data.get("screen_usage_min", 0)
            
            if (posture_deviation > 40 and 
                self.notification_settings['posture_alerts'] and
                not any(n['type'] == 'posture' and not n['read'] for n in self.notifications_history[-5:])):
                
                issue_text = ", ".join(posture_issues) if posture_issues else "ท่าทางไม่เหมาะสม"
                self.add_notification(
                    'posture',
                    'ท่าทางไม่เหมาะสม',
                    f'คุณนั่ง{issue_text} โปรดปรับท่าทางการนั่ง',
                    'danger'
                )
            
            elif (screen_usage_min > 0 and screen_usage_min % 60 == 0 and 
                  self.notification_settings['break_alerts']):
                
                self.add_notification(
                    'break',
                    'ถึงเวลาพักเบรก',
                    f'ลองลุกขึ้นยืดเส้นยืดสายสัก 5 นาที',
                    'success'
                )

    def mark_notification_read(self, notification_id):
        """ทำเครื่องหมายว่าอ่านแล้ว"""
        for notification in self.notifications_history:
            if notification['id'] == notification_id:
                notification['read'] = True
                return True
        return False

    def mark_all_notifications_read(self):
        """ทำเครื่องหมายว่าอ่านทั้งหมดแล้ว"""
        for notification in self.notifications_history:
            notification['read'] = True
        return True

    def get_notifications(self, limit=20, unread_only=False):
        """ดึงการแจ้งเตือน"""
        notifications = self.notifications_history.copy()
        
        if unread_only:
            notifications = [n for n in notifications if not n['read']]
        
        notifications.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return notifications[:limit]

    def update_notification_settings(self, new_settings):
        """อัปเดทการตั้งค่าการแจ้งเตือน"""
        self.notification_settings.update(new_settings)
        print(f"🔔 Updated notification settings")

    def webcam_loop(self):
        """ลูปหลักสำหรับประมวลผลกล้อง"""
        print("🎥 Starting webcam processing...")
        frame_counter = 0
        
        while self.running:
            if not self.cap or not self.cap.isOpened():
                print("❌ Camera not available")
                self.running = False
                break
                
            try:
                ret, frame = self.cap.read()
                if not ret or frame is None:
                    print("❌ Failed to read frame")
                    time.sleep(0.1)
                    continue
                
                # 1. Processing (Skip frames for performance)
                frame_counter += 1
                
                if frame_counter % self.frame_skip == 0:
                    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    
                    # 1.1 Posture Processing
                    self.pw.run(frame)
                    posture_dev = self.pw.deviation.current_deviation
                    
                    # 1.2 Eye and Emotion Processing
                    eye_alerts = self.eye_tracker.track(frame)
                    emotion_alerts = self.emotion_tracker.track(frame)
                    
                    # 1.3 Time Tracking Update
                    self.update_posture_time_tracking(posture_dev)
                    
                    # 1.4 Notification & Break Checks
                    self.check_for_breaks(eye_alerts)
                    self.generate_real_time_notifications()
                    
                # 2. Frame Encoding for Streaming
                self.latest_frame = frame.copy()
                
                if self.show_skeleton and self.pw.detector.results and self.pw.detector.results.pose_landmarks:
                    stream_frame = self.draw_skeleton_on_frame(frame)
                else:
                    stream_frame = frame.copy()
                
                _, buffer = cv2.imencode('.jpg', stream_frame, [
                    cv2.IMWRITE_JPEG_QUALITY, 70
                ])
                frame_encoded = base64.b64encode(buffer)
                
                with frame_lock:
                    global latest_frame_encoded
                    latest_frame_encoded = frame_encoded

                # 3. Shared Data Update (Every 2 seconds)
                current_time = time.time()
                if current_time - self.last_update >= 2.0:
                    with self.data_lock:
                        session_duration_sec = int(current_time - self.session_start)
                        session_screen_minutes = int(session_duration_sec / 60)
                        
                        next_break_min = max(0, int((self.eye_tracker.break_interval - (current_time - self.eye_tracker.last_break_reminder)) / 60))
                        
                        self.shared_data.update({
                            "posture_deviation": self.pw.deviation.current_deviation,
                            "posture_issues": self.pw.current_issues,
                            "eye_alerts": self.eye_tracker.track(),
                            "current_emotion": self.emotion_tracker.last_emotion,
                            "eye_status": self.eye_tracker.get_activity_status(),
                            "screen_usage_min": session_screen_minutes,
                            "next_break_min": next_break_min,
                            "timestamp": current_time,
                            "daily_summary": {
                                "avg_deviation": self.daily_summary.get("avg_deviation", 0),
                                "break_count": self.total_breaks_today,
                                "total_time": session_duration_sec
                            },
                            "base_posture_set": self.pw.base_posture is not None,
                            "monitoring_active": self.running,
                            "frame_count": frame_counter,
                            "skeleton_enabled": self.show_skeleton,
                            "good_posture_time": round(self.good_posture_time),
                            "bad_posture_time": round(self.bad_posture_time),
                            "current_posture_state": self.current_posture_state,
                            "good_posture_percentage": round(self.calculate_good_posture_percentage(), 1)
                        })
                            
                        self.last_update = current_time
                        
                    # บันทึกสถิติทุก 1 นาที
                    if current_time - self.last_stats_save >= 60:
                        self.save_current_stats()
                        self.last_stats_save = current_time
                        
                time.sleep(1.0 / self.processing_fps)
                
            except Exception as e:
                print(f"❌ Webcam loop error: {e}")
                time.sleep(0.1)
        
        # Clean up camera on exit
        if self.cap:
             self.cap.release()
        print("🎥 Webcam processing stopped")

# ฟังก์ชันช่วยเหลือ
def get_time_ago(timestamp):
    now = time.time()
    diff = now - timestamp
    
    if diff < 60:
        return "ไม่กี่วินาทีที่แล้ว"
    elif diff < 3600:
        minutes = int(diff / 60)
        return f"{minutes} นาทีที่แล้ว"
    elif diff < 86400:
        hours = int(diff / 3600)
        return f"{hours} ชั่วโมงที่แล้ว"
    else:
        days = int(diff / 86400)
        return f"{days} วันที่แล้ว"

# เริ่มต้นระบบ
captain = CaptainPosture()

# ============================================================================
# ENDPOINTS หลัก
# ============================================================================

@app.route('/status', methods=['GET'])
def status():
    return jsonify({"status": "running", "timestamp": time.time()}), 200

@app.route('/data', methods=['GET'])
def get_data():
    with captain.data_lock:
        return jsonify(captain.shared_data), 200

@app.route('/debug', methods=['GET'])
def debug_info():
    debug_data = {
        "camera_initialized": captain.camera_initialized,
        "camera_open": captain.cap is not None and captain.cap.isOpened(),
        "latest_frame_available": captain.latest_frame is not None,
        "base_posture_set": captain.pw.base_posture is not None,
        "frame_count": captain.frame_count,
        "session_duration": time.time() - captain.session_start,
        "monitoring_active": captain.running,
        "webcam_loop_running": captain.running,
        "skeleton_enabled": captain.show_skeleton,
        "good_posture_time": captain.good_posture_time,
        "bad_posture_time": captain.bad_posture_time,
        "current_posture_state": captain.current_posture_state,
        "total_breaks": captain.total_breaks_today,
        "historical_stats_count": len(captain.historical_stats),
        "notifications_count": len(captain.notifications_history),
        "unread_notifications": len([n for n in captain.notifications_history if not n['read']])
    }
    return jsonify(debug_data), 200

# การควบคุมการตรวจสอบ
@app.route('/set_base', methods=['POST'])
def set_base():
    success = captain.set_base_posture()
    if success:
        return jsonify({"success": True, "message": "Base posture set successfully"}), 200
    else:
        return jsonify({"success": False, "message": "Failed to set base posture"}), 400

@app.route('/clear_base', methods=['POST'])
def clear_base():
    captain.clear_base_posture()
    return jsonify({"success": True}), 200

@app.route('/start_monitoring', methods=['POST'])
def start_monitoring():
    success = captain.start_monitoring()
    if success:
        return jsonify({"success": True, "message": "Monitoring started"}), 200
    else:
        return jsonify({"success": False, "message": "Failed to start monitoring"}), 400

@app.route('/stop_monitoring', methods=['POST'])
def stop_monitoring():
    captain.stop_monitoring()
    return jsonify({"success": True}), 200

@app.route('/monitoring_status', methods=['GET'])
def monitoring_status():
    return jsonify({
        "monitoring": captain.running,
        "camera_initialized": captain.camera_initialized,
        "base_posture_set": captain.pw.base_posture is not None,
        "frame_count": captain.frame_count,
        "latest_frame_available": captain.latest_frame is not None,
        "skeleton_enabled": captain.show_skeleton
    }), 200

@app.route('/session_state', methods=['GET'])
def get_session_state():
    """Get current session state (Used by device.html for restoration)"""
    try:
        return jsonify({
            'success': True,
            'session_active': captain.running,
            'monitoring_active': captain.running,
            'base_posture_set': captain.pw.base_posture is not None,
            'session_start_time': captain.session_start,
            'session_id': f"session_{int(captain.session_start)}"
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/stream_frame', methods=['GET'])
def stream_frame():
    """Get single frame for streaming"""
    try:
        with frame_lock:
            if latest_frame_encoded is not None:
                frame_data = base64.b64decode(latest_frame_encoded)
                response = make_response(frame_data)
                response.headers.set('Content-Type', 'image/jpeg')
                response.headers.set('Cache-Control', 'no-cache, no-store, must-revalidate')
                response.headers.set('Pragma', 'no-cache')
                response.headers.set('Expires', '0')
                return response
            else:
                return jsonify({'error': 'No frame available'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500
        
@app.route('/toggle_skeleton', methods=['POST'])
def toggle_skeleton():
    data = request.json
    enable = data.get('enable', False)
    
    captain.show_skeleton = enable
    with captain.data_lock:
        captain.shared_data["skeleton_enabled"] = enable
        
    return jsonify({'success': True, 'enabled': enable})

# ⭐ NEW ENDPOINT: Goals for Statistics Page
@app.route('/goals', methods=['GET'])
def get_goals():
    """Returns the daily goals defined in CaptainPosture class."""
    with captain.data_lock:
        return jsonify(captain.daily_goals), 200

# สถิติและการวิเคราะห์
@app.route('/statistics', methods=['GET'])
def get_statistics():
    # Returns the summary as the base statistics data (compatible with frontend expectation)
    return get_statistics_summary()

@app.route('/statistics/history', methods=['GET'])
def get_statistics_history():
    hours = request.args.get('hours', 6, type=int)
    points_needed = hours * 60
    
    with captain.data_lock:
        history = captain.historical_stats[-points_needed:] if captain.historical_stats else []
        
        # Mock data if history is empty
        if not history:
            current_time = time.time()
            for i in range(points_needed):
                history.append({
                    'timestamp': current_time - (points_needed - i) * 60,
                    'posture_deviation': max(0, min(100, 20 + (i % 40))),
                    'good_posture_time': i * 60 * 0.7,
                    'bad_posture_time': i * 60 * 0.3,
                    'screen_usage_min': i,
                    'breaks_taken': i // 60
                })
        
    return jsonify(history), 200

@app.route('/statistics/summary', methods=['GET'])
def get_statistics_summary():
    with captain.data_lock:
        good_posture_percentage = captain.calculate_good_posture_percentage()
        session_duration_sec = time.time() - captain.session_start
        screen_usage_min = int(session_duration_sec / 60)
        
        # Calculate scores
        posture_compliance = min(100, good_posture_percentage)
        breaks_compliance = min(100, (captain.total_breaks_today / captain.daily_goals['breaks_taken']) * 100)
        screen_time_score = max(0, 100 - (screen_usage_min * 60 / captain.daily_goals['screen_time_limit']) * 100)
        
        # Mock average/historical data
        avg_sitting_time = screen_usage_min
        avg_alerts = max(1, int(captain.shared_data.get("posture_deviation", 0) / 10))
        response_rate = max(50, 100 - captain.shared_data.get("posture_deviation", 0))
        
        # 🔥 FIX: คำนวณ total_sitting_time จาก good_time + bad_time ในหน่วยวินาที
        total_session_seconds = captain.good_posture_time + captain.bad_posture_time

        summary_data = {
            'avg_sitting_time': f"{avg_sitting_time:.1f}",
            'avg_alerts': avg_alerts,
            'response_rate': f"{response_rate:.0f}",
            'avg_breaks': captain.total_breaks_today,
            'good_posture_percentage': round(good_posture_percentage, 1),
            'total_session_minutes': screen_usage_min,
            'goal_progress': {
                'posture': posture_compliance,
                'breaks': breaks_compliance,
                'screen_time': screen_time_score
            },
            'avg_posture_deviation': round(captain.shared_data.get("posture_deviation", 0), 1),
            
            'total_sitting_time': total_session_seconds, 
            'total_breaks': captain.total_breaks_today,
            'eye_health_score': max(50, 100 - screen_time_score),
            'good_posture_time': captain.good_posture_time,
            'bad_posture_time': captain.bad_posture_time
        }
        
        return jsonify(summary_data), 200

@app.route('/statistics/period', methods=['GET'])
def get_period_statistics():
    period = request.args.get('period', 'today')
    
    with captain.data_lock:
        
        if period == 'today':
            # 🔥 FIX: ดึงข้อมูลจาก Session State เพื่อให้ตรงกับ Dashboard
            
            total_session_seconds = captain.good_posture_time + captain.bad_posture_time
            good_posture_percentage = captain.calculate_good_posture_percentage()
            session_screen_minutes = captain.shared_data.get("screen_usage_min", 0)

            stats = {
                'total_sitting_time': total_session_seconds, 
                'good_posture_time': captain.good_posture_time,
                'bad_posture_time': captain.bad_posture_time,
                'total_breaks': captain.total_breaks_today,
                'posture_deviation': captain.shared_data.get("posture_deviation", 0),
                'good_posture_percentage': round(good_posture_percentage, 1),
                'eye_health_score': max(0, 100 - (session_screen_minutes / 4)),
                'date': datetime.now().strftime('%Y-%m-%d')
            }
        elif period == 'week':
            # Mock Data สำหรับ Week ยังคงเดิม
            
            total_session_seconds = captain.good_posture_time + captain.bad_posture_time
            good_posture_percentage = captain.calculate_good_posture_percentage()

            days = 7
            stats = {
                'total_sitting_time': total_session_seconds * days,
                'total_breaks': captain.total_breaks_today * days,
                'good_posture_percentage': round(good_posture_percentage * 0.95, 1),
                'eye_health_score': 85,
                'period': 'week'
            }
        
        return jsonify(stats), 200

@app.route('/statistics/hourly', methods=['GET'])
def get_hourly_statistics():
    hours = request.args.get('hours', 24, type=int)
    
    with captain.data_lock:
        # สร้างข้อมูลรายชั่วโมงจำลอง (เพื่อรองรับ Frontend)
        hourly_data = []
        current_time = time.time()
        
        for i in range(min(hours, 10)):
            hour_time = current_time - (9 - i) * 3600
            deviation = 20 + np.sin(hour_time/10) * 10
            hourly_data.append({
                'timestamp': hour_time,
                'hour': datetime.fromtimestamp(hour_time).strftime('%H:%M'),
                'posture_deviation': round(deviation, 1),
                'good_posture_percentage': max(40, min(90, 100 - deviation)),
                'screen_time_minutes': min(60, (i % 6) * 10 + 10),
                'breaks_taken': (i % 4)
            })
        
        return jsonify(hourly_data), 200

@app.route('/statistics/daily', methods=['GET'])
def get_daily_statistics():
    days = request.args.get('days', 7, type=int)
    
    with captain.data_lock:
        # สร้างข้อมูลรายวันจำลอง (เพื่อรองรับ Frontend)
        daily_data = []
        current_time = time.time()
        
        for i in range(days):
            day_time = current_time - (days - i - 1) * 86400
            deviation = 25 + np.sin(day_time/10) * 15
            daily_data.append({
                'timestamp': day_time,
                'date': datetime.fromtimestamp(day_time).strftime('%m/%d'),
                'posture_deviation': round(deviation, 1),
                'good_posture_percentage': max(30, min(95, 100 - deviation)),
                'screen_time_minutes': min(480, (i % 8) * 60 + 120),
                'breaks_taken': min(12, (i % 6) + 4),
            })
        
        return jsonify(daily_data), 200

# ระบบการแจ้งเตือน
@app.route('/notifications', methods=['GET'])
def get_notifications():
    limit = request.args.get('limit', 20, type=int)
    unread_only = request.args.get('unread_only', 'false').lower() == 'true'
    
    captain.generate_real_time_notifications()
    
    with captain.data_lock:
        notifications = captain.get_notifications(limit=limit, unread_only=unread_only)
        
        for notification in notifications:
            notification['time_ago'] = get_time_ago(notification['timestamp'])
        
        return jsonify({
            'notifications': notifications,
            'unread_count': len([n for n in captain.notifications_history if not n['read']]),
            'total_count': len(captain.notifications_history)
        }), 200

@app.route('/notifications/read_all', methods=['POST'])
def mark_all_notifications_read():
    with captain.data_lock:
        captain.mark_all_notifications_read()
        return jsonify({"success": True, "message": "All notifications marked as read"}), 200

# บันทึกข้อมูล
@app.route('/save_data', methods=['POST'])
def save_data():
    captain.save_user_data()
    return jsonify({"success": True, "message": "Data saved successfully"}), 200

# ============================================================================
# เริ่มต้นเซิร์ฟเวอร์
# ============================================================================

if __name__ == '__main__':
    print("🚀 Starting Captain Posture Server...")
    try:
        app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
    except KeyboardInterrupt:
        print("\n🛑 Shutting down Captain Posture...")
        captain.stop_monitoring()
        print("✅ Captain Posture stopped successfully")
    except Exception as e:
        print(f"❌ Server error: {e}")
        captain.stop_monitoring()