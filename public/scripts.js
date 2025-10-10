console.log("Test log from scripts.js");

// ✅ Use Firebase CDN imports (not from node_modules)
import { initializeApp } from "https://www.gstatic.com/firebasejs/10.14.0/firebase-app.js";
import { getAuth, signInAnonymously } from "https://www.gstatic.com/firebasejs/10.14.0/firebase-auth.js";
import { getFirestore, doc, setDoc, getDoc, serverTimestamp } from "https://www.gstatic.com/firebasejs/10.14.0/firebase-firestore.js";

// ✅ Import your config
import { firebaseConfig } from "./firebase_config.js";

console.log("Scripts.js loaded and Firebase initialized");

// Initialize Firebase
const app = initializeApp(firebaseConfig);
const auth = getAuth(app);
const db = getFirestore(app);

let userId;
let firebaseManager = null;

// ✅ Firebase Data Manager
class FirebaseDataManager {
    constructor(db, userId) {
        this.db = db;
        this.userId = userId;
        this.sessionId = new Date().toISOString();
        this.lastSaveTime = 0;
        this.saveInterval = 30000; // บันทึกทุก 30 วินาที
        console.log('📊 Firebase Data Manager initialized for user:', userId);
    }

    // บันทึกข้อมูล posture หลัก
    async savePostureData(postureData) {
        try {
            const currentTime = Date.now();
            
            // บันทึกเฉพาะถ้าผ่านไป 30 วินาทีแล้ว
            if (currentTime - this.lastSaveTime < this.saveInterval) {
                return;
            }

            const dataRef = doc(this.db, 'users', this.userId, 'sessions', this.sessionId);
            
            await setDoc(dataRef, {
                posture_deviation: postureData.posture_deviation || 0,
                posture_issues: postureData.posture_issues || [],
                eye_alerts: postureData.eye_alerts || [],
                current_emotion: postureData.current_emotion || 'neutral',
                screen_usage_min: postureData.screen_usage_min || 0,
                break_count: postureData.daily_summary?.break_count || 0,
                good_posture_time: postureData.good_posture_time || 0,
                bad_posture_time: postureData.bad_posture_time || 0,
                current_posture_state: postureData.current_posture_state || 'good',
                timestamp: serverTimestamp(),
                last_updated: new Date().toISOString()
            }, { merge: true });

            console.log('💾 Posture data saved to Firestore!', {
                deviation: postureData.posture_deviation,
                screen_time: postureData.screen_usage_min,
                good_time: postureData.good_posture_time,
                bad_time: postureData.bad_posture_time
            });

            this.lastSaveTime = currentTime;

        } catch (error) {
            console.error('❌ Error saving posture data:', error);
        }
    }

    // บันทึกสถิติ
    async saveStatistics(statistics) {
        try {
            const statsRef = doc(this.db, 'users', this.userId, 'statistics', 'daily');
            
            await setDoc(statsRef, {
                total_screen_time: statistics.screen_usage_min || 0,
                avg_posture_deviation: statistics.posture_deviation || 0,
                total_breaks: statistics.daily_summary?.break_count || 0,
                good_posture_percentage: statistics.good_posture_percentage || 0,
                session_count: 1,
                last_session: new Date().toISOString(),
                timestamp: serverTimestamp()
            }, { merge: true });

            console.log('📊 Statistics saved to Firestore!');

        } catch (error) {
            console.error('❌ Error saving statistics:', error);
        }
    }

