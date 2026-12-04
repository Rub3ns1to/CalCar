/**
 * Gestión del formulario dependiente Marca -> Modelo, DGT en vivo y ejemplos.
 */

import { calculateDgtLabel, getDgtBadgeInfo } from './dgt.js';

const CUSTOM_MODEL_VALUE = '__custom__';

export class VehicleFormController {
  constructor() {
    this.catalog = null;
    this.sampleIndex = 0;
    this.dgtManualOverride = false;
    this.selectedFuel = 'Gasolina';
    this.selectedTransmission = 'Manual';
    this.selectedCondition = 'Bueno';

    this.form = document.getElementById('valuation-form');
    this.makeEl = document.getElementById('make');
    this.modelEl = document.getElementById('model');
    this.customModelWrapper = document.getElementById('custom-model-wrapper');
    this.customModelEl = document.getElementById('custom-model');
    this.provinceEl = document.getElementById('province');
    this.yearEl = document.getElementById('year');
    this.kmEl = document.getElementById('km');
    this.powerEl = document.getElementById('power_cv');
    this.powerHintEl = document.getElementById('power-hint');

    this.dgtSelectEl = document.getElementById('dgt_label');
    this.dgtBadgeEl = document.getElementById('dgt-badge-preview');
    this.dgtModeLabelEl = document.getElementById('dgt-mode-label');
    this.dgtResetBtn = document.getElementById('dgt-reset-btn');

    this.sampleIndicatorEl = document.getElementById('sample-indicator');
    this.formErrorEl = document.getElementById('form-error');

    this._bindEvents();
    this._syncDgtPreview();
  }

  initCatalog(catalog) {
    this.catalog = catalog;

    this.makeEl.innerHTML = '';
    catalog.makes.forEach((make) => {
      const opt = document.createElement('option');
      opt.value = make;
      opt.textContent = make;
      this.makeEl.appendChild(opt);
    });

    this.provinceEl.innerHTML = '';
    catalog.provinces.forEach((prov) => {
      const opt = document.createElement('option');
      opt.value = prov;
      opt.textContent = prov;
      this.provinceEl.appendChild(opt);
    });
    if (catalog.provinces.includes('Madrid')) {
      this.provinceEl.value = 'Madrid';
    }

    if (catalog.makes.includes('SEAT')) {
      this.makeEl.value = 'SEAT';
    }
    this._populateModelsForMake(this.makeEl.value, 'León');
    this._updatePowerHint();
  }

