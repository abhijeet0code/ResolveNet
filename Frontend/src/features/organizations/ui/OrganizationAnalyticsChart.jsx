import React, { useEffect, useRef } from "react";
import Chart from "chart.js/auto";

const palette = ["#2f6b4f", "#6f9b7b", "#a7c7ad", "#c5d9c9", "#466d59", "#8aa994"];

export default function OrganizationAnalyticsChart({ item }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !item?.counts || item.suppressed) return undefined;
    const labels = Object.keys(item.counts);
    const values = labels.map((label) => Number(item.counts[label]) || 0);
    if (!labels.length) return undefined;

    const chart = new Chart(canvas, {
      type: item.question_type === "rating" ? "bar" : "bar",
      data: {
        labels,
        datasets: [{
          label: "Responses",
          data: values,
          backgroundColor: labels.map((_, index) => palette[index % palette.length]),
          borderRadius: 4,
          maxBarThickness: 34,
        }],
      },
      options: {
        indexAxis: "y",
        responsive: true,
        maintainAspectRatio: false,
        animation: false,
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { label: (context) => `${context.parsed.x} responses` } },
        },
        scales: {
          x: { beginAtZero: true, ticks: { precision: 0 }, grid: { color: "rgba(100,116,100,0.12)" } },
          y: { grid: { display: false } },
        },
      },
    });
    return () => chart.destroy();
  }, [item]);

  if (!item?.counts || item.suppressed || !Object.keys(item.counts).length) return null;
  return (
    <div className="mt-3 h-56 w-full" role="img" aria-label={`Response distribution for ${item.prompt}`}>
      <canvas ref={canvasRef} />
    </div>
  );
}
