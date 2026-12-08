// The installer on tools.html: reads a firmware file chosen on this computer, says what it is, and hands it to ESP Web
// Tools (assets/vendor/esp-web-tools, ESPHome's installer, the one web.esphome.io uses) through a manifest made in
// the browser. The file is never uploaded anywhere: the manifest and the file are blob: URLs of this page.

import './vendor/esp-web-tools/install-button.js';

const ESP_IMAGE_MAGIC = 0xe9;      // the first byte of an ESP-IDF image (the bootloader in a factory file, else the app)
const CHIP_ESP32S3 = 9;            // esp_image_header_t.chip_id
const PARTITIONS_AT = 0x8000;      // the partition table in a factory file (magic AA 50)
const APP_AT = 0x10000;            // app0 (firmware/partitions.csv)
const APP_DESC_MAGIC = 0xabcd5432; // esp_app_desc_t, 0x20 into the app

const u16 = (b, i) => b[i] | (b[i + 1] << 8);
const u32 = (b, i) => (b[i] | (b[i + 1] << 8) | (b[i + 2] << 16) | (b[i + 3] << 24)) >>> 0;
const cstr = (b, i, n) => { let s = ''; for (let k = i; k < i + n && b[k]; k++) s += String.fromCharCode(b[k]); return s; };

// What a .bin file is. kind: 'factory' (the whole flash from 0x0: what a new or blank clock needs), 'ota' (only the
// firmware, for updates over Wi-Fi), or 'other'. Reads only the file's bytes.
export async function inspect(file) {
  const b = new Uint8Array(await file.arrayBuffer());
  const info = { kind: 'other', chip: null, project: '', version: '', display: '', partitions: [] };
  if (b.length < 0x1000 || b[0] !== ESP_IMAGE_MAGIC) return info;
  info.chip = u16(b, 12);
  const isFactory = b.length > APP_AT + 0x100 && b[PARTITIONS_AT] === 0xaa && b[PARTITIONS_AT + 1] === 0x50;
  if (isFactory) {
    info.kind = 'factory';
    for (let i = PARTITIONS_AT; i < PARTITIONS_AT + 0xc00 && b[i] === 0xaa && b[i + 1] === 0x50; i += 32) {
      info.partitions.push({ label: cstr(b, i + 12, 16), offset: u32(b, i + 4), size: u32(b, i + 8) });
    }
  } else if (u32(b, 0x20) === APP_DESC_MAGIC) {
    info.kind = 'ota';
  }
  // ESPHome's "Project <name> version <x.y.z>" log line, and which update manifest the firmware reads: the colour
  // screen's builds read manifest-tft.json (firmware/athan.yaml's update_manifest).
  const text = new TextDecoder('latin1').decode(b);
  const m = text.match(/Project ([\w.-]+) version ([\w.+-]+)/);
  if (m) { info.project = m[1]; info.version = m[2]; }
  if (text.includes('/manifest-tft.json')) info.display = 'tft';
  else if (text.includes('/manifest.json')) info.display = 'oled';
  return info;
}

let fileUrl = null, manifestUrl = null;

// A manifest for ESP Web Tools, for one factory file written from address 0. "Erase device" is offered, not forced:
// without it the clock keeps its stored sounds and prayer times (the factory file itself rewrites the settings).
export function useFile(button, file, info) {
  if (fileUrl) URL.revokeObjectURL(fileUrl);
  if (manifestUrl) URL.revokeObjectURL(manifestUrl);
  fileUrl = URL.createObjectURL(file);
  const manifest = {
    name: `Athan clock${info.display === 'tft' ? ' (colour screen)' : info.display === 'oled' ? ' (OLED)' : ''}`,
    version: info.version || file.name,
    new_install_prompt_erase: true,
    new_install_improv_wait_time: 0, // the clock sets its Wi-Fi over Bluetooth, not over USB
    builds: [{ chipFamily: 'ESP32-S3', parts: [{ path: fileUrl, offset: 0 }] }],
  };
  manifestUrl = URL.createObjectURL(new Blob([JSON.stringify(manifest)], { type: 'application/json' }));
  button.manifest = manifestUrl;
}
