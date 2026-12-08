// popup/popup.js
// Uses storage functions from utils/storage.js (loaded before this script).

"use strict";

let currentTabUrl = null;
let currentTabId = null;
let currentPage = 1;
let isCurrentBookmarked = false;

// ── Helpers ───────────────────────────────────────────────────────────────

function isPdfUrl(url) {
  if (!url) return false;
  try {
    return new URL(url).pathname.toLowerCase().endsWith(".pdf");
  } catch (_) {
    return false;
  }
}

function getPageFromUrl(url) {
  try {
    const hash = new URL(url).hash;
    const match = hash.match(/page=(\d+)/i);
    return match ? parseInt(match[1], 10) : 1;
  } catch (_) {
    return 1;
  }
}

function formatRelativeTime(isoString) {
  const diff = Date.now() - new Date(isoString).getTime();
  const minutes = Math.floor(diff / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days === 1) return "yesterday";
  return `${days}d ago`;
}

function show(id) {
  document.getElementById(id).classList.remove("hidden");
}
function hide(id) {
  document.getElementById(id).classList.add("hidden");
}

// ── Current PDF ───────────────────────────────────────────────────────────

// Chrome's native PDF viewer runs in an isolated process — no web API can
// read the current page number. We use URL hash as best-effort auto-detection
// (works for web-served PDFs), and fall back to the user's manual input.
function getPageFromHash(url) {
  try {
    const hash = new URL(url).hash;
    const match = hash.match(/page=(\d+)/i);
    return match ? parseInt(match[1], 10) : null;
  } catch (_) {
    return null;
  }
}

function getPageInput() {
  const val = parseInt(document.getElementById("page-input").value, 10);
  return val > 0 ? val : 1;
}

function setPageInput(page) {
  document.getElementById("page-input").value = String(page > 0 ? page : 1);
}

async function loadCurrentPdf(url, tabId) {
  currentTabUrl = url;
  currentTabId = tabId;

  document.getElementById("current-filename").textContent = getFilename(url);
  document.getElementById("current-filename").title = url;

  // Pre-fill page from hash (works for web-served PDFs)
  // For Chrome native PDF viewer (file://) hash is not updated — user edits manually.
  const bookmark = await getBookmark(url);
  const hashPage = getPageFromHash(url);
  const savedPage = bookmark ? bookmark.lastPage : null;
  const page = hashPage || savedPage || 1;
  currentPage = page;
  setPageInput(page);

  const tracked = await isTracked(url);
  updateToggleButton(tracked);
  show("current-pdf");
}

function updateToggleButton(bookmarked) {
  const btn = document.getElementById("toggle-bookmark-btn");
  isCurrentBookmarked = bookmarked;
  if (bookmarked) {
    btn.textContent = "★ Bookmarked";
    btn.classList.add("bookmarked");
  } else {
    btn.textContent = "☆ Bookmark this PDF";
    btn.classList.remove("bookmarked");
  }
}

async function toggleBookmark() {
  if (!currentTabUrl) return;
  if (isCurrentBookmarked) {
    await deleteBookmark(currentTabUrl);
    updateToggleButton(false);
  } else {
    // Use the page number from the input field
    const page = getPageInput();
    currentPage = page;
    await saveBookmark(currentTabUrl, page);
    updateToggleButton(true);
  }
  await renderHistory();
}

// ── History list ──────────────────────────────────────────────────────────

async function renderHistory() {
  const list = document.getElementById("bookmark-list");
  const emptyState = document.getElementById("empty-state");
  const bookmarks = await getAllBookmarks();

  // Clear existing items
  list.replaceChildren();

  if (bookmarks.length === 0) {
    show("empty-state");
    return;
  }
  hide("empty-state");

  bookmarks.forEach((bm) => {
    const item = document.createElement("div");
    item.className = "bookmark-item";
    item.dataset.url = bm.url;

    // Info column
    const info = document.createElement("div");
    info.className = "bookmark-info";

    const name = document.createElement("span");
    name.className = "filename";
    name.textContent = bm.filename;
    name.title = bm.url;

    const meta = document.createElement("span");
    meta.className = "meta";
    meta.textContent = `Page ${bm.lastPage} • ${formatRelativeTime(bm.lastAccessed)}`;

    info.appendChild(name);
    info.appendChild(meta);

    // Action buttons
    const actions = document.createElement("div");
    actions.className = "bookmark-actions";

    const openBtn = document.createElement("button");
    openBtn.className = "btn-icon";
    openBtn.title = "Open PDF at saved page";
    openBtn.textContent = "→";
    openBtn.addEventListener("click", () => openPdf(bm.url, bm.lastPage));

    const delBtn = document.createElement("button");
    delBtn.className = "btn-icon btn-delete";
    delBtn.title = "Remove bookmark";
    delBtn.textContent = "×";
    delBtn.addEventListener("click", () => removeBookmark(bm.url));

    actions.appendChild(openBtn);
    actions.appendChild(delBtn);

    item.appendChild(info);
    item.appendChild(actions);
    list.appendChild(item);
  });
}

// ── Actions ───────────────────────────────────────────────────────────────

async function openPdf(url, page) {
  const targetUrl = page > 1 ? `${url}#page=${page}` : url;
  const normalBase = normalizeUrl(url);

  // Find if the PDF is already open in any tab
  try {
    const allTabs = await chrome.tabs.query({});
    const existing = allTabs.find((t) => {
      try {
        return normalizeUrl(t.url || "") === normalBase;
      } catch (_) {
        return false;
      }
    });

    if (existing) {
      await chrome.tabs.update(existing.id, { active: true, url: targetUrl });
    } else {
      await chrome.tabs.create({ url: targetUrl });
    }
  } catch (_) {
    await chrome.tabs.create({ url: targetUrl });
  }
  window.close();
}

async function removeBookmark(url) {
  await deleteBookmark(url);
  // Update toggle if this was the current tab
  if (currentTabUrl && normalizeUrl(currentTabUrl) === normalizeUrl(url)) {
    updateToggleButton(false);
  }
  await renderHistory();
}

async function clearAll() {
  if (!confirm("Remove all bookmarks? This cannot be undone.")) return;
  await clearAllBookmarks();
  if (currentTabUrl) updateToggleButton(false);
  await renderHistory();
}

// ── Init ──────────────────────────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", async () => {
  try {
    const [tab] = await chrome.tabs.query({
      active: true,
      currentWindow: true,
    });

    if (tab && isPdfUrl(tab.url)) {
      await loadCurrentPdf(tab.url, tab.id);
    } else {
      show("no-pdf");
    }

    await renderHistory();
  } catch (err) {
    show("no-pdf");
    console.error("[PDF Bookmark] popup init error:", err);
  }

  document
    .getElementById("toggle-bookmark-btn")
    .addEventListener("click", toggleBookmark);
  document.getElementById("clear-all-btn").addEventListener("click", clearAll);
});
