// utils/storage.js
// Shared storage utility — loaded as plain script in both content scripts and popup.
// All functions are top-level declarations, accessible as globals.
// Uses chrome.storage.local (available in all MV3 extension contexts).

const PDF_KEY_PREFIX = "pdf_";

function normalizeUrl(url) {
  try {
    const u = new URL(url);
    u.hash = "";
    u.search = "";
    return u.href;
  } catch (_) {
    return url;
  }
}

function hashString(str) {
  let hash = 5381;
  for (let i = 0; i < str.length; i++) {
    hash = ((hash << 5) + hash + str.charCodeAt(i)) >>> 0;
  }
  return PDF_KEY_PREFIX + hash.toString(36);
}

function getPdfKey(url) {
  return hashString(normalizeUrl(url));
}

function getFilename(url) {
  try {
    const u = new URL(url);
    const parts = u.pathname.split("/");
    const raw = parts[parts.length - 1];
    const decoded = decodeURIComponent(raw);
    return decoded || "document.pdf";
  } catch (_) {
    return "document.pdf";
  }
}

async function getBookmark(url) {
  const key = getPdfKey(url);
  const result = await chrome.storage.local.get(key);
  return result[key] || null;
}

async function saveBookmark(url, page) {
  const key = getPdfKey(url);
  const normalUrl = normalizeUrl(url);
  const existing = await getBookmark(url);
  const data = existing || {
    url: normalUrl,
    filename: getFilename(url),
    lastPage: page,
    lastAccessed: new Date().toISOString(),
  };
  data.lastPage = page;
  data.lastAccessed = new Date().toISOString();
  await chrome.storage.local.set({ [key]: data });
}

async function isTracked(url) {
  const bookmark = await getBookmark(url);
  return bookmark !== null;
}

async function deleteBookmark(url) {
  const key = getPdfKey(url);
  await chrome.storage.local.remove(key);
}

async function getAllBookmarks() {
  const all = await chrome.storage.local.get(null);
  return Object.values(all)
    .filter((v) => v && typeof v === "object" && v.url && v.lastAccessed)
    .sort((a, b) => new Date(b.lastAccessed) - new Date(a.lastAccessed));
}

async function clearAllBookmarks() {
  await chrome.storage.local.clear();
}
