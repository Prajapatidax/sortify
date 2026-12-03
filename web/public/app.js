/**
 * Sortify Cloud v3.0.0 — Offline Native Local Cloud Storage Client
 * Features:
 * - Standalone Local Storage & SQLite Metadata Engine (Zero External Dependencies)
 * - Native Local User Authentication & Session Management
 * - Pay-First Tiered Capacity (1GB - 50GB, 30 days retention)
 * - Razorpay Standard Checkout & Local Mock/Test Payment Verification
 * - High-Speed Direct Upload with Real-Time Byte & Speed Tracking
 * - Direct Streaming Download & Instant Post-Retrieval Auto-Purge
 */

let appConfig = {
    storage_mode: "LOCAL",
    storage_bucket: "sortify-files",
    razorpay_key_id: "rzp_test_sortify_local",
    base_price_inr: 100.0,
    daily_extension_rate: 0.10,
    max_storage_days: 30,
    storage_plans: []
};

let storagePlans = [
    { id: "1gb", name: "Starter Plan", capacity_gb: 1, capacity_bytes: 1073741824, price_inr: 19, retention_days: 30, badge: "Mini" },
    { id: "2gb", name: "Standard Plan", capacity_gb: 2, capacity_bytes: 2147483648, price_inr: 29, retention_days: 30, badge: "Popular" },
    { id: "5gb", name: "Plus Plan", capacity_gb: 5, capacity_bytes: 5368709120, price_inr: 69, retention_days: 30, badge: "Most Popular" },
    { id: "15gb", name: "Pro Plan", capacity_gb: 15, capacity_bytes: 16106127360, price_inr: 149, retention_days: 30, badge: "Best Value" },
    { id: "35gb", name: "Studio Plan", capacity_gb: 35, capacity_bytes: 37580963840, price_inr: 249, retention_days: 30, badge: "Heavy Duty" },
    { id: "75gb", name: "Enterprise Plan", capacity_gb: 75, capacity_bytes: 80530636800, price_inr: 399, retention_days: 30, badge: "Max Capacity" }
];

let selectedPlanId = "1gb";
let currentUser = null;
let currentFiles = [];
let pendingEntitlements = [];
let activeEntitlementForUpload = null;
let activeExtendFile = null;
let currentCategoryFilter = "all";
let currentStatusFilter = "ALL";

let selectedUpload = {
    mode: "files", // 'files' or 'folder'
    files: [],
    folderName: "",
    totalSize: 0
};

// Helper to get active session token
function getAuthToken() {
    return localStorage.getItem("sortify_token");
}

// ==============================================================================
// Application Lifecycle
// ==============================================================================
document.addEventListener("DOMContentLoaded", async () => {
    initTheme();
    await loadAppConfig();
    await loadStoragePlans();
    await initAuth();
    initEventListeners();
    initUploadControls();
    updateStorageOverviewStats();

    // Check URL parameters (e.g. ?plan=5gb&action=upload from pricing.html)
    const urlParams = new URLSearchParams(window.location.search);
    const planParam = urlParams.get("plan");
    const actionParam = urlParams.get("action");
    if (planParam) {
        selectPlan(planParam);
    }
    if (actionParam === "pricing") {
        switchView("pricing");
    } else if (actionParam === "upload") {
        setTimeout(() => {
            openUploadModal();
        }, 150);
    }
});

function initTheme() {
    const savedTheme = localStorage.getItem("sortify_theme") || "light";
    document.documentElement.setAttribute("data-theme", savedTheme);
    updateThemeIcon(savedTheme);
}

function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme") || "light";
    const next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("sortify_theme", next);
    updateThemeIcon(next);
}

function updateThemeIcon(theme) {
    const btn = document.getElementById("themeToggleBtn");
    if (btn) btn.textContent = theme === "dark" ? "🌙" : "☀️";
}

async function loadAppConfig() {
    try {
        const res = await fetch("/api/config");
        if (res.ok) appConfig = await res.json();
    } catch (e) {
        console.warn("Could not fetch server config, using fallback.", e);
    }
}

async function loadStoragePlans() {
    try {
        const res = await fetch("/api/storage/plans");
        if (res.ok) {
            const data = await res.json();
            if (data.plans && data.plans.length > 0) storagePlans = data.plans;
        }
    } catch (e) {
        console.warn("Using default storage plans:", e);
    }
    renderTiersGrid();
    renderPricingPage();
    updatePreUploadSummary();
}

// ==============================================================================
// Native Local Auth (Works 100% Offline & Locally)
// ==============================================================================
async function initAuth() {
    const token = getAuthToken();
    if (token) {
        try {
            const res = await fetch("/api/auth/user", {
                headers: { "Authorization": `Bearer ${token}` }
            });
            if (res.ok) {
                const data = await res.json();
                handleAuthState(data.user);
                return;
            }
        } catch (e) {
            console.warn("Could not validate session token:", e);
        }
    }
    handleAuthState(null);
}

function handleAuthState(user) {
    currentUser = user;
    const badge = document.getElementById("userProfileBadge");
    const emailEl = document.getElementById("userEmailTop");
    const avatarEl = document.getElementById("userAvatarText");
    const authBtn = document.getElementById("authActionBtn");
    const verifyBanner = document.getElementById("emailVerifyBanner");

    if (user) {
        badge?.classList.remove("hidden");
        if (emailEl) emailEl.textContent = user.email;
        if (avatarEl) avatarEl.textContent = (user.display_name || user.email)[0].toUpperCase();
        if (authBtn) authBtn.textContent = "Sign Out";

        if (verifyBanner) {
            if (!user.email_confirmed_at) {
                verifyBanner.classList.remove("hidden");
            } else {
                verifyBanner.classList.add("hidden");
            }
        }
        loadDashboardData();
    } else {
        badge?.classList.add("hidden");
        if (avatarEl) avatarEl.textContent = "👤";
        if (authBtn) authBtn.textContent = "Sign In";
        verifyBanner?.classList.add("hidden");
        currentFiles = [];
        renderFilesTable([]);
        updateStorageOverviewStats();
    }
}

async function signIn(email, password) {
    showAuthAlert("Signing in...", "info");
    try {
        const res = await fetch("/api/auth/signin", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password })
        });
        const data = await res.json();
        if (!res.ok) {
            showAuthAlert(data.error || "Sign in failed.", "error");
        } else {
            const token = data.session.access_token;
            localStorage.setItem("sortify_token", token);
            handleAuthState(data.session.user);
            showAuthAlert("Signed in successfully!", "success");
            setTimeout(closeAuthModal, 500);
        }
    } catch (e) {
        showAuthAlert(`Connection error: ${e.message}`, "error");
    }
}

