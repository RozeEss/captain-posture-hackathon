import cv2
from detector import PoseDetector
from deviation import Deviation
from dataclasses import dataclass
import numpy as np
import time

@dataclass
class BasePosture:
    nose: tuple
    mouth_l: tuple
    mouth_r: tuple
    l_shoulder: tuple
    r_shoulder: tuple

class PostureWatcher:
    def __init__(self):
        self.detector = PoseDetector()
        self.deviation = Deviation(threshold=30, max_buffer=0)  # ORIGINAL - unchanged
        self.base_posture = None
        self.cap = None
        self.current_issues = []
        self.last_detection_time = 0
        self.deviation_history = []
        self.last_base_set_time = 0
        self.last_good_time = 0
        
    def run(self, frame=None):
        if frame is None or self.base_posture is None:
            return

        try:
            img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            self.detector.find_pose(img_rgb, draw=False)
            
            current_time = time.time()
            if current_time - self.last_detection_time > 0.3:  # ORIGINAL SPEED: 0.3s throttle
                if current_time - self.last_base_set_time < 3.0:  # 3s grace
                    deviation_value = 0
                else:
                    deviation_value = self._get_deviation_from_base_posture()
                
                # Light smoothing for stability (3 frames)
                self.deviation_history.append(deviation_value)
                if len(self.deviation_history) > 3:
                    self.deviation_history.pop(0)
                smoothed_dev = int(np.mean(self.deviation_history))
                
                # ADD THESE LINES HERE - RECOVERY GRACE PERIOD
                if smoothed_dev < 20 and self.last_base_set_time + 3.0 < current_time:  # After initial grace
                    self.last_good_time = current_time  # Mark good time
                
                if current_time - self.last_good_time < 10.0:  # 10s recovery grace
                    self.deviation.current_deviation = max(0, smoothed_dev * 0.5)  # Halve deviation during recovery
                else:
                    self.deviation.current_deviation = smoothed_dev
                # END OF ADDED LINES
                
                self.current_issues = self._get_posture_issues()
                self.last_detection_time = current_time
                
        except Exception:
            pass

    def stop(self):
        print("Stopping PostureWatcher")
        pass

    def set_base_posture(self, frame=None):
        if frame is None:
            return False
            
        try:
            img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            _, lm = self.detector.find_pose(img_rgb, draw=False)
            
            if lm and len(lm) >= 13:
                # ORIGINAL: Simple single frame, 2D only
                nose = (lm[0].x, lm[0].y)
                mouth_l = (lm[9].x, lm[9].y)
                mouth_r = (lm[10].x, lm[10].y)
                l_shoulder = (lm[11].x, lm[11].y)
                r_shoulder = (lm[12].x, lm[12].y)
                
                self.base_posture = BasePosture(nose, mouth_l, mouth_r, l_shoulder, r_shoulder)
                self.deviation_history = []
                self.last_base_set_time = time.time()
                print("✅ Base posture set!")
                return True
            else:
                print("❌ No landmarks detected.")
                return False
        except Exception as e:
            print(f"Error: {e}")
            return False

    def _get_deviation_from_base_posture(self) -> int:
        # ORIGINAL SENSITIVITY: Fast detection of bad posture
        if not self.base_posture or not self.detector.results or not self.detector.results.pose_landmarks:
            return 0

        try:
            lm = self.detector.results.pose_landmarks.landmark
            if len(lm) < 13:
                return 0

            current_points = [
                (lm[0].x, lm[0].y),    # Nose
                (lm[9].x, lm[9].y),    # Mouth left
                (lm[10].x, lm[10].y),  # Mouth right
                (lm[11].x, lm[11].y),  # Left shoulder
                (lm[12].x, lm[12].y)   # Right shoulder
            ]

            base_points = [
                self.base_posture.nose,
                self.base_posture.mouth_l,
                self.base_posture.mouth_r,
                self.base_posture.l_shoulder,
                self.base_posture.r_shoulder
            ]

            # ORIGINAL: Simple L1 distance
            total_dev = 0
            for base_p, curr_p in zip(base_points, current_points):
                dx = abs(base_p[0] - curr_p[0])
                dy = abs(base_p[1] - curr_p[1])
                total_dev += (dx + dy)

            avg_dev = total_dev / 5
            
            # ORIGINAL SENSITIVITY: scale_factor=0.12 (detects bad posture ~30-40%)
            scale_factor = 0.12  # Lower = more sensitive, like original
            deviation = min(100, max(0, int(avg_dev / scale_factor * 100)))
            
            return deviation
            
        except Exception as e:
            return 0

    def _get_posture_issues(self):
        # FAST ISSUES: Trigger at 25%+ deviation, sensitive thresholds
        issues = []
        if self.deviation.current_deviation < 25:
            return issues

        try:
            lm = self.detector.results.pose_landmarks.landmark
            if len(lm) < 13:
                return issues

            nose = (lm[0].x, lm[0].y)
            l_shoulder = (lm[11].x, lm[11].y)
            r_shoulder = (lm[12].x, lm[12].y)

            base_nose = self.base_posture.nose
            base_l_shoulder = self.base_posture.l_shoulder
            base_r_shoulder = self.base_posture.r_shoulder

            base_mid_x = (base_l_shoulder[0] + base_r_shoulder[0]) / 2
            curr_mid_x = (l_shoulder[0] + r_shoulder[0]) / 2

            # Side lean - sensitive
            base_head_offset = base_nose[0] - base_mid_x
            curr_head_offset = nose[0] - curr_mid_x
            side_dev = abs(curr_head_offset - base_head_offset)
            if side_dev > 0.08:  # More sensitive
                direction = "left" if curr_head_offset > base_head_offset else "right"
                issues.append(f"Head lean {direction}")

            # Forward lean/hunch - sensitive
            base_head_y_rel = base_nose[1] - (base_l_shoulder[1] + base_r_shoulder[1]) / 2
            curr_head_y_rel = nose[1] - (l_shoulder[1] + r_shoulder[1]) / 2
            y_diff = curr_head_y_rel - base_head_y_rel
            if y_diff > 0.08:  # More sensitive
                issues.append("Forward lean")

            # Head down - sensitive
            if nose[1] > base_nose[1] + 0.08:  # More sensitive
                issues.append("Head down")

            # Shoulder tilt - sensitive
            base_shoulder_diff = abs(base_l_shoulder[1] - base_r_shoulder[1])
            curr_shoulder_diff = abs(l_shoulder[1] - r_shoulder[1])
            tilt_dev = abs(curr_shoulder_diff - base_shoulder_diff)
            if tilt_dev > 0.08:
                issues.append("Uneven shoulders")

            return issues[:2]
            
        except:
            return []

    def _handle_deviation(self):
        # ORIGINAL: Fast alerts on threshold=30
        if self.deviation.has_deviated():
            if not hasattr(self, '_last_alert') or time.time() - self._last_alert > 3:  # Faster alerts
                print(f"\n🚨 BAD POSTURE! {self.deviation.current_deviation}% deviation")
                if self.current_issues:
                    print(f"   Fix: {', '.join(self.current_issues)}")
                self._last_alert = time.time()