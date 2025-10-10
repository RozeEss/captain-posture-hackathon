// firebase_init.js
import { initializeApp } from 'https://www.gstatic.com/firebasejs/9.6.10/firebase-app.js';
import { getFirestore } from 'https://www.gstatic.com/firebasejs/9.6.10/firebase-firestore.js';
import { firebaseConfig } from './firebase_config.js';

// Initialize Firebase
const app = initializeApp(firebaseConfig);

// Initialize Firestore
const db = getFirestore(app);

// Firebase functions
const initializeFirebase = () => {
    console.log('✅ Firebase initialized successfully');
    return db;
};

// Session management with Firebase
const SessionManager = {
    // Save session data to Firebase
    async saveSessionEvent(eventType, data = {}) {
        try {
            if (!window.firebaseDb) {
                console.warn('⚠️ Firebase not available, using localStorage');
                return this.saveToLocalStorage(eventType, data);
            }

            const { collection, addDoc, serverTimestamp } = await import(
                'https://www.gstatic.com/firebasejs/9.6.10/firebase-firestore.js'
            );

            const sessionData = {
                event_type: eventType,
                session_id: data.session_id || this.generateSessionId(),
                user_id: this.getUserId(),
                timestamp: serverTimestamp(),
                ...data
            };

            const docRef = await addDoc(collection(window.firebaseDb, "user_sessions"), sessionData);
            console.log(`✅ ${eventType} saved to Firebase:`, docRef.id);
            
            // Backup to localStorage
            this.saveToLocalStorage(eventType, data);
            
            return docRef.id;
        } catch (error) {
            console.error(`❌ Error saving ${eventType} to Firebase:`, error);
            return this.saveToLocalStorage(eventType, data);
        }
    },

    // Save to localStorage as backup
    saveToLocalStorage(eventType, data) {
        try {
            const backupKey = 'sm_session_backup';
            const backups = JSON.parse(localStorage.getItem(backupKey) || '[]');
            
            backups.push({
                event_type: eventType,
                data: data,
                local_timestamp: new Date().toISOString(),
                backup_id: 'local_' + Date.now()
            });
            
            // Keep only last 50 events
            if (backups.length > 50) {
                backups.splice(0, backups.length - 50);
            }
            
            localStorage.setItem(backupKey, JSON.stringify(backups));
            console.log(`📦 ${eventType} backed up to localStorage`);
            
            return 'local_backup';
        } catch (error) {
            console.error('❌ Local storage backup failed:', error);
            return null;
        }
    },

    // Get user ID (create if not exists)
    getUserId() {
        let userId = localStorage.getItem('sm_user_id');
        if (!userId) {
            userId = 'user_' + Math.random().toString(36).substr(2, 9);
            localStorage.setItem('sm_user_id', userId);
        }
        return userId;
    },

    // Generate session ID
    generateSessionId() {
        return 'session_' + Date.now().toString(36) + '_' + Math.random().toString(36).substr(2, 5);
    },

    // Get current session from URL or generate
    getCurrentSessionId() {
        const urlParams = new URLSearchParams(window.location.search);
        return urlParams.get('session_id') || this.generateSessionId();
    },

    // Sync backup data to Firebase when online
    async syncBackupToFirebase() {
        try {
            const backupKey = 'sm_session_backup';
            const backups = JSON.parse(localStorage.getItem(backupKey) || '[]');
            
            if (backups.length === 0 || !window.firebaseDb) return;

            console.log(`🔄 Syncing ${backups.length} backup events to Firebase...`);
            
            const { collection, addDoc } = await import(
                'https://www.gstatic.com/firebasejs/9.6.10/firebase-firestore.js'
            );

            for (const backup of backups) {
                try {
                    await addDoc(collection(window.firebaseDb, "user_sessions_backup"), {
                        ...backup,
                        synced_at: new Date().toISOString(),
                        original_timestamp: backup.local_timestamp
                    });
                } catch (error) {
                    console.error('❌ Error syncing backup:', error);
                }
            }

            // Clear backups after successful sync
            localStorage.removeItem(backupKey);
            console.log('✅ Backup sync completed');
            
        } catch (error) {
            console.error('❌ Backup sync failed:', error);
        }
    }
};

export { db, initializeFirebase, SessionManager };