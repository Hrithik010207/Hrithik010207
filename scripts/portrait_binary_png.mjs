// Render data/portrait-source.jpg as a monochrome 0/1 binary ASCII art PNG.
// Usage: node scripts/portrait_binary_png.mjs
// Needs `sharp` (npm i sharp) and Python with fontTools (pip install fonttools brotli).
import sharp from 'sharp';
import fs from 'fs';
import path from 'path';
import { spawnSync } from 'child_process';
import { fileURLToPath } from 'url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..');
const src = path.join(root, 'data', 'portrait-source.jpg');
const outPng = path.join(root, 'assets', 'binary-portrait.png');
const tmp = '/tmp/render';
fs.mkdirSync(tmp, { recursive: true });
fs.mkdirSync(path.join(tmp, 'out'), { recursive: true });
fs.mkdirSync(path.join(root, 'assets'), { recursive: true });

// Grid: 0/1 digits only. Cell pitch is 16 x ~32 px, so 150 columns keep the
// original aspect ratio and give crisp, high-resolution digits.
const COLS = 180;
const CW = 14;
const meta = await sharp(src).metadata();
const W = COLS * CW;
const H = Math.round(W * meta.height / meta.width);
const ROWS = Math.round(COLS * (meta.height / meta.width) / 1.62);
const pitchY = H / ROWS;

// Luminance grid: blur a little first to soften the source halftone dots,
// then average each cell with a Lanczos resize. Colour is judged by its
// strongest channel (plus a little plain luma) so saturated colour, like the
// blue halo and headphones in the source art, keeps its glow in monochrome.
const rgb = await sharp(src)
  .blur(1.4)
  .resize(COLS, ROWS, { fit: 'fill', kernel: 'lanczos3' })
  .removeAlpha()
  .raw()
  .toBuffer();
const raw = Buffer.alloc(COLS * ROWS);
for (let i = 0; i < COLS * ROWS; i++) {
  const r = rgb[i * 3], g = rgb[i * 3 + 1], b = rgb[i * 3 + 2];
  raw[i] = Math.round(0.72 * Math.max(r, g, b) + 0.28 * (0.3 * r + 0.59 * g + 0.11 * b));
}

const n = COLS * ROWS;
const L = new Float32Array(n);
const hist = new Array(256).fill(0);
for (let i = 0; i < n; i++) {
  L[i] = raw[i] / 255;
  hist[raw[i]]++;
}
function pct(p) {
  const target = p * n;
  let acc = 0;
  for (let v = 0; v < 256; v++) {
    acc += hist[v];
    if (acc >= target) return v / 255;
  }
  return 1;
}
const lo = Math.max(0, pct(0.02) - 0.015);
const hi = Math.min(1, Math.max(pct(0.985), lo + 0.2));

// Tone curve: stretch to full range and deepen the shadows a little.
const tone = new Float32Array(n);
for (let i = 0; i < n; i++) {
  let l = (L[i] - lo) / (hi - lo);
  l = Math.min(1, Math.max(0, l));
  tone[i] = l;
}

// Local contrast: strengthen eyes, nose, lips, hair and jaw edges.
function boxBlur(a, w, h, r) {
  const out = new Float32Array(w * h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let sum = 0, cnt = 0;
      for (let dy = -r; dy <= r; dy++) {
        const yy = Math.min(h - 1, Math.max(0, y + dy));
        for (let dx = -r; dx <= r; dx++) {
          const xx = Math.min(w - 1, Math.max(0, x + dx));
          sum += a[yy * w + xx];
          cnt++;
        }
      }
      out[y * w + x] = sum / cnt;
    }
  }
  return out;
}
const blur = boxBlur(tone, COLS, ROWS, 2);
const shaped = new Float32Array(n);
for (let i = 0; i < n; i++) {
  shaped[i] = Math.min(1, Math.max(0, tone[i] + 0.7 * (tone[i] - blur[i])));
}
// Re-stretch after the detail boost so facial features get the full tonal range.
{
  const h2 = new Array(256).fill(0);
  for (let i = 0; i < n; i++) h2[Math.round(shaped[i] * 255)]++;
  const p2 = (p) => {
    const target = p * n;
    let acc = 0;
    for (let v = 0; v < 256; v++) { acc += h2[v]; if (acc >= target) return v / 255; }
    return 1;
  };
  const sLo = p2(0.02), sHi = Math.max(p2(0.9995), sLo + 0.2);
  for (let i = 0; i < n; i++) shaped[i] = Math.min(1, Math.max(0, (shaped[i] - sLo) / (sHi - sLo)));
}
// Density curve: background falls to pure black; dark clothing keeps a few digits.
const density = new Float32Array(n);
for (let i = 0; i < n; i++) {
  const l = shaped[i];
  density[i] = l < 0.07 ? 0 : Math.pow((l - 0.07) / 0.93, 0.95);
}

