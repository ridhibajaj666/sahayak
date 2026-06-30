/**
 * Results display manager for Sahayak.
 * Renders verdict, OCR text, structured data, and tampering analysis.
 */
class ResultsManager {
    constructor(app) {
        this.app = app;

        // Verdict
        this.verdictBadge = document.getElementById('verdict-badge');
        this.gaugeFill = document.getElementById('gauge-fill');
        this.gaugeValue = document.getElementById('gauge-value');
        this.verdictTime = document.getElementById('verdict-time');
        this.verdictDocId = document.getElementById('verdict-docid');

        // OCR
        this.ocrMeta = document.getElementById('ocr-meta');
        this.ocrText = document.getElementById('ocr-text');

        // Fields
        this.validationFill = document.getElementById('validation-fill');
        this.validationLabel = document.getElementById('validation-label');
        this.fieldsList = document.getElementById('fields-list');

        // Tampering
        this.riskBadge = document.getElementById('risk-badge');
        this.riskScore = document.getElementById('risk-score');
        this.subScores = document.getElementById('sub-scores');
        this.heatmapViewer = document.getElementById('heatmap-viewer');
        this.heatmapImage = document.getElementById('heatmap-image');
        this.tamperingDetails = document.getElementById('tampering-details');

        this.bindEvents();
    }

    bindEvents() {
        document.getElementById('export-json-btn')?.addEventListener('click', () => this.exportResults());
        document.getElementById('view-audit-btn')?.addEventListener('click', () => this.app.showSection('audit'));
        document.getElementById('new-scan-btn')?.addEventListener('click', () => {
            this.app.upload.clear();
            this.app.showSection('upload');
        });
        document.getElementById('toggle-heatmap')?.addEventListener('click', () => this.toggleHeatmap());
    }

    displayResults(data) {
        this.renderVerdict(data.verdict, data.verdict_confidence, data.total_duration, data.document_id);
        this.renderOCRResult(data.ocr || {});
        this.renderStructuredData(data.fields || [], data.validation || {});
        this.renderTamperingResult(data.tampering || {}, data.heatmap_url);

        // Reveal cards with stagger
        const resultsSection = document.getElementById('results');
        this.app.animations.revealCards(resultsSection, 150);
    }

    renderVerdict(verdict, confidence, duration, docId) {
        // Badge styling
        this.verdictBadge.textContent = verdict || '—';
        this.verdictBadge.className = 'verdict-badge';
        if (verdict === 'APPROVED') this.verdictBadge.classList.add('verdict--approved');
        else if (verdict === 'SUSPICIOUS') this.verdictBadge.classList.add('verdict--suspicious');
        else if (verdict === 'REJECTED') this.verdictBadge.classList.add('verdict--rejected');

        // Particles on verdict
        this.app.animations.createParticles(document.getElementById('verdict-card'));

        // Gauge animation
        const pct = Math.round(confidence || 0);
        const circumference = 2 * Math.PI * 52; // r=52
        const offset = circumference - (pct / 100) * circumference;
        this.gaugeFill.style.strokeDasharray = circumference;
        setTimeout(() => { this.gaugeFill.style.strokeDashoffset = offset; }, 100);

        // Gauge color
        if (verdict === 'APPROVED') this.gaugeFill.style.stroke = 'var(--green-light)';
        else if (verdict === 'SUSPICIOUS') this.gaugeFill.style.stroke = 'var(--warning)';
        else this.gaugeFill.style.stroke = 'var(--danger)';

        // Count up
        this.app.animations.countUp(this.gaugeValue, 0, pct);
        setTimeout(() => { this.gaugeValue.textContent = pct + '%'; }, 1600);

        // Meta
        this.verdictTime.textContent = duration ? `${(duration * 1000).toFixed(0)} ms` : '—';
        this.verdictDocId.textContent = docId ? docId.slice(0, 8) + '…' : '—';
    }

    renderOCRResult(ocr) {
        const rawText = ocr.raw_text || ocr.text || 'No text extracted.';
        const confidence = ocr.confidence || ocr.mean_confidence || 0;
        const language = ocr.language || '—';
        const wordCount = ocr.word_count || (ocr.structured_data ? ocr.structured_data.word_count : 0) || 0;

        this.ocrText.textContent = rawText;

        this.ocrMeta.innerHTML = `
            <span>🌐 ${this.formatLanguage(language)}</span>
            <span>📊 Confidence: ${Math.round(confidence)}%</span>
            <span>📝 ${wordCount} words</span>
        `;
    }

