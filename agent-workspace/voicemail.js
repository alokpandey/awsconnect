// Configuration
const CONFIG = {
    ccpUrl: 'https://salesforce-poc-1762819560.my.connect.aws/ccp-v2',
    apiEndpoint: 'https://c1rahhk284.execute-api.us-east-1.amazonaws.com/Prod/voicemail/',
    region: 'us-east-1'
};

// Global state
let allVoicemails = [];
let currentFilter = 'ALL';
let agentConnected = false;

// Initialize CCP
window.addEventListener('load', function() {
    console.log('Initializing CCP...');
    
    const ccpContainer = document.getElementById('ccp');
    
    connect.core.initCCP(ccpContainer, {
        ccpUrl: CONFIG.ccpUrl,
        loginPopup: true,
        loginPopupAutoClose: true,
        softphone: {
            allowFramedSoftphone: true
        }
    });

    // Agent events
    connect.agent(function(agent) {
        console.log('Agent connected:', agent.getName());
        agentConnected = true;
        
        // Load voicemails when agent connects
        loadVoicemails();
        
        // Auto-refresh every 30 seconds
        setInterval(loadVoicemails, 30000);
    });

    // Contact events
    connect.contact(function(contact) {
        console.log('Contact event:', contact.getContactId());
    });
});

// Load voicemails from API
async function loadVoicemails() {
    console.log('Loading voicemails...');
    
    try {
        const response = await fetch(CONFIG.apiEndpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                Details: {
                    Parameters: {
                        EventType: 'LIST',
                        Status: currentFilter
                    }
                }
            })
        });

        const data = await response.json();
        console.log('Voicemails loaded:', data);

        if (data.Voicemails) {
            allVoicemails = data.Voicemails;
            renderVoicemails();
            updateCounts();
        } else {
            console.error('No voicemails in response');
            showEmptyState();
        }
    } catch (error) {
        console.error('Error loading voicemails:', error);
        showError('Failed to load voicemails. Please try again.');
    }
}

// Render voicemails
function renderVoicemails() {
    const listContainer = document.getElementById('voicemail-list');
    
    // Filter voicemails
    let filteredVoicemails = allVoicemails;
    if (currentFilter !== 'ALL') {
        filteredVoicemails = allVoicemails.filter(vm => vm.Status === currentFilter);
    }

    if (filteredVoicemails.length === 0) {
        showEmptyState();
        return;
    }

    // Render voicemail cards
    listContainer.innerHTML = filteredVoicemails.map(vm => createVoicemailCard(vm)).join('');
}

// Create voicemail card HTML
function createVoicemailCard(voicemail) {
    const timestamp = new Date(voicemail.Timestamp * 1000);
    const formattedDate = timestamp.toLocaleString();
    const statusClass = voicemail.Status.toLowerCase().replace('_', '-');
    
    return `
        <div class="voicemail-card ${statusClass}">
            <div class="voicemail-header">
                <div class="caller-info">
                    <h3>${voicemail.CustomerName || 'Unknown Caller'}</h3>
                    <p>${voicemail.CallerPhone}</p>
                </div>
                <span class="status-badge ${statusClass}">${voicemail.Status.replace('_', ' ')}</span>
            </div>

            <div class="voicemail-details">
                <div class="detail-item">
                    <span class="detail-label">Date & Time</span>
                    <span class="detail-value">${formattedDate}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Account</span>
                    <span class="detail-value">${voicemail.AccountName || 'N/A'}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Email</span>
                    <span class="detail-value">${voicemail.CustomerEmail || 'N/A'}</span>
                </div>
                <div class="detail-item">
                    <span class="detail-label">Voicemail ID</span>
                    <span class="detail-value">${voicemail.VoicemailId.substring(0, 8)}...</span>
                </div>
            </div>

            ${voicemail.RecordingLocation ? `
                <div class="audio-player">
                    <audio controls preload="none" id="audio-${voicemail.VoicemailId}">
                        <source src="${voicemail.RecordingUrl || '#'}" type="audio/wav">
                        Your browser does not support the audio element.
                    </audio>
                </div>
            ` : '<p style="color: #999; font-style: italic;">Recording not available</p>'}

            <div class="voicemail-actions">
                ${voicemail.Status === 'NEW' ? `
                    <button class="btn btn-primary" onclick="markAsListened('${voicemail.VoicemailId}')">
                        ✓ Mark as Listened
                    </button>
                ` : ''}
                ${voicemail.Status !== 'CALLED_BACK' ? `
                    <button class="btn btn-success" onclick="callBack('${voicemail.CallerPhone}', '${voicemail.VoicemailId}')">
                        📞 Call Back
                    </button>
                ` : ''}
                <button class="btn btn-secondary" onclick="viewDetails('${voicemail.VoicemailId}')">
                    📋 View Details
                </button>
            </div>

            ${voicemail.Notes ? `
                <div style="margin-top: 15px; padding: 10px; background: #f8f9fa; border-radius: 4px;">
                    <strong>Notes:</strong> ${voicemail.Notes}
                </div>
            ` : ''}
        </div>
    `;
}

