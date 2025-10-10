from deepface import DeepFace
import time
from collections import defaultdict

class EmotionTracker:
    def __init__(self):
        self.last_emotion = "neutral"
        self.stress_count = 0
        self.last_stress_check = time.time()
        self.emotion_durations = defaultdict(float)  # emotion -> total duration (seconds)
        self.current_emotion_start = time.time()

    def track(self, frame):
        alerts = []
        try:
            result = DeepFace.analyze(frame, actions=['emotion'], 
                                     enforce_detection=False, 
                                     detector_backend='opencv')
            
            if isinstance(result, list) and len(result) > 0:
                emotion = result[0]['dominant_emotion']
                
                # Update durations if emotion changes
                if emotion != self.last_emotion:
                    duration = time.time() - self.current_emotion_start
                    self.emotion_durations[self.last_emotion] += duration
                    self.current_emotion_start = time.time()
                
                self.last_emotion = emotion
                
                # Stress check (unchanged)
                current_time = time.time()
                if current_time - self.last_stress_check > 10:
                    if emotion in ['sad', 'angry', 'fear', 'disgust', 'surprise']:
                        self.stress_count += 1
                        if self.stress_count >= 3:
                            alerts.append("Stress detected - Take a deep breath!")
                            self.stress_count = 0
                    else:
                        self.stress_count = 0
                    self.last_stress_check = current_time
            else:
                self.last_emotion = "neutral"
                
        except Exception:
            # Silent fallback on error
            self.last_emotion = "neutral"
        
        return alerts

    def get_longest_emotion(self):
        """Returns (emotion, duration_seconds) for the longest detected emotion"""
        if not self.emotion_durations:
            return "neutral", 0.0
        longest_emotion = max(self.emotion_durations, key=self.emotion_durations.get)
        return longest_emotion, self.emotion_durations[longest_emotion]