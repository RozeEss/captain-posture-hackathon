import time

class EyeTracker:
    def __init__(self, break_interval=3600):  # Default 1 hour
        print("👁️ EyeTracker: Timer-based break rule")
        self.start_time = time.time()
        self.last_break_reminder = self.start_time
        self.break_interval = break_interval  # Adjustable interval in seconds

    def track(self, frame=None):
        alerts = []
        current_time = time.time()
        
        if current_time - self.last_break_reminder > self.break_interval:
            alerts.append("Break: Look 30ft away for 30 seconds!")
            self.last_break_reminder = current_time
        
        return alerts

    def get_screen_usage(self):
        return int((time.time() - self.start_time) / 60)

    def get_activity_status(self):
        return "active"