// Mark voicemail as listened
async function markAsListened(voicemailId) {
    console.log('Marking as listened:', voicemailId);
    
    try {
        const response = await fetch(CONFIG.apiEndpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                Details: {
                    Parameters: {
                        EventType: 'UPDATE',
                        VoicemailId: voicemailId,
                        Action: 'LISTENED'
                    }
                }
            })
        });

        const data = await response.json();
        console.log('Update response:', data);

        if (data.Updated) {
            // Reload voicemails
            await loadVoicemails();
        } else {
            alert('Failed to update voicemail status');
        }
    } catch (error) {
        console.error('Error updating voicemail:', error);
        alert('Failed to update voicemail. Please try again.');
    }
}

// Call back customer
async function callBack(phoneNumber, voicemailId) {
    console.log('Calling back:', phoneNumber);
    
    if (!agentConnected) {
        alert('Please log in to the CCP first');
        return;
    }

    // In a real implementation, you would use AWS Connect API to initiate outbound call
    // For now, we'll just mark it as called back
    const confirmed = confirm(`Call ${phoneNumber}?\n\nNote: You'll need to manually dial this number using the CCP. After the call, this voicemail will be marked as "Called Back".`);
    
    if (confirmed) {
        try {
            const response = await fetch(CONFIG.apiEndpoint, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    Details: {
                        Parameters: {
                            EventType: 'UPDATE',
                            VoicemailId: voicemailId,
                            Action: 'CALLED_BACK',
                            Notes: `Called back on ${new Date().toLocaleString()}`
                        }
                    }
                })
            });

            const data = await response.json();
            console.log('Update response:', data);

            if (data.Updated) {
                // Reload voicemails
                await loadVoicemails();
                alert('Voicemail marked as called back. Please dial the number using the CCP.');
            } else {
                alert('Failed to update voicemail status');
            }
        } catch (error) {
            console.error('Error updating voicemail:', error);
            alert('Failed to update voicemail. Please try again.');
        }
    }
}

// View voicemail details
function viewDetails(voicemailId) {
    const voicemail = allVoicemails.find(vm => vm.VoicemailId === voicemailId);
    if (voicemail) {
        alert(`Voicemail Details:\n\n` +
              `ID: ${voicemail.VoicemailId}\n` +
              `Caller: ${voicemail.CustomerName}\n` +
              `Phone: ${voicemail.CallerPhone}\n` +
              `Email: ${voicemail.CustomerEmail}\n` +
              `Account: ${voicemail.AccountName}\n` +
              `Status: ${voicemail.Status}\n` +
              `Received: ${new Date(voicemail.Timestamp * 1000).toLocaleString()}\n` +
              `${voicemail.ListenedAt ? `Listened: ${new Date(voicemail.ListenedAt * 1000).toLocaleString()}\n` : ''}` +
              `${voicemail.CalledBackAt ? `Called Back: ${new Date(voicemail.CalledBackAt * 1000).toLocaleString()}\n` : ''}` +
              `${voicemail.Notes ? `Notes: ${voicemail.Notes}` : ''}`
        );
    }
}

// Update counts
function updateCounts() {
    const counts = {
        all: allVoicemails.length,
        new: allVoicemails.filter(vm => vm.Status === 'NEW').length,
        listened: allVoicemails.filter(vm => vm.Status === 'LISTENED').length,
        calledBack: allVoicemails.filter(vm => vm.Status === 'CALLED_BACK').length
    };

    document.getElementById('count-all').textContent = counts.all;
    document.getElementById('count-new').textContent = counts.new;
    document.getElementById('count-listened').textContent = counts.listened;
    document.getElementById('count-called-back').textContent = counts.calledBack;
}

// Show empty state
function showEmptyState() {
    const listContainer = document.getElementById('voicemail-list');
    listContainer.innerHTML = `
        <div class="empty-state">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z" />
            </svg>
            <h2>No Voicemails</h2>
            <p>There are no ${currentFilter === 'ALL' ? '' : currentFilter.toLowerCase().replace('_', ' ')} voicemails at this time.</p>
        </div>
    `;
}

// Show error
function showError(message) {
    const listContainer = document.getElementById('voicemail-list');
    listContainer.innerHTML = `
        <div class="empty-state">
            <h2>Error</h2>
            <p>${message}</p>
            <button class="btn btn-primary" onclick="loadVoicemails()" style="margin-top: 20px;">Try Again</button>
        </div>
    `;
}

// Filter button handlers
document.addEventListener('DOMContentLoaded', function() {
    const filterButtons = document.querySelectorAll('.filter-btn');
    
    filterButtons.forEach(button => {
        button.addEventListener('click', function() {
            // Remove active class from all buttons
            filterButtons.forEach(btn => btn.classList.remove('active'));
            
            // Add active class to clicked button
            this.classList.add('active');
            
            // Update filter
            currentFilter = this.dataset.filter;
            
            // Re-render voicemails
            renderVoicemails();
        });
    });
});

