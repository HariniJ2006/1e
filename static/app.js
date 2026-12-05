// Global State
let vehicles = [];
let historyLogs = [];
let isOnline = false;
let currentTab = "dashboard";

// Three.js instances
let scene, camera, renderer, carGroup;
let isSpinning = true;
const targetRotation = { x: 0, y: 0 };
let mousePressed = false;
let previousMousePosition = { x: 0, y: 0 };

// =====================================================================
// INITIALIZATION & TAB CONTROLS
// =====================================================================

document.addEventListener("DOMContentLoaded", () => {
    // Initial UI setups
    updateLiveDate();
    initThreeJS();
    setupEventListeners();
    
    // Fetch initial data
    loadAllData();
});

function updateLiveDate() {
    const options = { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' };
    document.getElementById("live-date").innerText = new Date().toLocaleDateString("en-US", options);
}

function setupEventListeners() {
    // Tab switching
    const navItems = document.querySelectorAll(".nav-item");
    navItems.forEach(item => {
        item.addEventListener("click", (e) => {
            e.preventDefault();
            const tabId = item.getAttribute("data-tab");
            switchTab(tabId);
        });
    });

    // Button controls
    document.getElementById("btn-spin").addEventListener("click", toggleAutoRotate);
    document.getElementById("btn-reset").addEventListener("click", resetCamera);
    document.getElementById("btn-refresh").addEventListener("click", loadAllData);
    
    // Forms
    document.getElementById("form-register-vehicle").addEventListener("submit", handleRegisterVehicle);
    document.getElementById("form-update-service").addEventListener("submit", handleUpdateService);
    
    // Search
    document.getElementById("btn-search-trigger").addEventListener("click", handleSearch);
    document.getElementById("search-input").addEventListener("keypress", (e) => {
        if (e.key === "Enter") handleSearch();
    });
}

function switchTab(tabId) {
    currentTab = tabId;
    
    // Update nav active state
    document.querySelectorAll(".nav-item").forEach(item => {
        if (item.getAttribute("data-tab") === tabId) {
            item.classList.add("active");
        } else {
            item.classList.remove("active");
        }
    });

    // Update panel visibility
    document.querySelectorAll(".tab-panel").forEach(panel => {
        if (panel.id === `tab-${tabId}`) {
            panel.classList.add("active");
        } else {
            panel.classList.remove("active");
        }
    });

    // Update page title
    const titles = {
        dashboard: "Dashboard",
        register: "Register Vehicle",
        update: "Update Service Status",
        search: "Search Vehicle",
        history: "Service History Logs"
    };
    document.getElementById("page-title").innerText = titles[tabId] || "AutoKeep";
    
    // Specific tab triggers
    if (tabId === "update") {
        populateVehicleDropdown();
    }
}

// =====================================================================
// DUAL-MODE DATA SYNCHRONIZATION
// =====================================================================

async function loadAllData() {
    try {
        // Attempt connection to Flask REST API
        const response = await fetch("/api/vehicles");
        if (response.ok) {
            vehicles = await response.json();
            
            // Also fetch history
            const historyResponse = await fetch("/api/vehicles/ALL/history"); // Custom route, but let's just construct global history
            // Wait, we can fetch global history by requesting vehicles, then their histories, or querying a global history.
            // Let's implement global history fetch by parsing all history files, or since we have a history.csv,
            // let's fetch a list of all history from the backend. Wait, let's look at app.py:
            // there is no global history endpoint, but we can call a general history reader endpoint,
            // or we can fetch histories for each vehicle, or we can just ask the backend for general logs.
            // Let's check if we can query history for all vehicles. Actually, let's load all logs:
            // We can retrieve global history from a simpler endpoint, or fetch for each vehicle,
            // or since we keep vehicles data formatted with count, we can load individual history on request.
            // For general listings, let's make an endpoint in app.py if needed, or we can load logs dynamically!
            // Wait, does app.py have global history? Let's check:
            // app.route("/api/vehicles/<vehicle_number>/history") handles it. If vehicle_number is "ALL" or similar?
            // Yes, app.py has:
            // @app.route("/api/vehicles/<vehicle_number>/history")
            // where we filter by vehicle_number. If we pass "ALL" to it, does it return all?
            // In app.py: "filtered = [r for r in history if r['VehicleNumber'].strip().upper() == v_num]"
            // If v_num is "ALL", it won't return anything since no vehicle is named "ALL".
            // But wait, we can fetch histories for each vehicle, or we can fetch local storage history, or let's create a global history list.
            // Let's make a quick adjustment or fetch history individually.
            // Better: we can request history for each registered vehicle and join them! That is standard and robust.
            
            historyLogs = [];
            for (let v of vehicles) {
                const hRes = await fetch(`/api/vehicles/${v.VehicleNumber}/history`);
                if (hRes.ok) {
                    const hData = await hRes.ok ? await hRes.json() : [];
                    // Add Owner name for global history display
                    hData.forEach(item => {
                        item.OwnerName = v.OwnerName;
                    });
                    historyLogs = historyLogs.concat(hData);
                }
            }
            
            isOnline = true;
            document.querySelector(".status-indicator").style.display = "flex";
            document.querySelector(".fallback-mode-badge").style.display = "none";
        } else {
            throw new Error("Backend response error");
        }
    } catch (e) {
        console.warn("Flask Backend offline or error. Falling back to Local Storage.", e);
        loadLocalData();
    }
    
    updateUI();
}

function loadLocalData() {
    isOnline = false;
    document.querySelector(".status-indicator").style.display = "none";
    document.querySelector(".fallback-mode-badge").style.display = "flex";
    
    // Load from LocalStorage
    const localVehicles = localStorage.getItem("vehicles");
    const localHistory = localStorage.getItem("history");
    
    vehicles = localVehicles ? JSON.parse(localVehicles) : [];
    historyLogs = localHistory ? JSON.parse(localHistory) : [];
    
    // Recalculate states since it's local
    vehicles = vehicles.map(v => {
        const calcs = calculateServiceDates(v.LastServiceDate);
        const remDays = calcs.remainingDays;
        const status = calcs.status;
        const totalServices = historyLogs.filter(h => h.VehicleNumber.toUpperCase() === v.VehicleNumber.toUpperCase()).length;
        return {
            ...v,
            NextServiceDate: calcs.nextServiceDate,
            RemainingDays: remDays,
            Status: status,
            TotalServices: totalServices
        };
    });
}

function saveLocalData() {
    localStorage.setItem("vehicles", JSON.stringify(vehicles));
    localStorage.setItem("history", JSON.stringify(historyLogs));
}

// =====================================================================
// DATA CALCULATIONS & VALIDATIONS
// =====================================================================

function calculateServiceDates(lastServiceDateStr) {
    const lastDate = new Date(lastServiceDateStr);
    const nextDate = new Date(lastDate.getTime() + (90 * 24 * 60 * 60 * 1000)); // +90 days
    
    const yyyy = nextDate.getFullYear();
    const mm = String(nextDate.getMonth() + 1).padStart(2, '0');
    const dd = String(nextDate.getDate()).padStart(2, '0');
    const nextServiceDate = `${yyyy}-${mm}-${dd}`;
    
    const today = new Date();
    // Normalize times to compare dates only
    today.setHours(0,0,0,0);
    nextDate.setHours(0,0,0,0);
    
    const diffTime = nextDate.getTime() - today.getTime();
    const remainingDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    
    let status = "";
    if (remainingDays > 0) {
        status = `Due in ${remainingDays} days`;
    } else if (remainingDays === 0) {
        status = "Due Today";
    } else {
        status = "Overdue";
    }
    
    return { nextServiceDate, remainingDays, status };
}

// =====================================================================
// UI RENDERING
// =====================================================================

function updateUI() {
    updateStatistics();
    renderVehicleList();
    renderGlobalHistory();
}

function updateStatistics() {
    document.getElementById("stat-total-vehicles").innerText = vehicles.length;
    
    const overdueCount = vehicles.filter(v => v.Status === "Overdue").length;
    document.getElementById("stat-overdue").innerText = overdueCount;
    
    // Due soon: remaining days between 1 and 7
    const dueSoonCount = vehicles.filter(v => v.RemainingDays > 0 && v.RemainingDays <= 7).length;
    document.getElementById("stat-due-soon").innerText = dueSoonCount;
    
    document.getElementById("stat-serviced").innerText = historyLogs.length;
}

function renderVehicleList() {
    const listContainer = document.getElementById("vehicle-cards-list");
    const emptyState = document.getElementById("vehicles-empty");
    
    listContainer.innerHTML = "";
    
    if (vehicles.length === 0) {
        emptyState.style.display = "flex";
        return;
    }
    
    emptyState.style.display = "none";
    
    vehicles.forEach(v => {
        const perspectiveDiv = document.createElement("div");
        perspectiveDiv.className = "vehicle-card-perspective";
        
        let statusClass = "green";
        if (v.Status === "Overdue") statusClass = "red";
        else if (v.Status === "Due Today" || (v.RemainingDays > 0 && v.RemainingDays <= 7)) statusClass = "orange";
        
        perspectiveDiv.innerHTML = `
            <div class="vehicle-card" data-vehicle="${v.VehicleNumber}">
                <div class="v-card-header">
                    <span class="v-card-number">${v.VehicleNumber}</span>
                    <span class="v-card-type-badge">${v.VehicleType}</span>
                </div>
                <div class="v-card-body">
                    <div class="v-card-row">
                        <span>Owner:</span>
                        <strong>${v.OwnerName}</strong>
                    </div>
                    <div class="v-card-row">
                        <span>Last Service:</span>
                        <strong>${v.LastServiceDate}</strong>
                    </div>
                    <div class="v-card-row">
                        <span>Next Service:</span>
                        <strong>${v.NextServiceDate}</strong>
                    </div>
                    <div class="v-card-row">
                        <span>Services Logged:</span>
                        <strong>${v.TotalServices}</strong>
                    </div>
                </div>
                <div class="v-card-footer">
                    <span class="v-status-badge ${statusClass}">${v.Status}</span>
                    <div class="v-card-actions">
                        <button class="btn-card-action btn-sms" title="Send SMS" data-id="${v.VehicleNumber}">
                            <i class="fa-solid fa-comment-sms"></i>
                        </button>
                        <button class="btn-card-action btn-pdf" title="Generate PDF" data-id="${v.VehicleNumber}">
                            <i class="fa-solid fa-file-pdf"></i>
                        </button>
                    </div>
                </div>
            </div>
        `;
        
        listContainer.appendChild(perspectiveDiv);
        
        // Add 3D Tilt Effect
        const card = perspectiveDiv.querySelector(".vehicle-card");
        setup3DTilt(perspectiveDiv, card);
    });
    
    // Register actions
    document.querySelectorAll(".btn-sms").forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            sendSMSAlert(btn.getAttribute("data-id"));
        });
    });
    
    document.querySelectorAll(".btn-pdf").forEach(btn => {
        btn.addEventListener("click", (e) => {
            e.stopPropagation();
            exportPDFReport(btn.getAttribute("data-id"));
        });
    });

    document.querySelectorAll(".vehicle-card").forEach(card => {
        card.addEventListener("click", () => {
            const vNum = card.getAttribute("data-vehicle");
            document.getElementById("search-input").value = vNum;
            switchTab("search");
            handleSearch();
        });
    });
}