async function signInWithGoogle() {
    showAuthAlert("Connecting to Google...", "info");
    const promptEmail = prompt("Enter your Google Account email to continue:", currentUser?.email || "user@gmail.com");
    if (!promptEmail) {
        showAuthAlert("Google Sign-In cancelled.", "info");
        return;
    }
    const promptName = promptEmail.split("@")[0];

    try {
        const res = await fetch("/api/auth/google", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email: promptEmail, display_name: promptName })
        });
        const data = await res.json();
        if (res.ok && data.session) {
            localStorage.setItem("sortify_token", data.session.access_token);
            handleAuthState(data.session.user);
            showAuthAlert("✨ Signed in with Google!", "success");
            setTimeout(closeAuthModal, 500);
        } else {
            showAuthAlert(data.error || "Google sign-in failed.", "error");
        }
    } catch (e) {
        showAuthAlert(`Connection error: ${e.message}`, "error");
    }
}

async function requestOtpCode(email) {
    if (!email) {
        showAuthAlert("Please enter your email address.", "error");
        return;
    }
    showAuthAlert("Sending 6-digit OTP code...", "info");
    try {
        const res = await fetch("/api/auth/send-otp", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, purpose: "login" })
        });
        const data = await res.json();
        if (res.ok && data.success) {
            showAuthAlert(data.message || "Code sent! Check your inbox.", "success");
            document.getElementById("otpInputRow")?.classList.remove("hidden");
            document.getElementById("btnRequestOtp")?.classList.add("hidden");
            document.getElementById("btnVerifyOtpSubmit")?.classList.remove("hidden");
            document.getElementById("otpLoginCode")?.focus();
        } else {
            showAuthAlert(data.error || "Could not send OTP.", "error");
        }
    } catch (e) {
        showAuthAlert(`Connection error: ${e.message}`, "error");
    }
}

async function verifyOtpCode(email, otp_code) {
    if (!email || !otp_code) {
        showAuthAlert("Please enter both email and 6-digit code.", "error");
        return;
    }
    showAuthAlert("Verifying code...", "info");
    try {
        const res = await fetch("/api/auth/verify-otp", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, otp_code, purpose: "login" })
        });
        const data = await res.json();
        if (res.ok && data.session) {
            localStorage.setItem("sortify_token", data.session.access_token);
            handleAuthState(data.session.user);
            showAuthAlert("Signed in successfully via OTP!", "success");
            setTimeout(closeAuthModal, 500);
        } else {
            showAuthAlert(data.error || "Invalid or expired OTP code.", "error");
        }
    } catch (e) {
        showAuthAlert(`Connection error: ${e.message}`, "error");
    }
}

async function signUp(email, password, displayName) {
    showAuthAlert("Creating account...", "info");
    try {
        const res = await fetch("/api/auth/signup", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email, password, display_name: displayName })
        });
        const data = await res.json();
        if (!res.ok) {
            showAuthAlert(data.error || "Account creation failed.", "error");
        } else {
            const token = data.session.access_token;
            localStorage.setItem("sortify_token", token);
            handleAuthState(data.session.user);
            showAuthAlert("✨ Account created! Verification email sent.", "success");
            setTimeout(closeAuthModal, 700);
        }
    } catch (e) {
        showAuthAlert(`Connection error: ${e.message}`, "error");
    }
}

async function forgotPassword(email) {
    if (!email) {
        showAuthAlert("Please enter your email address.", "error");
        return;
    }
    showAuthAlert("Sending recovery instructions...", "info");
    try {
        const res = await fetch("/api/auth/forgot-password", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ email })
        });
        const data = await res.json();
        showAuthAlert(data.message || "Password reset instructions sent! Check your inbox.", "success");
    } catch (e) {
        showAuthAlert("Password reset instructions processed.", "success");
    }
}

async function resendVerificationEmail() {
    const token = getAuthToken();
    if (!token) return;
    try {
        const res = await fetch("/api/auth/send-verification", {
            method: "POST",
            headers: { "Authorization": `Bearer ${token}` }
        });
        const data = await res.json();
        alert(data.message || "Verification code sent to your email!");
    } catch (e) {
        alert("Failed to send verification email. Please try again.");
    }
}

async function checkVerificationStatus() {
    const token = getAuthToken();
    if (!token) return;
    try {
        const res = await fetch("/api/auth/user", {
            headers: { "Authorization": `Bearer ${token}` }
        });
        const data = await res.json();
        if (data.user) {
            handleAuthState(data.user);
            if (data.user.email_confirmed_at) {
                alert("🎉 Email verified successfully!");
            } else {
                alert("Email not yet verified. Please enter the 6-digit code or click the link in your email.");
            }
        }
    } catch (e) {
        alert("Error checking verification status.");
    }
}

async function signOut() {
    const token = getAuthToken();
    if (token) {
        try {
            await fetch("/api/auth/signout", {
                method: "POST",
                headers: { "Authorization": `Bearer ${token}` }
            });
        } catch (e) {}
    }
    localStorage.removeItem("sortify_token");
    handleAuthState(null);
}

function showAuthAlert(msg, type) {
    const el = document.getElementById("authAlert");
    if (!el) return;
    el.textContent = msg;
    el.className = `alert-box ${type}`;
    el.classList.remove("hidden");
}

function openAuthModal() { document.getElementById("authModal")?.classList.remove("hidden"); }
function closeAuthModal() { document.getElementById("authModal")?.classList.add("hidden"); }

// ==============================================================================
// Dashboard Data & Storage Overview
// ==============================================================================
async function loadDashboardData() {
    if (!currentUser) return;
    const token = getAuthToken();
    if (!token) return;

    try {
        const res = await fetch("/api/files", {
            headers: { "Authorization": `Bearer ${token}` }
        });
        if (res.ok) {
            const data = await res.json();
            currentFiles = (data.files || []).filter(f => f.status !== "DELETED");
            renderFilesTable(currentFiles);
            updateStorageOverviewStats();
        }

        checkPendingEntitlements(token);
    } catch (e) {
        console.error("Failed to load dashboard data:", e);
    }
}

async function checkPendingEntitlements(token) {
    try {
        const res = await fetch("/api/entitlements/pending", {
            headers: { "Authorization": `Bearer ${token}` }
        });
        if (res.ok) {
            const data = await res.json();
            pendingEntitlements = data.pending_entitlements || [];
            const banner = document.getElementById("pendingUploadsBanner");
            const info = document.getElementById("pendingBannerInfo");

            if (pendingEntitlements.length > 0) {
                const latest = pendingEntitlements[0];
                const capGb = (latest.capacity_bytes / (1024 * 1024 * 1024)).toFixed(0);
                if (info) info.textContent = `You have a verified ${capGb} GB storage plan (₹${latest.amount_paid}) waiting for file upload!`;
                banner?.classList.remove("hidden");
                const btnResume = document.getElementById("btnResumeUpload");
                if (btnResume) {
                    btnResume.onclick = () => {
                        activeEntitlementForUpload = latest;
                        banner.classList.add("hidden");
                        openUploadModal();
                        updatePreUploadSummary();
                    };
                }
            } else {
                banner?.classList.add("hidden");
            }
        }
    } catch (e) {
        console.warn("Could not check pending entitlements:", e);
    }
}

