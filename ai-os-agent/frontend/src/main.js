const electronModule = require('electron');
const path = require('path');
const fs = require('fs');
const axios = require('axios');

if (!electronModule || typeof electronModule !== 'object') {
  console.error('[FATAL] Electron main process APIs are unavailable.');
  console.error(
    '[FATAL] Ensure startup uses `electron .` and `ELECTRON_RUN_AS_NODE` is not set.'
  );
  process.exit(1);
}

const { app, BrowserWindow, globalShortcut, ipcMain, Tray, Menu } = electronModule;

if (!app || typeof app.whenReady !== 'function') {
  console.error('[FATAL] Invalid Electron app object:', typeof app);
  process.exit(1);
}

const BACKEND_BASE = 'http://127.0.0.1:5000/api';

let mainWindow;
let tray;

console.log('Electron modules loaded');
console.log('app object type:', typeof app);
console.log('Main process initialized');

function createWindow() {
  console.log('Creating main window...');

  mainWindow = new BrowserWindow({
    width: 450,
    height: 700,
    frame: false,
    transparent: true,
    alwaysOnTop: true,
    resizable: false,
    skipTaskbar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true
    }
  });

  mainWindow.loadFile(path.join(__dirname, 'renderer/index.html'));
  mainWindow.hide();

  const registered = globalShortcut.register('Alt+Space', () => {
    if (!mainWindow) return;
    if (mainWindow.isVisible()) {
      mainWindow.hide();
    } else {
      mainWindow.show();
      mainWindow.focus();
    }
  });

  if (!registered) {
    console.error('Failed to register Alt+Space hotkey');
  } else {
    console.log('Alt+Space hotkey registered');
  }

  mainWindow.webContents.openDevTools();
  console.log('Window created');
}

function createTray() {
  const iconPath = path.join(__dirname, 'assets/icons/tray-icon.png');
  if (!fs.existsSync(iconPath)) {
    console.log('Tray icon not found, skipping tray creation');
    return;
  }

  try {
    tray = new Tray(iconPath);
    const contextMenu = Menu.buildFromTemplate([
      {
        label: 'Show AI OS Agent',
        click: () => {
          if (mainWindow) mainWindow.show();
        }
      },
      {
        label: 'Quit',
        click: () => app.quit()
      }
    ]);

    tray.setToolTip('AI OS Agent');
    tray.setContextMenu(contextMenu);
    tray.on('click', () => {
      if (!mainWindow) return;
      mainWindow.isVisible() ? mainWindow.hide() : mainWindow.show();
    });

    console.log('Tray created');
  } catch (error) {
    console.log('Tray creation failed:', error.message);
  }
}

app.whenReady().then(() => {
  console.log('Electron app ready');
  createWindow();
  createTray();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
});

ipcMain.handle('minimize-window', () => {
  if (mainWindow) mainWindow.hide();
});

ipcMain.handle('send-command', async (event, payload) => {
  const body =
    typeof payload === 'string'
      ? { command: payload }
      : {
          command: payload?.command || '',
          include_screenshot: !!payload?.includeScreenshot,
          context: payload?.context || null
        };

  console.log('IPC send-command payload:', body);

  try {
    const response = await axios.post(`${BACKEND_BASE}/command`, body, { timeout: 30000 });
    console.log('IPC send-command response status:', response.status);
    return response.data;
  } catch (error) {
    console.error('IPC send-command error:', error.message);
    return { success: false, error: error.message || 'Failed to connect to backend' };
  }
});

ipcMain.handle('confirm-command', async (event, payload) => {
  try {
    const response = await axios.post(
      `${BACKEND_BASE}/command/confirm`,
      {
        interpretation: payload?.interpretation,
        confirmed: !!payload?.confirmed
      },
      { timeout: 30000 }
    );
    return response.data;
  } catch (error) {
    console.error('IPC confirm-command error:', error.message);
    return { success: false, error: error.message };
  }
});

ipcMain.handle('get-history', async (event, limit) => {
  try {
    const response = await axios.get(`${BACKEND_BASE}/history`, {
      params: { limit: limit || 50 },
      timeout: 30000
    });
    return response.data;
  } catch (error) {
    console.error('IPC get-history error:', error.message);
    return { success: false, error: error.message };
  }
});

ipcMain.handle('get-workflows', async () => {
  try {
    const response = await axios.get(`${BACKEND_BASE}/workflows`, { timeout: 30000 });
    return response.data;
  } catch (error) {
    console.error('IPC get-workflows error:', error.message);
    return { success: false, error: error.message };
  }
});

ipcMain.handle('create-workflow', async (event, workflow) => {
  try {
    const response = await axios.post(`${BACKEND_BASE}/workflows`, workflow, { timeout: 30000 });
    return response.data;
  } catch (error) {
    console.error('IPC create-workflow error:', error.message);
    return { success: false, error: error.message };
  }
});

ipcMain.handle('run-workflow', async (event, name) => {
  try {
    const response = await axios.post(
      `${BACKEND_BASE}/workflows/${encodeURIComponent(name)}/run`,
      {},
      { timeout: 120000 }
    );
    return response.data;
  } catch (error) {
    console.error('IPC run-workflow error:', error.message);
    return { success: false, error: error.message };
  }
});
