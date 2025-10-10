const { app, BrowserWindow } = require('electron');
const path = require('path');

function createWindow() {
  const mainWindow = new BrowserWindow({
    width: 800,
    height: 600,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      webSecurity: true,
      preload: path.join(__dirname, 'preload.js')
    }
  });
  mainWindow.loadFile('public/dashboard.html');
  mainWindow.webContents.openDevTools();
}

app.whenReady().then(createWindow);
const { spawn } = require('child_process');

let mainWindow;
let pythonProcess;

function createWindow() {
  console.log('🎬 Creating Captain Posture window...');
  
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    titleBarStyle: 'hiddenInset',  // Modern look
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      enableRemoteModule: false
    },
    show: false
  });

  // Load your dashboard
  mainWindow.loadFile(path.join(__dirname, 'public/dashboard.html'));
  
  // Show when ready + DevTools for debugging
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
    mainWindow.webContents.openDevTools();
  });

  // Start Python backend
  startPythonBackend();

  mainWindow.on('closed', () => {
    mainWindow = null;
    if (pythonProcess) pythonProcess.kill();
  });
}

function startPythonBackend() {
  console.log('🐍 Starting Python backend...');
  const pythonPath = process.platform === 'win32' ? 'python' : 'python3';
  const scriptPath = path.join(__dirname, 'src/app.py');
  
  // Check if Python script exists
  const fs = require('fs');
  if (!fs.existsSync(scriptPath)) {
    console.log('⚠️  app.py not found - create it in src/');
    return;
  }
  
  pythonProcess = spawn(pythonPath, [scriptPath]);
  
  pythonProcess.stdout.on('data', (data) => {
    console.log(`🐍 Python: ${data}`);
  });
  
  pythonProcess.stderr.on('data', (data) => {
    console.error(`🐍 Error: ${data}`);
  });
  
  pythonProcess.on('close', (code) => {
    console.log(`🐍 Python exited with code ${code}`);
  });
}

// Start the app
app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
  if (pythonProcess) pythonProcess.kill();
  if (process.platform !== 'darwin') app.quit();
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});
