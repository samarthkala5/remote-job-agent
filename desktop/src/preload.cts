// Runs in the sandbox. The page gets one function and nothing else.
import electron = require('electron');

electron.contextBridge.exposeInMainWorld('rja', {
  invoke: (operation: string, input: unknown): Promise<unknown> =>
    electron.ipcRenderer.invoke('rja:invoke', operation, input),
});