function renderGlobalHistory() {
    const historyRows = document.getElementById("global-history-rows");
    historyRows.innerHTML = "";
    
    // Sort global history by date descending
    const sorted = [...historyLogs].sort((a, b) => new Date(b.ServiceDate) - new Date(a.ServiceDate));
    
    if (sorted.length === 0) {
        historyRows.innerHTML = `<tr><td colspan="4" style="text-align: center; color: var(--text-secondary);">No services completed yet.</td></tr>`;
        return;
    }
    
    sorted.forEach(h => {
        const row = document.createElement("tr");
        row.innerHTML = `
            <td><strong>${h.VehicleNumber}</strong></td>
            <td>${h.OwnerName || "Registered Owner"}</td>
            <td>${h.ServiceDate}</td>
            <td>Routine service completed</td>
        `;
        historyRows.appendChild(row);
    });
}

function populateVehicleDropdown() {
    const dropdown = document.getElementById("update-vehicle-number");
    dropdown.innerHTML = '<option value="" disabled selected>Select vehicle</option>';
    
    vehicles.forEach(v => {
        const opt = document.createElement("option");
        opt.value = v.VehicleNumber;
        opt.innerText = `${v.VehicleNumber} (${v.OwnerName})`;
        dropdown.appendChild(opt);
    });
}

