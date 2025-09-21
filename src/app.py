from flask import Flask, jsonify
import time
import threading
import random

app = Flask(__name__)

# Simulate posture data (replace with your OpenCV/MediaPipe code)
def get_posture_data():
    return {
        'posture_score': random.randint(70, 95),
        'deviation': random.randint(5, 20),
        'screen_time': round(random.uniform(1.5, 4.5), 1),
        'timestamp': time.time()
    }

@app.route('/status')
def status():
    return jsonify({
        'status': 'running',
        'message': 'Captain Posture Backend Active',
        'timestamp': time.time()
    })

@app.route('/data')
def data():
    return jsonify(get_posture_data())

@app.route('/posture')
def posture():
    return jsonify(get_posture_data())

if __name__ == '__main__':
    print("🚀 Captain Posture Python Backend Starting...")
    print("📡 API endpoints:")
    print("   GET /status - Backend status")
    print("   GET /data - Posture & screen time data")
    print("   GET /posture - Live posture data")
    print("🌐 Running on http://127.0.0.1:5000")
    print("Press Ctrl+C to stop")
    
    app.run(host='127.0.0.1', port=5000, debug=True)
