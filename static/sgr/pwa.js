if ('serviceWorker' in navigator && window.isSecureContext) {
  navigator.serviceWorker.register('/service-worker.js').catch(() => {
    // Installation is optional; normal online navigation stays available.
  });
}