// =====================================================================
// FORM SUBMISSION HANDLERS
// =====================================================================

async function handleRegisterVehicle(e) {
    e.preventDefault();
    
    const v_num = document.getElementById("reg-vehicle-number").value.trim().toUpperCase();
    const owner_name = document.getElementById("reg-owner-name").value.trim();
    const v_type = document.getElementById("reg-vehicle-type").value;
    const phone = document.getElementById("reg-phone-number").value.trim();
    const last_service = document.getElementById("reg-last-service").value;
    
    // Phone validation
    const cleanPhone = phone.replace(/[^0-9+-]/g, '');
    const digitCount = cleanPhone.replace(/[^0-9]/g, '').length;
    if (digitCount < 7) {
        showModal("Validation Error", "Please enter a valid phone number containing at least 7 digits.");
        return;
    }
    
    const submitBtn = document.getElementById("btn-submit-reg");
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Processing...';
    
    if (isOnline) {
        try {
            const res = await fetch("/api/vehicles", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    VehicleNumber: v_num,
                    OwnerName: owner_name,
                    VehicleType: v_type,
                    PhoneNumber: cleanPhone,
                    LastServiceDate: last_service
                })
            });
            
            const result = await res.json();
            if (res.ok) {
                showModal("Registration Successful", `Vehicle ${v_num} has been successfully added to the database.`);
                document.getElementById("form-register-vehicle").reset();
                loadAllData();
                switchTab("dashboard");
            } else {
                showModal("Error Registering Vehicle", result.error || "Something went wrong.");
            }
        } catch (err) {
            showModal("Network Error", "Unable to communicate with the Flask server. Attempting offline fallback.");
            isOnline = false;
        }
    }
    
    if (!isOnline) {
        // Check duplicate locally
        const duplicate = vehicles.some(v => v.VehicleNumber.toUpperCase() === v_num);
        if (duplicate) {
            showModal("Duplicate Error", `Vehicle number '${v_num}' is already registered in offline database.`);
            submitBtn.disabled = false;
            submitBtn.innerHTML = '<i class="fa-solid fa-circle-check"></i> Register & Initialize Vehicle';
            return;
        }
        
        const calcs = calculateServiceDates(last_service);
        const newVehicle = {
            VehicleNumber: v_num,
            OwnerName: owner_name,
            VehicleType: v_type,
            PhoneNumber: cleanPhone,
            LastServiceDate: last_service,
            NextServiceDate: calcs.nextServiceDate,
            RemainingDays: calcs.remainingDays,
            Status: calcs.status,
            TotalServices: 0
        };
        
        vehicles.push(newVehicle);
        saveLocalData();
        showModal("Offline Registration Successful", `Vehicle ${v_num} registered in Local Storage successfully!`);
        document.getElementById("form-register-vehicle").reset();
        updateUI();
        switchTab("dashboard");
    }
    
    submitBtn.disabled = false;
    submitBtn.innerHTML = '<i class="fa-solid fa-circle-check"></i> Register & Initialize Vehicle';
}

