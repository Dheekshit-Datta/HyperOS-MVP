const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  minimizeWindow: () => ipcRenderer.invoke('minimize-window'),
  sendCommand: (payload) => ipcRenderer.invoke('send-command', payload),
  confirmCommand: (payload) => ipcRenderer.invoke('confirm-command', payload),
  getHistory: (limit) => ipcRenderer.invoke('get-history', limit),
  getWorkflows: () => ipcRenderer.invoke('get-workflows'),
  createWorkflow: (payload) => ipcRenderer.invoke('create-workflow', payload),
  runWorkflow: (name) => ipcRenderer.invoke('run-workflow', name)
});
