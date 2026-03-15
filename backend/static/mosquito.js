// ============================================================================
// SMART MOSQUITO REPELLENT DASHBOARD
// FINAL STABLE VERSION (Flask + Manual Control + ESP32 Ready)
// ============================================================================

// ======================= CONFIG ===============================
const CONFIG = {
    DASHBOARD_API: "/api/dashboard",
    MODE_API: "/api/mode",
    RELAY_API: "/api/relay",
    REFRESH_INTERVAL: 60000,   // 60 seconds
 };

// ======================= GLOBAL STATE =========================
let charts = {};
let refreshTimer = null;
let activeHoursView = "learned";
let latestDashboardData = null;

// ======================= INIT ================================
document.addEventListener("DOMContentLoaded", () => {
    console.log("Dashboard initializing...");
    initializeCharts();
    fetchDashboardData();
    startAutoRefresh();
    
    window.setMode = setMode;
    window.setRelay = setRelay;
    window.onActiveHoursModeChange = onActiveHoursModeChange
});

// ======================= DATA FETCH ==========================
async function fetchDashboardData() {
    try {
        const response = await fetch(CONFIG.DASHBOARD_API);
        if (!response.ok) throw new Error("Dashboard API error"+ response.status);
        const data = await response.json();

        updateDashboard(data);
        updateConnectionStatus("connected", data.dataSource || "Backend");
    } catch (err) {
        console.error(err);
        updateConnectionStatus("error", "Disconnected");
    }
}

// ======================= DASHBOARD UPDATE ====================
function updateDashboard(data) {
	//====TOP STATUS CARD====
    setText("operatingMode", data.operatingMode);
    setText("dataSource", data.dataSource);
    setText("peakTime", data.summary?.peakTime || "Evening");
    if (data.summary && data.summary.avgIntensity !== undefined && data.summary.avgIntensity !== null) {
    setText("avgIntensity", String(data.summary.avgIntensity) + "%");
  } else {
    setText("avgIntensity", "--");
  }
    setText("totalDuration", data.summary?.totalDuration || "--");
    setText("lastUpdate", new Date(data.timestamp).toLocaleString());
	//=====CONTROL PANEL=====
    setText("currentMode", data.operatingMode);
    setText("relayStatus",data.relayStatus);


    //==========CHARTS===========
    latestDashboardData = data;
    renderActiveHoursChart();

    updateIntensityChart(data.intensityTimeline);
    updateUsagePatternChart(data.usagePattern);
}

// ============================== DROPDOWN LOGIC ==============================

function onActiveHoursModeChange() {
  const sel = document.getElementById("activeHoursMode");
  if (!sel) return;

  activeHoursView = sel.value; // "usage" or "learned"
  renderActiveHoursChart();
}

function renderActiveHoursChart() {
  if (!latestDashboardData) return;

  // Update subtitle text (optional but very useful)
  const sub = document.getElementById("activeHoursSubtitle");

  if (activeHoursView === "usage") {
    if (sub) sub.textContent = "Usage Frequency (Historical)";
    updateActiveHoursChart(latestDashboardData.usagePattern);
  } else {
    if (sub) sub.textContent = "Learned Probability (ML)";
    updateActiveHoursChart(latestDashboardData.activeHours);
  }
}



//======================== MODE CONTROL FUNCTION ================
async function setMode(mode) {
    try {
        const res = await fetch(CONFIG.MODE_API,{
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ mode }),
        });

        const data = await res.json();
        if (data.success) {
            console.log("Mode set to", data.mode);
	}
        setText("currentMode", data.mode);
	setText("operatingMode",data.mode);
	if (data.relayStatus) setText("relayStatus",data.relayStatus);
	fetchDashboardData();
   
    } catch (err) {
        console.error("Mode change error:", err);
    }
}

// ======================= RELAY CONTROL =======================
async function setRelay(state) {
    try {
        const res = await fetch(CONFIG.RELAY_API, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ state: state })
        });

        const data = await res.json();
        if (data.success) {
            console.log("Relay set to", data.relayStatus);
	}
	if(data.success){
         setText("relayStatus", data.relayStatus);
        }
	fetchDashboardData();
    } catch (err) {
        console.error("Relay control error:", err);
    }
}
//make functions available to onclick in html
window.setMode = setMode;
window.setRelay= setRelay;
// ======================= CONNECTION STATUS ===================
function updateConnectionStatus(status, source) {
    const el = document.getElementById("connectionStatus");
    const text = el.querySelector(".status-text");

    el.className = "connection-status " + status;

    if (status === "connected") text.textContent = `Connected - ${source}`;

    else if (status === "simulation") {
        text.textContent = "Connected – " + source;
    } else {
        text.textContent = "Disconnected";
    }
}

// ======================= CHART INIT ==========================
function initializeCharts() {
  Chart.defaults.color = "#b0b8d4";

  charts = {
    activeHours: new Chart(
      document.getElementById("activeHoursChart"),
      {
        type: "bar",
        data: {
          labels: [],
          datasets: [{
            label: "Mosquito Activity",
            data: [],
            backgroundColor: "#4CAF50"
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { min: 0, max: 1 } }
        }
      }
    ),

    intensity: new Chart(
      document.getElementById("intensityChart"),
      {
        type: "line",
        data: {
          labels: [],
          datasets: [{
            label: "Intensity",
            data: [],
            borderColor: "#2196F3",
            fill: false
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false
        }
      }
    ),

    usage: new Chart(
      document.getElementById("usagePatternChart"),
      {
        type: "bar",
        data: {
          labels: [],
          datasets: [{
            label: "Usage",
            data: [],
            backgroundColor: "#FF9800"
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { min: 0, max: 1, ticks: { stepSize: 1 } } }
        }
      }
    )
  };

  console.log("Charts initialized", charts);
}

// ======================= CHART UPDATE =======================
function updateActiveHoursChart(d) {
    if (!d || !charts.activeHours) return;
    charts.activeHours.data.labels = d.labels || [];
    charts.activeHours.data.datasets[0].data = d.values || [];
    charts.activeHours.update();
}

function updateIntensityChart(d) {
    if (!d || !charts.intensity) return;
    charts.intensity.data.labels = d.labels || [];
    charts.intensity.data.datasets[0].data = d.values || [];
    charts.intensity.update();
}

function updateUsagePatternChart(d) {
    if (!d || !charts.usage) return;
    charts.usage.data.labels = d.labels || [];
    charts.usage.data.datasets[0].data = d.values || [];
    charts.usage.update();
}

// ======================= AUTO REFRESH =======================
function startAutoRefresh() {
    if (refreshTimer) clearInterval(refreshTimer);
    refreshTimer = setInterval(fetchDashboardData, CONFIG.REFRESH_INTERVAL);
}

// ======================= UTIL ===============================
function setText(id, value) {
    const el = document.getElementById(id);
    if (el) el.textContent = value !== undefined && value !== null && value !== ""? value : "--";
}

window.setMode =setMode;
window.setRelay= setRelay;

