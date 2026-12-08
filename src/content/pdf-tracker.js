// content/pdf-tracker.js
// Runs in ISOLATED world. Reads the page number written by page-detector.js
// (MAIN world) via document.documentElement.dataset.pdfBmPage.
// Saves reading position to chrome.storage.local and restores it on load.

(async function () {
  "use strict";

  function isPdfUrl(url) {
    if (!url) return false;
    try {
      const pathname = new URL(url).pathname.toLowerCase();
      return pathname.endsWith(".pdf");
    } catch (_) {
      return false;
    }
  }

  // Read page from DOM attribute written by page-detector.js (MAIN world)
  function getDetectedPage() {
    const val = parseInt(document.documentElement.dataset.pdfBmPage, 10);
    return val > 0 ? val : null;
  }

  // URL hash fallback (#page=N set by toolbar / keyboard)
  function getPageFromHash() {
    const match = window.location.hash.match(/page=(\d+)/i);
    return match ? parseInt(match[1], 10) : null;
  }

  function detectCurrentPage() {
    return getDetectedPage() || getPageFromHash() || null;
  }

  function restorePage(pageNum) {
    window.location.hash = `page=${pageNum}`;
  }

  function showToast(message) {
    const existing = document.getElementById("pdf-bm-toast");
    if (existing) existing.remove();

    const toast = document.createElement("div");
    toast.id = "pdf-bm-toast";
    toast.textContent = message;
    toast.setAttribute("role", "status");
    toast.setAttribute("aria-live", "polite");
    toast.style.cssText = [
      "position: fixed",
      "top: 16px",
      "right: 16px",
      "z-index: 2147483647",
      "background: #1a73e8",
      "color: #ffffff",
      "padding: 10px 16px",
      "border-radius: 8px",
      "font-family: system-ui, -apple-system, sans-serif",
      "font-size: 13px",
      "font-weight: 500",
      "line-height: 1.4",
      "box-shadow: 0 4px 16px rgba(0,0,0,0.3)",
      "opacity: 1",
      "transition: opacity 0.4s ease",
      "pointer-events: none",
      "max-width: 280px",
      "word-break: break-word",
    ].join("; ");

    document.body.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
    }, 2600);
    setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, 3000);
  }

  // ── Main ──────────────────────────────────────────────────────────────────
  const url = window.location.href;
  if (!isPdfUrl(url)) return;

  // Only act on PDFs the user has explicitly bookmarked
  const tracked = await isTracked(url);
  if (!tracked) return;

  const bookmark = await getBookmark(url);
  let lastSavedPage = bookmark ? bookmark.lastPage : 1;

  // Debounced save — avoids spamming storage while scrolling
  let saveTimer = null;
  function scheduleSave(page) {
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      if (page !== lastSavedPage) {
        lastSavedPage = page;
        await saveBookmark(url, page);
      }
    }, 1500);
  }

  // ── Respond to popup asking for current page ───────────────────────────
  // popup.js sends { type: 'GET_CURRENT_PAGE' } to get real page at bookmark time.
  chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
    if (msg.type === "GET_CURRENT_PAGE") {
      const page = detectCurrentPage() || lastSavedPage;
      sendResponse({ page });
      return false; // synchronous response is fine here
    }
  });

  // ── Poll DOM attribute set by page-detector.js (MAIN world) ───────────
  setInterval(() => {
    const page = detectCurrentPage();
    if (page && page > 0 && page !== lastSavedPage) {
      scheduleSave(page);
    }
  }, 1500);

  // ── hashchange (toolbar, keyboard shortcuts) ──────────────────────────
  window.addEventListener("hashchange", () => {
    const page = getPageFromHash();
    if (page && page > 0) scheduleSave(page);
  });

  // ── Restore last page ─────────────────────────────────────────────────
  if (bookmark && bookmark.lastPage > 1) {
    setTimeout(() => {
      restorePage(bookmark.lastPage);
      showToast(`📖 Resumed at page ${bookmark.lastPage}`);
    }, 1200);
  }
})();
// content/pdf-tracker.js
// Injected into PDF tabs. Restores last page and tracks reading position.
// storage.js is loaded before this script via manifest content_scripts order.
//
// How Chrome PDF viewer page detection works:
//  - URL hash (#page=N) updates only when user uses the toolbar — NOT on scroll.
//  - The built-in viewer sends window.postMessage({ type: 'pageChange', pageNumber: N })
//    whenever the visible page changes, INCLUDING during scrolling.
//  - We listen to this message as the primary source, with hash as fallback.

