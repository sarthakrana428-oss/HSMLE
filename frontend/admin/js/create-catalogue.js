/**
 * HSMLE INDIA - Staff Portal Catalogue Builder
 * Interactive editor built around the official current HSMLE catalogue template.
 */

const CatalogueBuilder = {
  templateDefaults: null,
  categories: [],
  allProducts: [],
  state: {
    company_name: 'HSMLE INDIA',
    iso_badge: 'ISO 9001 : 2015',
    model_number: '',
    product_name: '',
    category_id: null,
    subcategory_id: null,
    category_name: '',
    subcategory_name: '',
    description: '',
    features: [],
    specifications: [],
    accessories_notes: '',
    footer_office: '',
    footer_workshop: '',
    footer_phone: '',
    footer_email: '',
    footer_website: '',
    apply_watermark: true,
    image_base64: null,
    existing_image_url: '',
    cloned_product_id: null
  },
  lastPdfBlobUrl: null,

  async init() {
    if (!AdminAPI.checkAuthOrRedirect()) return;

    this.bindEvents();

    try {
      const data = await AdminAPI.getCatalogueTemplate();
      this.templateDefaults = data.template;
      this.categories = data.categories || [];
      this.allProducts = data.products || [];

      this.populateCategorySelect();
      this.populateProductSelectors(this.allProducts);
      this.applyTemplateData(this.templateDefaults, 'Official Blank Template');

      // Support ?clone=<product_id> deep-link from Catalogue Section
      const params = new URLSearchParams(window.location.search);
      const cloneId = params.get('clone');
      if (cloneId) {
        await this.loadFromProduct(parseInt(cloneId, 10));
      }
    } catch (err) {
      window.showAdminToast(err.message || 'Failed to load catalogue template', 'error');
    }
  },

  bindEvents() {
    const bindInput = (id, key) => {
      const el = document.getElementById(id);
      if (!el) return;
      el.addEventListener('input', () => {
        this.state[key] = el.value;
        this.renderLivePreview();
      });
    };

    bindInput('inp-product-name', 'product_name');
    bindInput('inp-model-number', 'model_number');
    bindInput('inp-iso-badge', 'iso_badge');
    bindInput('inp-company-name', 'company_name');
    bindInput('inp-description', 'description');
    bindInput('inp-accessories', 'accessories_notes');
    bindInput('inp-footer-office', 'footer_office');
    bindInput('inp-footer-workshop', 'footer_workshop');
    bindInput('inp-footer-phone', 'footer_phone');
    bindInput('inp-footer-email', 'footer_email');
    bindInput('inp-footer-website', 'footer_website');

    document.getElementById('inp-apply-watermark').addEventListener('change', (e) => {
      this.state.apply_watermark = e.target.checked;
    });

    document.getElementById('inp-category-id').addEventListener('change', (e) => {
      const catId = e.target.value ? parseInt(e.target.value, 10) : null;
      this.state.category_id = catId;
      const cat = this.categories.find(c => c.id === catId);
      this.state.category_name = cat ? cat.name : '';
      this.populateSubcategorySelect(catId, null);
      this.renderLivePreview();
    });

    document.getElementById('inp-subcategory-id').addEventListener('change', (e) => {
      const subId = e.target.value ? parseInt(e.target.value, 10) : null;
      this.state.subcategory_id = subId;
      const cat = this.categories.find(c => c.id === this.state.category_id);
      const sub = cat ? (cat.subcategories || []).find(s => s.id === subId) : null;
      this.state.subcategory_name = sub ? sub.name : '';
      this.renderLivePreview();
    });

    // Clone search & load
    document.getElementById('clone-search-input').addEventListener('input', (e) => {
      const q = e.target.value.trim().toLowerCase();
      const filtered = !q
        ? this.allProducts
        : this.allProducts.filter(p =>
            (p.product_name || '').toLowerCase().includes(q) ||
            (p.model_number || '').toLowerCase().includes(q) ||
            (p.category_name || '').toLowerCase().includes(q)
          );
      this.populateProductSelectors(filtered, true);
    });

    document.getElementById('btn-load-clone').addEventListener('click', () => {
      const sel = document.getElementById('clone-product-select');
      if (!sel.value) {
        window.showAdminToast('Please choose an existing machine catalogue first', 'warning');
        return;
      }
      this.loadFromProduct(parseInt(sel.value, 10));
    });

    document.getElementById('btn-reset-template').addEventListener('click', () => {
      if (this.templateDefaults) {
        this.state.cloned_product_id = null;
        this.applyTemplateData(this.templateDefaults, 'Official Blank Template');
        window.showAdminToast('Reset to official HSMLE template', 'info');
      }
    });

    // Image file upload
    document.getElementById('inp-image-file').addEventListener('change', (e) => {
      const file = e.target.files && e.target.files[0];
      if (!file) return;
      if (file.size > 15 * 1024 * 1024) {
        window.showAdminToast('Image must be under 15 MB', 'error');
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        this.state.image_base64 = reader.result;
        this.updateImagePreviewUI();
        this.renderLivePreview();
      };
      reader.readAsDataURL(file);
    });

    document.getElementById('btn-clear-image').addEventListener('click', () => {
      this.state.image_base64 = null;
      this.state.existing_image_url = '';
      document.getElementById('inp-image-file').value = '';
      this.updateImagePreviewUI();
      this.renderLivePreview();
    });

    // Features & Specs dynamic buttons
    document.getElementById('btn-add-feature').addEventListener('click', () => {
      this.state.features.push('');
      this.renderFeaturesEditor();
      this.renderLivePreview();
    });

    document.getElementById('btn-add-spec').addEventListener('click', () => {
      this.state.specifications.push({ name: '', value: '' });
      this.renderSpecsEditor();
      this.renderLivePreview();
    });

    document.getElementById('btn-toggle-bulk-specs').addEventListener('click', () => {
      document.getElementById('bulk-specs-panel').classList.toggle('hidden');
    });

    document.getElementById('btn-apply-bulk-specs').addEventListener('click', () => {
      const raw = document.getElementById('inp-bulk-specs').value || '';
      const lines = raw.split(/\r?\n/).map(l => l.trim()).filter(Boolean);
      let added = 0;
      for (const line of lines) {
        let parts = line.includes('\t') ? line.split('\t') : line.split(':');
        if (parts.length >= 2) {
          const name = parts[0].trim();
          const value = parts.slice(1).join(':').trim();
          if (name || value) {
            this.state.specifications.push({ name, value });
            added++;
          }
        }
      }
      if (added > 0) {
        document.getElementById('inp-bulk-specs').value = '';
        document.getElementById('bulk-specs-panel').classList.add('hidden');
        this.renderSpecsEditor();
        this.renderLivePreview();
        window.showAdminToast(`Added ${added} specification rows`, 'success');
      } else {
        window.showAdminToast('Use "Parameter : Value" or tab-separated lines', 'warning');
      }
    });

    // Preview tabs
    document.getElementById('tab-live-preview').addEventListener('click', () => this.switchPreviewTab('live'));
    document.getElementById('tab-pdf-preview').addEventListener('click', () => this.switchPreviewTab('pdf'));

    // Top bar actions
    document.getElementById('btn-generate-pdf').addEventListener('click', () => this.generatePdfPreview());
    document.getElementById('btn-download-pdf').addEventListener('click', () => this.downloadPdfDirectly());

    // Save Modal
    document.getElementById('btn-open-save-modal').addEventListener('click', () => this.openSaveModal());
    document.getElementById('btn-close-save-modal').addEventListener('click', () => this.closeSaveModal());
    document.getElementById('btn-cancel-save').addEventListener('click', () => this.closeSaveModal());
    document.getElementById('btn-confirm-save').addEventListener('click', () => this.confirmSave());

    document.querySelectorAll('input[name="save_mode"]').forEach(radio => {
      radio.addEventListener('change', () => {
        const mode = document.querySelector('input[name="save_mode"]:checked').value;
        document.getElementById('save-attach-options').classList.toggle('hidden', mode !== 'attach_existing');
      });
    });
  },

  populateCategorySelect() {
    const sel = document.getElementById('inp-category-id');
    sel.innerHTML = '<option value="">Select category...</option>' +
      this.categories.map(c => `<option value="${c.id}">${this.escapeHtml(c.name)}</option>`).join('');
  },

  populateSubcategorySelect(catId, selectedSubId) {
    const sel = document.getElementById('inp-subcategory-id');
    const cat = this.categories.find(c => c.id === catId);
    const subs = cat ? (cat.subcategories || []) : [];
    sel.innerHTML = '<option value="">Select subcategory...</option>' +
      subs.map(s => `<option value="${s.id}" ${s.id === selectedSubId ? 'selected' : ''}>${this.escapeHtml(s.name)}</option>`).join('');
    if (selectedSubId) {
      const sub = subs.find(s => s.id === selectedSubId);
      this.state.subcategory_id = sub ? sub.id : null;
      this.state.subcategory_name = sub ? sub.name : '';
    } else {
      this.state.subcategory_id = null;
      this.state.subcategory_name = '';
    }
  },

  populateProductSelectors(products, onlyCloneSelect = false) {
    const optionsHtml = products.map(p =>
      `<option value="${p.id}">[${this.escapeHtml(p.model_number || 'N/A')}] ${this.escapeHtml(p.product_name)}</option>`
    ).join('');

    const cloneSel = document.getElementById('clone-product-select');
    cloneSel.innerHTML = '<option value="">— Select existing catalogue to clone —</option>' + optionsHtml;

    if (!onlyCloneSelect) {
      const targetSel = document.getElementById('save-target-product');
      targetSel.innerHTML = '<option value="">— Select target product —</option>' + optionsHtml;
    }
  },

  async loadFromProduct(productId) {
    try {
      const data = await AdminAPI.getCatalogueFromProduct(productId);
      this.state.cloned_product_id = data.product_id;
      this.applyTemplateData(data, `Cloned from #${data.product_id} (${data.model_number || 'Product'})`);
      window.showAdminToast(`Loaded current catalogue template for ${data.product_name}`, 'success');
    } catch (err) {
      window.showAdminToast(err.message || 'Failed to load product catalogue', 'error');
    }
  },

  applyTemplateData(src, badgeLabel) {
    this.state.company_name = src.company_name || 'HSMLE INDIA';
    this.state.iso_badge = src.iso_badge || 'ISO 9001 : 2015';
    this.state.model_number = src.model_number || '';
    this.state.product_name = src.product_name || '';
    this.state.category_id = src.category_id || null;
    this.state.subcategory_id = src.subcategory_id || null;
    this.state.category_name = src.category_name || '';
    this.state.subcategory_name = src.subcategory_name || '';
    this.state.description = src.description || '';
    this.state.features = Array.isArray(src.features) ? [...src.features] : [];
    this.state.specifications = Array.isArray(src.specifications)
      ? src.specifications.map(s => ({ name: s.name || '', value: s.value || '' }))
      : [];
    this.state.accessories_notes = src.accessories_notes || '';
    this.state.footer_office = src.footer_office || '';
    this.state.footer_workshop = src.footer_workshop || '';
    this.state.footer_phone = src.footer_phone || '';
    this.state.footer_email = src.footer_email || '';
    this.state.footer_website = src.footer_website || '';
    this.state.apply_watermark = src.apply_watermark !== false;
    this.state.image_base64 = null;
    this.state.existing_image_url = src.existing_image_url || '';

    // Sync inputs
    document.getElementById('inp-product-name').value = this.state.product_name;
    document.getElementById('inp-model-number').value = this.state.model_number;
    document.getElementById('inp-iso-badge').value = this.state.iso_badge;
    document.getElementById('inp-company-name').value = this.state.company_name;
    document.getElementById('inp-description').value = this.state.description;
    document.getElementById('inp-accessories').value = this.state.accessories_notes;
    document.getElementById('inp-footer-office').value = this.state.footer_office;
    document.getElementById('inp-footer-workshop').value = this.state.footer_workshop;
    document.getElementById('inp-footer-phone').value = this.state.footer_phone;
    document.getElementById('inp-footer-email').value = this.state.footer_email;
    document.getElementById('inp-footer-website').value = this.state.footer_website;
    document.getElementById('inp-apply-watermark').checked = this.state.apply_watermark;
    document.getElementById('inp-image-file').value = '';
    document.getElementById('loaded-source-badge').textContent = badgeLabel || 'Official Template';

    const catSel = document.getElementById('inp-category-id');
    catSel.value = this.state.category_id ? String(this.state.category_id) : '';
    if (this.state.category_id) {
      this.populateSubcategorySelect(this.state.category_id, this.state.subcategory_id);
    } else {
      document.getElementById('inp-subcategory-id').innerHTML = '<option value="">Select subcategory...</option>';
    }

    this.updateImagePreviewUI();
    this.renderFeaturesEditor();
    this.renderSpecsEditor();
    this.renderLivePreview();
  },

  resolveActiveImageSrc() {
    if (this.state.image_base64) return this.state.image_base64;
    if (this.state.existing_image_url) {
      const url = this.state.existing_image_url;
      if (url.startsWith('http://') || url.startsWith('https://') || url.startsWith('data:')) return url;
      return `${AdminAPI.getBaseUrl()}${url.startsWith('/') ? '' : '/'}${url}`;
    }
    return '';
  },

  updateImagePreviewUI() {
    const imgEl = document.getElementById('img-upload-preview');
    const phEl = document.getElementById('img-upload-placeholder');
    const clearBtn = document.getElementById('btn-clear-image');
    const statusEl = document.getElementById('img-source-status');
    const src = this.resolveActiveImageSrc();

    if (src) {
      imgEl.src = src;
      imgEl.classList.remove('hidden');
      phEl.classList.add('hidden');
      clearBtn.classList.remove('hidden');
      statusEl.textContent = this.state.image_base64 ? 'Using uploaded photo' : 'Using current product photo';
    } else {
      imgEl.src = '';
      imgEl.classList.add('hidden');
      phEl.classList.remove('hidden');
      clearBtn.classList.add('hidden');
      statusEl.textContent = 'No photo attached yet';
    }
  },

  renderFeaturesEditor() {
    const container = document.getElementById('features-list');
    if (!this.state.features.length) {
      container.innerHTML = '<p class="text-xs text-slate-400 italic">No features added yet. Click "+ Add Bullet" above.</p>';
      return;
    }
    container.innerHTML = this.state.features.map((feat, idx) => `
      <div class="flex items-center gap-2">
        <span class="w-2 h-2 rounded-full bg-amber-500 shrink-0"></span>
        <input type="text" data-feat-idx="${idx}" value="${this.escapeAttr(feat)}" placeholder="Enter key feature or application..." class="feat-input flex-1 px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg focus:outline-none focus:border-blue-500">
        <button type="button" data-del-feat="${idx}" class="del-feat-btn px-2 py-1 text-xs font-bold text-red-500 hover:bg-red-50 rounded cursor-pointer" title="Remove">✕</button>
      </div>
    `).join('');

    container.querySelectorAll('.feat-input').forEach(inp => {
      inp.addEventListener('input', (e) => {
        const i = parseInt(e.target.dataset.featIdx, 10);
        this.state.features[i] = e.target.value;
        this.renderLivePreview();
      });
    });

    container.querySelectorAll('.del-feat-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const i = parseInt(e.target.dataset.delFeat, 10);
        this.state.features.splice(i, 1);
        this.renderFeaturesEditor();
        this.renderLivePreview();
      });
    });
  },

  renderSpecsEditor() {
    const container = document.getElementById('specs-list');
    if (!this.state.specifications.length) {
      container.innerHTML = '<p class="text-xs text-slate-400 italic">No specification rows yet. Click "+ Add Row" or "Bulk Paste".</p>';
      return;
    }
    container.innerHTML = this.state.specifications.map((sp, idx) => `
      <div class="grid grid-cols-12 gap-2 items-center">
        <input type="text" data-spec-idx="${idx}" data-spec-field="name" value="${this.escapeAttr(sp.name)}" placeholder="e.g. Capacity" class="spec-input col-span-5 px-2.5 py-1.5 text-xs font-semibold border border-slate-300 rounded-lg focus:outline-none focus:border-blue-500">
        <input type="text" data-spec-idx="${idx}" data-spec-field="value" value="${this.escapeAttr(sp.value)}" placeholder="e.g. 1000 kN" class="spec-input col-span-6 px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg focus:outline-none focus:border-blue-500">
        <button type="button" data-del-spec="${idx}" class="del-spec-btn col-span-1 py-1 text-xs font-bold text-red-500 hover:bg-red-50 rounded cursor-pointer text-center" title="Remove">✕</button>
      </div>
    `).join('');

    container.querySelectorAll('.spec-input').forEach(inp => {
      inp.addEventListener('input', (e) => {
        const i = parseInt(e.target.dataset.specIdx, 10);
        const f = e.target.dataset.specField;
        this.state.specifications[i][f] = e.target.value;
        this.renderLivePreview();
      });
    });

    container.querySelectorAll('.del-spec-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        const i = parseInt(e.target.dataset.delSpec, 10);
        this.state.specifications.splice(i, 1);
        this.renderSpecsEditor();
        this.renderLivePreview();
      });
    });
  },

  buildHeaderHtml() {
    const logoUrl = `${AdminAPI.getBaseUrl()}/static/images/branding/logo.png`;
    return `
      <div style="height:6px;background:#0B2D56;"></div>
      <div style="height:3px;background:#D99810;"></div>
      <div class="px-6 pt-3 pb-2.5 flex items-center justify-between border-b-2" style="border-color:#0B2D56;">
        <div class="flex items-center gap-2.5 min-w-0">
          <img src="${logoUrl}" alt="HSMLE" class="h-10 w-auto object-contain shrink-0" onerror="this.style.display='none'">
          <div class="min-w-0">
            <div class="text-sm font-black tracking-tight truncate" style="color:#0B2D56;">${this.escapeHtml(this.state.company_name || 'HSMLE INDIA')}</div>
            <div class="text-[8px] font-bold uppercase tracking-wider text-slate-500">Precision Metallurgical &amp; Material Testing Equipment</div>
          </div>
        </div>
        ${this.state.iso_badge ? `
          <div class="px-2.5 py-1 rounded border text-center shrink-0" style="background:#F8F1DF;border-color:#D99810;">
            <div class="text-[6.5px] font-bold uppercase" style="color:#0B2D56;">Certified Company</div>
            <div class="text-[10px] font-black leading-tight" style="color:#071E3B;">${this.escapeHtml(this.state.iso_badge)}</div>
          </div>
        ` : ''}
      </div>
    `;
  },

  buildFooterHtml(pageNum, totalPages) {
    return `
      <div class="mt-auto px-6 pt-2 pb-2.5 border-t-2 text-[7.5px] leading-snug text-slate-600 flex items-start justify-between gap-3" style="border-color:#0B2D56;">
        <div class="max-w-[62%] space-y-0.5">
          <div>${this.escapeHtml(this.state.footer_office)}</div>
          <div>${this.escapeHtml(this.state.footer_workshop)}</div>
        </div>
        <div class="text-right space-y-0.5 shrink-0">
          <div class="font-bold" style="color:#0B2D56;">${this.escapeHtml(this.state.footer_phone)}</div>
          <div>${this.escapeHtml(this.state.footer_email)}</div>
          <div>${this.escapeHtml(this.state.footer_website)}</div>
          <div class="font-bold pt-0.5" style="color:#0B2D56;">Page ${pageNum} of ${totalPages}</div>
        </div>
      </div>
      <div style="height:5px;background:#0B2D56;"></div>
    `;
  },

  renderLivePreview() {
    const eyebrow = [this.state.category_name, this.state.subcategory_name].filter(Boolean).join(' › ');
    const imgSrc = this.resolveActiveImageSrc();
    const feats = this.state.features.map(f => f.trim()).filter(Boolean);
    const specs = this.state.specifications.filter(s => (s.name || '').trim() || (s.value || '').trim());
    const hasPage2 = specs.length > 0 || (this.state.accessories_notes || '').trim().length > 0;
    const totalPages = hasPage2 ? 2 : 1;

    const p1 = document.getElementById('live-page-1');
    p1.innerHTML = `
      ${this.buildHeaderHtml()}
      <div class="px-6 py-3 flex-1 flex flex-col gap-2.5 overflow-hidden">
        <div class="flex items-center justify-between gap-2">
          <span class="text-[8.5px] font-bold uppercase tracking-wider truncate" style="color:#D99810;">${this.escapeHtml(eyebrow || 'HSMLE PRODUCT CATALOGUE')}</span>
          ${this.state.model_number ? `<span class="px-2 py-0.5 rounded text-[8.5px] font-bold text-white shrink-0" style="background:#0B2D56;">MODEL: ${this.escapeHtml(this.state.model_number)}</span>` : ''}
        </div>
        <h3 class="text-base font-black uppercase leading-tight" style="color:#0B2D56;">${this.escapeHtml(this.state.product_name || 'UNTITLED PRODUCT')}</h3>

        <div class="w-full h-52 rounded-lg border border-slate-200 bg-white flex items-center justify-center p-2 overflow-hidden">
          ${imgSrc
            ? `<img src="${imgSrc}" alt="Product" class="max-h-full max-w-full object-contain">`
            : `<span class="text-[10px] font-semibold text-slate-400">PRODUCT IMAGE PLACEHOLDER</span>`
          }
        </div>

        ${this.state.description ? `
          <div>
            <div class="flex items-center gap-1.5 pb-1 mb-1 border-b border-slate-200">
              <span class="w-1 h-3 inline-block" style="background:#D99810;"></span>
              <span class="text-[9.5px] font-black uppercase" style="color:#0B2D56;">Product Description</span>
            </div>
            <p class="text-[9px] leading-relaxed text-slate-800 whitespace-pre-line">${this.escapeHtml(this.state.description)}</p>
          </div>
        ` : ''}

        ${feats.length ? `
          <div>
            <div class="flex items-center gap-1.5 pb-1 mb-1 border-b border-slate-200">
              <span class="w-1 h-3 inline-block" style="background:#D99810;"></span>
              <span class="text-[9.5px] font-black uppercase" style="color:#0B2D56;">Features &amp; Applications</span>
            </div>
            <ul class="space-y-1">
              ${feats.slice(0, 7).map(f => `
                <li class="flex items-start gap-1.5 text-[8.8px] leading-snug text-slate-800">
                  <span class="w-1.5 h-1.5 rounded-full mt-1 shrink-0" style="background:#D99810;"></span>
                  <span>${this.escapeHtml(f)}</span>
                </li>
              `).join('')}
              ${feats.length > 7 ? `<li class="text-[8px] italic text-slate-500">+ ${feats.length - 7} more features (auto-paginated in PDF)</li>` : ''}
            </ul>
          </div>
        ` : ''}
      </div>
      ${this.buildFooterHtml(1, totalPages)}
    `;

    const p2 = document.getElementById('live-page-2');
    p2.classList.toggle('hidden', !hasPage2);
    if (hasPage2) {
      p2.innerHTML = `
        ${this.buildHeaderHtml()}
        <div class="px-6 py-3 flex-1 flex flex-col gap-3 overflow-hidden">
          <div>
            <div class="text-xs font-black uppercase" style="color:#0B2D56;">${this.escapeHtml(this.state.product_name || 'UNTITLED PRODUCT')} — TECHNICAL SPECIFICATIONS</div>
            ${this.state.model_number ? `<div class="text-[9px] font-bold" style="color:#D99810;">Model: ${this.escapeHtml(this.state.model_number)}</div>` : ''}
          </div>

          ${specs.length ? `
            <div>
              <div class="flex items-center gap-1.5 pb-1 mb-1.5 border-b border-slate-200">
                <span class="w-1 h-3 inline-block" style="background:#D99810;"></span>
                <span class="text-[9.5px] font-black uppercase" style="color:#0B2D56;">Specifications &amp; Operating Parameters</span>
              </div>
              <table class="w-full border-collapse text-[8.5px]">
                <thead>
                  <tr style="background:#0B2D56;color:#fff;">
                    <th class="text-left px-2 py-1.5 font-bold w-2/5 border border-slate-300">Parameter</th>
                    <th class="text-left px-2 py-1.5 font-bold border border-slate-300">Specification</th>
                  </tr>
                </thead>
                <tbody>
                  ${specs.slice(0, 16).map((sp, i) => `
                    <tr style="background:${i % 2 === 1 ? '#F1F5F9' : '#FFFFFF'};">
                      <td class="px-2 py-1.5 font-semibold border border-slate-200" style="color:#071E3B;">${this.escapeHtml(sp.name || '—')}</td>
                      <td class="px-2 py-1.5 text-slate-800 border border-slate-200">${this.escapeHtml(sp.value || '—')}</td>
                    </tr>
                  `).join('')}
                </tbody>
              </table>
              ${specs.length > 16 ? `<div class="text-[8px] italic text-slate-500 mt-1">+ ${specs.length - 16} more rows (auto-paginated onto Page 3+ in PDF)</div>` : ''}
            </div>
          ` : ''}

          ${(this.state.accessories_notes || '').trim() ? `
            <div class="p-2.5 rounded-lg border" style="background:#F8F1DF;border-color:#D99810;">
              <div class="text-[8.5px] font-black uppercase mb-0.5" style="color:#0B2D56;">Standard Accessories &amp; Notes</div>
              <p class="text-[8.5px] leading-relaxed text-slate-800 whitespace-pre-line">${this.escapeHtml(this.state.accessories_notes)}</p>
            </div>
          ` : ''}
        </div>
        ${this.buildFooterHtml(2, totalPages)}
      `;
    }
  },

  switchPreviewTab(tab) {
    const isLive = tab === 'live';
    document.getElementById('pane-live-preview').classList.toggle('hidden', !isLive);
    document.getElementById('pane-pdf-preview').classList.toggle('hidden', isLive);

    const tLive = document.getElementById('tab-live-preview');
    const tPdf = document.getElementById('tab-pdf-preview');
    if (isLive) {
      tLive.className = 'px-3 py-1.5 text-xs font-bold rounded-lg bg-amber-500 text-slate-950 cursor-pointer transition';
      tPdf.className = 'px-3 py-1.5 text-xs font-bold rounded-lg bg-slate-800 text-slate-300 hover:text-white cursor-pointer transition';
    } else {
      tPdf.className = 'px-3 py-1.5 text-xs font-bold rounded-lg bg-amber-500 text-slate-950 cursor-pointer transition';
      tLive.className = 'px-3 py-1.5 text-xs font-bold rounded-lg bg-slate-800 text-slate-300 hover:text-white cursor-pointer transition';
    }
  },

  buildPayload(extra = {}) {
    return {
      company_name: this.state.company_name,
      iso_badge: this.state.iso_badge,
      model_number: this.state.model_number,
      product_name: this.state.product_name,
      category_id: this.state.category_id,
      subcategory_id: this.state.subcategory_id,
      category_name: this.state.category_name,
      subcategory_name: this.state.subcategory_name,
      description: this.state.description,
      features: this.state.features.map(f => f.trim()).filter(Boolean),
      specifications: this.state.specifications
        .filter(s => (s.name || '').trim() || (s.value || '').trim())
        .map(s => ({ name: (s.name || '').trim(), value: (s.value || '').trim() })),
      accessories_notes: this.state.accessories_notes,
      footer_office: this.state.footer_office,
      footer_workshop: this.state.footer_workshop,
      footer_phone: this.state.footer_phone,
      footer_email: this.state.footer_email,
      footer_website: this.state.footer_website,
      apply_watermark: this.state.apply_watermark,
      image_base64: this.state.image_base64,
      existing_image_url: this.state.existing_image_url,
      ...extra
    };
  },

  async generatePdfPreview() {
    if (!this.state.product_name.trim()) {
      window.showAdminToast('Please enter a Product Name first', 'warning');
      return;
    }

    this.switchPreviewTab('pdf');
    const loading = document.getElementById('pdf-loading-state');
    const empty = document.getElementById('pdf-empty-state');
    const iframe = document.getElementById('pdf-preview-iframe');

    empty.classList.add('hidden');
    iframe.classList.add('hidden');
    loading.classList.remove('hidden');

    try {
      const { blob, pages } = await AdminAPI.previewCataloguePdf(this.buildPayload());
      if (this.lastPdfBlobUrl) URL.revokeObjectURL(this.lastPdfBlobUrl);
      this.lastPdfBlobUrl = URL.createObjectURL(blob);

      iframe.src = this.lastPdfBlobUrl;
      iframe.classList.remove('hidden');
      document.getElementById('preview-status-pill').textContent = `PDF Ready • ${pages} Page${pages > 1 ? 's' : ''} • ${(blob.size / 1024).toFixed(0)} KB`;
      window.showAdminToast(`Generated ${pages}-page HSMLE catalogue PDF`, 'success');
    } catch (err) {
      empty.classList.remove('hidden');
      window.showAdminToast(err.message || 'Failed to generate PDF preview', 'error');
    } finally {
      loading.classList.add('hidden');
    }
  },

  async downloadPdfDirectly() {
    if (!this.state.product_name.trim()) {
      window.showAdminToast('Please enter a Product Name first', 'warning');
      return;
    }
    try {
      const { blob } = await AdminAPI.previewCataloguePdf(this.buildPayload());
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      const slug = (this.state.product_name || this.state.model_number || 'HSMLE-CATALOGUE')
        .toUpperCase()
        .replace(/[^A-Z0-9]+/g, '-')
        .replace(/^-|-$/g, '');
      a.href = url;
      a.download = `${slug || 'HSMLE-CATALOGUE'}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
      window.showAdminToast('Catalogue PDF downloaded', 'success');
    } catch (err) {
      window.showAdminToast(err.message || 'Failed to download PDF', 'error');
    }
  },

  async openSaveModal() {
    if (!this.state.product_name.trim()) {
      window.showAdminToast('Please enter a Product Name before saving', 'warning');
      return;
    }

    // If editing/cloning an existing catalogue, automatically replace it without showing options
    if (this.state.cloned_product_id) {
      const btn = document.getElementById('btn-open-save');
      const origHtml = btn ? btn.innerHTML : '';
      if (btn) {
        btn.disabled = true;
        btn.textContent = 'Saving...';
      }
      try {
        await AdminAPI.saveCatalogueBuilder(this.buildPayload({
          save_mode: 'attach_existing',
          target_product_id: this.state.cloned_product_id,
          sync_product_fields: true,
        }));
        window.showAdminToast('Existing catalogue replaced with new changes!', 'success');
      } catch (err) {
        window.showAdminToast(err.message || 'Failed to replace catalogue', 'error');
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = origHtml;
        }
      }
      return;
    }

    const resBox = document.getElementById('save-result-box');
    resBox.classList.add('hidden');
    resBox.innerHTML = '';

    // Pre-select cloned product if user cloned an existing product
    if (this.state.cloned_product_id) {
      document.getElementById('save-target-product').value = String(this.state.cloned_product_id);
    }

    document.getElementById('save-modal').classList.remove('hidden');
  },

  closeSaveModal() {
    document.getElementById('save-modal').classList.add('hidden');
  },

  async confirmSave() {
    const mode = document.querySelector('input[name="save_mode"]:checked').value;
    const targetProductId = document.getElementById('save-target-product').value
      ? parseInt(document.getElementById('save-target-product').value, 10)
      : null;
    const syncFields = document.getElementById('save-sync-fields').checked;
    const customFilename = document.getElementById('save-custom-filename').value.trim() || null;

    if (mode === 'attach_existing' && !targetProductId) {
      window.showAdminToast('Please select the target product to attach this catalogue to', 'warning');
      return;
    }

    const btn = document.getElementById('btn-confirm-save');
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = 'Generating & Saving...';

    try {
      const res = await AdminAPI.saveCatalogueBuilder(this.buildPayload({
        save_mode: mode,
        target_product_id: targetProductId,
        sync_product_fields: syncFields,
        custom_filename: customFilename
      }));

      const fullPdfUrl = `${AdminAPI.getBaseUrl()}${res.catalogue_path}`;
      const resBox = document.getElementById('save-result-box');
      resBox.innerHTML = `
        <div class="font-bold">${this.escapeHtml(res.message)}</div>
        <div class="text-[11px]">File: <code class="bg-white px-1 rounded">${this.escapeHtml(res.filename)}</code> (${res.pages} pages, ${(res.size_bytes / 1024).toFixed(0)} KB)</div>
        <div class="pt-1 flex flex-wrap gap-2">
          <a href="${fullPdfUrl}" target="_blank" class="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white text-[11px] font-bold rounded">Open Saved PDF ↗</a>
          ${res.product_id ? `<a href="../product.html?id=${res.product_id}" target="_blank" class="px-2.5 py-1 bg-blue-600 hover:bg-blue-700 text-white text-[11px] font-bold rounded">View Live Product ↗</a>` : ''}
        </div>
      `;
      resBox.classList.remove('hidden');
      window.showAdminToast(res.message, 'success');
    } catch (err) {
      window.showAdminToast(err.message || 'Failed to save catalogue', 'error');
    } finally {
      btn.disabled = false;
      btn.textContent = origText;
    }
  },

  escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  },

  escapeAttr(str) {
    return this.escapeHtml(str).replace(/'/g, '&#39;');
  }
};

document.addEventListener('DOMContentLoaded', () => CatalogueBuilder.init());
