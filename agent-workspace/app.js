// Configuration - UPDATE THESE VALUES
const CONFIG = {
    // Your AWS Connect instance URL
    ccpUrl: 'https://salesforce-poc-1762819560.my.connect.aws/ccp-v2',

    // API Gateway endpoint for case creation
    apiEndpoint: 'https://216010bix3.execute-api.us-east-1.amazonaws.com/prod/create-case',

    // AWS region
    region: 'us-east-1'
};

// Global state
let currentContact = null;
let customerData = null;

// Initialize AWS Connect Streams
function initializeConnect() {
    const ccpContainer = document.getElementById('ccp');
    
    connect.core.initCCP(ccpContainer, {
        ccpUrl: CONFIG.ccpUrl,
        loginPopup: true,
        loginPopupAutoClose: true,
        softphone: {
            allowFramedSoftphone: true
        }
    });
    
    // Agent state change events
    connect.agent(function(agent) {
        console.log('Agent initialized:', agent.getName());
        updateConnectionStatus(true);
        logActivity(`Agent ${agent.getName()} logged in`);
        
        agent.onStateChange(function(agentStateChange) {
            console.log('Agent state changed:', agentStateChange.newState);
            logActivity(`Agent state: ${agentStateChange.newState}`);
        });
    });
    
    // Contact events
    connect.contact(function(contact) {
        console.log('Contact event:', contact.getContactId());
        currentContact = contact;
        
        contact.onConnecting(function() {
            console.log('Contact connecting');
            logActivity('Incoming call connecting...');
            showCustomerLoading();
        });
        
        contact.onConnected(function() {
            console.log('Contact connected');
            handleContactConnected(contact);
        });
        
        contact.onEnded(function() {
            console.log('Contact ended');
            handleContactEnded();
        });
        
        contact.onError(function(error) {
            console.error('Contact error:', error);
            logActivity('Error: ' + error.message, 'error');
        });
    });
}

// Handle contact connected
function handleContactConnected(contact) {
    const phoneNumber = contact.getInitialConnection().getEndpoint().phoneNumber;
    logActivity(`Call connected from ${phoneNumber}`);

    // Sometimes attributes take a moment to populate, so retry a few times
    let retryCount = 0;
    const maxRetries = 5;

    function checkAttributes() {
        // Get both regular and external attributes
        const attributes = contact.getAttributes();

        console.log(`Attempt ${retryCount + 1}: Getting contact attributes...`);
        console.log('Regular attributes:', attributes);
        console.log('Regular attribute keys:', Object.keys(attributes));

        // Try to get the full contact data which includes external attributes
        const contactData = contact.toSnapshot();
        console.log('Full contact snapshot:', contactData);

        // Check if we have attributes from Lambda (could be in different places)
        let finalAttributes = {};

        // Method 1: Regular attributes
        if (attributes && Object.keys(attributes).length > 0) {
            console.log('✅ Found regular attributes');
            finalAttributes = attributes;
        }

        // Method 2: Check contact snapshot for attributes
        if (contactData && contactData.attributes) {
            console.log('✅ Found attributes in contact snapshot');
            finalAttributes = {...finalAttributes, ...contactData.attributes};
        }

        // Check if we have customer data
        const hasCustomerData = finalAttributes.CustomerName || finalAttributes.CustomerFound;

        if (hasCustomerData) {
            console.log('✅ Customer data found!');
            displayCustomerInfo(phoneNumber, finalAttributes);
            document.getElementById('submit-case').disabled = false;
        } else if (retryCount < maxRetries) {
            console.log(`⏳ No customer data yet, retrying in 500ms... (${retryCount + 1}/${maxRetries})`);
            retryCount++;
            setTimeout(checkAttributes, 500);
        } else {
            console.warn('❌ No customer data found after all retries');
            console.warn('Final attributes object:', finalAttributes);
            displayCustomerInfo(phoneNumber, finalAttributes);
            document.getElementById('submit-case').disabled = false;
        }
    }

    // Start checking for attributes
    checkAttributes();
}

// Handle contact ended
function handleContactEnded() {
    logActivity('Call ended');
    currentContact = null;
    customerData = null;
    
    // Reset UI
    document.getElementById('customer-details').style.display = 'none';
    document.getElementById('no-call').style.display = 'block';
    document.getElementById('submit-case').disabled = true;
    
    // Clear form
    clearCaseForm();
}

