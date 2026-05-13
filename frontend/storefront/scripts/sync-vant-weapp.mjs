import { cpSync, existsSync, mkdirSync, rmSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const currentDir = dirname(fileURLToPath(import.meta.url));
const projectRoot = resolve(currentDir, '..');
const sourceDir = resolve(projectRoot, 'node_modules', '@vant', 'weapp', 'lib');
const targetDir = resolve(projectRoot, 'src', 'wxcomponents', 'vant');

if (!existsSync(sourceDir)) {
  console.warn(`[sync-vant-weapp] source not found: ${sourceDir}`);
  process.exit(0);
}

mkdirSync(resolve(projectRoot, 'src', 'wxcomponents'), { recursive: true });
rmSync(targetDir, { recursive: true, force: true });
cpSync(sourceDir, targetDir, { recursive: true });

console.log(`[sync-vant-weapp] synced to ${targetDir}`);
