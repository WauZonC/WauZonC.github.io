import { execFileSync } from 'node:child_process';

// Evaluated once per build. The original full-resolution background remains the fallback.
function readPreviews() {
  try {
    const python = process.env.PHOTO_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
    return JSON.parse(execFileSync(python, ['scripts/photo-previews.py'], { encoding: 'utf8' }));
  } catch {
    console.warn('Photo previews unavailable. Using full resolution photos.');
    return {};
  }
}
export const previews = readPreviews();
