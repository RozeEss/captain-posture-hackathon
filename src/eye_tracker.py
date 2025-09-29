import cv2
import time

class EyeTracker:
    def __init__(self):
        print("👁️ EyeTracker: Simple reminders only")
        
        # Simple timers - nothing else
        self.start_time = time.time()
        self.last_break_reminder = self.start_time
        self.break_interval = 1200  # 20 minutes for 20-20-20 rule
        
        # Basic face detection
        self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')

    def track(self, frame):
        alerts = []
        current_time = time.time()
        
        # Only one thing: 20-20-20 rule
        if current_time - self.last_break_reminder > self.break_interval:
            alerts.append("20-20-20: Look 20ft away for 20 seconds!")
            self.last_break_reminder = current_time
        
        # Simple face detection (no timing complexity)
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = self.face_cascade.detectMultiScale(gray, 1.1, 4)
            
            if len(faces) > 0:
                # Face detected - draw simple green circle
                (x, y, w, h) = faces[0]
                center_x = x + w // 2
                center_y = y + h // 2
                cv2.circle(frame, (center_x, center_y), 20, (0, 255, 0), 2)
                cv2.putText(frame, "👁️ Active", (center_x + 25, center_y), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            else:
                # No face - simple text
                cv2.putText(frame, "👁️ Away", (10, 280), 
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (128, 128, 128), 2)
                           
        except Exception as e:
            print(f"Face detection error: {e}")
            # Fallback text
            cv2.putText(frame, "👁️ Timer", (10, 280), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (128, 128, 128), 2)
        
        return alerts

    def get_screen_usage(self):
        """Simple placeholder - no complex timing"""
        # For dashboard - just return 0 for now, or you can add simple logic later
        return 0

    def get_activity_status(self):
        """Simple status based on face detection in this frame"""
        return "active"  # Always active for simple version