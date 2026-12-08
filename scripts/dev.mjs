import { spawn } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, '..');
const backendDir = path.join(rootDir, 'backend');

const uvicornBin = path.join(backendDir, '.venv', 'bin', 'uvicorn');
const viteBin = path.join(rootDir, 'node_modules', '.bin', 'vite');

const children = [];
let shuttingDown = false;

function shutdown(signal = 'SIGTERM', exitCode = 0) {
  if (shuttingDown) return;
  shuttingDown = true;
  for (const child of children) {
    if (child.exitCode === null && !child.killed) {
      try {
        child.kill(signal);
      } catch {
        // ignore already exited child
      }
    }
  }
  setTimeout(() => {
    for (const child of children) {
      if (child.exitCode === null) {
        try {
          child.kill('SIGKILL');
        } catch {
          // ignore
        }
      }
    }
    process.exit(exitCode);
  }, 800).unref();
}

process.on('SIGINT', () => shutdown('SIGINT', 0));
process.on('SIGTERM', () => shutdown('SIGTERM', 0));

function checkBackendHealth() {
  return new Promise((resolve) => {
    const req = http.get('http://127.0.0.1:8001/api/v1/health', (res) => {
      res.resume();
      resolve(res.statusCode !== undefined && res.statusCode < 500);
    });
    req.on('error', () => resolve(false));
    req.setTimeout(1000, () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForBackend(timeoutMs = 25000) {
  const deadline = Date.now() + timeoutMs;
  while (!shuttingDown && Date.now() < deadline) {
    if (await checkBackendHealth()) {
      return true;
    }
    await new Promise((r) => setTimeout(r, 200));
  }
  return false;
}

async function main() {
  if (fs.existsSync(uvicornBin)) {
    const backendProc = spawn(
      uvicornBin,
      ['app.main:app', '--host', '127.0.0.1', '--port', '8001'],
      {
        cwd: backendDir,
        env: process.env,
        stdio: 'inherit',
      },
    );
    children.push(backendProc);
    backendProc.on('exit', (code) => {
      if (!shuttingDown) {
        console.error(`Backend process exited with code ${code ?? 1}`);
        shutdown('SIGTERM', code ?? 1);
      }
    });

    // Wait for FastAPI to finish binding port 8001 before starting Vite so
    // initial browser /api/* requests never hit ECONNREFUSED on port 8001.
    const ready = await waitForBackend();
    if (!ready && !shuttingDown) {
      console.warn('Backend health check timed out; starting Vite dev server anyway.');
    }
  } else {
    console.warn(`Backend uvicorn binary not found at ${uvicornBin}; starting frontend only.`);
  }

  if (shuttingDown) return;

  const frontendProc = spawn(viteBin, ['--port=3000', '--host=0.0.0.0'], {
    cwd: rootDir,
    env: process.env,
    stdio: 'inherit',
  });
  children.push(frontendProc);
  frontendProc.on('exit', (code) => {
    if (!shuttingDown) {
      shutdown('SIGTERM', code ?? 0);
    }
  });
}

void main();