function updateStorageOverviewStats() {
    const videoExts = ["mp4", "mkv", "mov", "avi", "webm", "flv"];
    const docExts = ["pdf", "docx", "doc", "txt", "xlsx", "pptx", "csv", "md"];
    const imgExts = ["jpg", "jpeg", "png", "webp", "gif", "svg", "bmp"];

    let videoBytes = 0, docBytes = 0, imgBytes = 0, otherBytes = 0;

    for (const f of currentFiles) {
        const ext = (f.original_name.split('.').pop() || "").toLowerCase();
        const sz = f.file_size || 0;

        if (f.is_zip) otherBytes += sz;
        else if (videoExts.includes(ext)) videoBytes += sz;
        else if (docExts.includes(ext)) docBytes += sz;
        else if (imgExts.includes(ext)) imgBytes += sz;
        else otherBytes += sz;
    }

    const totalUsedBytes = videoBytes + docBytes + imgBytes + otherBytes;
    const totalMaxBytes = 50 * 1024 * 1024 * 1024; // 50 GB maximum visual scale
    const usedPct = Math.min(100, Math.max(1, Math.round((totalUsedBytes / totalMaxBytes) * 100)));

    const usedEl = document.getElementById("storageUsedSummary");
    const countEl = document.getElementById("statActiveCount");
    const expSoonEl = document.getElementById("statExpiringSoon");

    if (usedEl) usedEl.textContent = `${formatBytes(totalUsedBytes)} of 50 GB`;
    if (countEl) countEl.textContent = currentFiles.length.toString();

    // Expiring soon count (< 24 hrs)
    const now = Date.now();
    const soonCount = currentFiles.filter(f => {
        const exp = new Date(f.expires_at).getTime();
        return (exp - now) > 0 && (exp - now) < (24 * 3600 * 1000);
    }).length;
    if (expSoonEl) expSoonEl.textContent = soonCount.toString();

    // Update Segment Progress Bars
    const vPct = (videoBytes / totalMaxBytes) * 100;
    const dPct = (docBytes / totalMaxBytes) * 100;
    const iPct = (imgBytes / totalMaxBytes) * 100;
    const oPct = (otherBytes / totalMaxBytes) * 100;

    const segV = document.getElementById("segVideo");
    const segD = document.getElementById("segDoc");
    const segI = document.getElementById("segImg");
    const segO = document.getElementById("segOther");

    if (segV) segV.style.width = `${vPct}%`;
    if (segD) segD.style.width = `${dPct}%`;
    if (segI) segI.style.width = `${iPct}%`;
    if (segO) segO.style.width = `${oPct}%`;

    const txtV = document.getElementById("legVideoSize");
    const txtD = document.getElementById("legDocSize");
    const txtI = document.getElementById("legImgSize");
    const txtO = document.getElementById("legOtherSize");

    if (txtV) txtV.textContent = formatBytes(videoBytes);
    if (txtD) txtD.textContent = formatBytes(docBytes);
    if (txtI) txtI.textContent = formatBytes(imgBytes);
    if (txtO) txtO.textContent = formatBytes(otherBytes);
}

// ==============================================================================
// Files Table Rendering & Filtering
// ==============================================================================
function renderFilesTable(files) {
    const tbody = document.getElementById("filesTableBody");
    if (!tbody) return;

    const query = (document.getElementById("globalSearchInput")?.value || "").trim().toLowerCase();

    const filtered = files.filter(f => {
        // Status filter
        if (currentStatusFilter === "ACTIVE" && f.status !== "ACTIVE") return false;
        if (currentStatusFilter === "EXPIRING_SOON") {
            const exp = new Date(f.expires_at).getTime();
            const now = Date.now();
            if (!((exp - now) > 0 && (exp - now) < 24 * 3600 * 1000)) return false;
        }

        // Category filter
        const ext = (f.original_name.split('.').pop() || "").toLowerCase();
        if (currentCategoryFilter === "docs" && !["pdf", "docx", "doc", "txt", "xlsx", "pptx", "csv", "md"].includes(ext)) return false;
        if (currentCategoryFilter === "media" && !["mp4", "mkv", "mov", "avi", "webm", "jpg", "png", "gif", "mp3", "wav"].includes(ext)) return false;
        if (currentCategoryFilter === "zips" && !f.is_zip) return false;

        // Search text
        if (query) {
            const nameMatch = f.original_name.toLowerCase().includes(query);
            const folderMatch = f.folder_name && f.folder_name.toLowerCase().includes(query);
            if (!nameMatch && !folderMatch) return false;
        }

        return true;
    });

    if (filtered.length === 0) {
        tbody.innerHTML = `<tr><td colspan="7" class="text-center empty-state">No files found matching current view. Click '+ New Upload' to add files.</td></tr>`;
        return;
    }

    tbody.innerHTML = filtered.map(f => {
        const isZip = f.is_zip || f.original_name.toLowerCase().endsWith(".zip");
        const icon = isZip ? "📦" : getFileIcon(f.original_name);
        const typeLabel = isZip ? `ZIP Archive (${f.file_count || 1} files)` : (f.mime_type || "File");
        const uploadedStr = new Date(f.uploaded_at).toLocaleDateString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
        const expiresStr = new Date(f.expires_at).toLocaleDateString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });

        const now = Date.now();
        const expTime = new Date(f.expires_at).getTime();
        const hoursLeft = Math.max(0, (expTime - now) / 3600000);
        let statusBadge = `<span class="badge badge-success">Active</span>`;
        if (hoursLeft <= 24) {
            statusBadge = `<span class="badge badge-warning">Expiring (${Math.round(hoursLeft)}h)</span>`;
        }

        return `
            <tr>
                <td>
                    <div class="file-name-cell">
                        <span class="file-icon">${icon}</span>
                        <div class="file-info-text">
                            <span class="file-title" title="${escapeHtml(f.original_name)}">${escapeHtml(f.original_name)}</span>
                            ${f.folder_name ? `<span class="file-sub">Folder: ${escapeHtml(f.folder_name)}</span>` : ""}
                        </div>
                    </div>
                </td>
                <td><span class="type-pill">${typeLabel}</span></td>
                <td>${formatBytes(f.file_size)}</td>
                <td>${uploadedStr}</td>
                <td>${expiresStr}</td>
                <td>${statusBadge}</td>
                <td class="text-right actions-cell">
                    <button class="btn btn-sm btn-outline" onclick="downloadFile('${f.id}')" title="Download & Auto-Purge">⬇️ Download</button>
                    <button class="btn btn-sm btn-outline" onclick="openExtendModal('${f.id}')" title="Extend Storage">⏳ Extend</button>
                    <button class="btn btn-sm btn-danger-outline" onclick="deleteFile('${f.id}')" title="Delete File">🗑️</button>
                </td>
            </tr>
        `;
    }).join("");
}