  _bindEvents() {
    this.makeEl.addEventListener('change', () => {
      this._populateModelsForMake(this.makeEl.value);
      this._updatePowerHint();
    });

    this.modelEl.addEventListener('change', () => {
      const isCustom = this.modelEl.value === CUSTOM_MODEL_VALUE;
      this.customModelWrapper.classList.toggle('hidden', !isCustom);
      if (isCustom) this.customModelEl.focus();
      this._updatePowerHint();
    });

    document.querySelectorAll('#fuel-group button[data-fuel]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this._setFuel(btn.dataset.fuel);
      });
    });

    document.querySelectorAll('#transmission-group button[data-transmission]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this._setTransmission(btn.dataset.transmission);
      });
    });

    document.querySelectorAll('#condition-group button[data-condition]').forEach((btn) => {
      btn.addEventListener('click', () => {
        this._setCondition(btn.dataset.condition);
      });
    });

    this.form.querySelectorAll('.check-pill input[type="checkbox"]').forEach((cb) => {
      cb.addEventListener('change', () => {
        cb.closest('.check-pill').classList.toggle('is-checked', cb.checked);
      });
    });

    this.yearEl.addEventListener('input', () => {
      if (!this.dgtManualOverride) {
        this._syncDgtPreview();
      }
    });

    this.dgtSelectEl.addEventListener('change', () => {
      this.dgtManualOverride = true;
      this._renderDgtBadge(this.dgtSelectEl.value);
      this.dgtModeLabelEl.textContent = 'Editada manualmente';
      this.dgtResetBtn.classList.remove('hidden');
    });

    this.dgtResetBtn.addEventListener('click', () => {
      this.dgtManualOverride = false;
      this._syncDgtPreview();
    });
  }

  _populateModelsForMake(make, preferredModel = null) {
    this.modelEl.innerHTML = '';
    const models = (this.catalog && this.catalog.models_by_make[make]) || [];
    models.forEach((model) => {
      const opt = document.createElement('option');
      opt.value = model;
      opt.textContent = model;
      this.modelEl.appendChild(opt);
    });

    const customOpt = document.createElement('option');
    customOpt.value = CUSTOM_MODEL_VALUE;
    customOpt.textContent = 'Otro modelo (escribir manualmente)';
    this.modelEl.appendChild(customOpt);

    if (preferredModel && models.includes(preferredModel)) {
      this.modelEl.value = preferredModel;
      this.customModelWrapper.classList.add('hidden');
    } else if (preferredModel && !models.includes(preferredModel)) {
      this.modelEl.value = CUSTOM_MODEL_VALUE;
      this.customModelEl.value = preferredModel;
      this.customModelWrapper.classList.remove('hidden');
    } else if (models.length > 0) {
      this.modelEl.value = models[0];
      this.customModelWrapper.classList.add('hidden');
    }
  }

  _updatePowerHint() {
    if (!this.catalog || !this.catalog.power_median_by_make_model) return;
    const make = this.makeEl.value;
    const model = this.modelEl.value;
    const key = `${make}__${model}`;
    const medianCv = this.catalog.power_median_by_make_model[key];
    if (medianCv) {
      this.powerHintEl.textContent = `Potencia típica para ${make} ${model}: ~${medianCv} CV`;
    } else {
      this.powerHintEl.textContent = '';
    }
  }

  _setFuel(fuel) {
    this.selectedFuel = fuel;
    document.querySelectorAll('#fuel-group button[data-fuel]').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.fuel === fuel);
    });
    if (!this.dgtManualOverride) {
      this._syncDgtPreview();
    }
  }

  _setTransmission(transmission) {
    this.selectedTransmission = transmission;
    document.querySelectorAll('#transmission-group button[data-transmission]').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.transmission === transmission);
    });
  }

  _setCondition(condition) {
    this.selectedCondition = condition;
    document.querySelectorAll('#condition-group button[data-condition]').forEach((btn) => {
      btn.classList.toggle('is-active', btn.dataset.condition === condition);
    });
  }

  _syncDgtPreview() {
    const label = calculateDgtLabel(this.yearEl.value, this.selectedFuel);
    this.dgtSelectEl.value = label;
    this._renderDgtBadge(label);
    this.dgtModeLabelEl.textContent = 'Cálculo automático';
    this.dgtResetBtn.classList.add('hidden');
  }

  _renderDgtBadge(label) {
    const info = getDgtBadgeInfo(label);
    this.dgtBadgeEl.className = `dgt-badge ${info.cssClass}`;
    this.dgtBadgeEl.textContent = info.text;
  }

  applyNextSampleCar() {
    if (!this.catalog || !this.catalog.sample_cars || this.catalog.sample_cars.length === 0) {
      return null;
    }
    const sample = this.catalog.sample_cars[this.sampleIndex % this.catalog.sample_cars.length];
    this.sampleIndex = (this.sampleIndex + 1) % this.catalog.sample_cars.length;
    const p = sample.payload;

    if (this.catalog.makes.includes(p.make)) {
      this.makeEl.value = p.make;
    }
    this._populateModelsForMake(this.makeEl.value, p.model);

    if (this.catalog.provinces.includes(p.province)) {
      this.provinceEl.value = p.province;
    }
    this.yearEl.value = p.year;
    this.kmEl.value = p.km;
    this.powerEl.value = p.power_cv;

    this.dgtManualOverride = false;
    this._setFuel(p.fuel);
    this._setTransmission(p.transmission);
    this._setCondition(p.condition);
    this._syncDgtPreview();
    this._updatePowerHint();

    const checklist = p.checklist || {};
    this.form.querySelectorAll('.check-pill input[type="checkbox"]').forEach((cb) => {
      cb.checked = Boolean(checklist[cb.name]);
      cb.closest('.check-pill').classList.toggle('is-checked', cb.checked);
    });

    this.sampleIndicatorEl.textContent = `Ejemplo cargado: ${sample.label}`;
    this.clearError();
    return sample;
  }

  showError(message) {
    this.formErrorEl.textContent = message;
    this.formErrorEl.classList.remove('hidden');
  }

  clearError() {
    this.formErrorEl.textContent = '';
    this.formErrorEl.classList.add('hidden');
  }

  readPayload() {
    this.clearError();

    const make = this.makeEl.value.trim();
    const isCustom = this.modelEl.value === CUSTOM_MODEL_VALUE;
    const model = (isCustom ? this.customModelEl.value : this.modelEl.value).trim();
    const province = this.provinceEl.value.trim();
    const year = Number(this.yearEl.value);
    const km = Number(this.kmEl.value);
    const power_cv = Number(this.powerEl.value);

    if (!make || !model) {
      this.showError('Indica una marca y un modelo válidos.');
      return null;
    }
    if (!Number.isInteger(year) || year < 1995 || year > 2026) {
      this.showError('El año de matriculación debe estar entre 1995 y 2026.');
      return null;
    }
    if (!Number.isFinite(km) || km < 0 || km > 500000) {
      this.showError('Los kilómetros deben estar entre 0 y 500.000 km.');
      return null;
    }
    if (!Number.isFinite(power_cv) || power_cv < 45 || power_cv > 650) {
      this.showError('La potencia debe estar entre 45 y 650 CV.');
      return null;
    }

    const checklist = {};
    this.form.querySelectorAll('.check-pill input[type="checkbox"]').forEach((cb) => {
      checklist[cb.name] = cb.checked;
    });

    return {
      make,
      model,
      year,
      km: Math.round(km),
      fuel: this.selectedFuel,
      transmission: this.selectedTransmission,
      power_cv: Math.round(power_cv),
      dgt_label: this.dgtManualOverride ? this.dgtSelectEl.value : null,
      province,
      condition: this.selectedCondition,
      checklist,
    };
  }
}
