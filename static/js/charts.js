/**
 * Gráficos interactivos Chart.js tematizados al cockpit Carbon & Crimson.
 */

let factorsChartInstance = null;
let depreciationChartInstance = null;

function formatEur(value, withSign = false) {
  const rounded = Math.round(Number(value));
  const absFormatted = Math.abs(rounded).toLocaleString('es-ES');
  if (withSign) {
    if (rounded > 0) return `+${absFormatted} €`;
    if (rounded < 0) return `-${absFormatted} €`;
  }
  return `${rounded < 0 ? '-' : ''}${absFormatted} €`;
}

export function renderFactorsChart(canvas, factors) {
  if (!canvas || typeof window.Chart === 'undefined') return;

  if (factorsChartInstance) {
    factorsChartInstance.destroy();
    factorsChartInstance = null;
  }

  const labels = factors.map((f) => f.label);
  const values = factors.map((f) => f.impact_eur);
  const bgColors = factors.map((f) => {
    if (f.direction === 'positive') return 'rgba(16, 185, 129, 0.85)';
    if (f.direction === 'negative') return 'rgba(239, 35, 60, 0.85)';
    return 'rgba(100, 116, 139, 0.7)';
  });
  const borderColors = factors.map((f) => {
    if (f.direction === 'positive') return '#10B981';
    if (f.direction === 'negative') return '#EF233C';
    return '#64748B';
  });

  factorsChartInstance = new window.Chart(canvas, {
    type: 'bar',
    data: {
      labels,
      datasets: [
        {
          label: 'Impacto en €',
          data: values,
          backgroundColor: bgColors,
          borderColor: borderColors,
          borderWidth: 1,
          borderRadius: 6,
          maxBarThickness: 24,
        },
      ],
    },
    options: {
      indexAxis: 'y',
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#0B0D11',
          borderColor: '#262F42',
          borderWidth: 1,
          titleColor: '#F8FAFC',
          bodyColor: '#CBD5E1',
          padding: 10,
          callbacks: {
            label(ctx) {
              const factor = factors[ctx.dataIndex];
              return `${formatEur(factor.impact_eur, true)} (${factor.detail})`;
            },
          },
        },
      },
      scales: {
        x: {
          grid: {
            color: (ctx) => (ctx.tick && ctx.tick.value === 0 ? '#475569' : 'rgba(38, 47, 66, 0.45)'),
          },
          ticks: {
            color: '#94A3B8',
            font: { size: 11 },
            callback: (val) => formatEur(val, true),
          },
        },
        y: {
          grid: { display: false },
          ticks: {
            color: '#E2E8F0',
            font: { size: 11, weight: '600' },
          },
        },
      },
    },
  });
}

export function renderDepreciationChart(canvas, points) {
  if (!canvas || typeof window.Chart === 'undefined') return;

  if (depreciationChartInstance) {
    depreciationChartInstance.destroy();
    depreciationChartInstance = null;
  }

  const ctx = canvas.getContext('2d');
  const gradient = ctx.createLinearGradient(0, 0, 0, 200);
  gradient.addColorStop(0, 'rgba(239, 35, 60, 0.35)');
  gradient.addColorStop(1, 'rgba(239, 35, 60, 0.02)');

  const labels = points.map((pt) => pt.label);
  const values = points.map((pt) => pt.estimated_price_eur);

  depreciationChartInstance = new window.Chart(canvas, {
    type: 'line',
    data: {
      labels,
      datasets: [
        {
          label: 'Valor estimado',
          data: values,
          borderColor: '#EF233C',
          backgroundColor: gradient,
          borderWidth: 2.5,
          fill: true,
          tension: 0.3,
          pointBackgroundColor: '#F59E0B',
          pointBorderColor: '#0B0D11',
          pointBorderWidth: 2,
          pointRadius: 5,
          pointHoverRadius: 7,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: '#0B0D11',
          borderColor: '#262F42',
          borderWidth: 1,
          titleColor: '#F8FAFC',
          bodyColor: '#CBD5E1',
          padding: 10,
          callbacks: {
            label(ctxItem) {
              const pt = points[ctxItem.dataIndex];
              const kmStr = pt.estimated_km.toLocaleString('es-ES');
              const lines = [
                `Precio estimado: ${formatEur(pt.estimated_price_eur)}`,
                `Kilómetros aprox.: ${kmStr} km`,
              ];
              if (pt.offset_years > 0) {
                lines.push(`Caída acumulada: -${formatEur(pt.cumulative_drop_eur)} (-${pt.cumulative_drop_pct} %)`);
              }
              return lines;
            },
          },
        },
      },
      scales: {
        x: {
          grid: { color: 'rgba(38, 47, 66, 0.35)' },
          ticks: { color: '#CBD5E1', font: { size: 11, weight: '600' } },
        },
        y: {
          grid: { color: 'rgba(38, 47, 66, 0.45)' },
          ticks: {
            color: '#94A3B8',
            font: { size: 11 },
            callback: (val) => formatEur(val),
          },
        },
      },
    },
  });
}