async function handleUpdateService(e) {
    e.preventDefault();
    
    const v_num = document.getElementById("update-vehicle-number").value;
    const service_date = document.getElementById("update-service-date").value;
    
    const vehicle = vehicles.find(v => v.VehicleNumber === v_num);
    if (!vehicle) return;
    
    // Date validation: service date cannot be older than last service date
    const prev = new Date(vehicle.LastServiceDate);
    const curr = new Date(service_date);
    if (curr < prev) {
        showModal("Validation Error", `Service date cannot be before the previous service date (${vehicle.LastServiceDate}).`);
        return;
    }
    
    const submitBtn = document.getElementById("btn-submit-update");
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Processing...';
    
    if (isOnline) {
        try {
            const res = await fetch("/api/service", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    VehicleNumber: v_num,
                    ServiceDate: service_date
                })
            });
            const result = await res.json();
            if (res.ok) {
                showModal("Service Logged", `Updated service date for ${v_num} successfully.`);
                document.getElementById("form-update-service").reset();
                loadAllData();
                switchTab("dashboard");
            } else {
                showModal("Error Logging Service", result.error || "Backend error.");
            }
        } catch (err) {
            showModal("Network Error", "Unable to communicate with the Flask server. Attempting offline fallback.");
            isOnline = false;
        }
    }
    
    if (!isOnline) {
        // Update vehicle locally
        const calcs = calculateServiceDates(service_date);
        
        vehicles = vehicles.map(v => {
            if (v.VehicleNumber === v_num) {
                return {
                    ...v,
                    LastServiceDate: service_date,
                    NextServiceDate: calcs.nextServiceDate,
                    RemainingDays: calcs.remainingDays,
                    Status: calcs.status,
                    TotalServices: v.TotalServices + 1
                };
            }
            return v;
        });
        
        historyLogs.push({
            VehicleNumber: v_num,
            ServiceDate: service_date,
            OwnerName: vehicle.OwnerName
        });
        
        saveLocalData();
        showModal("Offline Service Logged", `Service logged successfully in local database for ${v_num}.`);
        document.getElementById("form-update-service").reset();
        updateUI();
        switchTab("dashboard");
    }
    
    submitBtn.disabled = false;
    submitBtn.innerHTML = '<i class="fa-solid fa-floppy-disk"></i> Log Service Completed';
}

// =====================================================================
// SEARCH IMPLEMENTATION
// =====================================================================

