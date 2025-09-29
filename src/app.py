import time
import threading
import cv2
import mediapipe as mp
import numpy as np
import sys

# Import your modules
from posture import PostureWatcher
from eye_tracker import EyeTracker
from emotion_tracker import EmotionTracker

class CaptainPosture:
    def __init__(self):
        self.pw = PostureWatcher()
        self.running = True
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        self.cap = None
        self.latest_frame = None
        self.last_status_update = 0
        self.status_update_interval = 1.0
        
        # Tracking modules
        self.eye_tracker = EyeTracker()
        self.emotion_tracker = EmotionTracker()
        
        # Session tracking
        self.session_start = time.time()
        self.break_interval = 1800  # 30 minutes
        
        # Dashboard data (for future use)
        self.dashboard_data = {'deviation': 0, 'screen_usage': 0}
        
        print("🚀 Captain Posture - Smart Monitoring System")
        print("Hotkeys:")
        print("- Press 'S' to set base posture")
        print("- Press 'C' to clear base posture") 
        print("- Press 'Q' to quit")
        print("Starting posture detection with webcam...")

    def initialize_camera(self):
        for camera_index in [0, 1, 2]:
            print(f"Trying camera index {camera_index}...")
            self.cap = cv2.VideoCapture(camera_index)
            if self.cap.isOpened():
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                ret, test_frame = self.cap.read()
                if ret and test_frame is not None:
                    print(f"✅ Webcam opened successfully on index {camera_index}")
                    return True
                else:
                    self.cap.release()
            print(f"Failed camera index {camera_index}")
        
        print("❌ Could not open any webcam. Check camera connection.")
        return False

    def set_base_posture(self):
        if self.latest_frame is None:
            print("⚠️ No frame available. Wait for camera...")
            return False
            
        try:
            success = self.pw.set_base_posture(self.latest_frame)
            if success:
                print("✅ Base posture set! (0% for 3 seconds)")
            return success
        except Exception as e:
            print(f"❌ Error setting base posture: {e}")
            return False

    def clear_base_posture(self):
        try:
            self.pw.base_posture = None
            print("✅ Base posture cleared.")
        except Exception as e:
            print(f"❌ Error clearing base posture: {e}")

    def quit(self):
        print("\nQuitting Captain Posture...")
        self.running = False
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()
        print("👋 Smart Monitoring stopped.")
        sys.exit(0)

    def update_status(self):
        current_time = time.time()
        if current_time - self.last_status_update < self.status_update_interval:
            return
            
        if not self.running or not self.pw.base_posture or self.latest_frame is None:
            if self.running and not self.pw.base_posture:
                print("\r⚠️ Set base posture first (Press 'S')", end="", flush=True)
            self.last_status_update = current_time
            return
            
        try:
            self.pw.run(self.latest_frame)
        except:
            pass

        cd = getattr(self.pw.deviation, 'current_deviation', 0)
        issues_str = f" | {', '.join(self.pw.current_issues)}" if self.pw.current_issues else ""
        
        status = "Posture: "
        if cd < 20:
            status += f"✅ Good ({cd}%)"
        elif cd < 40:
            status += f"⚠️ Watch ({cd}%)"
        else:
            status += f"❌ BAD ({cd}%)"
            
        print(f"\r{status}{issues_str}", end="", flush=True)
        self.last_status_update = current_time

    def webcam_loop(self):
        if not self.initialize_camera():
            return
            
        print("\n📹 Camera started! Press 'S' to set base posture...")
        
        with self.mp_pose.Pose(min_detection_confidence=0.6, min_tracking_confidence=0.6) as pose:
            fps_time = time.time()
            frame_count = 0
            
            while self.running:
                ret, frame = self.cap.read()
                if not ret or frame is None:
                    print("\n❌ Camera failed. Retrying...")
                    time.sleep(1)
                    continue
                    
                self.latest_frame = frame
                frame_count += 1
                
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                try:
                    # POSTURE TRACKING
                    self.pw.run(frame_rgb)
                    results = self.pw.detector.results
                    if results and results.pose_landmarks:
                        self.mp_drawing.draw_landmarks(
                            frame, results.pose_landmarks, 
                            self.mp_pose.POSE_CONNECTIONS
                        )
                    
                    # EYE TRACKING
                    eye_alerts = self.eye_tracker.track(frame)
                    for i, alert in enumerate(eye_alerts):
                        y_pos = 110 + (i * 25)
                        cv2.putText(frame, f"👁️ {alert}", (10, y_pos), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
                    
                    # EMOTION TRACKING
                    emotion_alerts = self.emotion_tracker.track(frame)
                    for i, alert in enumerate(emotion_alerts):
                        y_pos = 180 + (i * 25)
                        cv2.putText(frame, f"😊 {alert}", (10, y_pos), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
                    
                    # EMOTION DISPLAY
                    emotion = getattr(self.emotion_tracker, 'last_emotion', 'neutral')
                    cv2.putText(frame, f"Emotion: {emotion}", (10, 210), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                
                except Exception as e:
                    print(f"Processing error: {e}")
                    continue
                
                # POSTURE DISPLAY
                if self.pw.base_posture:
                    cd = getattr(self.pw.deviation, 'current_deviation', 0)
                    color = (0, 255, 0) if cd < 20 else (0, 255, 255) if cd < 40 else (0, 0, 255)
                    cv2.putText(frame, f'Posture: {cd}%', (10, 70), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                    
                    if self.pw.current_issues:
                        issue_text = ', '.join(self.pw.current_issues)[:30] + '...'
                        cv2.putText(frame, f'Fix: {issue_text}', (10, 95), 
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
                
                
               # EYE STATUS DISPLAY - SIMPLE VERSION
                try:
                    eye_alerts = self.eye_tracker.track(frame)
                    for i, alert in enumerate(eye_alerts):
                        y_pos = 110 + (i * 25)
                        cv2.putText(frame, f"👁️ {alert}", (10, y_pos), 
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
                    
                    # Simple eye status
                    cv2.putText(frame, "👁️ Eye Monitor: Active", (10, 160), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
                            
                except Exception as e:
                    cv2.putText(frame, "👁️ Eye Monitor: --", (10, 160), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (128, 128, 128), 2)
                
                
                
                
                # BREAK REMINDERS
                session_time = time.time() - self.session_start
                if session_time > self.break_interval:
                    cv2.putText(frame, '🛑 BREAK TIME! Stand & stretch 1 min', 
                               (10, frame.shape[0]-80), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                    if session_time % 60 < 1:
                        print("\n🛑 BREAK REMINDER: Change position!")
                else:
                    remaining = int((self.break_interval - session_time) / 60)
                    cv2.putText(frame, f'Next break: {remaining} min', 
                               (10, frame.shape[0]-50), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 0), 1)
                
                # FPS
                if frame_count % 30 == 0:
                    current_time = time.time()
                    fps = frame_count / (current_time - fps_time) if (current_time - fps_time) > 0 else 0
                    fps_time = current_time
                    frame_count = 0
                    cv2.putText(frame, f'FPS: {int(fps)}', (10, 30), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                
                cv2.putText(frame, 'S: Set Base | C: Clear | Q: Quit', (10, frame.shape[0]-20), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
                
                cv2.imshow('Captain Posture - Smart Monitoring', frame)
                
                # KEY HANDLING - CLEAN VERSION
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q') or key == 27:
                    self.quit()
                elif key == ord('s'):
                    self.set_base_posture()
                elif key == ord('c'):
                    self.clear_base_posture()
                    
        if self.cap:
            self.cap.release()
        cv2.destroyAllWindows()

    def status_loop(self):
        time.sleep(1)
        while self.running:
            self.update_status()
            time.sleep(0.5)

    def run(self):
        try:
            status_thread = threading.Thread(target=self.status_loop, daemon=True)
            status_thread.start()
            self.webcam_loop()
        except KeyboardInterrupt:
            print("\nInterrupted by user")
        finally:
            self.quit()

if __name__ == "__main__":
    app = CaptainPosture()
    app.run()