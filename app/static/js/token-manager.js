/**
 * Auto-refresh de tokens JWT para Lab406
 * Intercepta respuestas 401/403 y refresca automáticamente el access token
 */

class TokenManager {
    constructor() {
        this.isRefreshing = false;
        this.refreshPromise = null;
        this.setupInterceptors();
    }

    /**
     * Configura interceptores para todas las peticiones fetch
     */
    setupInterceptors() {
        // Interceptar fetch global
        const originalFetch = window.fetch;
        
        window.fetch = async (url, options = {}) => {
            try {
                const response = await originalFetch(url, options);
                
                // Si recibimos 401, intentar refrescar token
                if (response.status === 401 && !url.includes('/auth/refresh')) {
                    console.log('� Backend envió 401 - Access token expirado, activando TokenManager...');
                    
                    const refreshed = await this.refreshAccessToken();
                    
                    if (refreshed) {
                        // Reenviar la petición original
                        console.log('✅ Token refrescado por TokenManager, reenviando petición original');
                        return await originalFetch(url, options);
                    } else {
                        // Si no se pudo refrescar, redirigir al login
                        console.log('❌ TokenManager: No se pudo refrescar, redirigiendo al login');
                        this.redirectToLogin();
                        return response;
                    }
                }
                
                return response;
                
            } catch (error) {
                console.error('Error en interceptor fetch:', error);
                throw error;
            }
        };
    }

    /**
     * Refresca el access token usando el refresh token
     * @returns {Promise<boolean>} True si el refresh fue exitoso
     */
    async refreshAccessToken() {
        // Evitar múltiples refresh simultáneos
        if (this.isRefreshing) {
            return await this.refreshPromise;
        }

        this.isRefreshing = true;
        this.refreshPromise = this._performRefresh();

        try {
            const result = await this.refreshPromise;
            return result;
        } finally {
            this.isRefreshing = false;
            this.refreshPromise = null;
        }
    }

    /**
     * Realiza la petición de refresh al servidor
     * @private
     */
    async _performRefresh() {
        try {
            const response = await fetch('/api/v1/auth/refresh', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                credentials: 'include' // Incluir cookies
            });

            if (response.ok) {
                const data = await response.json();
                console.log('✅ TokenManager: Access token refrescado exitosamente por endpoint /auth/refresh');
                console.log('🍪 TokenManager: Nuevas cookies access_token y refresh_token actualizadas');
                
                // Disparar evento personalizado para notificar a la aplicación
                window.dispatchEvent(new CustomEvent('tokenRefreshed', {
                    detail: { access_token: data.access_token }
                }));
                
                return true;
            } else {
                console.warn('❌ TokenManager: Error refrescando token:', response.status);
                return false;
            }
            
        } catch (error) {
            console.error('❌ Error en refresh token:', error);
            return false;
        }
    }

    /**
     * Redirige al usuario al login
     */
    redirectToLogin() {
        const currentUrl = encodeURIComponent(window.location.href);
        const loginUrl = `/api/v1/auth/login?next=${currentUrl}`;
        
        // Usar replace para evitar que el usuario pueda volver atrás
        window.location.replace(loginUrl);
    }

    /**
     * Verifica si el usuario está autenticado
     * @returns {boolean}
     */
    isAuthenticated() {
        // Verificar si existen las cookies de autenticación
        return document.cookie.includes('access_token=') || 
               document.cookie.includes('refresh_token=');
    }

    /**
     * Logout manual - limpia tokens y redirige
     */
    logout() {
        // Las cookies se limpiarán en el servidor
        window.location.href = '/api/v1/auth/logout';
    }
}

// Inicializar el gestor de tokens
const tokenManager = new TokenManager();

// Exportar para uso global
window.TokenManager = tokenManager;

// Configurar el refresh automático periódico (opcional)
// Refresca el token cada 25 minutos (antes de que expire a los 30)
setInterval(() => {
    if (tokenManager.isAuthenticated()) {
        console.log('🔄 Refresh periódico de token...');
        tokenManager.refreshAccessToken();
    }
}, 25 * 60 * 1000); // 25 minutos

console.log('🚀 Token Manager inicializado para Lab406');