async function handleSearch() {
    const v_num = document.getElementById("search-input").value.trim().toUpperCase();
    if (!v_num) {
        showModal("Search Error", "Please enter a vehicle number.");
        return;
    }
    
    const resultContainer = document.getElementById("search-result");
    const found = vehicles.find(v => v.VehicleNumber.toUpperCase() === v_num);
    
    if (!found) {
        resultContainer.style.display = "none";
        showModal("Search Result", `Vehicle '${v_num}' was not found in the directory.`);
        return;
    }
    
    // Fill vehicle specs
    document.getElementById("res-vehicle-number").innerText = found.VehicleNumber;
    document.getElementById("res-owner").innerText = `Owner: ${found.OwnerName}`;
    document.getElementById("res-type").innerText = found.VehicleType;
    document.getElementById("res-phone").innerText = found.PhoneNumber;
    document.getElementById("res-last").innerText = found.LastServiceDate;
    document.getElementById("res-next").innerText = found.NextServiceDate;
    document.getElementById("res-total-count").innerText = found.TotalServices;
    
    // Display remaining days
    const daysLeft = found.RemainingDays;
    const daysCounter = document.getElementById("res-days");
    daysCounter.innerText = daysLeft;
    
    const gauge = document.querySelector(".status-gauge");
    gauge.className = "status-gauge"; // Reset
    
    const badge = document.getElementById("res-status");
    badge.className = "status-badge"; // Reset
    badge.innerText = found.Status;
    
    if (found.Status === "Overdue") {
        gauge.classList.add("red");
        badge.classList.add("red");
    } else if (found.Status === "Due Today" || (found.RemainingDays > 0 && found.RemainingDays <= 7)) {
        gauge.classList.add("orange");
        badge.classList.add("orange");
    } else {
        gauge.classList.add("green");
        badge.classList.add("green");
    }
    
    // Action trigger linking
    document.getElementById("btn-search-sms").onclick = () => sendSMSAlert(found.VehicleNumber);
    document.getElementById("btn-search-pdf").onclick = () => exportPDFReport(found.VehicleNumber);
    
    // Load history rows
    const historyRows = document.getElementById("search-history-rows");
    historyRows.innerHTML = "";
    
    const vHistory = historyLogs.filter(h => h.VehicleNumber.toUpperCase() === v_num);
    vHistory.sort((a,b) => new Date(b.ServiceDate) - new Date(a.ServiceDate));
    
    if (vHistory.length === 0) {
        historyRows.innerHTML = `<tr><td colspan="3" style="text-align: center; color: var(--text-secondary);">No completed services found.</td></tr>`;
    } else {
        vHistory.forEach((h, idx) => {
            const row = document.createElement("tr");
            row.innerHTML = `
                <td>${idx + 1}</td>
                <td><strong>${h.ServiceDate}</strong></td>
                <td>Routine Service Maintenance Completed</td>
            `;
            historyRows.appendChild(row);
        });
    }
    
    resultContainer.style.display = "block";
}

// =====================================================================
// SMS & PDF FILE TRIGGERS
// =====================================================================

async function sendSMSAlert(vehicleNumber) {
    const vehicle = vehicles.find(v => v.VehicleNumber === vehicleNumber);
    if (!vehicle) return;
    
    if (isOnline) {
        try {
            const res = await fetch(`/api/vehicles/${vehicleNumber}/sms`, { method: "POST" });
            const result = await res.json();
            if (res.ok) {
                showModal("SMS Dispatch", result.message);
            } else {
                showModal("Twilio Dispatch Failed", result.error || "An error occurred.");
            }
        } catch (e) {
            showModal("Network Error", "Unable to trigger server SMS dispatch. Simulating sending locally.");
            simulateSMS(vehicle);
        }
    } else {
        simulateSMS(vehicle);
    }
}

function simulateSMS(v) {
    const msg = `Hi ${v.OwnerName}, your vehicle ${v.VehicleNumber} is due for service on ${v.NextServiceDate}. Status: ${v.Status}. Please schedule a service!`;
    console.log(`[SMS SIMULATION] To: ${v.PhoneNumber}\nBody: ${msg}`);
    showModal("SMS Notification (Local Simulator)", 
        `SMS sent successfully (Simulated)!\n\n` +
        `<strong>To:</strong> ${v.PhoneNumber}<br>` +
        `<strong>Message:</strong> "${msg}"`
    );
}

async function exportPDFReport(vehicleNumber) {
    const vehicle = vehicles.find(v => v.VehicleNumber === vehicleNumber);
    if (!vehicle) return;
    
    if (isOnline) {
        try {
            showModal("Report Generation", "Creating PDF report on server. Please wait...");
            const res = await fetch(`/api/vehicles/${vehicleNumber}/report`, { method: "POST" });
            const result = await res.json();
            if (res.ok) {
                // Open file in new tab
                window.open(result.download_url, "_blank");
                showModal("PDF Generated", `Report generated successfully. Open PDF: <a href="${result.download_url}" target="_blank" style="color: var(--accent-blue);">Download Report</a>`);
            } else {
                showModal("PDF Export Failed", result.error || "Server could not compile PDF.");
            }
        } catch (e) {
            showModal("Network Error", "Cannot reach Flask backend for PDF generation. Simulating local print report.");
            simulateLocalPrint(vehicle);
        }
    } else {
        simulateLocalPrint(vehicle);
    }
}

