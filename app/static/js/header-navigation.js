// Header Navigation - Dropdown y Sidebar Mobile
document.addEventListener('DOMContentLoaded', () => {
  // User Dropdown Toggle
  const userMenuTrigger = document.querySelector('.user-menu-trigger');
  const userDropdown = document.querySelector('.user-dropdown');
  
  if (userMenuTrigger && userDropdown) {
    userMenuTrigger.addEventListener('click', (e) => {
      e.stopPropagation();
      userDropdown.classList.toggle('active');
    });
    
    // Cerrar al hacer click fuera
    document.addEventListener('click', (e) => {
      if (!userMenuTrigger.contains(e.target) && !userDropdown.contains(e.target)) {
        userDropdown.classList.remove('active');
      }
    });
  }
  
  // Mobile Sidebar Toggle
  const hamburgerBtn = document.querySelector('.hamburger-btn');
  const mobileSidebar = document.querySelector('.mobile-sidebar');
  const sidebarOverlay = document.querySelector('.mobile-sidebar-overlay');
  const sidebarCloseBtn = document.querySelector('.nav-drawer-close');
  
  function openSidebar() {
    if (mobileSidebar && sidebarOverlay) {
      mobileSidebar.classList.add('active');
      sidebarOverlay.classList.add('active');
      document.body.style.overflow = 'hidden';
    }
  }
  
  function closeSidebar() {
    if (mobileSidebar && sidebarOverlay) {
      mobileSidebar.classList.remove('active');
      sidebarOverlay.classList.remove('active');
      document.body.style.overflow = '';
    }
  }
  
  if (hamburgerBtn) {
    hamburgerBtn.addEventListener('click', openSidebar);
  }
  
  if (sidebarOverlay) {
    sidebarOverlay.addEventListener('click', closeSidebar);
  }
  
  if (sidebarCloseBtn) {
    sidebarCloseBtn.addEventListener('click', closeSidebar);
  }
});