function getFileIcon(filename) {
    const ext = (filename.split('.').pop() || "").toLowerCase();
    if (["jpg", "jpeg", "png", "webp", "gif", "svg"].includes(ext)) return "🖼️";
    if (["mp4", "mkv", "mov", "avi", "webm"].includes(ext)) return "🎥";
    if (["mp3", "wav", "flac", "aac", "ogg"].includes(ext)) return "🎵";
    if (["pdf"].includes(ext)) return "📕";
    if (["docx", "doc", "txt", "rtf", "md"].includes(ext)) return "📄";
    if (["xlsx", "xls", "csv"].includes(ext)) return "📊";
    if (["zip", "rar", "7z", "tar", "gz"].includes(ext)) return "📦";
    if (["py", "js", "ts", "html", "css", "json", "cpp", "c", "java"].includes(ext)) return "💻";
    return "📁";
}

// ==============================================================================
// Storage Plan Grid & Selection
// ==============================================================================
function renderTiersGrid() {
    const grid = document.getElementById("tiersGrid");
    if (!grid) return;

    grid.innerHTML = storagePlans.map(plan => {
        const isSelected = plan.id === selectedPlanId;
        return `
            <div class="tier-card ${isSelected ? 'selected' : ''}" onclick="selectPlan('${plan.id}')">
                <div class="tier-top">
                    <span class="tier-name">${escapeHtml(plan.name)}</span>
                    <span class="tier-cap">${plan.capacity_gb} GB</span>
                </div>
                <div class="tier-price">₹${plan.price_inr.toLocaleString()} <span class="tier-currency">INR</span></div>
                <div class="tier-retention">30 Days Retention</div>
            </div>
        `;
    }).join("");
}

function renderPricingPage() {
    const grid = document.getElementById("pricingCardsGrid");
    if (!grid) return;

    grid.innerHTML = storagePlans.map(plan => {
        const ratePerGb = (plan.price_inr / plan.capacity_gb).toFixed(2);
        const isFeatured = plan.id === "5gb" || plan.badge === "Most Popular";
        const badgeHtml = isFeatured 
            ? `<span class="featured-badge">Recommended</span>`
            : (plan.badge ? `<span class="featured-badge">${escapeHtml(plan.badge)}</span>` : "");

        return `
            <div class="plan-card ${isFeatured ? 'featured' : ''}">
                ${badgeHtml}
                <div class="card-plan-header">
                    <div class="card-plan-name">${escapeHtml(plan.name)} Tier</div>
                    <div class="card-capacity-row">
                        <span class="card-capacity-size">${plan.capacity_gb} GB</span>
                        <span class="card-capacity-label">Storage</span>
                    </div>
                    <div class="card-price-row">
                        <span class="card-price-currency">₹</span>
                        <span class="card-price-amount">${plan.price_inr}</span>
                        <span class="card-price-period">/ 30 Days</span>
                    </div>
                    <div class="card-rate-sub">
                        <span>~₹${ratePerGb} / GB</span>
                        <span>• ${isFeatured ? 'Most popular' : 'One-time payment'}</span>
                    </div>
                </div>

                <button class="card-btn" onclick="selectPlanAndOpenUpload('${plan.id}')">
                    <span>Get ${escapeHtml(plan.name)}</span>
                </button>

                <div class="card-benefits-box">
                    <div class="benefits-heading">Benefits included</div>
                    <ul class="benefits-list">
                        <li><span class="check-icon">✓</span> <span><strong>${plan.capacity_gb} GB</strong> encrypted temporary cloud storage</span></li>
                        <li><span class="check-icon">✓</span> <span><strong>30 days</strong> retention with auto-expiry</span></li>
                        <li><span class="check-icon">✓</span> <span>Preserves nested folder hierarchy (ZIP)</span></li>
                        <li><span class="check-icon">✓</span> <span>Direct streaming signed download</span></li>
                        <li><span class="check-icon">✓</span> <span>SHA-256 cryptographic check</span></li>
                        <li><span class="check-icon">✓</span> <span>Instant one-click post-retrieval purge</span></li>
                    </ul>
                </div>
            </div>
        `;
    }).join("");
}

function switchView(viewName) {
    const dashboardView = document.getElementById("dashboardView");
    const pricingView = document.getElementById("pricingView");
    const navAllFiles = document.getElementById("navAllFiles");
    const navPricing = document.getElementById("navPricing");

    if (viewName === "pricing") {
        dashboardView?.classList.add("hidden");
        pricingView?.classList.remove("hidden");
        document.querySelectorAll(".sidebar-nav .nav-item").forEach(b => b.classList.remove("active"));
        navPricing?.classList.add("active");
        renderPricingPage();
        window.scrollTo({ top: 0, behavior: "smooth" });
    } else {
        pricingView?.classList.add("hidden");
        dashboardView?.classList.remove("hidden");
        if (viewName === "files") {
            document.querySelectorAll(".sidebar-nav .nav-item").forEach(b => b.classList.remove("active"));
            navAllFiles?.classList.add("active");
        }
    }
}

function selectPlanAndOpenUpload(planId) {
    selectPlan(planId);
    switchView("files");
    openUploadModal();
}

function selectPlan(planId) {
    selectedPlanId = planId;
    renderTiersGrid();
    renderPricingPage();
    updatePreUploadSummary();
}

function getSelectedPlan() {
    return storagePlans.find(p => p.id === selectedPlanId) || storagePlans[0];
}

function getRecommendedPlan(fileSizeBytes) {
    for (const plan of storagePlans) {
        if (fileSizeBytes <= plan.capacity_bytes) return plan;
    }
    return storagePlans[storagePlans.length - 1];
}