function simulateLocalPrint(v) {
    const vHistory = historyLogs.filter(h => h.VehicleNumber.toUpperCase() === v.VehicleNumber.toUpperCase());
    vHistory.sort((a,b) => new Date(b.ServiceDate) - new Date(a.ServiceDate));
    
    let historyStr = "";
    if (vHistory.length === 0) {
        historyStr = "<li>No completed services logged.</li>";
    } else {
        vHistory.forEach((h, idx) => {
            historyStr += `<li>Service #${idx + 1}: Completed on ${h.ServiceDate}</li>`;
        });
    }
    
    const popupContent = `
        <div style="background: white; color: black; padding: 25px; font-family: sans-serif; border-radius: 8px;">
            <h2 style="color: #1A365D; border-bottom: 2px solid #2B6CB0; padding-bottom: 10px; margin-top:0;">VEHICLE SERVICE REPORT</h2>
            <p><strong>Generated Date:</strong> ${new Date().toLocaleDateString()}</p>
            <table style="width: 100%; border-collapse: collapse; margin: 15px 0;">
                <tr style="background: #F7FAFC;"><td style="padding:8px; border:1px solid #E2E8F0;"><strong>Vehicle Number</strong></td><td style="padding:8px; border:1px solid #E2E8F0;">${v.VehicleNumber}</td></tr>
                <tr><td style="padding:8px; border:1px solid #E2E8F0;"><strong>Owner Name</strong></td><td style="padding:8px; border:1px solid #E2E8F0;">${v.OwnerName}</td></tr>
                <tr style="background: #F7FAFC;"><td style="padding:8px; border:1px solid #E2E8F0;"><strong>Type</strong></td><td style="padding:8px; border:1px solid #E2E8F0;">${v.VehicleType}</td></tr>
                <tr><td style="padding:8px; border:1px solid #E2E8F0;"><strong>Contact</strong></td><td style="padding:8px; border:1px solid #E2E8F0;">${v.PhoneNumber}</td></tr>
                <tr style="background: #F7FAFC;"><td style="padding:8px; border:1px solid #E2E8F0;"><strong>Last Service Date</strong></td><td style="padding:8px; border:1px solid #E2E8F0;">${v.LastServiceDate}</td></tr>
                <tr><td style="padding:8px; border:1px solid #E2E8F0;"><strong>Next Service Date</strong></td><td style="padding:8px; border:1px solid #E2E8F0;">${v.NextServiceDate}</td></tr>
                <tr style="background: #F7FAFC;"><td style="padding:8px; border:1px solid #E2E8F0;"><strong>Status</strong></td><td style="padding:8px; border:1px solid #E2E8F0; color:#E53E3E; font-weight:bold;">${v.Status}</td></tr>
            </table>
            <h3>Service History Logs</h3>
            <ul style="margin: 0; padding-left: 20px; line-height: 1.6;">${historyStr}</ul>
            <hr style="margin-top: 25px; border: 0; border-top: 1px solid #E2E8F0;">
            <p style="font-size:10px; color:#A0AEC0; text-align:center;">Local Storage Simulated PDF Export</p>
        </div>
    `;
    
    // Render report in a printable popup window
    const printWindow = window.open("", "_blank", "width=600,height=600");
    printWindow.document.write(`<html><head><title>Service Report - ${v.VehicleNumber}</title></head><body>${popupContent}</body></html>`);
    printWindow.document.close();
    
    // Give options to print
    showModal("Local Report Compilation", "Simulated PDF generated successfully! We've opened the layout in a new tab. You can press Ctrl+P in that tab to print/save as PDF.");
}

// =====================================================================
// THREE.JS 3D INTERACTIVE CAR MODEL
// =====================================================================

