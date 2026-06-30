/**
 * Upload manager for Sahayak.
 * Handles drag-and-drop, file validation, preview, and form submission.
 */
class UploadManager {
    constructor(app) {
        this.app = app;
        this.file = null;

        this.dropzone = document.getElementById('dropzone');
        this.dropzoneContent = document.getElementById('dropzone-content');
        this.dropzonePreview = document.getElementById('dropzone-preview');
        this.fileInput = document.getElementById('file-input');
        this.previewImage = document.getElementById('preview-image');
        this.fileInfo = document.getElementById('file-info');
        this.clearBtn = document.getElementById('clear-file');
        this.processBtn = document.getElementById('process-btn');
        this.langSelect = document.getElementById('language-select');
        this.docSelect = document.getElementById('doctype-select');

        this.bindEvents();
    }

    bindEvents() {
        // Click to browse
        this.dropzoneContent.addEventListener('click', () => this.fileInput.click());

        // File input change
        this.fileInput.addEventListener('change', (e) => {
            if (e.target.files.length) this.handleFile(e.target.files[0]);
        });

        // Drag events
        this.dropzone.addEventListener('dragenter', (e) => { e.preventDefault(); this.dropzone.classList.add('dropzone--active'); });
        this.dropzone.addEventListener('dragover', (e) => { e.preventDefault(); this.dropzone.classList.add('dropzone--active'); });
        this.dropzone.addEventListener('dragleave', () => this.dropzone.classList.remove('dropzone--active'));
        this.dropzone.addEventListener('drop', (e) => {
            e.preventDefault();
            this.dropzone.classList.remove('dropzone--active');
            if (e.dataTransfer.files.length) this.handleFile(e.dataTransfer.files[0]);
        });

        // Clear file
        this.clearBtn.addEventListener('click', (e) => { e.stopPropagation(); this.clear(); });

        // Process
        this.processBtn.addEventListener('click', () => this.processDocument());
    }

    handleFile(file) {
        // Validate type
        const validTypes = ['image/jpeg', 'image/png', 'image/tiff', 'image/bmp'];
        if (!validTypes.includes(file.type) && !file.name.match(/\.(jpg|jpeg|png|tiff|tif|bmp)$/i)) {
            this.app.showNotification('Invalid file type. Please upload JPEG, PNG, TIFF, or BMP.', 'error');
            this.app.animations.shakeElement(this.dropzone);
            return;
        }

        // Validate size (20MB)
        if (file.size > 20 * 1024 * 1024) {
            this.app.showNotification('File too large. Maximum size is 20MB.', 'error');
            this.app.animations.shakeElement(this.dropzone);
            return;
        }

        this.file = file;
        this.showPreview(file);
        this.processBtn.disabled = false;
    }

    showPreview(file) {
        const reader = new FileReader();
        reader.onload = (e) => {
            this.previewImage.src = e.target.result;
            this.dropzoneContent.style.display = 'none';
            this.dropzonePreview.style.display = 'block';
            this.fileInfo.textContent = `${file.name} • ${this.formatSize(file.size)} • ${file.type || 'image'}`;
        };
        reader.readAsDataURL(file);
    }

    clear() {
        this.file = null;
        this.fileInput.value = '';
        this.dropzoneContent.style.display = '';
        this.dropzonePreview.style.display = 'none';
        this.previewImage.src = '';
        this.fileInfo.textContent = '';
        this.processBtn.disabled = true;
    }

    async processDocument() {
        if (!this.file) return;

        const language = this.langSelect.value;
        const docType = this.docSelect.value;

        // Show processing section
        this.app.showSection('processing');
        this.app.animations.resetPipeline();
        this.processBtn.disabled = true;
        this.processBtn.innerHTML = '<span class="spinner"></span> Processing…';

        // Animate pipeline layers sequentially
        this.app.animations.animatePipeline(1);

        try {
            const formData = new FormData();
            formData.append('file', this.file);

            const url = `${this.app.API_BASE}/api/process?language=${language}&document_type=${docType}`;
            const response = await fetch(url, { method: 'POST', body: formData });

            if (!response.ok) {
                const err = await response.json().catch(() => ({ detail: 'Unknown error' }));
                throw new Error(err.detail || `Server error: ${response.status}`);
            }

            // Simulate pipeline progression
            this.app.animations.animatePipeline(2);
            await new Promise(r => setTimeout(r, 300));
            this.app.animations.animatePipeline(3);
            await new Promise(r => setTimeout(r, 300));
            this.app.animations.completePipeline();

            const data = await response.json();

            // Show results
            await new Promise(r => setTimeout(r, 500));
            this.app.currentDocument = data;
            this.app.results.displayResults(data);
            this.app.audit.renderAuditTrail(data.processing_steps || [], data.document_id);
            this.app.showSection('results');
            this.app.showNotification('Document processed successfully!', 'success');

        } catch (err) {
            console.error('Processing error:', err);
            this.app.showNotification(err.message || 'Processing failed. Check backend connection.', 'error');
            this.app.showSection('upload');
        } finally {
            this.processBtn.disabled = false;
            this.processBtn.innerHTML = `
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                Process Document
            `;
        }
    }

    formatSize(bytes) {
        if (bytes < 1024) return bytes + ' B';
        if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
        return (bytes / 1048576).toFixed(1) + ' MB';
    }
}

window.UploadManager = UploadManager;