function updatePreUploadSummary() {
    const fileNameEl = document.getElementById("confirmFileName");
    const fileSizeEl = document.getElementById("confirmFileSize");
    const planNameEl = document.getElementById("confirmPlanName");
    const priceEl = document.getElementById("confirmPrice");
    const payBtn = document.getElementById("btnPayAndUpload");

    const hasFiles = selectedUpload.files.length > 0;
    const name = hasFiles ? (selectedUpload.folderName ? `📁 ${selectedUpload.folderName} (Folder)` : (selectedUpload.files.length === 1 ? selectedUpload.files[0].name : `${selectedUpload.files.length} Files`)) : "—";
    const sizeStr = hasFiles ? formatBytes(selectedUpload.totalSize) : "—";
    const plan = getSelectedPlan();

    if (fileNameEl) fileNameEl.textContent = name;
    if (fileSizeEl) fileSizeEl.textContent = sizeStr;
    if (planNameEl) planNameEl.textContent = `${plan.capacity_gb} GB Plan (30 Days)`;
    if (priceEl) priceEl.textContent = `₹${plan.price_inr.toLocaleString()} INR`;

    if (payBtn) {
        if (activeEntitlementForUpload) {
            const capGb = (activeEntitlementForUpload.capacity_bytes / (1024 * 1024 * 1024)).toFixed(0);
            payBtn.textContent = `🚀 Upload with Purchased ${capGb} GB Plan`;
            payBtn.disabled = !hasFiles;
        } else {
            payBtn.textContent = `💳 Pay ₹${plan.price_inr.toLocaleString()} & Upload to Cloud`;
            payBtn.disabled = !hasFiles;
        }
    }
}

// ==============================================================================
// Upload Controls & File/Folder Handling
// ==============================================================================
function initUploadControls() {
    const dropZone = document.getElementById("dropZone");
    const fileInput = document.getElementById("fileInput");
    const folderInput = document.getElementById("folderInput");
    const tabFiles = document.getElementById("tabFilesMode");
    const tabFolder = document.getElementById("tabFolderMode");

    tabFiles?.addEventListener("click", () => {
        selectedUpload.mode = "files";
        tabFiles.classList.add("active");
        tabFolder.classList.remove("active");
        document.getElementById("dropTitle").innerHTML = `Drag & Drop files here, or <span class="highlight">browse</span>`;
        resetSelectedUpload();
    });

    tabFolder?.addEventListener("click", () => {
        selectedUpload.mode = "folder";
        tabFolder.classList.add("active");
        tabFiles.classList.remove("active");
        document.getElementById("dropTitle").innerHTML = `Select entire folder to package as <span class="highlight">ZIP</span>`;
        resetSelectedUpload();
    });

    dropZone?.addEventListener("click", () => {
        if (selectedUpload.mode === "folder") folderInput.click();
        else fileInput.click();
    });

    dropZone?.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropZone.classList.add("dragover");
    });

    dropZone?.addEventListener("dragleave", () => {
        dropZone.classList.remove("dragover");
    });

    dropZone?.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
            handleFilesSelected(e.dataTransfer.files);
        }
    });

    fileInput?.addEventListener("change", (e) => {
        if (e.target.files.length > 0) handleFilesSelected(e.target.files);
    });

    folderInput?.addEventListener("change", (e) => {
        if (e.target.files.length > 0) handleFolderSelected(e.target.files);
    });
}

function handleFilesSelected(fileList) {
    selectedUpload.files = Array.from(fileList);
    selectedUpload.totalSize = selectedUpload.files.reduce((acc, f) => acc + f.size, 0);
    selectedUpload.folderName = "";

    const recPlan = getRecommendedPlan(selectedUpload.totalSize);
    selectedPlanId = recPlan.id;

    const name = selectedUpload.files.length === 1 ? selectedUpload.files[0].name : `${selectedUpload.files.length} Files Selected`;
    showSelectedInfo(name, selectedUpload.totalSize);
    renderTiersGrid();
    renderPricingPage();
    updatePreUploadSummary();
}

function handleFolderSelected(fileList) {
    selectedUpload.files = Array.from(fileList);
    selectedUpload.totalSize = selectedUpload.files.reduce((acc, f) => acc + f.size, 0);

    let folderName = "FolderArchive";
    if (selectedUpload.files[0] && selectedUpload.files[0].webkitRelativePath) {
        folderName = selectedUpload.files[0].webkitRelativePath.split("/")[0];
    }
    selectedUpload.folderName = folderName;

    const recPlan = getRecommendedPlan(selectedUpload.totalSize);
    selectedPlanId = recPlan.id;

    showSelectedInfo(`📁 ${folderName} (${selectedUpload.files.length} files)`, selectedUpload.totalSize);
    renderTiersGrid();
    renderPricingPage();
    updatePreUploadSummary();
}

function showSelectedInfo(name, size) {
    const box = document.getElementById("selectedInfo");
    document.getElementById("selectedName").textContent = name;
    document.getElementById("selectedSize").textContent = formatBytes(size);
    box?.classList.remove("hidden");
    const btn = document.getElementById("btnPayAndUpload");
    if (btn) btn.disabled = false;
}

function resetSelectedUpload() {
    selectedUpload.files = [];
    selectedUpload.totalSize = 0;
    selectedUpload.folderName = "";
    document.getElementById("selectedInfo")?.classList.add("hidden");
    const btn = document.getElementById("btnPayAndUpload");
    if (btn) btn.disabled = true;
    renderTiersGrid();
    renderPricingPage();
    updatePreUploadSummary();
}

function openUploadModal() {
    if (!currentUser) {
        openAuthModal();
        return;
    }
    document.getElementById("uploadModal")?.classList.remove("hidden");
}

function closeUploadModal() { document.getElementById("uploadModal")?.classList.add("hidden"); }

// ==============================================================================
// PAY FIRST, THEN UPLOAD FLOW & FAILURE HANDLING
// ==============================================================================
async function startPaymentAndUploadFlow() {
    if (!currentUser) {
        openAuthModal();
        return;
    }

    if (selectedUpload.files.length === 0) {
        alert("Please select files or a folder to upload.");
        return;
    }

    const token = getAuthToken();
    const plan = getSelectedPlan();
    const btn = document.getElementById("btnPayAndUpload");
    btn.disabled = true;

    if (selectedUpload.totalSize > plan.capacity_bytes) {
        alert(`Your file (${formatBytes(selectedUpload.totalSize)}) is larger than the purchased ${plan.capacity_gb} GB plan (${formatBytes(plan.capacity_bytes)}).\n\nPlease select a larger storage plan.`);
        btn.disabled = false;
        return;
    }

    if (activeEntitlementForUpload) {
        await executeDirectUpload(token, activeEntitlementForUpload);
        return;
    }

    try {
        const orderRes = await fetch("/api/payment/create-order", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify({
                plan_id: plan.id,
                file_size: selectedUpload.totalSize
            })
        });

        if (!orderRes.ok) {
            const err = await orderRes.json();
            showPaymentFailureModal({
                description: err.error || "Server could not initialize payment order.",
                code: "ORDER_CREATION_FAILED",
                source: "backend"
            });
            btn.disabled = false;
            return;
        }

        const orderInfo = await orderRes.json();

        // Check if Razorpay JS is available in the browser window and live order was created
        const canUseRazorpayModal = typeof window.Razorpay !== "undefined" &&
            orderInfo.key_id &&
            !orderInfo.is_mock &&
            !orderInfo.key_id.includes("local") &&
            !orderInfo.key_id.includes("default");

        if (canUseRazorpayModal) {
            const options = {
                key: orderInfo.key_id,
                amount: orderInfo.amount_subunits,
                currency: orderInfo.currency,
                name: "Sortify Cloud",
                description: `${plan.name} (${plan.capacity_gb} GB Storage • 30 Days)`,
                order_id: orderInfo.order_id,
                prefill: {
                    email: currentUser.email,
                    name: currentUser.display_name || "Sortify User"
                },
                theme: { color: "#4b6b54" },
                handler: async function (response) {
                    await verifyAndExecuteUpload(token, plan, orderInfo, response);
                },
                modal: {
                    ondismiss: function () {
                        btn.disabled = false;
                    }
                }
            };

            const rzp = new window.Razorpay(options);
            rzp.on("payment.failed", function (response) {
                showPaymentFailureModal(response.error || {
                    description: "Payment transaction was declined or cancelled.",
                    code: "PAYMENT_FAILED",
                    source: "bank"
                });
            });
            rzp.open();
        } else {
            // Local / Mock test mode auto-verification
            const testResponse = {
                razorpay_order_id: orderInfo.order_id,
                razorpay_payment_id: `pay_test_${generateUUID().substring(0, 10)}`,
                razorpay_signature: "sig_mock_verified"
            };
            await verifyAndExecuteUpload(token, plan, orderInfo, testResponse);
        }

    } catch (e) {
        showPaymentFailureModal({
            description: e.message || "Failed to initialize payment.",
            code: "CLIENT_EXCEPTION",
            source: "browser"
        });
        btn.disabled = false;
    }
}

