// background.js — Minimal MV3 service worker
// Storage is accessed directly by content scripts and popup via utils/storage.js.

chrome.runtime.onInstalled.addListener(() => {
  console.log("[PDF Bookmark] Extension installed.");
});
