// Initialize Lucide Icons
lucide.createIcons();

// Global variables
let currentBusinessId = BUSINESS_ID;
let currentPage = 1;
let currentFilters = {};

// Initialize dashboard
document.addEventListener('DOMContentLoaded', function() {
    loadStatistics();
    loadAppointments();
    loadServices();
    loadBusinessHours();
    lucide.createIcons();

    document.getElementById('appointment-form').addEventListener('submit', handleFormSubmit);
});

// Alert System
function showAlert(message, type = 'info', title = '') {
    const container = document.getElementById('alert-container');
    const alertId = 'alert-' + Date.now();
    
    const icons = {
        success: 'check-circle',
        error: 'alert-circle',
        warning: 'alert-triangle',
        info: 'info'
    };
    
    const titles = {
        success: title || 'Éxito',
        error: title || 'Error',
        warning: title || 'Advertencia',
        info: title || 'Información'
    };
    
    const alert = document.createElement('div');
    alert.className = `alert ${type}`;
    alert.id = alertId;
    alert.innerHTML = `
        <div class="alert-icon">
            <i data-lucide="${icons[type]}"></i>
        </div>
        <div class="alert-content">
            <p class="alert-title">${titles[type]}</p>
            <p class="alert-message">${message}</p>
        </div>
        <button class="alert-close" onclick="closeAlert('${alertId}')">
            <i data-lucide="x"></i>
        </button>
    `;
    
    container.appendChild(alert);
    lucide.createIcons();
    
    setTimeout(() => closeAlert(alertId), 5000);
}

function closeAlert(alertId) {
    const alert = document.getElementById(alertId);
    if (alert) {
        alert.style.animation = 'slideOutRight 0.3s ease';
        setTimeout(() => alert.remove(), 300);
    }
}

// Loading Overlay
function showLoading() {
    document.getElementById('loading-overlay').classList.add('is-active');
}

function hideLoading() {
    document.getElementById('loading-overlay').classList.remove('is-active');
}

