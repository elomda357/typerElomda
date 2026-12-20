// A disposable Electron window for testing transport and lifecycle only.
const {app, BrowserWindow} = require('electron')
let window
app.whenReady().then(() => {
  window = new BrowserWindow({webPreferences: {sandbox:true, contextIsolation:true, nodeIntegration:false}})
  window.loadFile(__dirname + '/index.html')
})