// Display customer information
function displayCustomerInfo(phoneNumber, attributes) {
    document.getElementById('no-call').style.display = 'none';
    document.getElementById('customer-loading').style.display = 'none';
    document.getElementById('customer-details').style.display = 'block';

    // Log attributes for debugging
    console.log('=== CUSTOMER INFO DEBUG ===');
    console.log('Phone Number:', phoneNumber);
    console.log('Raw attributes object:', attributes);
    console.log('Attributes type:', typeof attributes);
    console.log('Attributes keys:', Object.keys(attributes));
    console.log('CustomerFound raw value:', attributes.CustomerFound);
    console.log('CustomerFound type:', typeof attributes.CustomerFound);
    console.log('CustomerName raw value:', attributes.CustomerName);
    console.log('=========================');

    // Parse customer data from attributes
    // AWS Connect stores all attributes as strings, so check for both boolean and string values
    // Also check if attributes object is empty
    const hasAttributes = attributes && Object.keys(attributes).length > 0;

    let customerFound = false;
    let customerName = 'Unknown';
    let customerEmail = '-';
    let customerAccount = '-';
    let contactId = '-';
    let accountId = '-';

    if (hasAttributes) {
        // Check CustomerFound - can be boolean true, string "true", or string "True"
        const foundValue = attributes.CustomerFound;
        customerFound = foundValue === true ||
                       foundValue === 'true' ||
                       foundValue === 'True' ||
                       foundValue === 'TRUE';

        customerName = attributes.CustomerName || 'Unknown';
        customerEmail = attributes.CustomerEmail || '-';
        customerAccount = attributes.AccountName || attributes.CustomerAccount || '-';
        contactId = attributes.ContactId || '-';
        accountId = attributes.AccountId || '-';

        console.log('Parsed customerFound:', customerFound);
    } else {
        console.warn('No attributes found! Attributes object is empty or null');
        logActivity('Warning: No customer attributes received from Lambda', 'warning');
    }

    // Store customer data
    customerData = {
        phoneNumber: phoneNumber,
        found: customerFound,
        name: customerName,
        email: customerEmail,
        account: customerAccount,
        contactId: contactId,
        accountId: accountId
    };

    // Update UI
    document.getElementById('customer-phone').textContent = phoneNumber;
    document.getElementById('customer-name').textContent = customerName;
    document.getElementById('customer-email').textContent = customerEmail;
    document.getElementById('customer-account').textContent = customerAccount;
    document.getElementById('customer-contact-id').textContent = contactId;
    document.getElementById('customer-account-id').textContent = accountId;

    // Show warning if customer not found
    if (!customerFound) {
        document.getElementById('customer-not-found').style.display = 'block';
        logActivity('Customer not found in Salesforce', 'warning');
    } else {
        document.getElementById('customer-not-found').style.display = 'none';
        logActivity(`Customer found: ${customerName}`, 'success');
    }
}

// Show customer loading state
function showCustomerLoading() {
    document.getElementById('no-call').style.display = 'none';
    document.getElementById('customer-details').style.display = 'none';
    document.getElementById('customer-loading').style.display = 'block';
}

// Update connection status
function updateConnectionStatus(connected) {
    const statusEl = document.getElementById('connection-status');
    if (connected) {
        statusEl.textContent = 'Connected';
        statusEl.className = 'status-connected';
    } else {
        statusEl.textContent = 'Disconnected';
        statusEl.className = 'status-disconnected';
    }
}

// Log activity
function logActivity(message, type = 'info') {
    const activityLog = document.getElementById('activity-log');
    const timestamp = new Date().toLocaleTimeString();
    
    // Remove placeholder message
    const placeholder = activityLog.querySelector('.info-message');
    if (placeholder) {
        placeholder.remove();
    }
    
    const activityItem = document.createElement('div');
    activityItem.className = 'activity-item';
    activityItem.innerHTML = `
        <div class="timestamp">${timestamp}</div>
        <div class="message">${message}</div>
    `;
    
    activityLog.insertBefore(activityItem, activityLog.firstChild);
    
    // Keep only last 10 items
    while (activityLog.children.length > 10) {
        activityLog.removeChild(activityLog.lastChild);
    }
}

// Handle case form submission
document.getElementById('case-form').addEventListener('submit', async function(e) {
    e.preventDefault();
    
    if (!customerData) {
        showError('No active call. Please connect a call first.');
        return;
    }
    
    const formData = {
        subject: document.getElementById('case-subject').value,
        priority: document.getElementById('case-priority').value,
        type: document.getElementById('case-type').value,
        status: document.getElementById('case-status').value,
        origin: document.getElementById('case-origin').value,
        description: document.getElementById('case-description').value,
        notes: document.getElementById('case-notes').value,
        phoneNumber: customerData.phoneNumber,
        contactId: customerData.contactId !== '-' ? customerData.contactId : null,
        accountId: customerData.accountId !== '-' ? customerData.accountId : null,
        connectContactId: currentContact ? currentContact.getContactId() : null
    };
    
    await createCase(formData);
});

// Create case via API
async function createCase(caseData) {
    const submitBtn = document.getElementById('submit-case');
    submitBtn.disabled = true;
    submitBtn.textContent = 'Creating Case...';
    
    hideMessages();
    
    try {
        const response = await fetch(CONFIG.apiEndpoint, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(caseData)
        });
        
        const result = await response.json();
        
        if (response.ok && result.caseId) {
            showSuccess(result.caseId);
            logActivity(`Case created: ${result.caseId}`, 'success');
            clearCaseForm();
        } else {
            throw new Error(result.error || 'Failed to create case');
        }
    } catch (error) {
        console.error('Error creating case:', error);
        showError(error.message);
        logActivity(`Error creating case: ${error.message}`, 'error');
    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Create Case in Salesforce';
    }
}

// Show success message
function showSuccess(caseId) {
    document.getElementById('created-case-id').textContent = caseId;
    document.getElementById('case-success').style.display = 'block';
    
    setTimeout(() => {
        document.getElementById('case-success').style.display = 'none';
    }, 10000);
}

// Show error message
function showError(message) {
    document.getElementById('error-message').textContent = message;
    document.getElementById('case-error').style.display = 'block';
}

// Hide messages
function hideMessages() {
    document.getElementById('case-success').style.display = 'none';
    document.getElementById('case-error').style.display = 'none';
}

// Clear case form
function clearCaseForm() {
    document.getElementById('case-form').reset();
    hideMessages();
}

// Clear form button
document.getElementById('clear-form').addEventListener('click', clearCaseForm);

// Initialize on page load
window.addEventListener('load', function() {
    console.log('Initializing AWS Connect Agent Workspace...');
    initializeConnect();
});