if (process.argv.includes('--debug')) {
  console.log(JSON.stringify({ lo: +lo.toFixed(3), hi: +hi.toFixed(3), p02: +pct(0.02).toFixed(3), p985: +pct(0.985).toFixed(3), meta: { w: meta.width, h: meta.height } }));
  const buf = Buffer.alloc(COLS * ROWS);
  for (let i = 0; i < n; i++) buf[i] = Math.round(255 * shaped[i]);
  await sharp(buf, { raw: { width: COLS, height: ROWS, channels: 1 } }).resize(COLS * 6, Math.round(ROWS * 6 * pitchY / CW), { kernel: 'nearest' }).png().toFile('/tmp/render/dbg-tone.png');
}

// Floyd-Steinberg dithering decides which cells get a digit.
// Bright cells get more digits and brighter digits; dark cells stay black.
const stride = COLS + 2;
const err = new Float32Array(stride * (ROWS + 2));
function addErr(x, y, v) {
  if (x < 0 || x >= COLS || y < 0 || y >= ROWS) return;
  err[(y + 1) * stride + (x + 1)] += v;
}
const cells = [];
let count = 0;
for (let y = 0; y < ROWS; y++) {
  const ltr = y % 2 === 0;
  for (let k = 0; k < COLS; k++) {
    const x = ltr ? k : COLS - 1 - k;
    const i = y * COLS + x;
    const v = density[i] + err[(y + 1) * stride + (x + 1)];
    const on = v >= 0.5;
    const e = v - (on ? 1 : 0);
    if (ltr) {
      addErr(x + 1, y, e * 7 / 16);
      addErr(x - 1, y + 1, e * 3 / 16);
      addErr(x, y + 1, e * 5 / 16);
      addErr(x + 1, y + 1, e * 1 / 16);
    } else {
      addErr(x - 1, y, e * 7 / 16);
      addErr(x + 1, y + 1, e * 3 / 16);
      addErr(x, y + 1, e * 5 / 16);
      addErr(x - 1, y + 1, e * 1 / 16);
    }
    if (!on) continue;
    // Digit grey: dim grey in shadows, white in highlights.
    const l = shaped[i];
    const grey = Math.round(255 * Math.min(1, 0.26 + 0.74 * Math.pow(l, 1.4)));
    // Mixed 0/1 pattern: deterministic hash so both digits appear organically.
    let h = (Math.imul(x + 1, 374761393) + Math.imul(y + 1, 668265263)) | 0;
    h = Math.imul(h ^ (h >>> 13), 1274126177) | 0;
    const bit = ((h ^ (h >>> 16)) & 1) ? '0' : '1';
    cells.push([x, y, grey, bit]);
    count++;
  }
}

// Glyph geometry for the SVG builder (JetBrains Mono: advance 0.6 em, digit height 0.74 em).
const em = Math.min(pitchY / 0.74 - 2.4, (CW / 0.6) * 1.18);
const sx = CW / (0.6 * em);
const digitH = 0.74 * em;
const bold = +(em * 0.038).toFixed(2);
const data = {
  W, H, COLS, ROWS, CW, pitchY, em, sx, bold,
  baseline: (pitchY - digitH) / 2 + digitH,
  cells,
};
const cellsPath = path.join(tmp, 'binary-cells.json');
const svgPath = path.join(tmp, 'binary-portrait.svg');
fs.writeFileSync(cellsPath, JSON.stringify(data));

const py = spawnSync('python3', [path.join(here, 'binary_png_svg.py'), cellsPath, svgPath], {
  stdio: ['ignore', 'inherit', 'inherit'],
});
if (py.status !== 0) throw new Error('binary_png_svg.py failed');

await sharp(fs.readFileSync(svgPath)).png({ compressionLevel: 9, adaptiveFiltering: true }).toFile(outPng);
fs.copyFileSync(outPng, path.join(tmp, 'out', 'binary-portrait.png'));
fs.copyFileSync(outPng, path.join(root, '..', 'preview', 'binary-portrait.png'));
console.log(`wrote assets/binary-portrait.png (${W}x${H}, ${count} digits, ${COLS}x${ROWS} grid)`);