function initThreeJS() {
    const container = document.getElementById("canvas3d-container");
    if (!container) return;
    
    // Scene
    scene = new THREE.Scene();
    scene.background = null; // Transparent background
    
    // Camera
    camera = new THREE.PerspectiveCamera(40, container.clientWidth / container.clientHeight, 0.1, 100);
    camera.position.set(0, 3, 10);
    camera.lookAt(0, 0, 0);
    
    // Renderer
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(container.clientWidth, container.clientHeight);
    renderer.setPixelRatio(window.devicePixelRatio);
    renderer.shadowMap.enabled = true;
    container.appendChild(renderer.domElement);
    
    // Lights
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.4);
    scene.add(ambientLight);
    
    const dirLight = new THREE.DirectionalLight(0x3a86ff, 0.8);
    dirLight.position.set(5, 10, 7);
    scene.add(dirLight);
    
    const pointLight = new THREE.PointLight(0xffffff, 0.5);
    pointLight.position.set(-5, 3, -5);
    scene.add(pointLight);
    
    // Build Low-Poly Stylized 3D Car
    carGroup = new THREE.Group();
    
    // Materials
    const bodyMat = new THREE.MeshPhongMaterial({ color: 0x1e3a8a, shininess: 80 });
    const cabinMat = new THREE.MeshPhongMaterial({ color: 0xa5f3fc, transparent: true, opacity: 0.7, shininess: 100 });
    const wheelMat = new THREE.MeshPhongMaterial({ color: 0x1f2937, shininess: 30 });
    const hubMat = new THREE.MeshPhongMaterial({ color: 0x9ca3af });
    const lightMat = new THREE.MeshBasicMaterial({ color: 0xffeb3b });
    const tailMat = new THREE.MeshBasicMaterial({ color: 0xef4444 });
    const exhaustMat = new THREE.MeshPhongMaterial({ color: 0x4b5563 });
    
    // Main Body/Chassis Box
    const bodyGeom = new THREE.BoxGeometry(1.6, 0.5, 3.2);
    const bodyMesh = new THREE.Mesh(bodyGeom, bodyMat);
    bodyMesh.position.y = 0.4;
    bodyMesh.name = "chassis";
    carGroup.add(bodyMesh);
    
    // Cabin Box
    const cabinGeom = new THREE.BoxGeometry(1.2, 0.5, 1.6);
    const cabinMesh = new THREE.Mesh(cabinGeom, cabinMat);
    cabinMesh.position.set(0, 0.85, -0.2);
    cabinMesh.name = "chassis";
    carGroup.add(cabinMesh);
    
    // Wheels (4 cylinders)
    const wheelGeom = new THREE.CylinderGeometry(0.35, 0.35, 0.3, 16);
    wheelGeom.rotateZ(Math.PI / 2); // Make cylinder run horizontally
    
    const hubGeom = new THREE.CylinderGeometry(0.15, 0.15, 0.32, 12);
    hubGeom.rotateZ(Math.PI / 2);
    
    const wheelPositions = [
        [-0.85, 0.35, 1],   // Front Left
        [0.85, 0.35, 1],    // Front Right
        [-0.85, 0.35, -1],  // Rear Left
        [0.85, 0.35, -1]    // Rear Right
    ];
    
    wheelPositions.forEach((pos, idx) => {
        const wMesh = new THREE.Mesh(wheelGeom, wheelMat);
        const hMesh = new THREE.Mesh(hubGeom, hubMat);
        
        const wGroup = new THREE.Group();
        wGroup.position.set(pos[0], pos[1], pos[2]);
        wGroup.add(wMesh);
        wGroup.add(hMesh);
        wGroup.name = "wheels";
        
        carGroup.add(wGroup);
    });
    
    // Front Grille / Engine Block indicator
    const engineGeom = new THREE.BoxGeometry(1.3, 0.3, 0.8);
    const engineMat = new THREE.MeshPhongMaterial({ color: 0x0f172a });
    const engineMesh = new THREE.Mesh(engineGeom, engineMat);
    engineMesh.position.set(0, 0.5, 1.25);
    engineMesh.name = "engine";
    carGroup.add(engineMesh);
    
    // Headlights (2 yellow spheres)
    const lightGeom = new THREE.SphereGeometry(0.1, 8, 8);
    const leftLight = new THREE.Mesh(lightGeom, lightMat);
    leftLight.position.set(-0.6, 0.5, 1.6);
    leftLight.name = "engine";
    
    const rightLight = leftLight.clone();
    rightLight.position.x = 0.6;
    rightLight.name = "engine";
    
    carGroup.add(leftLight);
    carGroup.add(rightLight);
    
    // Taillights (2 red spheres)
    const leftTail = new THREE.Mesh(lightGeom, tailMat);
    leftTail.position.set(-0.6, 0.5, -1.6);
    leftTail.name = "brakes";
    
    const rightTail = leftTail.clone();
    rightTail.position.x = 0.6;
    rightTail.name = "brakes";
    
    carGroup.add(leftTail);
    carGroup.add(rightTail);
    
    // Exhaust Pipes
    const exhaustGeom = new THREE.CylinderGeometry(0.06, 0.06, 0.3, 8);
    exhaustGeom.rotateX(Math.PI / 2);
    const pipe = new THREE.Mesh(exhaustGeom, exhaustMat);
    pipe.position.set(0.4, 0.25, -1.65);
    pipe.name = "body";
    carGroup.add(pipe);
    
    scene.add(carGroup);
    
    // Add grid floor helper for 3D anchor
    const gridHelper = new THREE.GridHelper(10, 20, 0x3a86ff, 0x1e293b);
    gridHelper.position.y = 0;
    scene.add(gridHelper);
    
    // Animate Loop
    const animate = () => {
        requestAnimationFrame(animate);
        
        if (isSpinning && !mousePressed) {
            carGroup.rotation.y += 0.006;
        } else {
            // Smoothly ease to user drag target rotations
            carGroup.rotation.y += (targetRotation.y - carGroup.rotation.y) * 0.1;
            carGroup.rotation.x += (targetRotation.x - carGroup.rotation.x) * 0.1;
        }
        
        renderer.render(scene, camera);
    };
    
    animate();
    
    // Register Drag / Orbit Interactions
    setupOrbitDrag(container);
    
    // Resize handler
    window.addEventListener("resize", () => {
        const width = container.clientWidth;
        const height = container.clientHeight;
        camera.aspect = width / height;
        camera.updateProjectionMatrix();
        renderer.setSize(width, height);
    });
}