    // บันทึกการแจ้งเตือน
    async saveNotification(notification) {
        try {
            const notifId = `notif_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
            const notifRef = doc(this.db, 'users', this.userId, 'notifications', notifId);
            
            await setDoc(notifRef, {
                type: notification.type,
                title: notification.title,
                description: notification.description,
                severity: notification.severity,
                read: false,
                timestamp: serverTimestamp(),
                created_at: new Date().toISOString()
            });

            console.log('🔔 Notification saved to Firestore:', notification.title);

        } catch (error) {
            console.error('❌ Error saving notification:', error);
        }
    }

    // บันทึก event พิเศษ
    async saveEvent(eventType, data = {}) {
        try {
            const eventRef = doc(this.db, 'users', this.userId, 'events', `${eventType}_${Date.now()}`);
            
            await setDoc(eventRef, {
                type: eventType,
                ...data,
                timestamp: serverTimestamp(),
                created_at: new Date().toISOString()
            });

            console.log(`🎯 Event saved: ${eventType}`);

        } catch (error) {
            console.error('❌ Error saving event:', error);
        }
    }
}

// ✅ ฟังก์ชันเริ่มบันทึกข้อมูล
function startDataSaving() {
    console.log('🚀 Starting data saving to Firebase...');
    
    // อัพเดทข้อมูลทุก 10 วินาที
    setInterval(async () => {
        try {
            const response = await fetch('http://localhost:5000/data');
            if (response.ok) {
                const postureData = await response.json();
                
                // บันทึกข้อมูล posture
                if (firebaseManager) {
                    await firebaseManager.savePostureData(postureData);
                }
                
                // อัพเดท UI
                updateDashboardUI(postureData);
            }
        } catch (error) {
            console.log('⏳ Backend not ready yet...');
        }
    }, 10000); // อัพเดททุก 10 วินาที

    // อัพเดทสถิติทุก 1 นาที
    setInterval(async () => {
        try {
            const response = await fetch('http://localhost:5000/statistics');
            if (response.ok) {
                const statistics = await response.json();
                
                if (firebaseManager) {
                    await firebaseManager.saveStatistics(statistics);
                }
            }
        } catch (error) {
            console.log('❌ Error fetching statistics:', error);
        }
    }, 60000);

    // บันทึกการแจ้งเตือนทุก 30 วินาที
    setInterval(async () => {
        try {
            const response = await fetch('http://localhost:5000/notifications?limit=5');
            if (response.ok) {
                const data = await response.json();
                const notifications = data.notifications || [];
                
                // บันทึกเฉพาะการแจ้งเตือนใหม่
                if (firebaseManager && notifications.length > 0) {
                    const latestNotification = notifications[0]; // การแจ้งเตือนล่าสุด
                    await firebaseManager.saveNotification(latestNotification);
                }
            }
        } catch (error) {
            console.log('❌ Error fetching notifications:', error);
        }
    }, 30000);
}

// ✅ ฟังก์ชันอัพเดท UI
function updateDashboardUI(data) {
    // Overview section
    document.getElementById('sittingTime')?.textContent = `เวลานั่งทั้งหมด: ${data.screen_usage_min || 0} นาที`;
    document.getElementById('postureQuality')?.textContent = `คุณภาพท่าทาง: ${100 - (data.posture_deviation || 0)}%`;
    document.getElementById('eyeStrain')?.textContent = `ความเมื่อยล้าสายตา: ${data.eye_alerts && data.eye_alerts.length > 0 ? 'สูง' : 'ต่ำ'}`;
    document.getElementById('breakStatus')?.textContent = `การพักเบรก: ${data.daily_summary?.break_count || 0}/${Math.ceil(data.next_break_min / 60) || 1} ครั้ง`;

    // Posture tracking
    document.getElementById('goodPostureTime')?.textContent = `ท่าทางดี: ${Math.round((data.good_posture_time || 0) / 60)} นาที`;
    document.getElementById('badPostureTime')?.textContent = `ท่าทางแย่: ${Math.round((data.bad_posture_time || 0) / 60)} นาที`;

    // Update connection status
    const statusElement = document.getElementById('connection-status');
    if (statusElement) {
        statusElement.textContent = 'Connected to Backend & Firebase';
        statusElement.style.color = 'var(--success)';
    }
}

// ✅ Anonymous sign-in
signInAnonymously(auth)
  .then((userCredential) => {
    userId = userCredential.user.uid;
    console.log('✅ User authenticated:', userId);
    
    // สร้าง Firebase Manager
    firebaseManager = new FirebaseDataManager(db, userId);
    
    checkConsent(userId);
    testFirebase(); // Run test after auth
    
    // เริ่มบันทึกข้อมูล
    startDataSaving();
  })
  .catch((error) => {
    console.error('❌ Auth error:', error);
    // Fallback: ยังทำงานได้แต่ไม่บันทึกข้อมูล
    startDataSaving();
  });

// ✅ Consent modal
async function checkConsent(userId) {
  try {
    const consentDoc = doc(db, 'consents', userId);
    const consentSnap = await getDoc(consentDoc);
    if (!consentSnap.exists() || !consentSnap.data().consented) {
      showConsentModal(userId);
    } else {
      console.log('✅ User has given consent');
    }
  } catch (error) {
    console.log('⚠️ Consent check skipped:', error);
  }
}

function showConsentModal(userId) {
  // สร้าง modal สำหรับ consent
  const modal = document.createElement('div');
  modal.style.cssText = `
    position: fixed;
    top: 0;
    left: 0;
    width: 100%;
    height: 100%;
    background: rgba(0,0,0,0.8);
    display: flex;
    justify-content: center;
    align-items: center;
    z-index: 10000;
    font-family: 'Noto Sans Thai', sans-serif;
  `;
  
  modal.innerHTML = `
    <div style="
      background: white;
      padding: 30px;
      border-radius: 15px;
      max-width: 500px;
      text-align: center;
      box-shadow: 0 10px 30px rgba(0,0,0,0.3);
    ">
      <h2 style="color: #e63946; margin-bottom: 15px;">Privacy Consent</h2>
      <p style="margin-bottom: 20px; line-height: 1.5;">
        เราเก็บข้อมูลท่าทางการนั่งและการใช้งานของคุณเพื่อปรับปรุงประสบการณ์การใช้งาน 
        ข้อมูลจะถูกเก็บเป็นแบบไม่ระบุตัวตนและใช้สำหรับการวิเคราะห์เท่านั้น
      </p>
      <div style="display: flex; gap: 15px; justify-content: center;">
        <button id="agreeBtn" style="
          padding: 10px 20px;
          background: #e63946;
          color: white;
          border: none;
          border-radius: 25px;
          cursor: pointer;
          font-weight: bold;
        ">ยอมรับ</button>
        <button id="disagreeBtn" style="
          padding: 10px 20px;
          background: #6c757d;
          color: white;
          border: none;
          border-radius: 25px;
          cursor: pointer;
        ">ไม่ยอมรับ</button>
      </div>
    </div>
  `;
  
  document.body.appendChild(modal);

  document.getElementById('agreeBtn').addEventListener('click', async () => {
    try {
      await setDoc(doc(db, 'consents', userId), { 
        consented: true, 
        timestamp: serverTimestamp() 
      });
      localStorage.setItem('consentGiven', 'true');
      modal.remove();
      console.log('✅ Consent saved');
    } catch (error) {
      console.error('Error saving consent:', error);
      modal.remove();
    }
  });

  document.getElementById('disagreeBtn').addEventListener('click', () => {
    alert('การให้ความยินยอมเป็นสิ่งจำเป็นสำหรับการใช้งานแอปพลิเคชัน');
    modal.remove();
  });
}

// ✅ ฟังก์ชันทดสอบ Firebase
async function testFirebase() {
  try {
    if (userId) {
      // ทดสอบบันทึกข้อมูล
      const testRef = doc(db, 'users', userId, 'test', 'connection_test');
      await setDoc(testRef, {
        testField: "Firebase connection successful!",
        timestamp: serverTimestamp(),
        user_id: userId,
        test_time: new Date().toISOString(),
        app_name: "Captain Posture"
      });
      console.log("✅ Test data saved to Firestore!");
      
      // ทดสอบอ่านข้อมูล
      const readTest = await getDoc(testRef);
      if (readTest.exists()) {
        console.log("✅ Test data read successfully:", readTest.data());
      }

      // บันทึก session start event
      if (firebaseManager) {
        await firebaseManager.saveEvent('session_start', {
          app_version: '1.0.0',
          platform: navigator.userAgent
        });
      }
    }
  } catch (error) {
    console.error("❌ Test Firebase error:", error);
  }
}

console.log('🎯 Captain Posture - Frontend Loaded!');

// Function to set base posture
document.getElementById('setBaseBtn')?.addEventListener('click', async () => {
  try {
    const response = await fetch('http://localhost:5000/set_base', {
      method: 'POST'
    });
    const data = await response.json();
    
    alert(data.success ? 'Base posture set successfully!' : 'Failed to set base posture. Check backend log.');
    
    if (data.success && firebaseManager) {
        // บันทึก event การตั้ง base posture
        await firebaseManager.saveEvent('base_posture_set', {
            success: true,
            message: 'User set base posture successfully'
        });
        console.log('📍 Base posture event saved to Firestore!');
    }
    
  } catch (error) {
    alert('Error connecting to backend. Ensure it\'s running at localhost:5000.');
    console.error('Fetch error:', error);
  }
});

// Function to start monitoring
document.getElementById('startMonitoring')?.addEventListener('click', async () => {
  try {
    const response = await fetch('http://localhost:5000/start_monitoring', {
      method: 'POST'
    });
    const data = await response.json();
    
    if (data.success && firebaseManager) {
        await firebaseManager.saveEvent('monitoring_started', {
            success: true,
            message: 'User started monitoring'
        });
    }
    
  } catch (error) {
    console.error('Error starting monitoring:', error);
  }
});

// Function to stop monitoring  
document.getElementById('stopMonitoring')?.addEventListener('click', async () => {
  try {
    const response = await fetch('http://localhost:5000/stop_monitoring', {
      method: 'POST'
    });
    const data = await response.json();
    
    if (data.success && firebaseManager) {
        await firebaseManager.saveEvent('monitoring_stopped', {
            success: true,
            message: 'User stopped monitoring'
        });
    }
    
  } catch (error) {
    console.error('Error stopping monitoring:', error);
  }
});

// ตรวจสอบว่าเป็นหน้า dashboard หรือไม่
if (!window.location.pathname.includes('dashboard.html')) {
    console.log('📊 Not dashboard page - using scripts.js functions');
    
    // Function to update dashboard with backend data (สำหรับหน้าอื่น)
    async function updateDashboard() {
      try {
        const response = await fetch('http://localhost:5000/data');
        if (response.ok) {
          const data = await response.json();

          // Overview section
          document.getElementById('sittingTime')?.textContent = `เวลานั่งทั้งหมด: ${data.screen_usage_min || 0} นาที`;
          document.getElementById('postureQuality')?.textContent = `คุณภาพท่าทาง: ${100 - (data.posture_deviation || 0)}%`;
          document.getElementById('eyeStrain')?.textContent = `ความเมื่อยล้าสายตา: ${data.eye_alerts && data.eye_alerts.length > 0 ? 'สูง' : 'ต่ำ'}`;
          document.getElementById('breakStatus')?.textContent = `การพักเบรก: ${data.daily_summary?.break_count || 0}/${Math.ceil(data.next_break_min / 60) || 1} ครั้ง`;

          // Save to Firestore if user is authenticated
          if (firebaseManager) {
            await firebaseManager.savePostureData(data);
          }
        }
      } catch (error) {
        console.error('Data fetch error:', error);
      }
    }

    // Test backend connection and start updates (สำหรับหน้าอื่น)
    async function connectToBackend() {
      try {
        const response = await fetch('http://localhost:5000/status');
        if (response.ok) {
          const data = await response.json();
          console.log('✅ Backend connected:', data.status);
          updateDashboard(); // Initial update
          return true;
        }
      } catch (error) {
        console.log('⏳ Backend starting up...', error);
      }
      return false;
    }

    document.addEventListener('DOMContentLoaded', () => {
      console.log('📱 DOM loaded - Initializing Captain Posture for other page...');
      connectToBackend().then(connected => {
        if (connected) {
          setInterval(updateDashboard, 5000); // Poll every 5 seconds
        } else {
          const interval = setInterval(() => {
            connectToBackend().then(connected => {
              if (connected) {
                clearInterval(interval);
                setInterval(updateDashboard, 5000); // Start polling
              }
            });
          }, 2000); // Check every 2 seconds
        }
      });
    });

} else {
    console.log('📊 Dashboard page - using built-in JavaScript instead');
}

// Settings helper functions (ใช้ได้ทุกหน้า)
window.CaptainPosture = {
  saveSetting: (key, value) => {
    localStorage.setItem(`captain-posture-${key}`, value);
    console.log(`💾 Saved ${key}: ${value}`);
    
    // บันทึกการตั้งค่าลง Firebase ด้วย
    if (firebaseManager) {
      firebaseManager.saveEvent('setting_changed', {
        key: key,
        value: value
      });
    }
  },
  loadSetting: (key, defaultValue = '') => {
    return localStorage.getItem(`captain-posture-${key}`) || defaultValue;
  },
  getStatus: () => {
    return document.getElementById('connection-status')?.textContent || 'Disconnected';
  },
  // ฟังก์ชันช่วยสำหรับ Firebase
  getFirebaseManager: () => firebaseManager,
  getUserId: () => userId
};

// Global error handler สำหรับ Firebase
window.addEventListener('error', (event) => {
  if (event.message.includes('firebase') || event.message.includes('Firebase')) {
    console.error('🔥 Firebase Error:', event.error);
  }
});

console.log('⚡ Captain Posture JavaScript ready with Firebase Integration!');