function showPaymentFailureModal(err) {
    const modal = document.getElementById("paymentFailModal");
    const descEl = document.getElementById("failErrorDescription");
    const codeEl = document.getElementById("failErrorCode");
    const paymentIdEl = document.getElementById("failPaymentId");
    const sourceEl = document.getElementById("failErrorSource");
    const btn = document.getElementById("btnPayAndUpload");

    if (descEl) descEl.textContent = err.description || err.reason || "The payment transaction was cancelled or declined by your bank.";
    if (codeEl) codeEl.textContent = err.code || "TRANSACTION_DECLINED";
    if (paymentIdEl) paymentIdEl.textContent = err.metadata?.payment_id || err.payment_id || "—";
    if (sourceEl) sourceEl.textContent = `${err.source || 'bank'} / ${err.step || 'payment_authorization'}`;

    if (modal) modal.classList.remove("hidden");
    if (btn) btn.disabled = false;
}

function closePaymentFailureModal() {
    document.getElementById("paymentFailModal")?.classList.add("hidden");
    const btn = document.getElementById("btnPayAndUpload");
    if (btn) btn.disabled = false;
}

async function verifyAndExecuteUpload(token, plan, orderInfo, razorpayResponse) {
    const progressBox = document.getElementById("uploadProgressBox");
    const progressStatus = document.getElementById("progressStatus");
    const progressPct = document.getElementById("progressPct");
    const progressBarFill = document.getElementById("progressBarFill");

    progressBox.classList.remove("hidden");
    progressStatus.textContent = "Verifying payment authorization with server...";
    progressBarFill.style.width = "10%";
    progressPct.textContent = "10%";

    try {
        const verifyRes = await fetch("/api/payment/verify", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify({
                order_id: razorpayResponse.razorpay_order_id,
                payment_id: razorpayResponse.razorpay_payment_id,
                signature: razorpayResponse.razorpay_signature,
                plan_id: plan.id
            })
        });

        if (!verifyRes.ok) {
            const err = await verifyRes.json();
            throw new Error(`Signature verification failed: ${err.error}`);
        }

        const entitlementData = await verifyRes.json();
        activeEntitlementForUpload = entitlementData;

        progressStatus.textContent = `✅ Payment Verified (${plan.capacity_gb} GB Purchased). Uploading file...`;
        await executeDirectUpload(token, entitlementData);

    } catch (e) {
        progressBox.classList.add("hidden");
        showPaymentFailureModal({
            description: `Verification error: ${e.message}`,
            code: "SIGNATURE_VERIFICATION_FAILED",
            source: "backend_hmac"
        });
    }
}

