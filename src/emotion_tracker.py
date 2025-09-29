from deepface import DeepFace
import cv2
import time

class EmotionTracker:
    def __init__(self):
        self.last_emotion = "neutral"
        self.stress_count = 0
        self.last_stress_check = time.time()

    def track(self, frame):
        alerts = []
        try:
            # Analyze emotion (lightweight, single action)
            result = DeepFace.analyze(frame, actions=['emotion'], 
                                    enforce_detection=False, 
                                    detector_backend='opencv')
            
            if isinstance(result, list) and len(result) > 0:
                emotion = result[0]['dominant_emotion']
                self.last_emotion = emotion
                
                # Stress detection (persistent negative emotions)
                current_time = time.time()
                if current_time - self.last_stress_check > 10:  # Check every 10s
                    if emotion in ['sad', 'angry', 'fear', 'disgust', 'surprise']:
                        self.stress_count += 1
                        if self.stress_count >= 3:  # 3 consecutive negative readings
                            alerts.append("Stress detected - Take a deep breath!")
                            self.stress_count = 0  # Reset after alert
                    else:
                        self.stress_count = 0  # Reset on positive/neutral
                    self.last_stress_check = current_time
            else:
                # Fallback if no face detected
                self.last_emotion = "neutral"
                
        except Exception as e:
            # Silent fail - emotion tracking is secondary
            pass
        
        return alerts