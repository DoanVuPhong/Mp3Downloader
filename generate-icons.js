// generate-icons.js
// Run once: node generate-icons.js
// Generates icon16.png, icon48.png, icon128.png in src/icons/
// Uses only Node.js built-ins (zlib, fs, path) — no npm required.

"use strict";

const zlib = require("zlib");
const fs = require("fs");
const path = require("path");

// ── CRC32 ─────────────────────────────────────────────────────────────────
const CRC_TABLE = (() => {
  const t = new Uint32Array(256);
  for (let i = 0; i < 256; i++) {
    let c = i;
    for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
    t[i] = c;
  }
  return t;
})();

function crc32(buf) {
  let crc = 0xffffffff;
  for (let i = 0; i < buf.length; i++)
    crc = CRC_TABLE[(crc ^ buf[i]) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function u32(n) {
  const b = Buffer.alloc(4);
  b.writeUInt32BE(n >>> 0, 0);
  return b;
}

function chunk(type, data) {
  const t = Buffer.from(type, "ascii");
  return Buffer.concat([
    u32(data.length),
    t,
    data,
    u32(crc32(Buffer.concat([t, data]))),
  ]);
}

// ── Draw pixels (RGBA) ───────────────────────────────────────────────────
function drawIcon(size) {
  const px = new Uint8Array(size * size * 4); // RGBA

  const set = (x, y, r, g, b, a = 255) => {
    if (x < 0 || x >= size || y < 0 || y >= size) return;
    const i = (y * size + x) * 4;
    px[i] = r;
    px[i + 1] = g;
    px[i + 2] = b;
    px[i + 3] = a;
  };

  const radius = Math.round(size * 0.18);

  // Background: rounded rect, blue #1a73e8
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = Math.min(x, size - 1 - x);
      const dy = Math.min(y, size - 1 - y);
      if (dx < radius && dy < radius) {
        const dist = Math.hypot(radius - dx, radius - dy);
        if (dist > radius) {
          set(x, y, 0, 0, 0, 0);
          continue;
        }
      }
      set(x, y, 0x1a, 0x73, 0xe8);
    }
  }

  // White bookmark shape: rectangle with downward V notch at bottom
  const m = Math.round(size * 0.22);
  const bx = m;
  const bw = size - m * 2;
  const by = Math.round(size * 0.14);
  const bh = Math.round(size * 0.7);

  for (let y = by; y < by + bh; y++) {
    const relY = y - by;
    for (let x = bx; x < bx + bw; x++) {
      const relX = x - bx;
      // Bottom-half: V cut
      const notchStart = Math.round(bh * 0.6);
      if (relY >= notchStart) {
        const d = relY - notchStart;
        const half = bw / 2;
        // Left side of V
        if (relX < half - d - 1 || relX > half + d) continue;
        // Exclude the interior of the V (only the two angled sides)
        const innerLeft = d;
        const innerRight = bw - d - 1;
        if (relX > innerLeft && relX < innerRight) continue;
      }
      set(x, y, 255, 255, 255);
    }
  }

  return px;
}

// ── PNG encoder ──────────────────────────────────────────────────────────
function makePNG(size) {
  const px = drawIcon(size);
  const sig = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);

  const ihdr = Buffer.concat([
    u32(size),
    u32(size),
    Buffer.from([8, 6, 0, 0, 0]), // 8-bit RGBA
  ]);

  // Raw scanlines: filter byte (0=None) + RGBA per pixel
  const raw = Buffer.alloc(size * (1 + size * 4));
  for (let y = 0; y < size; y++) {
    const rowStart = y * (1 + size * 4);
    raw[rowStart] = 0; // filter None
    const rowData = Buffer.from(px.buffer, y * size * 4, size * 4);
    rowData.copy(raw, rowStart + 1);
  }

  const compressed = zlib.deflateSync(raw, { level: 9 });

  return Buffer.concat([
    sig,
    chunk("IHDR", ihdr),
    chunk("IDAT", compressed),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

// ── Write files ──────────────────────────────────────────────────────────
const outDir = path.join(__dirname, "src", "icons");
fs.mkdirSync(outDir, { recursive: true });

[16, 48, 128].forEach((size) => {
  const png = makePNG(size);
  const dest = path.join(outDir, `icon${size}.png`);
  fs.writeFileSync(dest, png);
  console.log(`✓ icon${size}.png  (${png.length} bytes)`);
});

console.log(
  "\nDone! Load src/ as an unpacked extension in chrome://extensions",
);