// Load statistics
async function loadStatistics() {
    try {
        const response = await fetch(`/api/v1/appointments/stats/${currentBusinessId}`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        const stats = await response.json();
        
        document.getElementById('total-appointments').textContent = stats.total_appointments;
        document.getElementById('pending-appointments').textContent = stats.pending_appointments;
        document.getElementById('confirmed-appointments').textContent = stats.confirmed_appointments;
        document.getElementById('today-appointments').textContent = stats.today_appointments;
    } catch (error) {
        console.error('Error loading statistics:', error);
        showAlert('Error cargando estadísticas', 'error');
    }
}

// Load appointments
async function loadAppointments(page = 1) {
    const container = document.getElementById('appointments-container');
    container.innerHTML = `
        <div class="loading-state">
            <div class="spinner"></div>
            <p class="loading-text">Cargando citas...</p>
        </div>
    `;
    
    try {
        const params = new URLSearchParams({
            business_id: currentBusinessId,
            page: page,
            per_page: 10,
            ...currentFilters
        });
        
        const response = await fetch(`/api/v1/appointments/?${params}`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        const data = await response.json();
        
        if (data.appointments.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="empty-state-icon">
                        <i data-lucide="calendar-x"></i>
                    </div>
                    <h3 class="empty-state-title">No hay citas</h3>
                    <p class="empty-state-text">No se encontraron citas con los filtros seleccionados</p>
                </div>
            `;
            lucide.createIcons();
            return;
        }
        
        let html = '';
        data.appointments.forEach(appointment => {
            const datetimeStr = appointment.appointment_datetime.replace('Z', '');
            const datetime = new Date(datetimeStr + (datetimeStr.includes('T') && !datetimeStr.includes(':00:00') ? ':00' : ''));
            
            html += `
                <div class="appointment-card ${appointment.is_archived ? 'archived' : ''}">
                    <div class="appointment-header">
                        <div class="appointment-client">
                            <i data-lucide="user"></i>
                            ${appointment.client_name}
                            ${appointment.is_archived ? '<span class="archived-badge"><i data-lucide="archive"></i> Archivada</span>' : ''}
                        </div>
                        <span class="status-badge ${appointment.status.toLowerCase()}">
                            <i data-lucide="circle"></i>
                            ${appointment.status}
                        </span>
                    </div>
                    
                    <div class="appointment-body">
                        <div class="appointment-service">
                            <i data-lucide="package"></i>
                            ${appointment.service_name || 'Servicio no especificado'}
                        </div>
                        
                        <div class="appointment-meta">
                            <div class="meta-item">
                                <i data-lucide="calendar"></i>
                                ${datetime.toLocaleDateString('es-ES')}
                            </div>
                            <div class="meta-item">
                                <i data-lucide="clock"></i>
                                ${datetime.toLocaleTimeString('es-ES', {hour: '2-digit', minute: '2-digit'})}
                            </div>
                            <div class="meta-item">
                                <i data-lucide="timer"></i>
                                ${appointment.duration_formatted}
                            </div>
                            ${appointment.employee_name ? `
                                <div class="meta-item">
                                    <i data-lucide="user-check"></i>
                                    ${appointment.employee_name}
                                </div>
                            ` : ''}
                            ${appointment.client_phone ? `
                                <div class="meta-item">
                                    <i data-lucide="phone"></i>
                                    ${appointment.client_phone}
                                </div>
                            ` : ''}
                        </div>
                        
                        ${appointment.client_notes ? `
                            <div class="appointment-notes">
                                <i data-lucide="message-circle"></i>
                                ${appointment.client_notes}
                            </div>
                        ` : ''}
                    </div>
                    
                    <div class="appointment-actions">
                        <button class="btn btn-primary btn-sm" onclick="editAppointment(${appointment.id})">
                            <i data-lucide="edit"></i>
                            Editar
                        </button>
                        ${appointment.status === 'PENDING' ? `
                            <button class="btn btn-success btn-sm" onclick="confirmAppointment(${appointment.id})">
                                <i data-lucide="check"></i>
                                Confirmar
                            </button>
                        ` : ''}
                        ${appointment.can_be_cancelled ? `
                            <button class="btn btn-danger btn-sm" onclick="cancelAppointment(${appointment.id})">
                                <i data-lucide="x"></i>
                                Cancelar
                            </button>
                        ` : ''}
                        ${!appointment.is_archived && (appointment.status === 'CANCELLED' || appointment.status === 'COMPLETED') ? `
                            <button class="btn btn-ghost btn-sm" onclick="archiveAppointment(${appointment.id})">
                                <i data-lucide="archive"></i>
                                Archivar
                            </button>
                        ` : ''}
                        ${appointment.is_archived ? `
                            <button class="btn btn-secondary btn-sm" onclick="unarchiveAppointment(${appointment.id})">
                                <i data-lucide="archive-restore"></i>
                                Desarchivar
                            </button>
                        ` : ''}
                    </div>
                </div>
            `;
        });
        
        container.innerHTML = html;
        lucide.createIcons();
        currentPage = page;
        
    } catch (error) {
        console.error('Error loading appointments:', error);
        container.innerHTML = `
            <div class="empty-state">
                <div class="empty-state-icon">
                    <i data-lucide="alert-circle"></i>
                </div>
                <h3 class="empty-state-title">Error</h3>
                <p class="empty-state-text">No se pudieron cargar las citas</p>
            </div>
        `;
        lucide.createIcons();
        showAlert('Error cargando citas', 'error');
    }
}

// Apply filters
function applyFilters() {
    currentFilters = {};
    
    const status = document.getElementById('status-filter').value;
    const dateFrom = document.getElementById('date-from-filter').value;
    const dateTo = document.getElementById('date-to-filter').value;
    const client = document.getElementById('client-filter').value;
    const includeArchived = document.getElementById('include-archived-filter').checked;
    
    if (status) currentFilters.status = status;
    if (dateFrom) currentFilters.date_from = dateFrom;
    if (dateTo) currentFilters.date_to = dateTo;
    if (client) currentFilters.client_name = client;
    if (includeArchived) currentFilters.include_archived = true;
    
    loadAppointments(1);
}

// Clear filters
function clearFilters() {
    document.getElementById('status-filter').value = '';
    document.getElementById('date-from-filter').value = '';
    document.getElementById('date-to-filter').value = '';
    document.getElementById('client-filter').value = '';
    document.getElementById('include-archived-filter').checked = false;
    currentFilters = {};
    loadAppointments(1);
}

// Quick filter functions
function loadTodayAppointments() {
    const today = new Date().toISOString().split('T')[0];
    document.getElementById('date-from-filter').value = today;
    document.getElementById('date-to-filter').value = today;
    applyFilters();
}

function loadUpcomingAppointments() {
    const today = new Date().toISOString().split('T')[0];
    const nextWeek = new Date();
    nextWeek.setDate(nextWeek.getDate() + 7);
    
    document.getElementById('date-from-filter').value = today;
    document.getElementById('date-to-filter').value = nextWeek.toISOString().split('T')[0];
    applyFilters();
}

function loadPendingAppointments() {
    document.getElementById('status-filter').value = 'PENDING';
    applyFilters();
}

// Modal functions
function openNewAppointmentModal() {
    document.getElementById('modal-title').innerHTML = '<i data-lucide="calendar-plus"></i> Nueva Cita';
    document.getElementById('appointment-form').reset();
    document.getElementById('appointment-id').value = '';
    document.getElementById('appointment-modal').classList.add('is-open');
    lucide.createIcons();
}

function closeAppointmentModal() {
    document.getElementById('appointment-modal').classList.remove('is-open');
}

// Edit appointment
async function editAppointment(appointmentId) {
    try {
        showLoading();
        const response = await fetch(`/api/v1/appointments/${appointmentId}?business_id=${currentBusinessId}`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        const appointment = await response.json();
        
        document.getElementById('modal-title').innerHTML = '<i data-lucide="edit"></i> Editar Cita';
        document.getElementById('appointment-id').value = appointment.id;
        document.getElementById('client-name').value = appointment.client_name;
        document.getElementById('client-phone').value = appointment.client_phone || '';
        document.getElementById('client-email').value = appointment.client_email || '';
        document.getElementById('service-id').value = appointment.service_id;
        
        const datetimeStr = appointment.appointment_datetime.replace('Z', '').split('.')[0];
        document.getElementById('appointment-datetime').value = datetimeStr.slice(0, 16);
        
        document.getElementById('duration-minutes').value = appointment.duration_minutes;
        document.getElementById('client-notes').value = appointment.client_notes || '';
        
        document.getElementById('appointment-modal').classList.add('is-open');
        lucide.createIcons();
        hideLoading();
    } catch (error) {
        console.error('Error loading appointment:', error);
        showAlert('Error cargando la cita', 'error');
        hideLoading();
    }
}

// Confirm appointment
async function confirmAppointment(appointmentId) {
    if (!confirm('¿Confirmar esta cita?')) return;
    
    try {
        showLoading();
        const response = await fetch(`/api/v1/appointments/${appointmentId}?business_id=${currentBusinessId}`, {
            method: 'PUT',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({status: 'CONFIRMED'})
        });
        
        if (response.ok) {
            showAlert('Cita confirmada exitosamente', 'success');
            loadAppointments();
            loadStatistics();
        } else {
            showAlert('Error confirmando la cita', 'error');
        }
        hideLoading();
    } catch (error) {
        console.error('Error confirming appointment:', error);
        showAlert('Error confirmando la cita', 'error');
        hideLoading();
    }
}

// Cancel appointment
async function cancelAppointment(appointmentId) {
    if (!confirm('¿Cancelar esta cita?')) return;
    
    try {
        showLoading();
        const response = await fetch(`/api/v1/appointments/${appointmentId}?business_id=${currentBusinessId}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            showAlert('Cita cancelada', 'success');
            loadAppointments();
            loadStatistics();
        } else {
            showAlert('Error cancelando la cita', 'error');
        }
        hideLoading();
    } catch (error) {
        console.error('Error cancelling appointment:', error);
        showAlert('Error cancelando la cita', 'error');
        hideLoading();
    }
}

// Archive appointment
async function archiveAppointment(appointmentId) {
    if (!confirm('¿Archivar esta cita? Se ocultará de la vista principal pero podrá recuperarla usando el filtro "Incluir archivadas".')) return;
    
    try {
        showLoading();
        const response = await fetch(`/api/v1/appointments/${appointmentId}/archive?business_id=${currentBusinessId}`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showAlert('Cita archivada exitosamente', 'success');
            loadAppointments();
            loadStatistics();
        } else {
            const error = await response.json();
            showAlert(error.detail || 'Error archivando la cita', 'error');
        }
        hideLoading();
    } catch (error) {
        console.error('Error archiving appointment:', error);
        showAlert('Error archivando la cita', 'error');
        hideLoading();
    }
}

// Unarchive appointment
async function unarchiveAppointment(appointmentId) {
    if (!confirm('¿Desarchivar esta cita? Volverá a ser visible en la vista principal.')) return;
    
    try {
        showLoading();
        const response = await fetch(`/api/v1/appointments/${appointmentId}/unarchive?business_id=${currentBusinessId}`, {
            method: 'POST',
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        
        if (response.ok) {
            showAlert('Cita desarchivada exitosamente', 'success');
            loadAppointments();
            loadStatistics();
        } else {
            const error = await response.json();
            showAlert(error.detail || 'Error desarchivando la cita', 'error');
        }
        hideLoading();
    } catch (error) {
        console.error('Error unarchiving appointment:', error);
        showAlert('Error desarchivando la cita', 'error');
        hideLoading();
    }
}

// Load services for dropdown
async function loadServices() {
    try {
        const response = await fetch(`/api/v1/services/?business_id=${currentBusinessId}&per_page=100`, {
            headers: {
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            }
        });
        const data = await response.json();
        
        const select = document.getElementById('service-id');
        select.innerHTML = '<option value="">Seleccionar servicio...</option>';
        
        data.services.forEach(service => {
            select.innerHTML += `<option value="${service.id}">${service.name}</option>`;
        });
    } catch (error) {
        console.error('Error loading services:', error);
    }
}

// Load business hours
async function loadBusinessHours() {
    const container = document.getElementById('business-hours-container');
    try {
        container.innerHTML = `
            <ul class="business-hours-list">
                <li class="business-hours-item">
                    <span class="day-label">Lun-Vie</span>
                    <span class="hours-label">09:00 - 18:00</span>
                </li>
                <li class="business-hours-item">
                    <span class="day-label">Sábado</span>
                    <span class="hours-label">09:00 - 14:00</span>
                </li>
                <li class="business-hours-item">
                    <span class="day-label">Domingo</span>
                    <span class="hours-label">Cerrado</span>
                </li>
            </ul>
        `;
    } catch (error) {
        container.innerHTML = '<p style="color: var(--color-gray-500);">Error cargando horarios</p>';
    }
}

// Handle form submission
async function handleFormSubmit(e) {
    e.preventDefault();
    
    const appointmentId = document.getElementById('appointment-id').value;
    const isEdit = !!appointmentId;
    
    const datetimeInput = document.getElementById('appointment-datetime').value;
    
    // Construir payload según operación (crear vs actualizar)
    let data;
    
    if (isEdit) {
        // AppointmentUpdate schema - solo campos editables
        data = {
            appointment_datetime: datetimeInput,
            duration_minutes: parseInt(document.getElementById('duration-minutes').value) || 60,
            notes: document.getElementById('client-notes').value,
            client_name: document.getElementById('client-name').value,
            client_phone: document.getElementById('client-phone').value,
            client_email: document.getElementById('client-email').value
        };
    } else {
        // AppointmentCreate schema - todos los campos requeridos
        data = {
            business_id: currentBusinessId,
            service_id: parseInt(document.getElementById('service-id').value),
            user_id: 1,
            employee_id: null,
            appointment_datetime: datetimeInput,
            duration_minutes: parseInt(document.getElementById('duration-minutes').value) || 60,
            notes: document.getElementById('client-notes').value,
            client_name: document.getElementById('client-name').value,
            client_phone: document.getElementById('client-phone').value,
            client_email: document.getElementById('client-email').value
        };
    }

    console.log(`${isEdit ? 'Actualizar' : 'Crear'} cita:`, JSON.stringify(data, null, 2));
    
    try {
        showLoading();
        const url = isEdit 
            ? `/api/v1/appointments/${appointmentId}?business_id=${currentBusinessId}`
            : '/api/v1/appointments/';
        
        const response = await fetch(url, {
            method: isEdit ? 'PUT' : 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${localStorage.getItem('access_token')}`
            },
            body: JSON.stringify(data)
        });
        
        if (response.ok) {
            const result = await response.json();
            console.log("✅ Cita guardada exitosamente:", result);
            
            const message = result.employee_name 
                ? `Cita ${isEdit ? 'actualizada' : 'creada'} exitosamente. Empleado asignado: ${result.employee_name}`
                : `Cita ${isEdit ? 'actualizada' : 'creada'} exitosamente`;
            
            showAlert(message, 'success');
            closeAppointmentModal();
            loadAppointments();
            loadStatistics();
        } else {
            const error = await response.json();
            console.error("❌ Error del servidor:", error);
            showAlert(error.detail || 'Error desconocido', 'error');
        }
        hideLoading();
    } catch (error) {
        console.error('Error saving appointment:', error);
        showAlert('Error guardando la cita', 'error');
        hideLoading();
    }
};