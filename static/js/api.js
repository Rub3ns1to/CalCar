/**
 * Cliente HTTP para la API FastAPI de CalCar.
 */

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    let detail = `Error HTTP ${response.status}`;
    if (data && typeof data.detail === 'string') {
      detail = data.detail;
    } else if (data && Array.isArray(data.detail) && data.detail.length > 0) {
      detail = data.detail.map((item) => item.msg || String(item)).join(' · ');
    }
    throw new Error(detail);
  }
  return data;
}

export function fetchHealth() {
  return requestJson('/api/v1/health');
}

export function fetchCatalog() {
  return requestJson('/api/v1/catalog');
}

export function fetchModelInfo() {
  return requestJson('/api/v1/model-info');
}

export function postValuate(payload) {
  return requestJson('/api/v1/valuate', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function postGenerateAd(payload) {
  return requestJson('/api/v1/generate-ad', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}
