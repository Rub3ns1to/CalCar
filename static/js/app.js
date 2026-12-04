/**
 * Orquestador principal de la interfaz CalCar.
 */

import {
  fetchCatalog,
  fetchHealth,
  fetchModelInfo,
  postGenerateAd,
  postValuate,
} from './api.js';
import { renderDepreciationChart, renderFactorsChart } from './charts.js';
import { getDgtBadgeInfo } from './dgt.js';
import { VehicleFormController } from './form.js';
import { PhotoGalleryController } from './photos.js';

let lastPayload = null;
let lastValuation = null;
let selectedPlatform = 'wallapop';

function formatEur(value) {
  return `${Math.round(Number(value)).toLocaleString('es-ES')} €`;
}

function escapeHtml(text) {
  return String(text)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}

function renderDashboard(result, photoCtrl) {
  document.getElementById('empty-state').classList.add('hidden');
  const dashboard = document.getElementById('results-dashboard');
  dashboard.classList.remove('hidden');

  const v = result.vehicle;
  const p = result.prices;
  const d = result.dealer_comparison;

  document.getElementById('res-vehicle-title').textContent = `${v.make} ${v.model} (${v.year})`;
  document.getElementById('res-vehicle-meta').textContent =
    `${v.km.toLocaleString('es-ES')} km · ${v.power_cv} CV · ${v.fuel} · ${v.transmission} · ${v.province}`;

  const dgtInfo = getDgtBadgeInfo(v.dgt_label);
  const resDgtBadge = document.getElementById('res-dgt-badge');
  resDgtBadge.className = `dgt-badge ${dgtInfo.cssClass}`;
  resDgtBadge.textContent = dgtInfo.text;

  const sign = p.condition_adjustment_pct > 0 ? '+' : '';
  document.getElementById('res-condition-pill').textContent =
    `Estado ${v.condition} (${sign}${p.condition_adjustment_pct.toFixed(1)} %)`;

  // Mostrar tira de fotos subidas (clicables para ampliar en Lightbox)
  photoCtrl.renderResultStrip(document.getElementById('res-photo-strip'));

  document.getElementById('price-fast-sale').textContent = formatEur(p.fast_sale_price_eur);
  document.getElementById('price-fair').textContent = formatEur(p.fair_price_eur);
  document.getElementById('price-fair-range').textContent =
    `Rango óptimo: ${formatEur(p.fair_min_eur)} – ${formatEur(p.fair_max_eur)}`;
  document.getElementById('price-listing').textContent = formatEur(p.listing_price_eur);
  document.getElementById('price-negotiation-hint').textContent =
    `Incluye +${formatEur(p.negotiation_margin_eur)} (+${p.negotiation_margin_pct} %) de margen para regateo.`;

  document.getElementById('dealer-discount-badge').textContent =
    `Descuento medio -${d.dealer_discount_pct} %`;
  document.getElementById('dealer-savings').textContent = `+${formatEur(d.private_sale_savings_eur)}`;
  const dealerRatioPct = Math.max(55, Math.min(90, Math.round((d.dealer_offer_mid_eur / p.fair_price_eur) * 100)));
  document.getElementById('dealer-bar-fill').style.width = `${dealerRatioPct}%`;
  document.getElementById('dealer-offer-range').textContent =
    `Compraventa estimado: ${formatEur(d.dealer_offer_mid_eur)} (banda ${formatEur(d.dealer_offer_min_eur)} – ${formatEur(d.dealer_offer_max_eur)})`;
  document.getElementById('dealer-fair-ref').textContent =
    `Venta particular: ${formatEur(p.fair_price_eur)}`;

  document.getElementById('base-ref-note').textContent =
    `Impacto en € respecto al valor medio de referencia (${formatEur(result.base_market_reference_eur)})`;
  renderFactorsChart(document.getElementById('factors-chart'), result.factors);

  document.getElementById('annual-km-note').textContent =
    `Proyección con ~${result.estimated_annual_km.toLocaleString('es-ES')} km/año estimados`;
  renderDepreciationChart(document.getElementById('depreciation-chart'), result.depreciation_3y);

  const depTable = document.getElementById('depreciation-table');
  depTable.innerHTML = '';
  result.depreciation_3y.forEach((pt) => {
    const cell = document.createElement('div');
    cell.className = 'rounded-xl bg-[#F8FAFC] border border-[#E2E6EC] p-2';
    const dropText = pt.offset_years === 0 ? 'Actual' : `-${pt.cumulative_drop_pct} %`;
    cell.innerHTML = `
      <div class="text-[10px] font-bold uppercase text-[#64748B]">${escapeHtml(pt.label)}</div>
      <div class="font-display text-xs sm:text-sm font-bold text-[#111827] tabular-nums mt-0.5">${escapeHtml(formatEur(pt.estimated_price_eur))}</div>
      <div class="text-[10px] font-semibold ${pt.offset_years === 0 ? 'text-[#059669]' : 'text-[#DC1E35]'}">${escapeHtml(dropText)}</div>
    `;
    depTable.appendChild(cell);
  });

  document.getElementById('ad-result-box').classList.add('hidden');
}

