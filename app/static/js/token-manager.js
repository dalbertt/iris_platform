/**
 * Auto-refresh de tokens JWT para Lab406
 * Sistema proactivo que verifica el estado del token y lo refresca antes de expirar
 * También intercepta respuestas 401 como fallback
 */

class TokenManager {
    constructor() {
        this.isRefreshing = false;
        this.refreshPromise = null;
        this.checkInterval = null;
        this.setupInterceptors();
        this.startProactiveRefresh();
    }

    /**
     * Configura interceptores para todas las peticiones fetch (fallback reactivo)
     */
    setupInterceptors() {
        // Interceptar fetch global
        const originalFetch = window.fetch;
        
        window.fetch = async (url, options = {}) => {
            try {
                const response = await originalFetch(url, options);
                
                // Si recibimos 401, intentar refrescar token (fallback)
                if (response.status === 401 && !url.includes('/auth/refresh') && !url.includes('/auth/check-token')) {
                    console.warn('⚠️ Backend envió 401 - Access token expirado (fallback reactivo)');
                    
                    const refreshed = await this.refreshAccessToken();
                    
                    if (refreshed) {
                        // Reenviar la petición original
                        console.log('✅ Token refrescado, reenviando petición original');
                        return await originalFetch(url, options);
                    } else {
                        // Si no se pudo refrescar, redirigir al login
                        console.error('❌ No se pudo refrescar token, redirigiendo al login');
                        this.redirectToLogin();
                        return response;
                    }
                }
                
                return response;
                
            } catch (error) {
                console.error('❌ Error en interceptor fetch:', error);
                throw error;
            }
        };
    }

    /**
     * Inicia el sistema proactivo de verificación y refresh automático
     */
    startProactiveRefresh() {
        // Verificar estado del token cada 5 minutos (optimizado para tokens de 30 min)
        this.checkInterval = setInterval(async () => {
            try {
                await this.checkAndRefreshIfNeeded();
            } catch (error) {
                console.error('[TokenManager] ❌ Error en verificación proactiva:', error);
            }
        }, 5 * 60 * 1000); // 5 minutos

        // Verificación inicial inmediata
        setTimeout(() => this.checkAndRefreshIfNeeded(), 1000);
        
        console.log('[TokenManager] 🔄 Sistema de auto-refresh proactivo activado (verifica cada 5 minutos)');
    }

    /**
     * Verifica el estado del token y refresca si es necesario
     * @private
     */
    async checkAndRefreshIfNeeded() {
        try {
            console.log('[TokenManager] 🔍 Verificando estado del token...');
            const response = await fetch('/api/v1/auth/check-token', {
                method: 'GET',
                credentials: 'include' // Incluir cookies httpOnly
            });

            if (!response.ok) {
                console.warn('[TokenManager] ⚠️ No se pudo verificar estado del token - Status:', response.status);
                return;
            }

            const data = await response.json();
            console.log('[TokenManager] 📊 Estado del token:', {
                valid: data.valid,
                needs_refresh: data.needs_refresh,
                expires_in_minutes: Math.floor(data.expires_in_seconds / 60),
                expires_in_seconds: data.expires_in_seconds
            });
            
            // Si el token no es válido, redirigir al login
            if (!data.valid) {
                console.warn('[TokenManager] ❌ Token inválido detectado, redirigiendo al login');
                this.redirectToLogin();
                return;
            }

            // Si necesita refresh, refrescar proactivamente
            if (data.needs_refresh) {
                console.log(`[TokenManager] 🔄 Token expira en ${data.expires_in_seconds}s (${Math.floor(data.expires_in_seconds / 60)} min) - Refrescando proactivamente...`);
                await this.refreshAccessToken();
            } else {
                console.log(`[TokenManager] ✅ Token válido - Expira en ${data.expires_in_seconds}s (${Math.floor(data.expires_in_seconds / 60)} minutos) - No requiere refresh`);
            }

        } catch (error) {
            console.error('[TokenManager] ❌ Error verificando estado del token:', error);
        }
    }

    /**
     * Refresca el access token usando el refresh token
     * @returns {Promise<boolean>} True si el refresh fue exitoso
     */
    async refreshAccessToken() {
        // Evitar múltiples refresh simultáneos
        if (this.isRefreshing) {
            console.log('[TokenManager] ⏳ Refresh ya en progreso, esperando...');
            return await this.refreshPromise;
        }

        console.log('[TokenManager] 🔄 Iniciando proceso de refresh...');
        this.isRefreshing = true;
        this.refreshPromise = this._performRefresh();

        try {
            const result = await this.refreshPromise;
            return result;
        } finally {
            this.isRefreshing = false;
            this.refreshPromise = null;
            console.log('[TokenManager] 🏁 Proceso de refresh finalizado');
        }
    }

    /**
     * Realiza la petición de refresh al servidor
     * @private
     */
    async _performRefresh() {
        try {
            console.log('[TokenManager] 📡 Enviando petición de refresh al servidor...');
            const response = await fetch('/api/v1/auth/refresh', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                credentials: 'include' // Incluir cookies httpOnly
            });

            if (response.ok) {
                const data = await response.json();
                console.log('[TokenManager] ✅ Access token refrescado exitosamente');
                console.log(`[TokenManager] 🍪 Nuevas cookies actualizadas - Expira en ${data.expires_in}s (${Math.floor(data.expires_in / 60)} minutos)`);
                
                // Disparar evento personalizado para notificar a la aplicación
                window.dispatchEvent(new CustomEvent('tokenRefreshed', {
                    detail: { 
                        access_token: data.access_token,
                        expires_in: data.expires_in
                    }
                }));
                
                return true;
            } else {
                console.error('[TokenManager] ❌ Error refrescando token - Status:', response.status);
                return false;
            }
            
        } catch (error) {
            console.error('[TokenManager] ❌ Error en petición de refresh:', error);
            return false;
        }
    }

    /**
     * Redirige al usuario al login
     */
    redirectToLogin() {
        const currentUrl = encodeURIComponent(window.location.href);
        const loginUrl = `/api/v1/auth/login?next=${currentUrl}`;
        
        console.log('[TokenManager] 🔐 Sesión expirada - Redirigiendo al login...');
        // Usar replace para evitar que el usuario pueda volver atrás
        window.location.replace(loginUrl);
    }

    /**
     * Detiene el sistema de auto-refresh
     */
    stop() {
        if (this.checkInterval) {
            clearInterval(this.checkInterval);
            this.checkInterval = null;
            console.log('🛑 Sistema de auto-refresh detenido');
        }
    }

    /**
     * Logout manual - limpia tokens y redirige
     */
    logout() {
        this.stop();
        window.location.href = '/api/v1/auth/logout';
    }
}

// Inicializar el gestor de tokens
const tokenManager = new TokenManager();

// Exportar para uso global
window.TokenManager = tokenManager;

// Limpiar interval al cerrar la página
window.addEventListener('beforeunload', () => {
    tokenManager.stop();
});

console.log('[TokenManager] 🚀 Inicializado - Sistema proactivo de auto-refresh activo (intervalo: 5 minutos, threshold: 10 minutos)');