/**
 * Audit trail manager for Sahayak.
 * Renders processing steps as an interactive timeline.
 */
class AuditManager {
    constructor(app) {
        this.app = app;
        this.timeline = document.getElementById('audit-timeline');
        this.downloadBtn = document.getElementById('download-audit-btn');
        this.currentDocId = null;

        this.downloadBtn?.addEventListener('click', () => this.downloadAudit());
    }

    renderAuditTrail(steps, documentId) {
        this.currentDocId = documentId;

        if (!steps || steps.length === 0) {
            this.timeline.innerHTML = '<p class="text-muted">No audit data available.</p>';
            return;
        }

        let html = '';
        steps.forEach((step, index) => {
            const status = step.status || 'unknown';
            const statusClass = status === 'completed' ? 'completed' : status === 'failed' ? 'failed' : '';
            const icon = status === 'completed' ? '✓' : status === 'failed' ? '✗' : '⟳';
            const duration = step.duration ? `${(step.duration * 1000).toFixed(0)} ms` : '—';

            let detailsHtml = '';
            if (step.details && typeof step.details === 'object') {
                detailsHtml = '<div class="timeline-item__details">';
                for (const [key, val] of Object.entries(step.details)) {
                    detailsHtml += `<div><strong>${this.formatKey(key)}:</strong> ${val}</div>`;
                }
                detailsHtml += '</div>';
            }

            html += `
                <div class="timeline-item ${statusClass}" onclick="this.classList.toggle('expanded')">
                    <div class="timeline-item__header">
                        <div>
                            <span class="timeline-item__name">${icon} ${step.name || `Step ${index + 1}`}</span>
                            <div class="timeline-item__status">${status}</div>
                        </div>
                        <span class="timeline-item__duration">${duration}</span>
                    </div>
                    ${detailsHtml}
                </div>
            `;
        });

        this.timeline.innerHTML = html;
    }

    async downloadAudit() {
        if (!this.currentDocId) {
            this.app.showNotification('No audit data to download.', 'warning');
            return;
        }

        try {
            const response = await fetch(`${this.app.API_BASE}/api/audit/${this.currentDocId}`);
            if (!response.ok) throw new Error('Failed to fetch audit data');

            const data = await response.json();
            const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `audit_${this.currentDocId}.json`;
            a.click();
            URL.revokeObjectURL(url);
            this.app.showNotification('Audit trail downloaded.', 'success');
        } catch (err) {
            // Fallback: use current document data
            const data = this.app.currentDocument;
            if (data) {
                const blob = new Blob([JSON.stringify({ document_id: this.currentDocId, steps: data.processing_steps }, null, 2)], { type: 'application/json' });
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `audit_${this.currentDocId}.json`;
                a.click();
                URL.revokeObjectURL(url);
            } else {
                this.app.showNotification('Could not download audit data.', 'error');
            }
        }
    }

    formatKey(key) {
        return key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    }
}

window.AuditManager = AuditManager;
