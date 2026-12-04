/**
 * Galería local de fotos del vehículo (hasta 20 imágenes) con visor ampliable (Lightbox).
 * Las imágenes permanecen en el navegador del usuario sin enviarse a servidores externos.
 */

const MAX_PHOTOS = 20;

export class PhotoGalleryController {
  constructor() {
    this.photos = []; // [{ id, name, url }]
    this.activeIndex = 0;

    this.dropzoneEl = document.getElementById('photo-dropzone');
    this.inputEl = document.getElementById('photo-input');
    this.counterEl = document.getElementById('photo-counter');
    this.gridEl = document.getElementById('photo-grid');
    this.limitNoticeEl = document.getElementById('photo-limit-notice');

    this.lightboxEl = document.getElementById('photo-lightbox');
    this.lightboxImgEl = document.getElementById('lightbox-img');
    this.lightboxCaptionEl = document.getElementById('lightbox-caption');
    this.lightboxPrevBtn = document.getElementById('lightbox-prev');
    this.lightboxNextBtn = document.getElementById('lightbox-next');
    this.lightboxCloseBtn = document.getElementById('lightbox-close');

    this._bindEvents();
    this._renderGrid();
  }

  _bindEvents() {
    if (this.dropzoneEl && this.inputEl) {
      this.dropzoneEl.addEventListener('click', () => {
        this.inputEl.click();
      });

      this.inputEl.addEventListener('change', (event) => {
        if (event.target.files && event.target.files.length > 0) {
          this.addFiles(event.target.files);
          this.inputEl.value = '';
        }
      });

      this.dropzoneEl.addEventListener('dragover', (event) => {
        event.preventDefault();
        this.dropzoneEl.classList.add('is-dragover');
      });

      this.dropzoneEl.addEventListener('dragleave', () => {
        this.dropzoneEl.classList.remove('is-dragover');
      });

      this.dropzoneEl.addEventListener('drop', (event) => {
        event.preventDefault();
        this.dropzoneEl.classList.remove('is-dragover');
        if (event.dataTransfer && event.dataTransfer.files.length > 0) {
          this.addFiles(event.dataTransfer.files);
        }
      });
    }

    if (this.lightboxCloseBtn) {
      this.lightboxCloseBtn.addEventListener('click', () => this.closeLightbox());
    }
    if (this.lightboxPrevBtn) {
      this.lightboxPrevBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.stepLightbox(-1);
      });
    }
    if (this.lightboxNextBtn) {
      this.lightboxNextBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.stepLightbox(1);
      });
    }
    if (this.lightboxEl) {
      this.lightboxEl.addEventListener('click', (event) => {
        if (event.target === this.lightboxEl) {
          this.closeLightbox();
        }
      });
    }

    document.addEventListener('keydown', (event) => {
      if (!this.lightboxEl || this.lightboxEl.classList.contains('hidden')) return;
      if (event.key === 'Escape') {
        this.closeLightbox();
      } else if (event.key === 'ArrowLeft') {
        this.stepLightbox(-1);
      } else if (event.key === 'ArrowRight') {
        this.stepLightbox(1);
      }
    });
  }

  addFiles(fileList) {
    const incoming = Array.from(fileList).filter((file) => file.type.startsWith('image/'));
    if (incoming.length === 0) return;

    const remaining = MAX_PHOTOS - this.photos.length;
    const accepted = incoming.slice(0, Math.max(0, remaining));

    accepted.forEach((file, idx) => {
      const url = URL.createObjectURL(file);
      this.photos.push({
        id: `${Date.now()}-${idx}-${Math.random().toString(36).slice(2, 7)}`,
        name: file.name,
        url,
      });
    });

    if (this.limitNoticeEl) {
      if (incoming.length > remaining) {
        this.limitNoticeEl.textContent = `Máximo ${MAX_PHOTOS} fotos por coche.`;
        this.limitNoticeEl.classList.remove('hidden');
      } else {
        this.limitNoticeEl.classList.add('hidden');
      }
    }

    this._renderGrid();
  }

  removePhoto(photoId) {
    const idx = this.photos.findIndex((p) => p.id === photoId);
    if (idx === -1) return;
    URL.revokeObjectURL(this.photos[idx].url);
    this.photos.splice(idx, 1);

    if (this.limitNoticeEl) {
      this.limitNoticeEl.classList.add('hidden');
    }

    if (this.photos.length === 0) {
      this.closeLightbox();
    } else if (this.activeIndex >= this.photos.length) {
      this.activeIndex = this.photos.length - 1;
    }
    this._renderGrid();
  }

  _renderGrid() {
    if (this.counterEl) {
      this.counterEl.textContent = `${this.photos.length} / ${MAX_PHOTOS} fotos`;
    }
    if (!this.gridEl) return;

    this.gridEl.innerHTML = '';
    if (this.photos.length === 0) {
      this.gridEl.classList.add('hidden');
      return;
    }

    this.gridEl.classList.remove('hidden');
    this.photos.forEach((photo, index) => {
      const item = document.createElement('div');
      item.className = 'photo-thumb aspect-[4/3] group';
      item.title = 'Haz clic para ampliar';

      const img = document.createElement('img');
      img.src = photo.url;
      img.alt = photo.name;
      img.className = 'w-full h-full object-cover';

      const removeBtn = document.createElement('button');
      removeBtn.type = 'button';
      removeBtn.setAttribute('aria-label', 'Eliminar foto');
      removeBtn.textContent = '×';
      removeBtn.className =
        'absolute top-1 right-1 h-5 w-5 rounded-full bg-black/75 hover:bg-[#DC1E35] text-white text-xs font-bold flex items-center justify-center opacity-90 transition';
      removeBtn.addEventListener('click', (event) => {
        event.stopPropagation();
        this.removePhoto(photo.id);
      });

      item.addEventListener('click', () => {
        this.openLightbox(index);
      });

      item.appendChild(img);
      item.appendChild(removeBtn);
      this.gridEl.appendChild(item);
    });
  }

  renderResultStrip(containerEl) {
    if (!containerEl) return;
    containerEl.innerHTML = '';
    if (this.photos.length === 0) {
      containerEl.classList.add('hidden');
      return;
    }

    containerEl.classList.remove('hidden');
    this.photos.forEach((photo, index) => {
      const thumbBtn = document.createElement('button');
      thumbBtn.type = 'button';
      thumbBtn.className =
        'photo-thumb h-14 w-20 shrink-0 rounded-lg overflow-hidden border border-[#E2E6EC] focus:outline-none focus:ring-2 focus:ring-[#DC1E35]';
      thumbBtn.title = `Ampliar ${photo.name}`;

      const img = document.createElement('img');
      img.src = photo.url;
      img.alt = photo.name;
      img.className = 'w-full h-full object-cover';

      thumbBtn.appendChild(img);
      thumbBtn.addEventListener('click', () => this.openLightbox(index));
      containerEl.appendChild(thumbBtn);
    });
  }

  openLightbox(index) {
    if (this.photos.length === 0 || !this.lightboxEl) return;
    this.activeIndex = ((index % this.photos.length) + this.photos.length) % this.photos.length;
    this._updateLightboxView();
    this.lightboxEl.classList.remove('hidden');
  }

  stepLightbox(delta) {
    if (this.photos.length <= 1) return;
    this.activeIndex =
      ((this.activeIndex + delta) % this.photos.length + this.photos.length) % this.photos.length;
    this._updateLightboxView();
  }

  _updateLightboxView() {
    const current = this.photos[this.activeIndex];
    if (!current) return;
    this.lightboxImgEl.src = current.url;
    this.lightboxImgEl.alt = current.name;
    this.lightboxCaptionEl.textContent = `${this.activeIndex + 1} / ${this.photos.length} · ${current.name}`;

    const showNav = this.photos.length > 1;
    if (this.lightboxPrevBtn) this.lightboxPrevBtn.classList.toggle('hidden', !showNav);
    if (this.lightboxNextBtn) this.lightboxNextBtn.classList.toggle('hidden', !showNav);
  }

  closeLightbox() {
    if (!this.lightboxEl) return;
    this.lightboxEl.classList.add('hidden');
  }
}
