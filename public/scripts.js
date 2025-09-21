console.log('🎯 Captain Posture - Frontend Loaded!');

// Test Python backend connection
async function connectToBackend() {
  try {
    const response = await fetch('http://localhost:5000/status');
    if (response.ok) {
      const data = await response.json();
      console.log('✅ Backend connected:', data.message);
      return true;
    }
  } catch (error) {
    console.log('⏳ Backend starting up...');
  }
  return false;
}

// Fetch live posture data
async function fetchPostureData() {
  try {
    const response = await fetch('http://localhost:5000/data');
    if (response.ok) {
      const data = await response.json();
      updateDashboard(data);
      return data;
    }
  } catch (error) {
    console.log('🔄 No data yet - backend loading...');
  }
}

// Update your HTML dashboard
function updateDashboard(data) {
  // Update posture score
  const postureEl = document.getElementById('posture-score') || 
                   document.querySelector('[data-posture]');
  if (postureEl) {
    postureEl.textContent = data.posture_score + '%';
    postureEl.className = data.posture_score > 80 ? 'good' : 'warning';
  }
  
  // Update deviation
  const deviationEl = document.getElementById('deviation') ||
                     document.querySelector('[data-deviation]');
  if (deviationEl) {
    deviationEl.textContent = data.deviation + '%';
  }
  
  // Update screen time
  const screenEl = document.getElementById('screen-time') ||
                  document.querySelector('[data-screen-time]');
  if (screenEl) {
    screenEl.textContent = data.screen_time + 'h';
  }
  
  // Update status
  const statusEl = document.getElementById('connection-status');
  if (statusEl) {
    statusEl.textContent = 'Connected';
    statusEl.className = 'status-connected';
  }
}

// Auto-refresh data every 5 seconds
setInterval(fetchPostureData, 5000);

// Page load
document.addEventListener('DOMContentLoaded', () => {
  console.log('📱 DOM loaded - Initializing Captain Posture...');
  
  // Test connection immediately
  connectToBackend().then(connected => {
    if (connected) {
      fetchPostureData();
    } else {
      // Retry every 2 seconds until connected
      const interval = setInterval(() => {
        connectToBackend().then(connected => {
          if (connected) {
            clearInterval(interval);
            fetchPostureData();
          }
        });
      }, 2000);
    }
  });
  
  // Navigation highlighting
  const navLinks = document.querySelectorAll('nav a, .nav-link, .menu-link');
  navLinks.forEach(link => {
    link.addEventListener('click', () => {
      navLinks.forEach(l => l.classList.remove('active'));
      link.classList.add('active');
    });
  });
});

// Settings helper functions
window.CaptainPosture = {
  saveSetting: (key, value) => {
    localStorage.setItem(`captain-posture-${key}`, value);
    console.log(`💾 Saved ${key}: ${value}`);
  },
  
  loadSetting: (key, defaultValue = '') => {
    return localStorage.getItem(`captain-posture-${key}`) || defaultValue;
  },
  
  getStatus: () => {
    return document.getElementById('connection-status')?.textContent || 'Disconnected';
  }
};

console.log('⚡ Captain Posture JavaScript ready!');
