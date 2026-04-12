/**
 * Iris Platform - Service Worker
 * 
 * Handles push notifications and notification clicks for both:
 * - Admin panel (/webapp/*) — business owners/staff
 * - Public catalog (/{slug}) — end customers
 * No offline caching - not needed for MVP.
 */

const SW_VERSION = "1.1.0";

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

  const defaultIcon = "/static/img/Lab406_icono_192.png";
  const defaultBadge = "/static/img/Lab406_icono_96_badge.png";
  const title = data.title || "Iris";
  const options = {
    body: data.body || "",
    icon: data.icon || defaultIcon,
    badge: data.badge || defaultBadge,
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
// Notification Click - Route to admin panel or catalog as appropriate
// ============================================================================

self.addEventListener("notificationclick", (event) => {
  event.notification.close();

  const targetUrl = event.notification.data?.url || "/webapp/dashboard";
  const isAdmin = targetUrl.startsWith("/webapp");

  event.waitUntil(
    clients
      .matchAll({ type: "window", includeUncontrolled: true })
      .then((clientList) => {
        // Only consider top-level windows — skip iframes (e.g. chat iframe inside catalog)
        const topWindows = clientList.filter(
          (c) => c.frameType === "top-level"
        );

        for (const client of topWindows) {
          const clientIsAdmin = client.url.includes("/webapp");
          if (clientIsAdmin === isAdmin && "focus" in client) {
            client.focus();
            client.navigate(targetUrl);
            return;
          }
        }
        if (clients.openWindow) {
          return clients.openWindow(targetUrl);
        }
      })
  );
});
