// content/page-detector.js
// Runs in MAIN world.
// Chrome's native PDF viewer runs in an isolated process — shadow DOM, embed,
// and iframe are all inaccessible. The only reliable signal is the URL hash:
// Chrome PDF viewer updates window.location.hash to #page=N on navigation.
// This script monitors the hash and writes the page number to
// document.documentElement.dataset.pdfBmPage for pdf-tracker.js to read.

(function detectPdfPage() {
  "use strict";

  let detectedPage = 0; // 0 = not yet detected
  let lastHash = "";

  function writePage(page) {
    if (!page || page < 1) return;
    if (page === detectedPage) return;
    detectedPage = page;
    document.documentElement.dataset.pdfBmPage = String(page);
  }

  // ── URL hash — primary and most reliable method ───────────────────────────
  // Chrome PDF viewer sets #page=N when the user navigates between pages.
  function getPageFromHash() {
    const hash = window.location.hash;
    const match = hash.match(/[#&]page=(\d+)/i);
    return match ? parseInt(match[1], 10) : null;
  }

  function checkHash() {
    const hash = window.location.hash;
    if (hash === lastHash) return;
    lastHash = hash;
    const page = getPageFromHash();
    if (page) writePage(page);
  }

  // hashchange fires when Chrome PDF viewer updates the URL on page navigation
  window.addEventListener("hashchange", checkHash);

  // ── Polling hash — catches cases where hashchange doesn't fire ────────────
  // Chrome PDF viewer sometimes sets the hash without firing hashchange.
  // Poll frequently at first, then settle to 1s interval.
  const FAST_INTERVAL = 300; // ms — for first 10 seconds
  const SLOW_INTERVAL = 1000; // ms — after that

  let pollCount = 0;
  const fastTimer = setInterval(() => {
    checkHash();
    pollCount++;
    if (pollCount >= 33) {
      // ~10 seconds of fast polling
      clearInterval(fastTimer);
      setInterval(checkHash, SLOW_INTERVAL);
    }
  }, FAST_INTERVAL);

  // ── Initial read ──────────────────────────────────────────────────────────
  // Read immediately in case the URL already has #page=N on load
  checkHash();
})();
