import { build } from 'esbuild';
import { createHash } from 'node:crypto';
import { writeFile } from 'node:fs/promises';

const { outputFiles } = await build({
  entryPoints: ['src/echo/main.tsx'],
  bundle: true, minify: true, write: false, outfile: 'game.js',
  define: { 'process.env.NODE_ENV': '"production"', __STANDALONE__: 'true' },
});
const js = outputFiles.find(f=>f.path.endsWith('.js')).text;
const css = outputFiles.find(f=>f.path.endsWith('.css')).text;
const hash = createHash('sha256').update(js).digest('base64');
await writeFile('../Second Earth.html', `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-${hash}'; style-src 'unsafe-inline'; connect-src 'none'; form-action 'none'; base-uri 'none'">
<title>Second Earth</title><style>${css}</style></head>
<body><div id="root"></div><script>${js}</script></body></html>`);