async function executeDirectUpload(token, entitlement) {
    const progressBox = document.getElementById("uploadProgressBox");
    const progressStatus = document.getElementById("progressStatus");
    const progressPct = document.getElementById("progressPct");
    const progressBarFill = document.getElementById("progressBarFill");
    const progressTransferred = document.getElementById("progressTransferred");
    const progressSpeed = document.getElementById("progressSpeed");

    progressBox.classList.remove("hidden");
    progressBarFill.style.width = "15%";
    progressPct.textContent = "15%";

    try {
        let uploadBlob = null;
        let finalName = "archive.zip";
        let isZip = false;
        let fileCount = 1;

        const isFolderMode = selectedUpload.mode === "folder";
        const isMultiFiles = selectedUpload.files.length > 1;

        if (isFolderMode || isMultiFiles) {
            isZip = true;
            fileCount = selectedUpload.files.length;
            finalName = selectedUpload.folderName ? `${selectedUpload.folderName}.zip` : "files_archive.zip";

            progressStatus.textContent = `Packing ${fileCount} files into ZIP archive...`;
            progressBarFill.style.width = "25%";
            progressPct.textContent = "25%";

            if (typeof window.JSZip === "undefined") {
                throw new Error("JSZip compression library is missing. Please refresh the page.");
            }

            const zip = new window.JSZip();
            for (const file of selectedUpload.files) {
                const relativePath = file.webkitRelativePath || file.name;
                zip.file(relativePath, file);
            }

            uploadBlob = await zip.generateAsync({
                type: "blob",
                compression: "DEFLATE",
                compressionOptions: { level: 1 }
            }, (meta) => {
                const pct = Math.round(25 + meta.percent * 0.25);
                progressBarFill.style.width = `${pct}%`;
                progressPct.textContent = `${pct}%`;
                progressStatus.textContent = `Packaging ZIP (${Math.round(meta.percent)}%)...`;
            });
        } else {
            uploadBlob = selectedUpload.files[0];
            finalName = uploadBlob.name;
            isZip = finalName.toLowerCase().endsWith(".zip");
            fileCount = 1;
        }

        if (uploadBlob.size > entitlement.capacity_bytes) {
            throw new Error(`Your file (${formatBytes(uploadBlob.size)}) exceeds your purchased plan capacity (${formatBytes(entitlement.capacity_bytes)}).`);
        }

        progressStatus.textContent = `Uploading ${finalName} to storage...`;
        progressBarFill.style.width = "50%";
        progressPct.textContent = "50%";
        progressTransferred.textContent = `0 B / ${formatBytes(uploadBlob.size)}`;

        const startTime = Date.now();

        // Perform direct high-speed upload to backend server with byte progress
        const uploadResult = await new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open("POST", "/api/upload/file");
            xhr.setRequestHeader("Authorization", `Bearer ${token}`);
            xhr.setRequestHeader("X-Entitlement-Id", entitlement.entitlement_id || entitlement.id);
            xhr.setRequestHeader("X-File-Name", encodeURIComponent(finalName));
            xhr.setRequestHeader("X-Is-Zip", isZip ? "1" : "0");
            xhr.setRequestHeader("X-File-Count", String(fileCount));
            xhr.setRequestHeader("X-Folder-Name", encodeURIComponent(selectedUpload.folderName || ""));

            xhr.upload.onprogress = (event) => {
                if (event.lengthComputable) {
                    const pct = Math.round(50 + (event.loaded / event.total) * 45);
                    progressBarFill.style.width = `${pct}%`;
                    progressPct.textContent = `${pct}%`;
                    progressTransferred.textContent = `${formatBytes(event.loaded)} / ${formatBytes(event.total)}`;
                    const elapsed = Math.max(0.1, (Date.now() - startTime) / 1000);
                    const speed = event.loaded / elapsed;
                    progressSpeed.textContent = `Speed: ${formatBytes(speed)}/s`;
                }
            };

            xhr.onload = () => {
                if (xhr.status >= 200 && xhr.status < 300) {
                    try {
                        resolve(JSON.parse(xhr.responseText));
                    } catch (err) {
                        resolve({ success: true });
                    }
                } else {
                    try {
                        const errJson = JSON.parse(xhr.responseText);
                        reject(new Error(errJson.error || `Upload failed with status ${xhr.status}`));
                    } catch (err) {
                        reject(new Error(`Upload failed with status ${xhr.status}`));
                    }
                }
            };

            xhr.onerror = () => reject(new Error("Network connection error during file upload."));
            xhr.send(uploadBlob);
        });

        progressBarFill.style.width = "100%";
        progressPct.textContent = "100%";
        progressStatus.textContent = "✅ Upload complete! Cloud file ACTIVE.";

        activeEntitlementForUpload = null;

        setTimeout(() => {
            progressBox.classList.add("hidden");
            resetSelectedUpload();
            closeUploadModal();
            loadDashboardData();
            alert(`🎉 '${finalName}' is safely stored in temporary cloud storage!\n\nStatus: ACTIVE\nStorage: 30 Days Retention.`);
        }, 1000);

    } catch (e) {
        alert(`Upload error: ${e.message}\n\n💡 Your payment is verified. You can retry the upload using the 'Resume Upload' banner.`);
        progressBox.classList.add("hidden");
        document.getElementById("btnPayAndUpload").disabled = false;
        checkPendingEntitlements(token);
    }
}

// ==============================================================================
// Downloads, Extensions & Auto-Purge
// ==============================================================================
async function downloadFile(fileId) {
    if (!currentUser) return;
    const token = getAuthToken();
    try {
        // Direct download URL with authentication token
        const downloadUrl = `/api/files/${fileId}/download?token=${token}`;
        const a = document.createElement("a");
        a.href = downloadUrl;
        a.target = "_blank";
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);

        // Auto-purge retrieved file from storage
        setTimeout(async () => {
            try {
                await fetch(`/api/files/${fileId}/complete-retrieval`, {
                    method: "POST",
                    headers: { "Authorization": `Bearer ${token}` }
                });
                loadDashboardData();
            } catch (purgeErr) {
                console.warn("Auto-purge notice:", purgeErr);
            }
        }, 2000);
    } catch (e) {
        alert(`Download failed: ${e.message}`);
    }
}

function openExtendModal(fileId) {
    activeExtendFile = currentFiles.find(f => f.id === fileId);
    if (!activeExtendFile) return;

    document.getElementById("extendTargetName").textContent = activeExtendFile.original_name;
    document.getElementById("extendDaysInput").value = 3;
    updateExtendQuote();
    document.getElementById("extendModal")?.classList.remove("hidden");
}

function closeExtendModal() {
    document.getElementById("extendModal")?.classList.add("hidden");
    activeExtendFile = null;
}

function updateExtendQuote() {
    const days = parseInt(document.getElementById("extendDaysInput").value, 10) || 1;
    const price = days * (appConfig.base_price_inr * appConfig.daily_extension_rate);
    document.getElementById("extendPriceTotal").textContent = `₹${price.toFixed(2)} INR`;
}

