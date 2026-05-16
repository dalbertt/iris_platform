/**
 * CATALOG PUBLIC PAGE - JAVASCRIPT
 * Filtrado de items, panel de chat flotante e integración con chat web.
 */

(function () {
    'use strict';

    // ══════════════════════════════════════════
    // CONFIGURACIÓN
    // ══════════════════════════════════════════
    const config = {
        businessId: window.CATALOG_CONFIG?.businessId || 0,
        businessSlug: window.CATALOG_CONFIG?.businessSlug || '',
        businessName: window.CATALOG_CONFIG?.businessName || '',
        businessType: window.CATALOG_CONFIG?.businessType || 'service',
        chatEnabled: window.CATALOG_CONFIG?.chatEnabled || false,
        chatBaseUrl: window.CATALOG_CONFIG?.chatBaseUrl || '',
    };

    // ══════════════════════════════════════════
    // ESTADO
    // ══════════════════════════════════════════
    const state = {
        isChatOpen: false,
        chatLoaded: false,      // true once iframe has been injected
        pendingPreload: null,   // message to preload next time chat opens
    };

    // ══════════════════════════════════════════
    // ELEMENTOS DOM
    // ══════════════════════════════════════════
    const el = {
        filterPills: () => document.querySelectorAll('.filter-pill'),
        cards: () => document.querySelectorAll('.catalog-card'),
        catalogGrid: document.getElementById('catalogGrid'),
        emptyState: document.getElementById('emptyState'),
        fabChat: document.getElementById('fabChat'),
        fabIcon: document.getElementById('fabIcon'),
        fabBadge: document.getElementById('fabBadge'),
        fabWelcomeBubble: document.getElementById('fabWelcomeBubble'),
        chatPanel: document.getElementById('chatPanel'),
        chatPanelBody: document.querySelector('.chat-panel-body'),
        chatLoading: document.getElementById('chatLoading'),
        closeChatPanel: document.getElementById('closeChatPanel'),
        chatOverlay: document.getElementById('chatOverlay'),
        openChatFromBanner: document.getElementById('openChatFromBanner'),
    };


    // ══════════════════════════════════════════
    // FILTRADO
    // ══════════════════════════════════════════

    /**
     * Aplica filtro a las tarjetas según categoría y tipo de item.
     * @param {string} category - Nombre de categoría o "all"
     * @param {string} type     - "all", "service" o "product"
     */
    function applyFilter(category, type) {
        let visibleCount = 0;

        el.cards().forEach(card => {
            const cardType = card.dataset.type;
            const cardCategory = card.dataset.category || '';

            const typeMatch = type === 'all' || cardType === type;
            const categoryMatch = category === 'all' || cardCategory === category;

            if (typeMatch && categoryMatch) {
                card.classList.remove('hidden');
                visibleCount++;
            } else {
                card.classList.add('hidden');
            }
        });

        // Mostrar/ocultar empty state
        if (el.emptyState) {
            el.emptyState.style.display = visibleCount === 0 ? 'block' : 'none';
        }
    }

    /**
     * Activa visualmente la pill seleccionada.
     */
    function activatePill(pill) {
        el.filterPills().forEach(p => p.classList.remove('active'));
        pill.classList.add('active');
    }

    /**
     * Activa la pill "Todos" si existe; si no, deja todas sin activo.
     */
    function activateAllPill() {
        const allPill = document.querySelector('.filter-pill[data-filter="all"][data-type="all"]');
        if (allPill) allPill.classList.add('active');
        // Si no hay pill "Todos" (negocio solo servicios o solo productos),
        // no se activa ninguna pill — el estado vacío indica "ver todos".
    }

    /**
     * Inicializa los event listeners de las filter pills.
     * Hacer click en una pill ya activa la deselecciona y vuelve a "todos".
     */
    function setupFilters() {
        el.filterPills().forEach(pill => {
            pill.addEventListener('click', () => {
                const isAlreadyActive = pill.classList.contains('active');
                const isAllPill = pill.dataset.filter === 'all' && pill.dataset.type === 'all';

                // Deseleccionar → volver a "todos"
                if (isAlreadyActive && !isAllPill) {
                    el.filterPills().forEach(p => p.classList.remove('active'));
                    activateAllPill();
                    applyFilter('all', 'all');
                    return;
                }

                activatePill(pill);
                const filter = pill.dataset.filter || 'all';
                const type = pill.dataset.type || 'all';
                applyFilter(filter, type);
            });
        });
    }


    // ══════════════════════════════════════════
    // CHAT PANEL
    // ══════════════════════════════════════════

    /**
     * Construye la URL del chat con preload opcional.
     * El parámetro ?preload= será leído por chat_wrapper y pasado a chat.js.
     */
    function buildChatUrl(preloadMessage) {
        let url = config.chatBaseUrl;
        if (preloadMessage) {
            url += '?preload=' + encodeURIComponent(preloadMessage);
        }
        return url;
    }

    /**
     * Inyecta el iframe en el panel. Solo se hace una vez.
     * Si ya está cargado y hay un nuevo preload, comunica via postMessage.
     */
    function ensureChatLoaded(preloadMessage) {
        if (!el.chatPanelBody) return;

        if (!state.chatLoaded) {
            // Primera carga: inyectar iframe
            const iframe = document.createElement('iframe');
            iframe.id = 'chatIframe';
            iframe.src = buildChatUrl(preloadMessage);
            iframe.title = `Chat ${config.businessName}`;
            iframe.allow = 'microphone';

            iframe.addEventListener('load', () => {
                if (el.chatLoading) {
                    el.chatLoading.style.display = 'none';
                }
            });

            el.chatPanelBody.appendChild(iframe);
            state.chatLoaded = true;

        } else if (preloadMessage) {
            // Ya cargado: enviar mensaje via postMessage al iframe
            const iframe = document.getElementById('chatIframe');
            if (iframe && iframe.contentWindow) {
                iframe.contentWindow.postMessage(
                    { type: 'CATALOG_PRELOAD', message: preloadMessage },
                    window.location.origin
                );
            }
        }
    }

    /**
     * Abre el panel de chat (con preload de mensaje opcional).
     */
    function openChat(preloadMessage) {
        if (!config.chatEnabled) return;

        state.isChatOpen = true;
        state.pendingPreload = preloadMessage || null;

        ensureChatLoaded(preloadMessage);

        if (el.chatPanel) {
            el.chatPanel.classList.add('open');
        }
        if (el.chatOverlay) {
            el.chatOverlay.classList.add('visible');
        }
        if (el.fabChat) {
            el.fabChat.classList.add('open');
            el.fabChat.classList.remove('fab-chat--attention');
            el.fabBadge.style.display = 'none';
        }
        if (el.fabIcon) {
            el.fabIcon.className = 'fas fa-times';
        }

        // Dismiss welcome bubble
        dismissWelcomeBubble();

        // Prevenir scroll del body en mobile
        document.body.style.overflow = 'hidden';

        // Trigger push notification setup on first chat interaction
        window.dispatchEvent(new Event('catalog-chat-opened'));
    }

    /**
     * Cierra el panel de chat.
     */
    function closeChat() {
        state.isChatOpen = false;

        if (el.chatPanel) {
            el.chatPanel.classList.remove('open');
        }
        if (el.chatOverlay) {
            el.chatOverlay.classList.remove('visible');
        }
        if (el.fabChat) {
            el.fabChat.classList.remove('open');
        }
        if (el.fabIcon) {
            el.fabIcon.className = 'fas fa-comments';
        }

        document.body.style.overflow = '';
    }

    /**
     * Toggle de apertura/cierre del chat.
     */
    function toggleChat() {
        if (state.isChatOpen) {
            closeChat();
        } else {
            openChat(null);
        }
    }

    /**
     * Configura event listeners del panel de chat.
     */
    function setupChatPanel() {
        if (!config.chatEnabled) return;

        if (el.fabChat) {
            el.fabChat.addEventListener('click', toggleChat);
        }
        if (el.closeChatPanel) {
            el.closeChatPanel.addEventListener('click', closeChat);
        }
        if (el.chatOverlay) {
            el.chatOverlay.addEventListener('click', closeChat);
        }
        if (el.openChatFromBanner) {
            el.openChatFromBanner.addEventListener('click', () => openChat(null));
        }

        // Cerrar con Escape
        document.addEventListener('keydown', e => {
            if (e.key === 'Escape' && state.isChatOpen) {
                closeChat();
            }
        });
    }


    // ══════════════════════════════════════════
    // TARJETAS — CLICK PARA ABRIR CHAT
    // ══════════════════════════════════════════

    /**
     * Configura el evento click en las tarjetas y botones de acción.
     * Al hacer click → abre el chat con mensaje preloaded.
     */
    function setupCardActions() {
        if (!config.chatEnabled) return;

        // Click en botón de acción (Agendar / Pedir)
        document.querySelectorAll('.card-action-btn').forEach(btn => {
            btn.addEventListener('click', e => {
                e.stopPropagation();
                const preload = btn.dataset.preload || null;
                openChat(preload);
            });
        });

        // Click en la card completa
        el.cards().forEach(card => {
            card.addEventListener('click', () => {
                const preload = card.dataset.preload || null;
                openChat(preload);
            });
        });
    }


    // ══════════════════════════════════════════
    // WELCOME BUBBLE + FAB ATTENTION
    // ══════════════════════════════════════════

    let welcomeBubbleTimer = null;

    function dismissWelcomeBubble() {
        if (el.fabWelcomeBubble) {
            el.fabWelcomeBubble.classList.remove('visible');
        }
        // if (el.fabBadge) {
        //     el.fabBadge.style.display = 'none';
        // }
        if (welcomeBubbleTimer) {
            clearTimeout(welcomeBubbleTimer);
            welcomeBubbleTimer = null;
        }
    }

    function setupWelcomeBubble() {
        if (!config.chatEnabled || !el.fabWelcomeBubble) return;

        // Add attention pulse to FAB
        if (el.fabChat) {
            el.fabChat.classList.add('fab-chat--attention');
        }

        // Show bubble after 3s
        setTimeout(() => {
            if (state.isChatOpen) return;
            el.fabWelcomeBubble.classList.add('visible');
            if (el.fabBadge) el.fabBadge.style.display = 'flex';

            // Auto-dismiss after 8s
            welcomeBubbleTimer = setTimeout(() => {
                dismissWelcomeBubble();
                if (el.fabChat) el.fabChat.classList.remove('fab-chat--attention');
            }, 8000);
        }, 3000);

        // Remove attention pulse after ~4s regardless
        setTimeout(() => {
            if (el.fabChat) el.fabChat.classList.remove('fab-chat--attention');
        }, 4000);

        // Clicking the bubble opens chat
        el.fabWelcomeBubble.addEventListener('click', () => openChat(null));
    }


    // ══════════════════════════════════════════
    // NOTIFICATION PERMISSION MODAL
    // ══════════════════════════════════════════

    /**
     * Shows the notification permission modal.
     * Called after a booking is confirmed (BOOKING_CONFIRMED postMessage from chat iframe).
     */
    function showNotificationModal() {
        if (!('Notification' in window)) return;

        const dismissKey = `notif_dismissed_${config.businessId}`;
        const modal = document.getElementById('notification-modal');
        if (!modal) return;

        const permission = Notification.permission;

        if (permission === 'granted') {
            if (typeof window.setupCustomerPush === 'function') {
                window.setupCustomerPush();
            }
            return;
        }

        if (localStorage.getItem(dismissKey)) return;

        const overlay = document.getElementById('notifModalOverlay');

        if (permission === 'denied') {
            document.getElementById('notifStateAsk').style.display = 'none';
            document.getElementById('notifStateDenied').style.display = 'block';
            modal.style.display = 'flex';

            document.getElementById('notifBtnDismissDenied').addEventListener('click', () => {
                if (document.getElementById('notifDontAskDeniedCheck').checked) {
                    localStorage.setItem(dismissKey, '1');
                }
                modal.style.display = 'none';
            });
            if (overlay) overlay.addEventListener('click', () => { modal.style.display = 'none'; });
            return;
        }

        modal.style.display = 'flex';

        document.getElementById('notifBtnActivate').addEventListener('click', async () => {
            modal.style.display = 'none';
            const result = await Notification.requestPermission();
            if (result === 'granted' && typeof window.setupCustomerPush === 'function') {
                window.setupCustomerPush();
            }
        });

        document.getElementById('notifBtnDismiss').addEventListener('click', () => {
            if (document.getElementById('notifDontAskCheck').checked) {
                localStorage.setItem(dismissKey, '1');
            }
            modal.style.display = 'none';
        });

        if (overlay) overlay.addEventListener('click', () => { modal.style.display = 'none'; });
    }

    /**
     * Listens for BOOKING_CONFIRMED postMessage from the embedded chat iframe
     * and triggers the notification permission modal at the right moment.
     */
    function setupNotificationModal() {
        // Silently subscribe if permission already granted
        if ('Notification' in window && Notification.permission === 'granted') {
            if (typeof window.setupCustomerPush === 'function') {
                window.setupCustomerPush();
            }
        }

        // Show modal only after a booking/order is confirmed
        window.addEventListener('message', (event) => {
            if (event.origin !== window.location.origin) return;
            if (event.data?.type === 'BOOKING_CONFIRMED') {
                showNotificationModal();
            }
        });
    }


    // ══════════════════════════════════════════
    // INICIALIZACIÓN
    // ══════════════════════════════════════════

    function init() {
        console.log('[Catalog] Inicializando...', config);

        setupFilters();
        setupChatPanel();
        setupCardActions();
        setupWelcomeBubble();
        setupNotificationModal();

        // Aplicar filtro inicial (mostrar todo)
        applyFilter('all', 'all');

        console.log('[Catalog] Listo.');
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

})();
