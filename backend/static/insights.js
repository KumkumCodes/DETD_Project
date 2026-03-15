// ============================================================================
// ML INSIGHTS PAGE LOGIC
// ============================================================================

document.addEventListener("DOMContentLoaded", () => {
    fetchInsights();
    // Refresh every 30s
    setInterval(fetchInsights, 30000);
});

async function fetchInsights() {
    try {
        const res = await fetch("/api/insights");
        const data = await res.json();
        updateUI(data);
    } catch (err) {
        console.error("Failed to fetch insights:", err);
    }
}

function updateUI(data) {
    // Metrics
    document.getElementById("confidenceVal").textContent = data.confidence + "%";
    document.getElementById("confidenceBar").style.width = data.confidence + "%";
    document.getElementById("interactionsVal").textContent = data.totalInteractions;
    document.getElementById("activeHoursVal").textContent = data.activeHoursCount;
    document.getElementById("modelStatus").textContent = "Model: " + data.modelStatus;

    // Charts
    renderProbChart(data.learnedProbability);
    renderIntensityCurve(data.intensityCurve);

    // Table
    const tableBody = document.getElementById("hourlyTableBody");
    tableBody.innerHTML = "";
    data.hourlyData.forEach(row => {
        const tr = document.createElement("tr");
        tr.style.borderBottom = "1px solid var(--border-color)";
        
        const decisionStyle = row.decision === "ON" ? "color: var(--primary-color); font-weight: bold;" : "color: var(--text-secondary);";
        
        tr.innerHTML = `
            <td style="padding: 12px; color: var(--text-primary);">${row.hour}</td>
            <td style="padding: 12px;">${row.probability}%</td>
            <td style="padding: 12px;">${row.intensity}%</td>
            <td style="padding: 12px; ${decisionStyle}">${row.decision}</td>
        `;
        tableBody.appendChild(tr);
    });
}

let probChart = null;
function renderProbChart(d) {
    const ctx = document.getElementById("probChart").getContext("2d");
    if (probChart) {
        probChart.data.labels = d.labels;
        probChart.data.datasets[0].data = d.values;
        probChart.update();
        return;
    }

    probChart = new Chart(ctx, {
        type: "bar",
        data: {
            labels: d.labels,
            datasets: [{
                label: "Learned Probability (%)",
                data: d.values,
                backgroundColor: "rgba(76, 175, 80, 0.6)",
                borderColor: "#4CAF50",
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { min: 0, max: 100, ticks: { color: "#b0b8d4" }, grid: { color: "rgba(255,255,255,0.05)" } },
                x: { ticks: { color: "#b0b8d4" }, grid: { display: false } }
            },
            plugins: {
                legend: { display: false }
            }
        }
    });
}

let intensityChart = null;
function renderIntensityCurve(d) {
    const ctx = document.getElementById("intensityCurveChart").getContext("2d");
    if (intensityChart) {
        intensityChart.data.labels = d.labels;
        intensityChart.data.datasets[0].data = d.values;
        intensityChart.update();
        return;
    }

    intensityChart = new Chart(ctx, {
        type: "line",
        data: {
            labels: d.labels,
            datasets: [{
                label: "Predicted Intensity (%)",
                data: d.values,
                borderColor: "#2196F3",
                backgroundColor: "rgba(33, 150, 243, 0.1)",
                fill: true,
                tension: 0.4,
                pointRadius: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { min: 0, max: 100, ticks: { color: "#b0b8d4" }, grid: { color: "rgba(255,255,255,0.05)" } },
                x: { ticks: { color: "#b0b8d4" }, grid: { display: false } }
            },
            plugins: {
                legend: { display: false }
            }
        }
    });
}
