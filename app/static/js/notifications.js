/**
 * Notifications System - Frontend
 * 
 * Features:
 * - Polling for new notifications every 30 seconds
 * - Display notification bell with badge count
 * - Dropdown with recent notifications
 * - Sound alert on new notifications
 * - Browser Notification API for native notifications
 * - Click to mark as read and navigate
 */

class NotificationManager {
    constructor() {
        this.pollingInterval = 30000; // 30 seconds
        // Restore count from sessionStorage so page navigations don't trigger false alerts
        this.previousCount = parseInt(sessionStorage.getItem('iris_notif_count') || '0', 10);
        this.isFirstFetch = true; // On first fetch, sync count without alerting
        this.pollTimer = null;
        this.hasBrowserPermission = false;
        
        // Sound for notification alert
        this.notificationSound = new Audio('/static/sounds/notification.mp3');
        
        this.init();
    }
    
    async init() {
        console.log('[Notifications] Initializing notification system');
        
        // Request browser notification permission if not already granted
        await this.requestBrowserPermission();
        
        // Subscribe to Web Push if permission granted and SW available
        if (this.hasBrowserPermission) {
            await this.setupPushSubscription();
        }
        
        // Initial fetch
        await this.fetchNotifications();
        
        // Start polling
        this.startPolling();
        
        // Setup UI event listeners
        this.setupEventListeners();
    }
    
    async requestBrowserPermission() {
        if (!('Notification' in window)) {
            console.warn('[Notifications] Browser does not support notifications');
            return;
        }
        
        if (Notification.permission === 'granted') {
            this.hasBrowserPermission = true;
            console.log('[Notifications] Browser notification permission already granted');
        } else if (Notification.permission !== 'denied') {
            // Request permission in a non-intrusive way
            const permission = await Notification.requestPermission();
            this.hasBrowserPermission = (permission === 'granted');
            console.log(`[Notifications] Browser permission: ${permission}`);
        }
    }
    
    startPolling() {
        console.log('[Notifications] Starting polling');
        this.pollTimer = setInterval(() => {
            this.fetchNotifications();
        }, this.pollingInterval);
    }
    
    stopPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
    }
    
    async fetchNotifications() {
        try {
            // Fetch unread count
            const countResponse = await fetch('/api/v1/notifications/count', {
                credentials: 'include'
            });
            
            if (!countResponse.ok) {
                console.error('[Notifications] Failed to fetch count:', countResponse.status);
                return;
            }
            
            const countData = await countResponse.json();
            const currentCount = countData.unread;
            
            // Update badge
            this.updateBadge(currentCount);
            
            if (this.isFirstFetch) {
                // First fetch after a page load: just sync the baseline count, no alerts.
                // This prevents firing sound/notification every time the user navigates.
                console.log(`[Notifications] Initial sync — baseline count: ${currentCount}`);
                this.isFirstFetch = false;
            } else if (currentCount > this.previousCount) {
                // New notifications arrived since the last poll
                const newCount = currentCount - this.previousCount;
                console.log(`[Notifications] ${newCount} new notification(s)`);
                
                // Play sound
                this.playNotificationSound();
                
                // Show browser notification
                await this.showBrowserNotification(newCount);
            }
            
            this.previousCount = currentCount;
            // Persist so the next page load starts from the right baseline
            sessionStorage.setItem('iris_notif_count', currentCount);
            
        } catch (error) {
            console.error('[Notifications] Error fetching notifications:', error);
        }
    }
    
    async loadNotificationsList() {
        try {
            const response = await fetch('/api/v1/notifications?unread_only=false&limit=10', {
                credentials: 'include'
            });
            
            if (!response.ok) {
                console.error('[Notifications] Failed to load notifications list');
                return;
            }
            
            const notifications = await response.json();
            this.renderNotificationsList(notifications);
            
        } catch (error) {
            console.error('[Notifications] Error loading notifications list:', error);
        }
    }
    
    renderNotificationsList(notifications) {
        const dropdown = document.getElementById('notifications-dropdown');
        if (!dropdown) return;

        
        if (notifications.length === 0) {
            dropdown.innerHTML = '<div class="notification-empty">No hay notificaciones</div>';
            return;
        }

        const notificationList = dropdown.querySelector('.notifications-list');
        
        notificationList.innerHTML = notifications.map(notif => {
            const readClass = notif.is_read ? 'read' : 'unread';
            const icon = this.getNotificationIcon(notif.type);
            const url = this.getNotificationUrl(notif);
            
            return `
                <div class="notification-item ${readClass}" data-id="${notif.id}" data-url="${url}">
                    <div class="notification-icon">${icon}</div>
                    <div class="notification-content">
                        <div class="notification-title">${this.escapeHtml(notif.title)}</div>
                        <div class="notification-message">${this.escapeHtml(notif.message)}</div>
                        <div class="notification-time">${this.formatTime(notif.created_at)}</div>
                    </div>
                </div>
            `;
        }).join('');
    }
    
    updateBadge(count) {
        const badge = document.getElementById('notification-badge');
        if (!badge) return;
        
        if (count > 0) {
            badge.textContent = count > 99 ? '99+' : count;
            badge.style.display = 'flex';
        } else {
            badge.style.display = 'none';
        }
    }
    
    playNotificationSound() {
        // Play sound (with fallback if file doesn't exist)
        this.notificationSound.play().catch(err => {
            console.warn('[Notifications] Could not play sound:', err);
        });
    }
    
    async showBrowserNotification(count) {
        if (!this.hasBrowserPermission) return;
        
        const title = count === 1 ? 'Nueva notificación' : `${count} notificaciones nuevas`;
        const body = 'Tienes nuevas actualizaciones en tu negocio';
        
        try {
            const notification = new Notification(title, {
                body: body,
                icon: window.IRIS_BUSINESS_LOGO || '/static/images/favicon.ico',
                tag: 'iris-notification',
                requireInteraction: false
            });
            
            notification.onclick = () => {
                window.focus();
                notification.close();
                // Open notifications dropdown
                const bell = document.getElementById('notification-bell');
                if (bell) bell.click();
            };
        } catch (error) {
            console.error('[Notifications] Error showing browser notification:', error);
        }
    }
    
    setupEventListeners() {
        // Toggle dropdown on bell click
        const bell = document.getElementById('notification-bell');
        if (bell) {
            bell.addEventListener('click', async (e) => {
                e.preventDefault();
                e.stopPropagation();
                
                const dropdown = document.getElementById('notifications-dropdown');
                const dropdownOverlay = document.querySelector('.notifications-dropdown-overlay');
                const isVisible = dropdown.classList.contains('show');
                
                if (!isVisible) {
                    // Load notifications when opening
                    await this.loadNotificationsList();
                    dropdownOverlay.classList.add('show');
                    dropdown.classList.add('show');
                } else {
                    dropdown.classList.remove('show');
                    dropdownOverlay.classList.remove('show');
                }
            });
        }
        
        // Close dropdown when clicking outside
        document.addEventListener('click', (e) => {
            const dropdown = document.getElementById('notifications-dropdown');
            const bell = document.getElementById('notification-bell');
            
            if (dropdown && !dropdown.contains(e.target) && !bell.contains(e.target) || e.target.closest('.notifications-close-btn')) {
                dropdown.classList.remove('show');
                const dropdownOverlay = document.querySelector('.notifications-dropdown-overlay');
                if (dropdownOverlay) {
                    dropdownOverlay.classList.remove('show');
                }
            }
        });
        
        // Handle notification click (using event delegation)
        const dropdown = document.getElementById('notifications-dropdown');
        if (dropdown) {
            dropdown.addEventListener('click', async (e) => {
                const item = e.target.closest('.notification-item');
                if (!item) return;
                
                const notificationId = parseInt(item.dataset.id);
                const url = item.dataset.url;
                
                // Mark as read
                await this.markAsRead(notificationId);
                
                // Navigate to the reference
                if (url) {
                    window.location.href = url;
                }
            });
        }
        
        // Mark all as read button
        const markAllBtn = document.getElementById('mark-all-read-btn');
        if (markAllBtn) {
            markAllBtn.addEventListener('click', async (e) => {
                e.preventDefault();
                await this.markAllAsRead();
            });
        }
    }
    
    async markAsRead(notificationId) {
        try {
            const response = await fetch(`/api/v1/notifications/${notificationId}/read`, {
                method: 'POST',
                credentials: 'include'
            });
            
            if (response.ok) {
                // Update badge count
                this.previousCount = Math.max(0, this.previousCount - 1);
                this.updateBadge(this.previousCount);
                sessionStorage.setItem('iris_notif_count', this.previousCount);
            }
        } catch (error) {
            console.error('[Notifications] Error marking as read:', error);
        }
    }
    
    async markAllAsRead() {
        try {
            const response = await fetch('/api/v1/notifications/read-all', {
                method: 'POST',
                credentials: 'include'
            });
            
            if (response.ok) {
                this.previousCount = 0;
                sessionStorage.setItem('iris_notif_count', 0);
                this.updateBadge(0);
                await this.loadNotificationsList();
            }
        } catch (error) {
            console.error('[Notifications] Error marking all as read:', error);
        }
    }
    
    getNotificationIcon(type) {
        const icons = {
            'new_appointment': '📅',
            'new_order': '🛒',
            'cancelled_appointment': '❌',
            'rescheduled_appointment': '🔄'
        };
        return icons[type] || '🔔';
    }
    
    getNotificationUrl(notification) {
        if (!notification.reference_id || !notification.reference_type) {
            return '#';
        }
        
        const businessId = notification.business_id;
        
        if (notification.reference_type === 'appointment') {
            return `/webapp/appointments/dashboard/${businessId}?appointment=${notification.reference_id}`;
        } else if (notification.reference_type === 'order') {
            return `/webapp/orders/${businessId}?order=${notification.reference_id}`;
        }
        
        return '#';
    }
    
    formatTime(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diffMs = now - date;
        const diffMins = Math.floor(diffMs / 60000);
        
        if (diffMins < 1) return 'Ahora';
        if (diffMins < 60) return `Hace ${diffMins} min`;
        
        const diffHours = Math.floor(diffMins / 60);
        if (diffHours < 24) return `Hace ${diffHours}h`;
        
        const diffDays = Math.floor(diffHours / 24);
        if (diffDays === 1) return 'Ayer';
        if (diffDays < 7) return `Hace ${diffDays} días`;
        
        return date.toLocaleDateString('es-ES', { month: 'short', day: 'numeric' });
    }
    
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    // ========================================================================
    // Web Push (PWA) subscription
    // ========================================================================

    async setupPushSubscription() {
        if (!('serviceWorker' in navigator) || !('PushManager' in window)) {
            console.log('[Push] Web Push not supported in this browser');
            return;
        }

        try {
            const registration = await navigator.serviceWorker.ready;

            // Check if already subscribed
            const existing = await registration.pushManager.getSubscription();
            if (existing) {
                console.log('[Push] Already subscribed to Web Push');
                return;
            }

            // Fetch VAPID public key from backend
            const keyResponse = await fetch('/api/v1/notifications/push/vapid-public-key', {
                credentials: 'include'
            });
            if (!keyResponse.ok) {
                console.log('[Push] VAPID public key not available — Web Push skipped');
                return;
            }
            const { publicKey } = await keyResponse.json();

            // Subscribe
            const subscription = await registration.pushManager.subscribe({
                userVisibleOnly: true,
                applicationServerKey: this._urlBase64ToUint8Array(publicKey)
            });

            // Save subscription to backend
            await fetch('/api/v1/notifications/push/subscribe', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                credentials: 'include',
                body: JSON.stringify({ subscription: subscription.toJSON() })
            });

            console.log('[Push] Web Push subscription saved');
        } catch (err) {
            console.warn('[Push] Error setting up Web Push:', err);
        }
    }

    /** Convert URL-safe base64 VAPID public key to Uint8Array for pushManager.subscribe() */
    _urlBase64ToUint8Array(base64String) {
        const padding = '='.repeat((4 - (base64String.length % 4)) % 4);
        const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/');
        const rawData = atob(base64);
        return Uint8Array.from([...rawData].map(c => c.charCodeAt(0)));
    }
}

// Initialize when DOM is ready
// IRIS_AUTHENTICATED is injected by base.html when user is logged in
document.addEventListener('DOMContentLoaded', () => {
    console.log('[Notifications] DOM loaded, initializing notification manager');
    if (window.IRIS_AUTHENTICATED) {
        window.notificationManager = new NotificationManager();
    }
});
