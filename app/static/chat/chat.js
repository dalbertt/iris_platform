/**
 * CHAT WEBAPP - JAVASCRIPT CLIENT
 * Gestión completa de la interfaz de chat
 * Mobile-first, optimizado para rendimiento
 */

(function() {
    'use strict';

    // ==================== CONFIGURACIÓN ====================
    const config = {
        businessId: window.CHAT_CONFIG?.businessId || 1,
        businessSlug: window.CHAT_CONFIG?.businessSlug || '',
        businessName: window.CHAT_CONFIG?.businessName || 'Negocio',
        apiBaseUrl: window.CHAT_CONFIG?.apiBaseUrl || '/api/v1/chat',
        preloadMessage: window.CHAT_CONFIG?.preloadMessage || '',
        maxRetries: 3,
        retryDelay: 1000,
        typingDelay: 800,
    };

    // ==================== ELEMENTOS DOM ====================
    const elements = {
        messagesArea: document.getElementById('messagesArea'),
        messageForm: document.getElementById('messageForm'),
        messageInput: document.getElementById('messageInput'),
        sendBtn: document.getElementById('sendBtn'),
        typingIndicator: document.getElementById('typingIndicator'),
        infoBtn: document.getElementById('infoBtn'),
        infoModal: document.getElementById('infoModal'),
        closeModal: document.getElementById('closeModal'),
        chatContainer: document.getElementById('chatContainer'),
        welcomeTime: document.getElementById('welcomeTime'),
    };

    // ==================== ESTADO DE LA APLICACIÓN ====================
    let state = {
        sessionId: null,
        isLoading: false,
        messageHistory: [],
        retryCount: 0,
        suppressSound: false,
        manualMode: false,
        lastMessageIndex: 0,  // tracks total messages seen for polling
        manualPollTimer: null,
        manualPollTimeout: null,  // stop polling after 5 min of inactivity
    };

    // ==================== SOUND MANAGER ====================
    // Genera sonidos sintéticos estilo mensajería usando Web Audio API.
    // No requiere archivos externos. Falla silenciosamente si no hay soporte.
    const SoundManager = (function () {
        let _ctx = null;

        function getCtx() {
            if (!_ctx) {
                _ctx = new (window.AudioContext || window.webkitAudioContext)();
            }
            if (_ctx.state === 'suspended') _ctx.resume();
            return _ctx;
        }

        function note(freq, startTime, duration, volume, freqEnd) {
            const c = getCtx();
            const osc = c.createOscillator();
            const gain = c.createGain();
            osc.connect(gain);
            gain.connect(c.destination);
            osc.type = 'sine';
            osc.frequency.setValueAtTime(freq, startTime);
            if (freqEnd) {
                osc.frequency.exponentialRampToValueAtTime(freqEnd, startTime + duration * 0.65);
            }
            gain.gain.setValueAtTime(volume, startTime);
            gain.gain.exponentialRampToValueAtTime(0.001, startTime + duration);
            osc.start(startTime);
            osc.stop(startTime + duration);
        }

        return {
            playSend() {
                if (!window.AudioContext && !window.webkitAudioContext) return;
                if (state.suppressSound) return;
                try {
                    const c = getCtx();
                    const t = c.currentTime;
                    // Espejo descendente del receive: 750→420 Hz
                    // note(750, t, 0.10, 0.20, 420);
                    note(420, t, 0.10, 0.20, 750);
                } catch (_) {}
            },
            playReceive() {
                if (!window.AudioContext && !window.webkitAudioContext) return;
                if (state.suppressSound) return;
                try {
                    const c = getCtx();
                    const t = c.currentTime;
                    // Barrido ascendente suave — espejo del send pero hacia arriba
                    note(420, t, 0.10, 0.20, 750);
                } catch (_) {}
            },
        };
    })();

    // ==================== GESTIÓN DE SESIÓN ====================
    
    /**
     * Genera un ID de sesión único
     */
    function generateSessionId() {
        const timestamp = Date.now();
        const random = Math.random().toString(36).substring(2, 15);
        return `sess_${timestamp}_${random}`;
    }

    /**
     * Obtiene o crea una sesión
     */
    function initializeSession() {
        const storageKey = `chat_session_${config.businessId}`;
        let session = localStorage.getItem(storageKey);
        
        if (!session) {
            session = generateSessionId();
            localStorage.setItem(storageKey, session);
            console.log('[Chat] Nueva sesión creada:', session);
        } else {
            console.log('[Chat] Sesión recuperada:', session);
        }
        
        state.sessionId = session;
        return session;
    }

    // ==================== UTILIDADES ====================
    
    /**
     * Formatea timestamp a hora local
     * El backend ya envía timestamps en zona horaria de Cuba
     */
    function formatTime(date = new Date()) {
        const hours = date.getHours().toString().padStart(2, '0');
        const minutes = date.getMinutes().toString().padStart(2, '0');
        return `${hours}:${minutes}`;
    }

    /**
     * Escapa HTML para prevenir XSS
     */
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Convierte saltos de línea a <br>
     */
    function nl2br(text) {
        return text.replace(/\n/g, '<br>');
    }

    /**
     * Scroll suave al último mensaje
     */
    function scrollToBottom(smooth = true) {
        if (elements.chatContainer) {
            const scrollOptions = {
                top: elements.chatContainer.scrollHeight,
                behavior: smooth ? 'smooth' : 'auto'
            };
            elements.chatContainer.scrollTo(scrollOptions);
        }
    }

    /**
     * Auto-resize del textarea
     */
    function autoResizeTextarea() {
        if (!elements.messageInput) return;
        
        elements.messageInput.style.height = 'auto';
        const newHeight = Math.min(elements.messageInput.scrollHeight, 100);
        elements.messageInput.style.height = newHeight + 'px';
    }

    // ==================== INTERFAZ DE USUARIO ====================
    
    /**
     * Agrega una burbuja con valor copiable (número de cuenta, etc.)
     */
    function addCopyableMessageToUI(text, copyableValue, timestamp = new Date()) {
        if (!elements.messagesArea) return;

        const messageWrapper = document.createElement('div');
        messageWrapper.className = 'message-wrapper bot-message';

        const messageBubble = document.createElement('div');
        messageBubble.className = 'message-bubble';

        const messageContent = document.createElement('div');
        messageContent.className = 'message-content';

        const messageParagraph = document.createElement('p');
        messageParagraph.innerHTML = nl2br(escapeHtml(text));
        messageContent.appendChild(messageParagraph);

        // Contenedor del valor copiable
        const copyableContainer = document.createElement('div');
        copyableContainer.className = 'copyable-value-container';

        const valueSpan = document.createElement('span');
        valueSpan.className = 'copyable-value';
        valueSpan.textContent = copyableValue;

        const copyBtn = document.createElement('button');
        copyBtn.className = 'copy-btn';
        copyBtn.title = 'Copiar';
        copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i>';
        copyBtn.addEventListener('click', () => {
            navigator.clipboard.writeText(copyableValue).then(() => {
                copyBtn.innerHTML = '<i class="fa-solid fa-check"></i>';
                copyBtn.classList.add('copied');
                setTimeout(() => {
                    copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i>';
                    copyBtn.classList.remove('copied');
                }, 2000);
            }).catch(() => {
                // Fallback para entornos sin clipboard API
                const textArea = document.createElement('textarea');
                textArea.value = copyableValue;
                textArea.style.position = 'fixed';
                textArea.style.opacity = '0';
                document.body.appendChild(textArea);
                textArea.select();
                document.execCommand('copy');
                document.body.removeChild(textArea);
                copyBtn.innerHTML = '<i class="fa-solid fa-check"></i>';
                setTimeout(() => { copyBtn.innerHTML = '<i class="fa-regular fa-copy"></i>'; }, 2000);
            });
        });

        copyableContainer.appendChild(valueSpan);
        copyableContainer.appendChild(copyBtn);
        messageContent.appendChild(copyableContainer);

        const messageTime = document.createElement('div');
        messageTime.className = 'message-time';
        const timeSpan = document.createElement('span');
        timeSpan.textContent = formatTime(timestamp);
        messageTime.appendChild(timeSpan);

        messageBubble.appendChild(messageContent);
        messageBubble.appendChild(messageTime);
        messageWrapper.appendChild(messageBubble);
        elements.messagesArea.appendChild(messageWrapper);

        setTimeout(() => scrollToBottom(true), 100);
        SoundManager.playReceive();

        // Notify catalog parent that a booking was just confirmed
        if (window.parent !== window) {
            window.parent.postMessage({ type: 'BOOKING_CONFIRMED' }, window.location.origin);
        }

        state.messageHistory.push({
            content: `${text}\n${copyableValue}`,
            isBot: true,
            timestamp: timestamp.toISOString()
        });
    }

    /**
     * Agrega mensajes del bot progresivamente si están separados por ---MSG-BREAK---
     * o si la respuesta contiene una lista estructurada de mensajes tipados.
     */
    function addBotMessagesProgressively(content, timestamp = new Date(), structuredMessages = null) {
        // Si hay mensajes estructurados (lista de dicts con type, content, copyable_value)
        if (structuredMessages && structuredMessages.length > 0) {
            let cumulativeDelay = 0;
            structuredMessages.forEach((msg, index) => {
                const delay = index === 0 ? 0 : Math.round((msg.delay_seconds || 0.9) * 1000);
                cumulativeDelay += delay;
                setTimeout(() => {
                    if (msg.type === 'copyable') {
                        addCopyableMessageToUI(msg.content || '', msg.copyable_value || '', timestamp);
                    } else {
                        addMessageToUI(msg.content || '', true, timestamp);
                    }
                    if (index === structuredMessages.length - 1) {
                        hideTypingIndicator();
                    }
                }, cumulativeDelay);
            });
            return;
        }

        // Fallback: dividir por separador de texto plano
        const separator = '\n\n---MSG-BREAK---\n\n';
        
        if (!content.includes(separator)) {
            // Mensaje único, renderizar inmediatamente
            addMessageToUI(content, true, timestamp);
            hideTypingIndicator();
            return;
        }
        
        // Dividir mensajes
        const messageParts = content.split(separator).map(part => part.trim()).filter(part => part);
        
        console.log(`[Chat] Detectados ${messageParts.length} mensajes separados, renderizando progresivamente`);
        
        // Renderizar cada parte con delay
        messageParts.forEach((part, index) => {
            setTimeout(() => {
                addMessageToUI(part, true, timestamp);
                
                // Ocultar typing indicator después del último mensaje
                if (index === messageParts.length - 1) {
                    hideTypingIndicator();
                }
            }, index * 900); // 900ms entre cada burbuja
        });
    }
    
    /**
     * Agrega un mensaje a la UI
     */
    function addMessageToUI(content, isBot = false, timestamp = new Date()) {
        if (!elements.messagesArea) return;

        const messageWrapper = document.createElement('div');
        messageWrapper.className = `message-wrapper ${isBot ? 'bot-message' : 'user-message'}`;
        
        const messageBubble = document.createElement('div');
        messageBubble.className = 'message-bubble';
        
        const messageContent = document.createElement('div');
        messageContent.className = 'message-content';
        
        const messageParagraph = document.createElement('p');
        // Escapar HTML pero permitir saltos de línea
        messageParagraph.innerHTML = nl2br(escapeHtml(content));
        messageContent.appendChild(messageParagraph);
        
        const messageTime = document.createElement('div');
        messageTime.className = 'message-time';
        
        const timeSpan = document.createElement('span');
        timeSpan.textContent = formatTime(timestamp);
        messageTime.appendChild(timeSpan);
        
        messageBubble.appendChild(messageContent);
        messageBubble.appendChild(messageTime);
        messageWrapper.appendChild(messageBubble);
        
        elements.messagesArea.appendChild(messageWrapper);
        
        // Scroll después de agregar el mensaje
        setTimeout(() => scrollToBottom(true), 100);

        // Sonido de recepción para mensajes del bot
        if (isBot) SoundManager.playReceive();
        
        // Guardar en historial
        state.messageHistory.push({
            content,
            isBot,
            timestamp: timestamp.toISOString()
        });
    }

    /**
     * Muestra indicador de escritura
     */
    function showTypingIndicator() {
        if (elements.typingIndicator) {
            elements.typingIndicator.style.display = 'flex';
        }
    }

    /**
     * Oculta indicador de escritura
     */
    function hideTypingIndicator() {
        if (elements.typingIndicator) {
            elements.typingIndicator.style.display = 'none';
        }
    }

    /**
     * Actualiza el texto del indicador de escritura durante el streaming SSE
     */
    function updateTypingStatus(text) {
        const typingText = elements.typingIndicator?.querySelector('.typing-text');
        if (typingText) typingText.textContent = text;
    }

    /**
     * Muestra mensaje de error
     */
    function showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'error-message';
        errorDiv.textContent = message;
        
        if (elements.messagesArea) {
            elements.messagesArea.appendChild(errorDiv);
            scrollToBottom(true);
        }
        
        // Remover después de 5 segundos
        setTimeout(() => {
            if (errorDiv.parentNode) {
                errorDiv.remove();
            }
        }, 5000);
    }

    /**
     * Habilita/deshabilita el botón de envío
     */
    function updateSendButton() {
        if (!elements.sendBtn || !elements.messageInput) return;
        
        const hasText = elements.messageInput.value.trim().length > 0;
        elements.sendBtn.disabled = !hasText || state.isLoading;
    }

    // ==================== MANUAL MODE (HUMAN TAKEOVER) ====================

    /**
     * Shows/hides the "connected with agent" indicator in the chat header.
     */
    function setManualModeUI(active) {
        state.manualMode = active;
        const header = document.querySelector('.chat-header');
        if (!header) return;

        let indicator = document.getElementById('agentModeIndicator');
        if (active) {
            if (!indicator) {
                indicator = document.createElement('div');
                indicator.id = 'agentModeIndicator';
                indicator.style.cssText = [
                    'display:inline-flex', 'align-items:center', 'gap:0.3rem',
                    'font-size:0.72rem', 'color:#a78bfa', 'font-weight:600',
                    'padding:0.15rem 0.5rem', 'border-radius:999px',
                    'background:#7c3aed22', 'border:1px solid #7c3aed',
                    'margin-left:0.5rem',
                ].join(';');
                indicator.innerHTML = '&#9679; Agente en línea';
                header.appendChild(indicator);
            }
        } else {
            if (indicator) indicator.remove();
        }
    }

    /**
     * Polls /api/v1/chat/poll for new agent messages while in manual mode.
     * Stops after POLL_TIMEOUT_MS of no new messages (or when mode reverts).
     */
    const POLL_INTERVAL_MS = 4000;
    const POLL_TIMEOUT_MS  = 5 * 60 * 1000; // 5 minutes

    function startManualModePoll(totalAtStart) {
        stopManualModePoll();
        state.lastMessageIndex = totalAtStart;

        // Safety timeout: stop polling after 5 minutes of inactivity
        state.manualPollTimeout = setTimeout(stopManualModePoll, POLL_TIMEOUT_MS);

        state.manualPollTimer = setInterval(async () => {
            try {
                const url = `${config.apiBaseUrl}/poll?session_id=${encodeURIComponent(state.sessionId)}&business_id=${config.businessId}&since=${state.lastMessageIndex}`;
                const resp = await fetch(url);
                if (!resp.ok) return;
                const data = await resp.json();

                // If mode was deactivated by admin, stop polling
                if (!data.manual_mode) {
                    stopManualModePoll();
                    setManualModeUI(false);
                    return;
                }

                // Render any new assistant messages
                if (data.messages && data.messages.length > 0) {
                    data.messages.forEach(msg => {
                        addMessageToUI(msg.content, true, new Date(msg.timestamp));
                    });
                    // Reset inactivity timeout on new messages
                    clearTimeout(state.manualPollTimeout);
                    state.manualPollTimeout = setTimeout(stopManualModePoll, POLL_TIMEOUT_MS);
                }

                state.lastMessageIndex = data.total;
            } catch (err) {
                console.warn('[Chat] Error en polling modo manual:', err.message);
            }
        }, POLL_INTERVAL_MS);

        console.log('[Chat] Polling modo manual iniciado (índice:', totalAtStart, ')');
    }

    function stopManualModePoll() {
        if (state.manualPollTimer) {
            clearInterval(state.manualPollTimer);
            state.manualPollTimer = null;
        }
        if (state.manualPollTimeout) {
            clearTimeout(state.manualPollTimeout);
            state.manualPollTimeout = null;
        }
        console.log('[Chat] Polling modo manual detenido');
    }

    // ==================== API CALLS ====================
    
    /**
     * Envía mensaje al backend
     */
    async function sendMessage(message) {
        const payload = {
            business_id: config.businessId,
            session_id: state.sessionId,
            message: message.trim()
        };

        try {
            const response = await fetch(`${config.apiBaseUrl}/send`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                // Intentar parsear error del servidor
                let errorMessage = 'Error al enviar el mensaje';
                try {
                    const errorData = await response.json();
                    errorMessage = errorData.detail || errorMessage;
                } catch (e) {
                    // Si no se puede parsear, usar mensaje genérico
                }
                
                if (response.status === 429) {
                    errorMessage = 'Demasiados mensajes. Por favor espera un momento.';
                } else if (response.status === 404) {
                    errorMessage = 'Negocio no encontrado.';
                } else if (response.status === 403) {
                    errorMessage = 'El chat no está disponible en este momento.';
                }
                
                throw new Error(errorMessage);
            }

            const data = await response.json();
            return data;
            
        } catch (error) {
            console.error('[Chat] Error en sendMessage:', error);
            throw error;
        }
    }

    /**
     * Envía mensaje al backend y procesa la respuesta vía SSE (streaming).
     * Emite eventos de estado durante la ejecución de tools para feedback en tiempo real.
     */
    async function sendMessageStreaming(message) {
        const response = await fetch(`${config.apiBaseUrl}/stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                business_id: config.businessId,
                session_id: state.sessionId,
                message: message.trim()
            })
        });

        if (!response.ok) {
            let errorMessage = 'Error al enviar el mensaje';
            try {
                const errorData = await response.json();
                errorMessage = errorData.detail || errorMessage;
            } catch (e) {}

            if (response.status === 429) errorMessage = 'Demasiados mensajes. Por favor espera un momento.';
            else if (response.status === 404) errorMessage = 'Negocio no encontrado.';
            else if (response.status === 403) errorMessage = 'El chat no está disponible en este momento.';

            throw new Error(errorMessage);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let firstMessageReceived = false;

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const events = buffer.split('\n\n');
            buffer = events.pop(); // último fragmento puede estar incompleto

            for (const rawEvent of events) {
                if (!rawEvent.trim()) continue;

                const eventMatch = rawEvent.match(/^event: (.+)$/m);
                const dataMatch = rawEvent.match(/^data: (.+)$/m);
                if (!dataMatch) continue;

                const eventType = eventMatch?.[1] || 'message';
                let payload;
                try {
                    payload = JSON.parse(dataMatch[1]);
                } catch (e) {
                    console.error('[Chat] Error parseando evento SSE:', dataMatch[1]);
                    continue;
                }

                if (eventType === 'status') {
                    updateTypingStatus(payload.text);
                } else if (eventType === 'message') {
                    if (!firstMessageReceived) {
                        hideTypingIndicator();
                        firstMessageReceived = true;
                    }
                    if (payload.type === 'copyable') {
                        addCopyableMessageToUI(payload.content, payload.copyable_value);
                    } else {
                        addMessageToUI(payload.content, true);
                    }
                } else if (eventType === 'done') {
                    if (!firstMessageReceived) hideTypingIndicator();
                    updateTypingStatus('Escribiendo...');
                    // Manual mode: bot was paused, start polling for agent replies
                    if (payload.manual_mode) {
                        setManualModeUI(true);
                        const totalNow = state.messageHistory.length;
                        startManualModePoll(totalNow);
                    }
                } else if (eventType === 'error') {
                    hideTypingIndicator();
                    throw new Error(payload.detail || 'Error al procesar tu mensaje.');
                }
            }
        }

        // Garantizar que el indicador quede oculto y el texto reseteado
        if (!firstMessageReceived) hideTypingIndicator();
        updateTypingStatus('Escribiendo...');
    }

    // ==================== MANEJADORES DE EVENTOS ====================
    
    /**
     * Maneja el envío del formulario
     */
    async function handleSubmit(event) {
        event.preventDefault();
        
        if (state.isLoading || !elements.messageInput) return;
        
        const message = elements.messageInput.value.trim();
        if (!message) return;

        // Estado de carga
        state.isLoading = true;
        updateSendButton();

        // Agregar mensaje del usuario a la UI
        addMessageToUI(message, false);
        SoundManager.playSend();
        
        // Limpiar input
        elements.messageInput.value = '';
        autoResizeTextarea();
        
        // Mostrar indicador de escritura
        showTypingIndicator();

        try {
            await sendMessageStreaming(message);
        } catch (error) {
            console.error('[Chat] Error al procesar mensaje:', error);
            showError(error.message || 'Error al enviar el mensaje. Intenta de nuevo.');
            hideTypingIndicator();
        } finally {
            state.isLoading = false;
            updateSendButton();
        }
    }

    /**
     * Maneja cambios en el input
     */
    function handleInputChange() {
        autoResizeTextarea();
        updateSendButton();
    }

    /**
     * Maneja el Enter en el input (enviar mensaje)
     */
    function handleKeyDown(event) {
        // Enter sin Shift = enviar
        if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault();
            if (!state.isLoading && elements.messageInput.value.trim()) {
                handleSubmit(event);
            }
        }
    }

    /**
     * Maneja apertura del modal
     */
    function handleOpenModal() {
        if (elements.infoModal) {
            elements.infoModal.style.display = 'flex';
        }
    }

    /**
     * Maneja cierre del modal
     */
    function handleCloseModal() {
        if (elements.infoModal) {
            elements.infoModal.style.display = 'none';
        }
    }

    /**
     * Cierra modal al hacer click en el backdrop
     */
    function handleModalBackdropClick(event) {
        if (event.target === elements.infoModal) {
            handleCloseModal();
        }
    }

    // ==================== INICIALIZACIÓN ====================
    
    /**
     * Configura todos los event listeners
     */
    function setupEventListeners() {
        // Formulario de mensaje
        if (elements.messageForm) {
            elements.messageForm.addEventListener('submit', handleSubmit);
        }

        // Input de mensaje
        if (elements.messageInput) {
            elements.messageInput.addEventListener('input', handleInputChange);
            elements.messageInput.addEventListener('keydown', handleKeyDown);
        }

        // Botones del modal
        if (elements.infoBtn) {
            elements.infoBtn.addEventListener('click', handleOpenModal);
        }
        
        if (elements.closeModal) {
            elements.closeModal.addEventListener('click', handleCloseModal);
        }
        
        if (elements.infoModal) {
            elements.infoModal.addEventListener('click', handleModalBackdropClick);
        }

        // Prevenir zoom en iOS al hacer foco en el input
        if (elements.messageInput && /iPhone|iPad|iPod/.test(navigator.userAgent)) {
            elements.messageInput.addEventListener('focus', function() {
                this.style.fontSize = '16px';
            });
        }
    }

    /**
     * Inicializa el timestamp del mensaje de bienvenida
     */
    function initializeWelcomeMessage() {
        if (elements.welcomeTime) {
            elements.welcomeTime.textContent = formatTime();
        }
    }

    /**
     * Carga historial previo (si existe)
     */
    async function loadChatHistory() {
        try {
            const response = await fetch(
                `${config.apiBaseUrl}/history/${state.sessionId}?business_id=${config.businessId}`
            );
            
            if (response.ok) {
                const data = await response.json();
                
                // Si hay mensajes previos (más allá del mensaje de bienvenida)
                if (data.messages && data.messages.length > 1) {
                    console.log('[Chat] Cargando historial previo:', data.messages.length, 'mensajes cargados');
                    
                    // Limpiar área de mensajes (excepto bienvenida)
                    const welcomeMsg = elements.messagesArea?.firstElementChild;
                    if (elements.messagesArea) {
                        elements.messagesArea.innerHTML = '';
                    }
                    
                    // Restaurar mensajes del historial (sin sonidos)
                    state.suppressSound = true;
                    const separator = '\n\n---MSG-BREAK---\n\n';
                    const copyablePattern = /^([\s\S]*)\[COPY:([^\]]+)\]$/;
                    data.messages.forEach(msg => {
                        const isBot = msg.role === 'assistant';
                        if (isBot && msg.content.includes(separator)) {
                            // Si el mensaje del bot tiene múltiples partes, renderizar cada una
                            const messageParts = msg.content.split(separator).map(part => part.trim()).filter(part => part);
                            messageParts.forEach(part => {
                                const copyMatch = part.match(copyablePattern);
                                if (copyMatch) {
                                    addCopyableMessageToUI(copyMatch[1].trim(), copyMatch[2], new Date(msg.timestamp));
                                } else {
                                    addMessageToUI(part, isBot, new Date(msg.timestamp));
                                }
                            });
                        } else {
                            const copyMatch = msg.content.match(copyablePattern);
                            if (isBot && copyMatch) {
                                addCopyableMessageToUI(copyMatch[1].trim(), copyMatch[2], new Date(msg.timestamp));
                            } else {
                                addMessageToUI(msg.content, isBot, new Date(msg.timestamp));
                            }
                        }
                    });
                    state.suppressSound = false;
                }
            }
        } catch (error) {
            console.log('[Chat] No se pudo cargar historial previo:', error.message);
            // No mostrar error al usuario, continuar normalmente
        }

        // Check if this chat is currently in manual mode and start polling if so
        try {
            const pollResp = await fetch(
                `${config.apiBaseUrl}/poll?session_id=${encodeURIComponent(state.sessionId)}&business_id=${config.businessId}&since=0`
            );
            if (pollResp.ok) {
                const pollData = await pollResp.json();
                if (pollData.manual_mode) {
                    setManualModeUI(true);
                    startManualModePoll(pollData.total);
                }
            }
        } catch (_) {
            // Silent — polling is best-effort
        }
    }

    /**
     * Función principal de inicialización
     */
    async function init() {
        console.log('[Chat] Inicializando aplicación...');
        
        // Inicializar sesión
        initializeSession();
        
        // Configurar event listeners
        setupEventListeners();
        
        // Inicializar UI
        initializeWelcomeMessage();
        updateSendButton();
        
        // Cargar historial previo (si existe)
        await loadChatHistory();
        
        // Scroll inicial al último mensaje
        scrollToBottom(false);

        // Si se recibió un mensaje preloaded desde el catálogo, rellenar el input
        if (config.preloadMessage && elements.messageInput) {
            elements.messageInput.value = config.preloadMessage;
            autoResizeTextarea();
            updateSendButton();
            elements.messageInput.focus();
            console.log('[Chat] Mensaje preloaded desde catálogo:', config.preloadMessage);
        } else if (elements.messageInput) {
            // Focus en el input
            elements.messageInput.focus();
        }
        
        console.log('[Chat] Aplicación inicializada correctamente');
        console.log('[Chat] Session ID:', state.sessionId);
        console.log('[Chat] Business ID:', config.businessId);
        console.log('[Chat] Business Slug:', config.businessSlug);
    }

    /**
     * Listener para mensajes postMessage del catálogo padre.
     * El catálogo puede enviar: { type: 'CATALOG_PRELOAD', message: '...' }
     */
    window.addEventListener('message', function(event) {
        // Solo aceptar mensajes del mismo origen
        if (event.origin !== window.location.origin) return;

        if (event.data && event.data.type === 'CATALOG_PRELOAD') {
            const msg = event.data.message || '';
            if (msg && elements.messageInput) {
                elements.messageInput.value = msg;
                autoResizeTextarea();
                updateSendButton();
                elements.messageInput.focus();
                console.log('[Chat] Mensaje recibido via postMessage:', msg);
            }
        }
    });

    // ==================== INICIO ====================
    
    // Inicializar cuando el DOM esté listo
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

    // Exponer API pública (para debugging)
    window.ChatApp = {
        state,
        config,
        sendMessage,
        addMessageToUI,
        scrollToBottom,
        clearSession: function() {
            const storageKey = `chat_session_${config.businessId}`;
            localStorage.removeItem(storageKey);
            console.log('[Chat] Sesión limpiada');
            location.reload();
        }
    };

})();