(async function () {
  "use strict";

  function isPdfUrl(url) {
    if (!url) return false;
    try {
      const pathname = new URL(url).pathname.toLowerCase();
      return pathname.endsWith(".pdf");
    } catch (_) {
      return false;
    }
  }

  function getPageFromHash() {
    const match = window.location.hash.match(/page=(\d+)/i);
    return match ? parseInt(match[1], 10) : null;
  }

  function restorePage(pageNum) {
    // Setting the hash tells Chrome's PDF viewer to scroll to that page.
    window.location.hash = `page=${pageNum}`;
  }

  function showToast(message) {
    const existing = document.getElementById("pdf-bm-toast");
    if (existing) existing.remove();

    const toast = document.createElement("div");
    toast.id = "pdf-bm-toast";
    toast.textContent = message;
    toast.setAttribute("role", "status");
    toast.setAttribute("aria-live", "polite");
    toast.style.cssText = [
      "position: fixed",
      "top: 16px",
      "right: 16px",
      "z-index: 2147483647",
      "background: #1a73e8",
      "color: #ffffff",
      "padding: 10px 16px",
      "border-radius: 8px",
      "font-family: system-ui, -apple-system, sans-serif",
      "font-size: 13px",
      "font-weight: 500",
      "line-height: 1.4",
      "box-shadow: 0 4px 16px rgba(0,0,0,0.3)",
      "opacity: 1",
      "transition: opacity 0.4s ease",
      "pointer-events: none",
      "max-width: 280px",
      "word-break: break-word",
    ].join("; ");

    document.body.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = "0";
    }, 2600);
    setTimeout(() => {
      if (toast.parentNode) toast.remove();
    }, 3000);
  }

  // ── Main ──────────────────────────────────────────────────────────────────
  const url = window.location.href;
  if (!isPdfUrl(url)) return;

  // Only act on PDFs the user has explicitly bookmarked
  const tracked = await isTracked(url);
  if (!tracked) return;

  const bookmark = await getBookmark(url);
  let lastSavedPage = bookmark ? bookmark.lastPage : 1;

  // Debounced save — avoids spamming storage on rapid scroll
  let saveTimer = null;
  function scheduleSave(page) {
    if (saveTimer) clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      if (page !== lastSavedPage) {
        lastSavedPage = page;
        await saveBookmark(url, page);
      }
    }, 1000);
  }

  // ── Primary: postMessage from Chrome PDF viewer ────────────────────────
  // Chrome's built-in PDF viewer fires this on EVERY page change including scroll.
  // Format: { type: 'pageChange', pageNumber: N }  (1-indexed)
  window.addEventListener("message", (event) => {
    const data = event.data;
    if (!data || typeof data !== "object") return;

    // Chrome PDF viewer pageChange event
    if (data.type === "pageChange" && typeof data.pageNumber === "number") {
      const page = data.pageNumber;
      if (page > 0) scheduleSave(page);
      return;
    }

    // Some Chrome versions use 'documentLoaded' to report initial page
    if (data.type === "documentLoaded" && typeof data.pageNumber === "number") {
      const page = data.pageNumber;
      if (page > 0 && page !== lastSavedPage) scheduleSave(page);
    }
  });

  // ── Secondary: hashchange (toolbar navigation, keyboard shortcuts) ─────
  window.addEventListener("hashchange", () => {
    const page = getPageFromHash();
    if (page && page > 0) scheduleSave(page);
  });

  // ── Fallback: periodic poll (catches edge cases / older Chrome) ────────
  setInterval(() => {
    const page = getPageFromHash();
    if (page && page > 0 && page !== lastSavedPage) scheduleSave(page);
  }, 5000);

  // ── Restore last page ─────────────────────────────────────────────────
  if (bookmark && bookmark.lastPage > 1) {
    setTimeout(() => {
      restorePage(bookmark.lastPage);
      showToast(`📖 Resumed at page ${bookmark.lastPage}`);
    }, 900);
  }
})();
