/**
 * Iris Admin Panel - Service Worker
 * 
 * Minimal service worker: handles push events and notification clicks.
 * No offline caching - not needed for MVP.
 */

const SW_VERSION = "1.0.0";

// ============================================================================
// Install / Activate (minimal - no caching)
// ============================================================================

self.addEventListener("install", (event) => {
  console.log("[SW] Installed v" + SW_VERSION);
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  console.log("[SW] Activated v" + SW_VERSION);
  event.waitUntil(clients.claim());
});

// ============================================================================
// Push Event - Show native OS notification
// ============================================================================

self.addEventListener("push", (event) => {
  if (!event.data) return;

  let data;
  try {
    data = event.data.json();
  } catch (e) {
    data = {
      title: "Iris",
      body: event.data.text(),
      url: "/webapp/dashboard",
    };
  }

  const title = data.title || "Iris";
  const options = {
    body: data.body || "",
    icon: "/static/img/Lab406_Logo_Sin_Text_Fondo.png",
    badge: "/static/img/Lab406_Logo_Sin_Text_Fondo.png",
    tag: data.tag || "iris-notification",
    renotify: true,
    data: {
      url: data.url || "/webapp/dashboard",
    },
    requireInteraction: false,
  };

  event.waitUntil(self.registration.showNotification(title, options));
});

// ============================================================================
// Notification Click - Open admin panel on the related entity
// ============================================================================

self.addEventListener("notificationclick", (event) => {
  event.notification.close();

  const targetUrl = event.notification.data?.url || "/webapp/dashboard";

  event.waitUntil(
    clients
      .matchAll({ type: "window", includeUncontrolled: true })
      .then((clientList) => {
        // Focus existing tab if open
        for (const client of clientList) {
          if (client.url.includes("/webapp") && "focus" in client) {
            client.focus();
            client.navigate(targetUrl);
            return;
          }
        }
        // Open new tab
        if (clients.openWindow) {
          return clients.openWindow(targetUrl);
        }
      })
  );
});