function setupOrbitDrag(container) {
    container.addEventListener("mousedown", (e) => {
        mousePressed = true;
        isSpinning = false;
        previousMousePosition = { x: e.clientX, y: e.clientY };
    });
    
    window.addEventListener("mouseup", () => {
        mousePressed = false;
    });
    
    container.addEventListener("mousemove", (e) => {
        if (!mousePressed) return;
        
        const deltaMove = {
            x: e.clientX - previousMousePosition.x,
            y: e.clientY - previousMousePosition.y
        };
        
        // Update targets based on drag speed
        targetRotation.y += deltaMove.x * 0.005;
        targetRotation.x += deltaMove.y * 0.005;
        
        // Limit X rotation (pitch) to avoid model flipping upside down
        targetRotation.x = Math.max(-Math.PI/6, Math.min(Math.PI/6, targetRotation.x));
        
        previousMousePosition = { x: e.clientX, y: e.clientY };
    });

    // Touch support
    container.addEventListener("touchstart", (e) => {
        if (e.touches.length === 1) {
            mousePressed = true;
            isSpinning = false;
            previousMousePosition = { x: e.touches[0].clientX, y: e.touches[0].clientY };
        }
    });

    container.addEventListener("touchend", () => {
        mousePressed = false;
    });

    container.addEventListener("touchmove", (e) => {
        if (!mousePressed || e.touches.length !== 1) return;
        const deltaMove = {
            x: e.touches[0].clientX - previousMousePosition.x,
            y: e.touches[0].clientY - previousMousePosition.y
        };
        targetRotation.y += deltaMove.x * 0.008;
        targetRotation.x += deltaMove.y * 0.008;
        targetRotation.x = Math.max(-Math.PI/6, Math.min(Math.PI/6, targetRotation.x));
        previousMousePosition = { x: e.touches[0].clientX, y: e.touches[0].clientY };
    });
    
    // Highlight components on hover click legend parts
    const legends = document.querySelectorAll(".indicator-item");
    legends.forEach(l => {
        l.addEventListener("click", () => {
            const part = l.getAttribute("data-part");
            highlightCarPart(part);
        });
    });
}

function highlightCarPart(partName) {
    if (!carGroup) return;
    
    // Color targets
    const highlightColors = {
        engine: 0xef476f, // glowing red
        brakes: 0xffb703, // yellow
        body: 0x3a86ff,   // blue
        wheels: 0x06d6a0  // green
    };
    
    // Pulse colors
    carGroup.children.forEach(mesh => {
        if (mesh.name === partName || (partName === "body" && mesh.name === "chassis")) {
            // Cache original color
            const originalColor = mesh.material.color.getHex();
            
            // Flash color
            mesh.material.color.setHex(highlightColors[partName]);
            
            // Revert back after 800ms
            setTimeout(() => {
                mesh.material.color.setHex(originalColor);
            }, 800);
        }
        
        // Nested groups for wheels
        if (mesh.name === "wheels" && partName === "wheels") {
            mesh.children.forEach(w => {
                const orig = w.material.color.getHex();
                w.material.color.setHex(0x06d6a0);
                setTimeout(() => w.material.color.setHex(orig), 800);
            });
        }
    });
}

function toggleAutoRotate() {
    isSpinning = !isSpinning;
    const btn = document.getElementById("btn-spin");
    if (isSpinning) {
        btn.innerHTML = '<i class="fa-solid fa-rotate"></i> Rotate';
        btn.classList.remove("active");
    } else {
        btn.innerHTML = '<i class="fa-solid fa-play"></i> Play';
        btn.classList.add("active");
        targetRotation.y = carGroup.rotation.y;
        targetRotation.x = carGroup.rotation.x;
    }
}

function resetCamera() {
    if (carGroup) {
        carGroup.rotation.set(0, 0, 0);
        targetRotation.x = 0;
        targetRotation.y = 0;
    }
    isSpinning = true;
    const btn = document.getElementById("btn-spin");
    btn.innerHTML = '<i class="fa-solid fa-rotate"></i> Rotate';
}

// =====================================================================
// CSS 3D TILT ANIMATION IMPLEMENTATION
// =====================================================================

function setup3DTilt(container, card) {
    container.addEventListener("mousemove", (e) => {
        const rect = container.getBoundingClientRect();
        
        // Mouse coordinate offsets from card center
        const mouseX = e.clientX - rect.left - rect.width / 2;
        const mouseY = e.clientY - rect.top - rect.height / 2;
        
        // Convert to rotate degree offsets (max 15 degrees)
        const angleX = -(mouseY / (rect.height / 2)) * 12;
        const angleY = (mouseX / (rect.width / 2)) * 12;
        
        // Apply transform details
        card.style.transform = `rotateX(${angleX}deg) rotateY(${angleY}deg) scale3d(1.03, 1.03, 1.03)`;
    });
    
    container.addEventListener("mouseleave", () => {
        // Return smoothly to flat
        card.style.transform = "rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)";
    });
}

// =====================================================================
// MODAL NOTIFICATIONS CONTROLLER
// =====================================================================

function showModal(title, message) {
    document.getElementById("modal-title").innerText = title;
    document.getElementById("modal-message").innerHTML = message;
    document.getElementById("modal-alert").classList.add("active");
}

function closeModal() {
    document.getElementById("modal-alert").classList.remove("active");
}
window.closeModal = closeModal;
