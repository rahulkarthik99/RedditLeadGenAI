/**
 * RedditLeadGen - Main JavaScript
 * Version: 1.0
 * Author: RedditLeadGen Team
 */

// ===== Global Utilities =====
const RedditLeadGen = {
    // Configuration
    config: {
        apiUrl: '/api',
        debug: false,
        csrfToken: document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || ''
    },
    
    // State management
    state: {
        currentUser: null,
        notifications: [],
        modals: {},
        toasts: []
    },
    
    // Initialize the application
    init: function() {
        console.log('🚀 RedditLeadGen initialized');
        this.initEventListeners();
        this.initTooltips();
        this.initDropdowns();
        this.initModals();
        this.initForms();
        this.initCharts();
        this.loadUserData();
        this.initNotifications();
    },
    
    // ===== Event Listeners =====
    initEventListeners: function() {
        // Global click handler for dropdowns
        document.addEventListener('click', (e) => {
            // Close all dropdowns when clicking outside
            if (!e.target.closest('.dropdown')) {
                this.closeAllDropdowns();
            }
        });
        
        // Handle escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.closeAllModals();
            }
        });
        
        // Handle form submissions
        document.querySelectorAll('form[data-ajax]').forEach(form => {
            form.addEventListener('submit', this.handleAjaxSubmit.bind(this));
        });
    },
    
    // ===== API Calls =====
    api: {
        baseUrl: '/api',
        
        async request(endpoint, options = {}) {
            const defaultOptions = {
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': RedditLeadGen.config.csrfToken
                },
                credentials: 'same-origin'
            };
            
            const config = { ...defaultOptions, ...options };
            
            try {
                const response = await fetch(`${this.baseUrl}${endpoint}`, config);
                
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                
                const data = await response.json();
                return data;
            } catch (error) {
                console.error('API Error:', error);
                RedditLeadGen.showToast('API Error: ' + error.message, 'error');
                throw error;
            }
        },
        
        get(endpoint) {
            return this.request(endpoint, { method: 'GET' });
        },
        
        post(endpoint, data) {
            return this.request(endpoint, {
                method: 'POST',
                body: JSON.stringify(data)
            });
        },
        
        put(endpoint, data) {
            return this.request(endpoint, {
                method: 'PUT',
                body: JSON.stringify(data)
            });
        },
        
        delete(endpoint) {
            return this.request(endpoint, { method: 'DELETE' });
        }
    },
    
    // ===== User Functions =====
    loadUserData: async function() {
        try {
            const userData = await this.api.get('/user/profile');
            this.state.currentUser = userData;
            this.updateUserUI();
        } catch (error) {
            console.log('User not logged in or error loading user data');
        }
    },
    
    updateUserUI: function() {
        if (!this.state.currentUser) return;
        
        // Update user avatar
        document.querySelectorAll('[data-user-avatar]').forEach(el => {
            const name = this.state.currentUser.business_name || this.state.currentUser.email;
            el.textContent = name.charAt(0).toUpperCase();
        });
        
        // Update user name
        document.querySelectorAll('[data-user-name]').forEach(el => {
            el.textContent = this.state.currentUser.business_name || this.state.currentUser.email;
        });
        
        // Update credits
        document.querySelectorAll('[data-user-credits]').forEach(el => {
            el.textContent = this.state.currentUser.credits || 0;
        });
    },
    
    // ===== Tooltips =====
    initTooltips: function() {
        document.querySelectorAll('[data-tooltip]').forEach(el => {
            const tooltip = document.createElement('div');
            tooltip.className = 'tooltip-content';
            tooltip.textContent = el.getAttribute('data-tooltip');
            
            el.classList.add('tooltip');
            el.appendChild(tooltip);
        });
    },
    
    // ===== Dropdowns =====
    initDropdowns: function() {
        document.querySelectorAll('[data-dropdown]').forEach(button => {
            button.addEventListener('click', (e) => {
                e.stopPropagation();
                const dropdownId = button.getAttribute('data-dropdown');
                const dropdown = document.getElementById(dropdownId);
                
                if (dropdown) {
                    const isVisible = dropdown.style.display === 'block';
                    this.closeAllDropdowns();
                    
                    if (!isVisible) {
                        dropdown.style.display = 'block';
                        button.classList.add('active');
                    }
                }
            });
        });
    },
    
    closeAllDropdowns: function() {
        document.querySelectorAll('[data-dropdown]').forEach(button => {
            button.classList.remove('active');
        });
        
        document.querySelectorAll('.dropdown-menu').forEach(dropdown => {
            dropdown.style.display = 'none';
        });
    },
    
    // ===== Modals =====
    initModals: function() {
        document.querySelectorAll('[data-modal]').forEach(button => {
            button.addEventListener('click', () => {
                const modalId = button.getAttribute('data-modal');
                this.openModal(modalId);
            });
        });
        
        document.querySelectorAll('[data-modal-close]').forEach(button => {
            button.addEventListener('click', () => {
                const modal = button.closest('.modal');
                if (modal) {
                    this.closeModal(modal.id);
                }
            });
        });
    },
    
    openModal: function(modalId) {
        const modal = document.getElementById(modalId);
        const backdrop = document.createElement('div');
        backdrop.className = 'modal-backdrop';
        backdrop.id = `backdrop-${modalId}`;
        
        document.body.appendChild(backdrop);
        modal.style.display = 'block';
        document.body.style.overflow = 'hidden';
        
        this.state.modals[modalId] = true;
    },
    
    closeModal: function(modalId) {
        const modal = document.getElementById(modalId);
        const backdrop = document.getElementById(`backdrop-${modalId}`);
        
        if (modal) modal.style.display = 'none';
        if (backdrop) backdrop.remove();
        document.body.style.overflow = '';
        
        this.state.modals[modalId] = false;
    },
    
    closeAllModals: function() {
        Object.keys(this.state.modals).forEach(modalId => {
            this.closeModal(modalId);
        });
    },
    
    // ===== Forms =====
    initForms: function() {
        // Form validation
        document.querySelectorAll('form[data-validate]').forEach(form => {
            form.addEventListener('submit', this.validateForm.bind(this));
        });
        
        // Password strength indicator
        document.querySelectorAll('[data-password-strength]').forEach(input => {
            input.addEventListener('input', (e) => {
                this.checkPasswordStrength(e.target);
            });
        });
    },
    
    validateForm: function(e) {
        const form = e.target;
        let isValid = true;
        
        // Clear previous errors
        form.querySelectorAll('.form-error').forEach(el => el.remove());
        form.querySelectorAll('.error').forEach(el => el.classList.remove('error'));
        
        // Validate required fields
        form.querySelectorAll('[required]').forEach(field => {
            if (!field.value.trim()) {
                isValid = false;
                this.showFieldError(field, 'This field is required');
            }
        });
        
        // Validate email fields
        form.querySelectorAll('[type="email"]').forEach(field => {
            if (field.value && !this.validateEmail(field.value)) {
                isValid = false;
                this.showFieldError(field, 'Please enter a valid email address');
            }
        });
        
        // Validate password match
        const password = form.querySelector('[name="password"]');
        const confirmPassword = form.querySelector('[name="confirm_password"]');
        
        if (password && confirmPassword && password.value !== confirmPassword.value) {
            isValid = false;
            this.showFieldError(confirmPassword, 'Passwords do not match');
        }
        
        if (!isValid) {
            e.preventDefault();
        }
    },
    
    showFieldError: function(field, message) {
        field.classList.add('error');
        
        const error = document.createElement('div');
        error.className = 'form-error';
        error.textContent = message;
        
        field.parentNode.insertBefore(error, field.nextSibling);
    },
    
    validateEmail: function(email) {
        const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        return re.test(email);
    },
    
    checkPasswordStrength: function(input) {
        const password = input.value;
        const strength = {
            score: 0,
            message: ''
        };
        
        if (password.length >= 8) strength.score += 25;
        if (password.match(/[a-z]/)) strength.score += 25;
        if (password.match(/[A-Z]/)) strength.score += 25;
        if (password.match(/[0-9]/)) strength.score += 15;
        if (password.match(/[^a-zA-Z0-9]/)) strength.score += 10;
        
        if (strength.score < 50) {
            strength.message = 'Weak';
        } else if (strength.score < 75) {
            strength.message = 'Medium';
        } else {
            strength.message = 'Strong';
        }
        
        // Update UI
        const indicator = input.closest('.form-group')?.querySelector('[data-strength-indicator]');
        if (indicator) {
            indicator.style.width = strength.score + '%';
            indicator.textContent = strength.message;
            indicator.className = `progress-bar strength-${strength.message.toLowerCase()}`;
        }
    },
    
    handleAjaxSubmit: async function(e) {
        e.preventDefault();
        
        const form = e.target;
        const submitButton = form.querySelector('[type="submit"]');
        const originalText = submitButton?.textContent;
        
        // Show loading
        if (submitButton) {
            submitButton.disabled = true;
            submitButton.innerHTML = '<span class="spinner spinner-sm mr-2"></span>Loading...';
        }
        
        try {
            const formData = new FormData(form);
            const data = Object.fromEntries(formData.entries());
            
            const response = await this.api.post(form.action, data);
            
            // Handle success
            if (response.success) {
                this.showToast(response.message || 'Success!', 'success');
                
                // Redirect if specified
                if (response.redirect) {
                    window.location.href = response.redirect;
                }
                
                // Reload if specified
                if (response.reload) {
                    window.location.reload();
                }
            } else {
                this.showToast(response.error || 'An error occurred', 'error');
            }
        } catch (error) {
            this.showToast(error.message, 'error');
        } finally {
            // Restore button
            if (submitButton) {
                submitButton.disabled = false;
                submitButton.textContent = originalText;
            }
        }
    },
    
    // ===== Notifications & Toasts =====
    initNotifications: function() {
        // Check for new notifications every 30 seconds
        setInterval(() => {
            this.checkNotifications();
        }, 30000);
    },
    
    checkNotifications: async function() {
        try {
            const data = await this.api.get('/notifications');
            if (data.notifications && data.notifications.length > 0) {
                data.notifications.forEach(notification => {
                    this.showToast(notification.message, notification.type);
                });
            }
        } catch (error) {
            console.log('Error checking notifications');
        }
    },
    
    showToast: function(message, type = 'info', duration = 5000) {
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        
        // Icon based on type
        const icons = {
            success: 'check-circle',
            error: 'exclamation-circle',
            warning: 'exclamation-triangle',
            info: 'info-circle'
        };
        
        toast.innerHTML = `
            <i class="fas fa-${icons[type] || icons.info} mr-2"></i>
            <span>${message}</span>
            <button onclick="this.parentElement.remove()" class="ml-4 text-white hover:text-gray-200">
                <i class="fas fa-times"></i>
            </button>
        `;
        
        document.body.appendChild(toast);
        
        // Show with animation
        setTimeout(() => toast.classList.add('show'), 100);
        
        // Auto remove
        setTimeout(() => {
            toast.classList.remove('show');
            setTimeout(() => toast.remove(), 300);
        }, duration);
        
        this.state.toasts.push(toast);
    },
    
    // ===== Charts =====
    initCharts: function() {
        if (typeof Chart === 'undefined') return;
        
        // Leads trend chart
        const leadsChart = document.getElementById('leadsChart');
        if (leadsChart) {
            new Chart(leadsChart, {
                type: 'line',
                data: {
                    labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
                    datasets: [{
                        label: 'Leads Found',
                        data: [12, 19, 15, 17, 24, 23, 20],
                        borderColor: '#4f46e5',
                        backgroundColor: 'rgba(79, 70, 229, 0.1)',
                        tension: 0.4,
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            display: false
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            grid: {
                                color: 'rgba(0, 0, 0, 0.05)'
                            }
                        }
                    }
                }
            });
        }
        
        // Subreddit distribution chart
        const subredditChart = document.getElementById('subredditChart');
        if (subredditChart) {
            new Chart(subredditChart, {
                type: 'doughnut',
                data: {
                    labels: ['r/SaaS', 'r/startups', 'r/marketing', 'Others'],
                    datasets: [{
                        data: [45, 30, 15, 10],
                        backgroundColor: [
                            '#4f46e5',
                            '#8b5cf6',
                            '#ec4899',
                            '#9ca3af'
                        ],
                        borderWidth: 0
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            });
        }
        
        // Conversion funnel chart
        const funnelChart = document.getElementById('funnelChart');
        if (funnelChart) {
            new Chart(funnelChart, {
                type: 'bar',
                data: {
                    labels: ['Leads', 'Contacted', 'Responses', 'Meetings', 'Deals'],
                    datasets: [{
                        label: 'Count',
                        data: [100, 60, 30, 15, 5],
                        backgroundColor: [
                            '#4f46e5',
                            '#8b5cf6',
                            '#ec4899',
                            '#f59e0b',
                            '#10b981'
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            display: false
                        }
                    }
                }
            });
        }
    },
    
    // ===== Lead Management =====
    leads: {
        async search(keywords, subreddits, depth) {
            try {
                const response = await RedditLeadGen.api.post('/leads/search', {
                    keywords,
                    subreddits,
                    depth
                });
                
                if (response.success) {
                    RedditLeadGen.showToast(`Found ${response.count} leads!`, 'success');
                    return response;
                }
            } catch (error) {
                RedditLeadGen.showToast(error.message, 'error');
            }
        },
        
        async getSuggestions(leadId) {
            try {
                const response = await RedditLeadGen.api.get(`/leads/${leadId}/suggestions`);
                return response.suggestions;
            } catch (error) {
                RedditLeadGen.showToast(error.message, 'error');
            }
        },
        
        async updateStatus(leadId, status) {
            try {
                const response = await RedditLeadGen.api.put(`/leads/${leadId}/status`, { status });
                
                if (response.success) {
                    RedditLeadGen.showToast('Lead status updated', 'success');
                }
            } catch (error) {
                RedditLeadGen.showToast(error.message, 'error');
            }
        },
        
        async export(format = 'csv') {
            try {
                const response = await RedditLeadGen.api.get(`/leads/export?format=${format}`);
                
                if (response.url) {
                    window.location.href = response.url;
                }
            } catch (error) {
                RedditLeadGen.showToast(error.message, 'error');
            }
        }
    },
    
    // ===== Copy to Clipboard =====
    copyToClipboard: function(text) {
        navigator.clipboard.writeText(text).then(() => {
            this.showToast('Copied to clipboard!', 'success');
        }).catch(() => {
            this.showToast('Failed to copy', 'error');
        });
    },
    
    // ===== Formatting Utilities =====
    formatDate: function(date) {
        const d = new Date(date);
        return d.toLocaleDateString('en-US', {
            month: 'short',
            day: 'numeric',
            year: 'numeric'
        });
    },
    
    formatTime: function(date) {
        const d = new Date(date);
        return d.toLocaleTimeString('en-US', {
            hour: '2-digit',
            minute: '2-digit'
        });
    },
    
    formatNumber: function(num) {
        return new Intl.NumberFormat('en-US').format(num);
    },
    
    formatCurrency: function(amount) {
        return new Intl.NumberFormat('en-US', {
            style: 'currency',
            currency: 'USD'
        }).format(amount);
    },
    
    // ===== Search & Filter =====
    debounce: function(func, wait) {
        let timeout;
        return function executedFunction(...args) {
            const later = () => {
                clearTimeout(timeout);
                func(...args);
            };
            clearTimeout(timeout);
            timeout = setTimeout(later, wait);
        };
    },
    
    filterTable: function(input, tableId) {
        const filter = input.value.toLowerCase();
        const rows = document.querySelectorAll(`#${tableId} tbody tr`);
        
        rows.forEach(row => {
            const text = row.textContent.toLowerCase();
            row.style.display = text.includes(filter) ? '' : 'none';
        });
    },
    
    // ===== Loading States =====
    showLoading: function(selector) {
        const el = document.querySelector(selector);
        if (el) {
            el.classList.add('loading');
            el.setAttribute('aria-busy', 'true');
        }
    },
    
    hideLoading: function(selector) {
        const el = document.querySelector(selector);
        if (el) {
            el.classList.remove('loading');
            el.setAttribute('aria-busy', 'false');
        }
    }
};

// ===== Initialize on DOM Load =====
document.addEventListener('DOMContentLoaded', () => {
    RedditLeadGen.init();
});

// ===== Export for use in other scripts =====
window.RedditLeadGen = RedditLeadGen;