    renderStructuredData(fields, validation) {
        const score = validation.score || 0;

        // Validation bar
        this.validationFill.style.width = `${score}%`;
        this.validationLabel.textContent = `Validation: ${Math.round(score)}%`;

        if (!fields || fields.length === 0) {
            this.fieldsList.innerHTML = '<p class="text-muted">No structured fields extracted.</p>';
            return;
        }

        const FIELD_LABELS = {
            owner_name: '👤 Owner Name',
            father_name: '👨 Father\'s Name',
            survey_number: '🔢 Survey/Khasra No.',
            khata_number: '📋 Khata No.',
            area: '📐 Land Area',
            land_type: '🌾 Land Type',
            village: '🏘️ Village',
            tehsil: '🏛️ Tehsil/Taluk',
            district: '📍 District',
        };

        let html = '';
        for (const field of fields) {
            const name = field.field_name || field.name || '—';
            const label = FIELD_LABELS[name] || name;
            const value = field.value || '—';
            const conf = field.confidence || 0;

            let confClass = 'confidence--low';
            let confLabel = 'Low';
            if (conf >= 0.8) { confClass = 'confidence--high'; confLabel = 'High'; }
            else if (conf >= 0.5) { confClass = 'confidence--medium'; confLabel = 'Med'; }

            html += `
                <div class="field-item">
                    <div>
                        <div class="field-item__label">${label}</div>
                        <div class="field-item__value">${value}</div>
                    </div>
                    <span class="field-item__confidence ${confClass}">${confLabel}</span>
                </div>
            `;
        }

        // Add validation issues
        if (validation.issues && validation.issues.length > 0) {
            html += '<div style="margin-top: 1rem; padding-top: 0.5rem; border-top: 1px solid var(--glass-border);">';
            html += '<div class="field-item__label" style="margin-bottom: 0.5rem;">⚠️ Validation Issues</div>';
            for (const issue of validation.issues) {
                html += `<div style="font-size: 0.85rem; color: var(--warning); margin-bottom: 0.25rem;">• ${issue}</div>`;
            }
            html += '</div>';
        }

        this.fieldsList.innerHTML = html;
    }

    renderTamperingResult(tampering, heatmapUrl) {
        const score = tampering.tampering_score || 0;
        const riskLevel = tampering.risk_level || 'CLEAN';

        // Risk badge
        this.riskBadge.textContent = riskLevel;
        this.riskBadge.className = 'risk-badge';
        if (riskLevel === 'CLEAN') this.riskBadge.classList.add('verdict--approved');
        else if (riskLevel === 'SUSPICIOUS') this.riskBadge.classList.add('verdict--suspicious');
        else this.riskBadge.classList.add('verdict--rejected');

        // Risk score count-up
        this.app.animations.countUp(this.riskScore, 0, Math.round(score));

        // Sub-scores
        this.subScores.innerHTML = `
            <div class="sub-score-item">
                <div class="sub-score-item__label">ELA</div>
                <div class="sub-score-item__value">${Math.round(tampering.ela_score || 0)}</div>
            </div>
            <div class="sub-score-item">
                <div class="sub-score-item__label">Noise</div>
                <div class="sub-score-item__value">${Math.round(tampering.noise_score || 0)}</div>
            </div>
            <div class="sub-score-item">
                <div class="sub-score-item__label">Copy-Move</div>
                <div class="sub-score-item__value">${Math.round(tampering.copy_move_score || 0)}</div>
            </div>
        `;

        // Heatmap
        if (heatmapUrl) {
            this.heatmapImage.src = heatmapUrl;
            this.heatmapViewer.style.display = 'block';
        } else {
            this.heatmapViewer.style.display = 'none';
        }

        // Details
        const details = tampering.details || [];
        if (details.length > 0) {
            this.tamperingDetails.innerHTML = '<ul>' + details.map(d => `<li>${d}</li>`).join('') + '</ul>';
        } else {
            this.tamperingDetails.innerHTML = '';
        }
    }

    toggleHeatmap() {
        const img = this.heatmapImage;
        img.style.opacity = img.style.opacity === '0' ? '1' : '0';
    }

    exportResults() {
        const data = this.app.currentDocument;
        if (!data) return;

        // Remove internal keys
        const exported = { ...data };
        delete exported._ela_image;
        delete exported._noise_map;

        const blob = new Blob([JSON.stringify(exported, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `sahayak_${data.document_id || 'result'}.json`;
        a.click();
        URL.revokeObjectURL(url);
        this.app.showNotification('Results exported as JSON.', 'success');
    }

    formatLanguage(code) {
        const langs = { hin: 'Hindi', tel: 'Telugu', tam: 'Tamil', kan: 'Kannada', eng: 'English' };
        return langs[code] || code;
    }
}

window.ResultsManager = ResultsManager;