async function confirmExtendPayment() {
    if (!activeExtendFile || !currentUser) return;
    const token = getAuthToken();
    const days = parseInt(document.getElementById("extendDaysInput").value, 10) || 1;

    try {
        const extendRes = await fetch(`/api/files/${activeExtendFile.id}/extend`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${token}`
            },
            body: JSON.stringify({ additional_days: days })
        });

        if (extendRes.ok) {
            closeExtendModal();
            loadDashboardData();
            alert(`🎉 Storage extended by ${days} days!`);
        } else {
            const err = await extendRes.json();
            alert(`Extension failed: ${err.error}`);
        }
    } catch (e) {
        alert(`Extension failed: ${e.message}`);
    }
}

async function deleteFile(fileId, optionalName) {
    const fileObj = currentFiles.find(f => f.id === fileId);
    const fileName = optionalName || (fileObj ? fileObj.original_name : "this file");
    if (!confirm(`Permanently delete '${fileName}' from temporary cloud storage?\nThis action cannot be undone.`)) {
        return;
    }
    const token = getAuthToken();
    try {
        const res = await fetch(`/api/files/${fileId}`, {
            method: "DELETE",
            headers: { "Authorization": `Bearer ${token}` }
        });
        if (res.ok) loadDashboardData();
        else {
            const err = await res.json();
            alert(`Delete failed: ${err.error}`);
        }
    } catch (e) {
        alert(`Delete failed: ${e.message}`);
    }
}

// ==============================================================================
// Event Listeners
// ==============================================================================
function initEventListeners() {
    document.getElementById("themeToggleBtn")?.addEventListener("click", toggleTheme);

    // Navigation
    document.getElementById("navAllFiles")?.addEventListener("click", () => switchView("files"));
    document.getElementById("navPricing")?.addEventListener("click", () => switchView("pricing"));
    document.getElementById("btnSidebarUpgrade")?.addEventListener("click", () => switchView("pricing"));
    document.getElementById("btnHeaderPricing")?.addEventListener("click", (e) => {
        e.preventDefault();
        switchView("pricing");
    });
    document.getElementById("btnHeaderNewUpload")?.addEventListener("click", () => {
        switchView("files");
        openUploadModal();
    });
    document.getElementById("navUploadAction")?.addEventListener("click", () => {
        switchView("files");
        openUploadModal();
    });

    document.getElementById("authActionBtn")?.addEventListener("click", () => {
        if (currentUser) signOut();
        else openAuthModal();
    });

    document.getElementById("closeUploadModalBtn")?.addEventListener("click", closeUploadModal);
    document.getElementById("cancelUploadModalBtn")?.addEventListener("click", closeUploadModal);
    document.getElementById("closeAuthModalBtn")?.addEventListener("click", closeAuthModal);
    document.getElementById("closeExtendModalBtn")?.addEventListener("click", closeExtendModal);
    document.getElementById("cancelExtendBtn")?.addEventListener("click", closeExtendModal);
    document.getElementById("closeFailModalBtn")?.addEventListener("click", closePaymentFailureModal);
    document.getElementById("dismissFailModalBtn")?.addEventListener("click", closePaymentFailureModal);
    document.getElementById("retryPaymentBtn")?.addEventListener("click", () => {
        closePaymentFailureModal();
        startPaymentAndUploadFlow();
    });

    // Mobile Drawer Navigation
    const mobileMenuBtn = document.getElementById("btnMobileMenuToggle");
    const closeSidebarBtn = document.getElementById("btnCloseSidebar");
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");

    function openMobileSidebar() {
        sidebar?.classList.add("open");
        backdrop?.classList.add("active");
    }
    function closeMobileSidebar() {
        sidebar?.classList.remove("open");
        backdrop?.classList.remove("active");
    }

    mobileMenuBtn?.addEventListener("click", openMobileSidebar);
    closeSidebarBtn?.addEventListener("click", closeMobileSidebar);
    backdrop?.addEventListener("click", closeMobileSidebar);

    // Auto-close sidebar on item click on mobile
    document.querySelectorAll(".sidebar .nav-item").forEach(item => {
        item.addEventListener("click", () => {
            if (window.innerWidth <= 900) closeMobileSidebar();
        });
    });

    // Verification Banner Actions
    document.getElementById("resendVerifyBtn")?.addEventListener("click", resendVerificationEmail);
    document.getElementById("checkVerifyBtn")?.addEventListener("click", checkVerificationStatus);
    document.getElementById("footerNavFiles")?.addEventListener("click", () => switchView("files"));

    // Cookie Consent Banner
    if (!localStorage.getItem("sortify_cookie_consent")) {
        document.getElementById("cookieBanner")?.classList.remove("hidden");
    }
    document.getElementById("cookieAcceptBtn")?.addEventListener("click", () => {
        localStorage.setItem("sortify_cookie_consent", "accepted");
        document.getElementById("cookieBanner")?.classList.add("hidden");
    });
    document.getElementById("cookieEssentialBtn")?.addEventListener("click", () => {
        localStorage.setItem("sortify_cookie_consent", "essential");
        document.getElementById("cookieBanner")?.classList.add("hidden");
    });

    // Continue with Google
    document.getElementById("btnGoogleAuth")?.addEventListener("click", signInWithGoogle);

    // Auth Form Tabs
    function setAuthTab(tab) {
        document.querySelectorAll(".auth-tab-btn").forEach(b => {
            b.classList.toggle("active", b.getAttribute("data-tab") === tab);
        });
        document.getElementById("signInForm")?.classList.toggle("hidden", tab !== "signin");
        document.getElementById("otpAuthForm")?.classList.toggle("hidden", tab !== "otp");
        document.getElementById("signUpForm")?.classList.toggle("hidden", tab !== "signup");
        document.getElementById("forgotForm")?.classList.toggle("hidden", tab !== "forgot");
        document.getElementById("authAlert")?.classList.add("hidden");
    }

    document.querySelectorAll(".auth-tab-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            setAuthTab(btn.getAttribute("data-tab"));
        });
    });

    document.getElementById("switchToOtpBtn")?.addEventListener("click", () => setAuthTab("otp"));
    document.getElementById("switchToPasswordBtn")?.addEventListener("click", () => setAuthTab("signin"));
    document.getElementById("switchToForgotBtn")?.addEventListener("click", () => setAuthTab("forgot"));

    // Auth Forms Submit
    document.getElementById("signInForm")?.addEventListener("submit", (e) => {
        e.preventDefault();
        signIn(document.getElementById("loginEmail").value.trim(), document.getElementById("loginPassword").value);
    });

    // Email OTP Authentication
    document.getElementById("btnRequestOtp")?.addEventListener("click", () => {
        requestOtpCode(document.getElementById("otpLoginEmail").value.trim());
    });

    document.getElementById("otpAuthForm")?.addEventListener("submit", (e) => {
        e.preventDefault();
        verifyOtpCode(
            document.getElementById("otpLoginEmail").value.trim(),
            document.getElementById("otpLoginCode").value.trim()
        );
    });

    document.getElementById("signUpForm")?.addEventListener("submit", (e) => {
        e.preventDefault();
        signUp(
            document.getElementById("regEmail").value.trim(),
            document.getElementById("regPassword").value,
            document.getElementById("regName").value.trim()
        );
    });

    document.getElementById("forgotForm")?.addEventListener("submit", (e) => {
        e.preventDefault();
        forgotPassword(document.getElementById("forgotEmail").value.trim());
    });

    // Search & Category Filters
    document.getElementById("globalSearchInput")?.addEventListener("input", () => renderFilesTable(currentFiles));
    document.getElementById("btnRefreshFiles")?.addEventListener("click", loadDashboardData);

    document.querySelectorAll(".pill-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            document.querySelectorAll(".filter-pills .pill-btn").forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            currentStatusFilter = btn.getAttribute("data-status");
            renderFilesTable(currentFiles);
        });
    });

    document.querySelectorAll(".sidebar-nav .nav-item[data-filter-type]").forEach(btn => {
        btn.addEventListener("click", () => {
            switchView("files");
            document.querySelectorAll(".sidebar-nav .nav-item").forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            const filterType = btn.getAttribute("data-filter-type");
            currentCategoryFilter = filterType || "all";
            renderFilesTable(currentFiles);
        });
    });

    document.getElementById("btnPayAndUpload")?.addEventListener("click", startPaymentAndUploadFlow);
    document.getElementById("extendDaysInput")?.addEventListener("input", updateExtendQuote);
    document.getElementById("confirmExtendBtn")?.addEventListener("click", confirmExtendPayment);
}

// Utilities
function formatBytes(bytes, decimals = 1) {
    if (!bytes || bytes === 0) return "0 B";
    const k = 1024;
    const dm = decimals < 0 ? 0 : decimals;
    const sizes = ["B", "KB", "MB", "GB", "TB"];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + " " + sizes[i];
}

function escapeHtml(text) {
    if (!text) return "";
    return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

function generateUUID() {
    return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
        const r = Math.random() * 16 | 0, v = c === "x" ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}