function renderAdResult(ad) {
  const box = document.getElementById('ad-result-box');
  box.classList.remove('hidden');

  const highlightsEl = document.getElementById('ad-highlights');
  highlightsEl.innerHTML = '';
  ad.highlights.forEach((item) => {
    const pill = document.createElement('span');
    pill.className =
      'text-[11px] font-medium px-2.5 py-1 rounded-full bg-[#ECFDF5] text-[#065F46] border border-[#A7F3D0]';
    pill.textContent = item;
    highlightsEl.appendChild(pill);
  });

  document.getElementById('ad-textarea').value = ad.full_text;
}

function renderModelModal(info) {
  const m = info.metrics || {};
  const importanceEntries = Object.entries(info.feature_importance || {}).slice(0, 6);
  const maxImp = importanceEntries.length > 0 ? Math.max(...importanceEntries.map(([, val]) => val), 0.01) : 1;

  const featureLabels = {
    car_age: 'Antigüedad',
    power_cv: 'Potencia (CV)',
    dgt_label: 'Etiqueta DGT',
    model: 'Modelo',
    km: 'Kilómetros',
    make: 'Marca',
    transmission: 'Cambio',
    make_model: 'Marca + Modelo',
    km_per_year: 'Km anuales',
    fuel: 'Combustible',
    province: 'Provincia',
  };

  const barsHtml = importanceEntries
    .map(([key, val]) => {
      const pct = Math.round(val * 100);
      const width = Math.max(6, Math.round((val / maxImp) * 100));
      const label = featureLabels[key] || key;
      return `
        <div class="space-y-1">
          <div class="flex justify-between text-xs">
            <span class="text-[#111827] font-medium">${escapeHtml(label)}</span>
            <span class="text-[#64748B] tabular-nums">${pct} %</span>
          </div>
          <div class="h-2 rounded-full bg-[#E2E8F0] overflow-hidden">
            <div class="h-full bg-[#DC1E35] rounded-full" style="width:${width}%"></div>
          </div>
        </div>
      `;
    })
    .join('');

  document.getElementById('model-modal-body').innerHTML = `
    <div class="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-center">
      <div class="rounded-xl bg-[#F8FAFC] border border-[#E2E6EC] p-3">
        <div class="text-[11px] text-[#64748B]">R² test</div>
        <div class="font-display text-lg font-bold text-[#059669] tabular-nums">${Number(m.r2 || 0).toFixed(4)}</div>
      </div>
      <div class="rounded-xl bg-[#F8FAFC] border border-[#E2E6EC] p-3">
        <div class="text-[11px] text-[#64748B]">Error mediano</div>
        <div class="font-display text-lg font-bold text-[#111827] tabular-nums">${escapeHtml(formatEur(m.median_ae_eur || 0))}</div>
      </div>
      <div class="rounded-xl bg-[#F8FAFC] border border-[#E2E6EC] p-3">
        <div class="text-[11px] text-[#64748B]">MAE</div>
        <div class="font-display text-lg font-bold text-[#111827] tabular-nums">${escapeHtml(formatEur(m.mae_eur || 0))}</div>
      </div>
      <div class="rounded-xl bg-[#F8FAFC] border border-[#E2E6EC] p-3">
        <div class="text-[11px] text-[#64748B]">RMSE</div>
        <div class="font-display text-lg font-bold text-[#111827] tabular-nums">${escapeHtml(formatEur(m.rmse_eur || 0))}</div>
      </div>
    </div>
    <div class="rounded-xl bg-[#F8FAFC] border border-[#E2E6EC] p-3 text-xs text-[#475569] space-y-1">
      <div><strong class="text-[#111827]">Motor de cálculo:</strong> ${escapeHtml(info.model_type)} entrenado con datos reales</div>
      <div><strong class="text-[#111827]">Muestra de mercado:</strong> ${Number(info.clean_rows).toLocaleString('es-ES')} vehículos de España (${escapeHtml(info.dataset_source)})</div>
      <div><strong class="text-[#111827]">Calibración temporal:</strong> snapshot ${escapeHtml(info.training_snapshot_year)} → referencia ${escapeHtml(info.reference_year)}</div>
    </div>
    <div class="space-y-2">
      <div class="text-xs font-bold uppercase tracking-wider text-[#334155]">Variables más influyentes</div>
      ${barsHtml}
    </div>
  `;
}

