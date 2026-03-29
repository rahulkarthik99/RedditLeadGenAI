/**
 * Dashboard specific JavaScript
 */

const Dashboard = {
    init: function() {
        this.initCharts();
        this.initLeadSearch();
        this.initLeadFilters();
        this.initBulkActions();
        this.initKeyboardShortcuts();
    },
    
    initCharts: function() {
        // Performance over time chart
        const ctx = document.getElementById('performanceChart');
        if (ctx) {
            new Chart(ctx, {
                type: 'line',
                data: {
                    labels: ['Week 1', 'Week 2', 'Week 3', 'Week 4'],
                    datasets: [{
                        label: 'Leads',
                        data: [45, 62, 78, 94],
                        borderColor: '#4f46e5',
                        backgroundColor: 'rgba(79, 70, 229, 0.1)',
                        tension: 0.4,
                        fill: true
                    }, {
                        label: 'Conversions',
                        data: [8, 12, 18, 24],
                        borderColor: '#10b981',
                        backgroundColor: 'rgba(16, 185, 129, 0.1)',
                        tension: 0.4,
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    interaction: {
                        mode: 'index',
                        intersect: false
                    },
                    plugins: {
                        legend: {
                            position: 'bottom'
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
    },
    
    initLeadSearch: function() {
        const searchForm = document.getElementById('leadSearchForm');
        if (searchForm) {
            searchForm.addEventListener('submit', async (e) => {
                e.preventDefault();
                
                const formData = new FormData(searchForm);
                const data = {
                    keywords: formData.get('keywords'),
                    subreddits: Array.from(formData.getAll('subreddits')),
                    depth: formData.get('depth')
                };
                
                // Show loading
                Dashboard.showSearchLoading();
                
                try {
                    const result = await RedditLeadGen.leads.search(
                        data.keywords,
                        data.subreddits,
                        data.depth
                    );
                    
                    if (result) {
                        Dashboard.displaySearchResults(result.leads);
                    }
                } finally {
                    Dashboard.hideSearchLoading();
                }
            });
        }
    },
    
    showSearchLoading: function() {
        const container = document.getElementById('searchResults');
        if (container) {
            container.innerHTML = `
                <div class="text-center py-12">
                    <div class="spinner-lg mx-auto mb-4"></div>
                    <p class="text-gray-600">Searching Reddit for leads...</p>
                </div>
            `;
        }
    },
    
    hideSearchLoading: function() {
        // Loading removed when results displayed
    },
    
    displaySearchResults: function(leads) {
        const container = document.getElementById('searchResults');
        if (!container) return;
        
        if (!leads || leads.length === 0) {
            container.innerHTML = `
                <div class="text-center py-12 bg-gray-50 rounded-lg">
                    <i class="fas fa-search text-4xl text-gray-400 mb-3"></i>
                    <h3 class="text-lg font-medium mb-2">No leads found</h3>
                    <p class="text-gray-600">Try adjusting your keywords or subreddits</p>
                </div>
            `;
            return;
        }
        
        let html = '<div class="space-y-4">';
        
        leads.forEach(lead => {
            const scoreClass = lead.score >= 80 ? 'badge-success' :
                              lead.score >= 60 ? 'badge-warning' : 'badge-neutral';
            
            html += `
                <div class="bg-white border rounded-lg p-6 hover:shadow-lg transition">
                    <div class="flex justify-between items-start mb-3">
                        <h4 class="font-semibold text-lg">${lead.title}</h4>
                        <span class="badge ${scoreClass}">${lead.score}% match</span>
                    </div>
                    
                    <p class="text-gray-600 mb-4">${lead.text}</p>
                    
                    <div class="flex flex-wrap gap-4 text-sm text-gray-500 mb-4">
                        <span><i class="fas fa-user mr-1"></i>u/${lead.author}</span>
                        <span><i class="fas fa-reddit mr-1"></i>${lead.subreddit}</span>
                        <span><i class="fas fa-arrow-up mr-1 text-green-500"></i>${lead.score}</span>
                        <span><i class="fas fa-comment mr-1 text-blue-500"></i>${lead.comments}</span>
                        <span><i class="fas fa-clock mr-1"></i>${RedditLeadGen.formatDate(lead.created)}</span>
                    </div>
                    
                    <div class="flex items-center justify-between">
                        <div class="flex gap-2">
                            ${lead.keywords_matched.map(k => 
                                `<span class="badge badge-primary">${k}</span>`
                            ).join('')}
                        </div>
                        
                        <button onclick="Dashboard.showLeadDetails('${lead.id}')" 
                                class="btn btn-sm btn-primary">
                            View & Respond
                        </button>
                    </div>
                </div>
            `;
        });
        
        html += '</div>';
        container.innerHTML = html;
    },
    
    initLeadFilters: function() {
        const filterInput = document.getElementById('filterLeads');
        if (filterInput) {
            filterInput.addEventListener('input', 
                RedditLeadGen.debounce((e) => {
                    RedditLeadGen.filterTable(e.target, 'leadsTable');
                }, 300)
            );
        }
        
        // Status filter
        const statusFilter = document.getElementById('statusFilter');
        if (statusFilter) {
            statusFilter.addEventListener('change', () => {
                Dashboard.filterByStatus(statusFilter.value);
            });
        }
    },
    
    filterByStatus: function(status) {
        const rows = document.querySelectorAll('#leadsTable tbody tr');
        
        rows.forEach(row => {
            const rowStatus = row.querySelector('[data-status]')?.getAttribute('data-status');
            
            if (status === 'all' || rowStatus === status) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    },
    
    initBulkActions: function() {
        const selectAll = document.getElementById('selectAll');
        if (selectAll) {
            selectAll.addEventListener('change', (e) => {
                const checkboxes = document.querySelectorAll('.lead-checkbox');
                checkboxes.forEach(cb => cb.checked = e.target.checked);
                Dashboard.updateBulkActions();
            });
        }
        
        // Individual checkboxes
        document.querySelectorAll('.lead-checkbox').forEach(cb => {
            cb.addEventListener('change', Dashboard.updateBulkActions);
        });
    },
    
    updateBulkActions: function() {
        const selected = document.querySelectorAll('.lead-checkbox:checked').length;
        const bulkBar = document.getElementById('bulkActions');
        
        if (selected > 0 && bulkBar) {
            bulkBar.classList.remove('hidden');
            bulkBar.querySelector('[data-selected-count]').textContent = selected;
        } else if (bulkBar) {
            bulkBar.classList.add('hidden');
        }
    },
    
    showLeadDetails: async function(leadId) {
        try {
            const response = await RedditLeadGen.api.get(`/leads/${leadId}`);
            const lead = response.lead;
            
            // Get AI suggestions
            const suggestions = await RedditLeadGen.leads.getSuggestions(leadId);
            
            // Show modal with lead details
            const modal = document.createElement('div');
            modal.className = 'modal';
            modal.id = 'leadModal';
            modal.innerHTML = `
                <div class="modal-header">
                    <h3 class="modal-title">Lead Details</h3>
                    <button class="modal-close" onclick="RedditLeadGen.closeModal('leadModal')">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="modal-body">
                    <h4 class="font-bold mb-2">${lead.reddit_title}</h4>
                    <p class="text-gray-600 mb-4">${lead.reddit_text}</p>
                    
                    <div class="bg-gray-50 p-4 rounded-lg mb-4">
                        <h5 class="font-semibold mb-2">Lead Score: ${lead.lead_score}%</h5>
                        <div class="progress mb-2">
                            <div class="progress-bar" style="width: ${lead.lead_score}%"></div>
                        </div>
                    </div>
                    
                    <h5 class="font-semibold mb-2">AI Suggested Response:</h5>
                    <div class="bg-blue-50 p-4 rounded-lg mb-4">
                        <p class="text-sm">${suggestions}</p>
                    </div>
                    
                    <div class="flex gap-2">
                        <button onclick="Dashboard.markAsContacted('${lead.id}')" 
                                class="btn btn-success flex-1">
                            <i class="fas fa-check mr-2"></i>Mark Contacted
                        </button>
                        <button onclick="Dashboard.generateResponse('${lead.id}')" 
                                class="btn btn-primary flex-1">
                            <i class="fas fa-robot mr-2"></i>Generate Response
                        </button>
                    </div>
                </div>
            `;
            
            document.body.appendChild(modal);
            RedditLeadGen.openModal('leadModal');
            
        } catch (error) {
            RedditLeadGen.showToast('Error loading lead details', 'error');
        }
    },
    
    markAsContacted: async function(leadId) {
        await RedditLeadGen.leads.updateStatus(leadId, 'contacted');
        RedditLeadGen.closeModal('leadModal');
        
        // Update table row
        const row = document.querySelector(`tr[data-lead-id="${leadId}"]`);
        if (row) {
            const statusBadge = row.querySelector('[data-status]');
            if (statusBadge) {
                statusBadge.setAttribute('data-status', 'contacted');
                statusBadge.className = 'badge badge-warning';
                statusBadge.textContent = 'Contacted';
            }
        }
    },
    
    generateResponse: async function(leadId) {
        const modal = document.getElementById('leadModal');
        const responseBtn = modal.querySelector('.btn-primary');
        
        responseBtn.disabled = true;
        responseBtn.innerHTML = '<span class="spinner spinner-sm mr-2"></span>Generating...';
        
        try {
            const response = await RedditLeadGen.api.post(`/leads/${leadId}/generate-response`);
            
            // Update response area
            const responseArea = modal.querySelector('.bg-blue-50');
            responseArea.innerHTML = `
                <p class="text-sm">${response.response}</p>
                <button onclick="RedditLeadGen.copyToClipboard('${response.response}')" 
                        class="btn btn-sm btn-ghost mt-2">
                    <i class="fas fa-copy mr-1"></i>Copy
                </button>
            `;
            
        } finally {
            responseBtn.disabled = false;
            responseBtn.innerHTML = '<i class="fas fa-robot mr-2"></i>Generate Response';
        }
    },
    
    initKeyboardShortcuts: function() {
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + K to focus search
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                document.getElementById('searchLeads')?.focus();
            }
            
            // Ctrl/Cmd + N for new search
            if ((e.ctrlKey || e.metaKey) && e.key === 'n') {
                e.preventDefault();
                document.querySelector('[data-modal="leadSearchModal"]')?.click();
            }
        });
    }
};

// Initialize dashboard when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    if (document.getElementById('dashboard')) {
        Dashboard.init();
    }
});