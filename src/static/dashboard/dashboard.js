const historyDataElement = document.getElementById("history-chart-data");
if (historyDataElement) {
    const historyData = JSON.parse(historyDataElement.textContent);
    const colors = ["#E3C77E", "#8FA3BF", "#7C8B7A", "#B0743F", "#CFD3D9", "#6E7681"];
    const dayInMilliseconds = 24 * 60 * 60 * 1000;
    const timeRange = historyData.timestamps[historyData.timestamps.length - 1]
        - historyData.timestamps[0];
    const tickDateOptions = {
        timeZone: historyData.time_zone,
        month: "short",
        day: "numeric",
    };
    if (timeRange >= 365 * dayInMilliseconds) {
        tickDateOptions.year = "numeric";
    }
    if (timeRange < 2 * dayInMilliseconds) {
        tickDateOptions.hour = "2-digit";
        tickDateOptions.minute = "2-digit";
    }
    const tickDateFormatter = new Intl.DateTimeFormat(undefined, tickDateOptions);
    const tooltipDateFormatter = new Intl.DateTimeFormat(undefined, {
        timeZone: historyData.time_zone,
        dateStyle: "medium",
        timeStyle: "short",
    });

    new Chart(document.getElementById("wealth-history-chart"), {
        type: "line",
        data: {
            datasets: historyData.datasets.map((dataset, index) => ({
                ...dataset,
                data: dataset.data.map((value, pointIndex) => ({
                    x: historyData.timestamps[pointIndex],
                    y: value,
                })),
                borderColor: colors[index % colors.length],
                backgroundColor: colors[index % colors.length] + "22",
                borderWidth: 2,
                pointRadius: 2,
                tension: 0.2,
                spanGaps: false,
            })),
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: {
                x: {
                    type: "linear",
                    ticks: {
                        maxTicksLimit: 8,
                        callback: (value) => tickDateFormatter.format(Number(value)),
                    },
                },
                y: { beginAtZero: true },
            },
            plugins: {
                tooltip: {
                    callbacks: {
                        title: (items) => tooltipDateFormatter.format(
                            new Date(items[0].parsed.x)
                        ),
                    },
                },
            },
        },
    });
}

const allocationDataElement = document.getElementById("allocation-chart-data");
if (allocationDataElement) {
    const allocationData = JSON.parse(allocationDataElement.textContent);
    const colors = ["#E3C77E", "#8FA3BF", "#7C8B7A", "#B0743F", "#CFD3D9", "#6E7681"];
    const percentageLabelsPlugin = {
        id: "percentageLabels",
        afterDatasetsDraw(chart) {
            const values = chart.data.datasets[0].data;
            const total = values.reduce(
                (sum, value, index) => (
                    chart.getDataVisibility(index)
                        ? sum + Number(value)
                        : sum
                ),
                0
            );
            if (total <= 0) {
                return;
            }

            const { ctx } = chart;
            ctx.save();
            ctx.font = "600 11px sans-serif";
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.lineWidth = 3;
            ctx.strokeStyle = "rgba(0, 0, 0, 0.75)";
            ctx.fillStyle = "#fff";

            chart.getDatasetMeta(0).data.forEach((arc, index) => {
                if (!chart.getDataVisibility(index)) {
                    return;
                }

                const position = arc.tooltipPosition();
                const percentage = Number(values[index]) / total * 100;
                const label = `${percentage.toFixed(1)}%`;
                ctx.strokeText(label, position.x, position.y);
                ctx.fillText(label, position.x, position.y);
            });

            ctx.restore();
        },
    };

    allocationData.forEach((allocation) => {
        new Chart(document.getElementById(allocation.id), {
            type: "doughnut",
            data: {
                labels: allocation.labels,
                datasets: [{
                    data: allocation.values,
                    backgroundColor: allocation.labels.map(
                        (_, index) => colors[index % colors.length]
                    ),
                    borderWidth: 0,
                }],
            },
            plugins: [percentageLabelsPlugin],
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: "bottom" } },
            },
        });
    });
}
