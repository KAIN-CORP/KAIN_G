const { app, BrowserWindow } = require('electron');
const { spawn } = require('child_process');
const http = require('http');
const path = require('path');

const ROOT_DIR = app.isPackaged ? process.resourcesPath : path.resolve(__dirname, '..');
const BACKEND_PORT = Number(process.env.EVOLIFE_PORT || 8765);
const HEALTH_URL = `http://127.0.0.1:${BACKEND_PORT}/api/health`;
const UI_URL = process.env.EVOLIFE_DEV === '1'
  ? 'http://127.0.0.1:5173'
  : `http://127.0.0.1:${BACKEND_PORT}`;

let backendProc = null;
let mainWindow = null;

function checkHealth() {
  return new Promise((resolve) => {
    const req = http.get(HEALTH_URL, (res) => {
      resolve(res.statusCode === 200);
      res.resume();
    });
    req.on('error', () => resolve(false));
    req.setTimeout(1000, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForBackend(timeoutMs = 25000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (await checkHealth()) return true;
    await new Promise((r) => setTimeout(r, 350));
  }
  return false;
}

function startBackendIfNeeded() {
  const pyExe = process.env.EVOLIFE_PYTHON || 'python';
  const env = { ...process.env };
  if (app.isPackaged && !env.EVOLIFE_DATA_DIR) {
    env.EVOLIFE_DATA_DIR = path.join(app.getPath('userData'), 'evolife_data');
  }
  backendProc = spawn(pyExe, ['launch_evolife.py', '--port', String(BACKEND_PORT)], {
    cwd: ROOT_DIR,
    env,
    stdio: 'pipe',
    windowsHide: true,
  });
  backendProc.stdout.on('data', (d) => process.stdout.write(`[backend] ${d}`));
  backendProc.stderr.on('data', (d) => process.stderr.write(`[backend] ${d}`));
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1100,
    minHeight: 720,
    backgroundColor: '#060911',
    title: 'PROJECT EVOLIFE — GENESIS 0.1',
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.loadURL(UI_URL);
  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

app.whenReady().then(async () => {
  const alreadyUp = await checkHealth();
  if (!alreadyUp) {
    startBackendIfNeeded();
    const ok = await waitForBackend();
    if (!ok) {
      console.error('Failed to connect to PROJECT EVOLIFE backend.');
      app.quit();
      return;
    }
  }
  createWindow();

  const smokeExitArg = process.argv.find((a) => a.startsWith('--smoke-exit-ms='));
  if (smokeExitArg) {
    const ms = Number(smokeExitArg.split('=')[1]) || 3000;
    setTimeout(() => app.quit(), ms);
  }
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('will-quit', () => {
  if (backendProc && !backendProc.killed) {
    backendProc.kill();
  }
});