async function copyTextToClipboard(text) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const textarea = document.getElementById('ad-textarea');
  textarea.select();
  document.execCommand('copy');
}

document.addEventListener('DOMContentLoaded', async () => {
  const formCtrl = new VehicleFormController();
  const photoCtrl = new PhotoGalleryController();
  const statusBadge = document.getElementById('engine-status-badge');
  const submitBtn = document.getElementById('submit-btn');

  async function runValuation() {
    const payload = formCtrl.readPayload();
    if (!payload) return;

    submitBtn.disabled = true;
    const originalHtml = submitBtn.innerHTML;
    submitBtn.textContent = 'Calculando tasación...';
    try {
      const result = await postValuate(payload);
      lastPayload = payload;
      lastValuation = result;
      renderDashboard(result, photoCtrl);
    } catch (err) {
      formCtrl.showError(err.message || 'No se pudo completar la tasación.');
    } finally {
      submitBtn.disabled = false;
      submitBtn.innerHTML = originalHtml;
    }
  }

  try {
    const [health, catalog] = await Promise.all([fetchHealth(), fetchCatalog()]);
    formCtrl.initCatalog(catalog);

    if (health.model_ready) {
      statusBadge.innerHTML =
        '<span class="h-2 w-2 rounded-full bg-[#10B981]"></span> Tasador listo';
      statusBadge.classList.add('border-emerald-700/70', 'text-emerald-200');
    } else {
      statusBadge.innerHTML =
        '<span class="h-2 w-2 rounded-full bg-[#F59E0B]"></span> Modelo pendiente';
    }
  } catch (err) {
    statusBadge.innerHTML =
      '<span class="h-2 w-2 rounded-full bg-[#EF233C]"></span> Error de conexión';
    formCtrl.showError(err.message || 'No se pudo cargar el catálogo de vehículos.');
  }

  formCtrl.form.addEventListener('submit', (event) => {
    event.preventDefault();
    runValuation();
  });

  document.getElementById('load-sample-btn').addEventListener('click', () => {
    formCtrl.applyNextSampleCar();
  });

  document.getElementById('hero-sample-btn').addEventListener('click', () => {
    formCtrl.applyNextSampleCar();
    runValuation();
  });

  document.querySelectorAll('#ad-platform-group button[data-platform]').forEach((btn) => {
    btn.addEventListener('click', () => {
      selectedPlatform = btn.dataset.platform;
      document.querySelectorAll('#ad-platform-group button[data-platform]').forEach((b) => {
        b.classList.toggle('is-active', b.dataset.platform === selectedPlatform);
      });
    });
  });

  const generateAdBtn = document.getElementById('generate-ad-btn');
  generateAdBtn.addEventListener('click', async () => {
    if (!lastPayload || !lastValuation) return;
    generateAdBtn.disabled = true;
    generateAdBtn.textContent = 'Redactando...';
    try {
      const ad = await postGenerateAd({
        vehicle: lastPayload,
        suggested_price_eur: lastValuation.prices.listing_price_eur,
        fair_price_eur: lastValuation.prices.fair_price_eur,
        platform: selectedPlatform,
        extra_notes: document.getElementById('ad-extra-notes').value.trim() || null,
      });
      renderAdResult(ad);
    } catch (err) {
      formCtrl.showError(err.message || 'No se pudo redactar el anuncio.');
    } finally {
      generateAdBtn.disabled = false;
      generateAdBtn.textContent = 'Redactar anuncio para publicar';
    }
  });

  const copyBtn = document.getElementById('copy-ad-btn');
  copyBtn.addEventListener('click', async () => {
    const text = document.getElementById('ad-textarea').value;
    if (!text) return;
    try {
      await copyTextToClipboard(text);
      const labelSpan = copyBtn.querySelector('span');
      const prev = labelSpan.textContent;
      labelSpan.textContent = '¡Copiado al portapapeles!';
      setTimeout(() => {
        labelSpan.textContent = prev;
      }, 2000);
    } catch {
      formCtrl.showError('No se pudo copiar automáticamente; selecciona el texto manualmente.');
    }
  });

  const modal = document.getElementById('model-modal');
  let modalLoaded = false;

  document.getElementById('open-model-modal-btn').addEventListener('click', async () => {
    modal.classList.remove('hidden');
    if (modalLoaded) return;
    try {
      const info = await fetchModelInfo();
      renderModelModal(info);
      modalLoaded = true;
    } catch (err) {
      document.getElementById('model-modal-body').textContent =
        err.message || 'No se pudieron cargar las métricas del modelo.';
    }
  });

  document.getElementById('close-model-modal-btn').addEventListener('click', () => {
    modal.classList.add('hidden');
  });

  modal.addEventListener('click', (event) => {
    if (event.target === modal) modal.classList.add('hidden');
  });
});
