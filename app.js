/**
 * Sahayak — Main Application Controller
 * Initializes all modules and manages global state.
 */
class SahayakApp {
    constructor() {
        this.API_BASE = window.location.origin;
        this.currentDocument = null;
        this.isProcessing = false;

        // Initialize modules
        this.animations = new AnimationManager();
        this.upload = new UploadManager(this);
        this.results = new ResultsManager(this);
        this.audit = new AuditManager(this);

        this.init();
    }

    async init() {
        this.animations.init();
        this.setupNavigation();
        await this.checkHealth();
    }

    // ── Navigation ─────────────────────────────────────────────
    setupNavigation() {
        // Smooth scroll for nav links
        document.querySelectorAll('.nav-link').forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const sectionId = link.getAttribute('data-section');
                if (sectionId) {
                    this.showSection(sectionId);
                    document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
            });
        });

        // Hero CTA buttons
        document.querySelectorAll('a[href^="#"]').forEach(link => {
            if (link.classList.contains('nav-link')) return;
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const target = link.getAttribute('href').slice(1);
                const el = document.getElementById(target);
                if (el) {
                    if (el.style.display === 'none') el.style.display = '';
                    el.scrollIntoView({ behavior: 'smooth', block: 'start' });
                }
            });
        });

        // Active nav on scroll
        const sections = ['hero', 'upload', 'results', 'audit', 'about'];
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
                    const link = document.querySelector(`.nav-link[data-section="${entry.target.id}"]`);
                    link?.classList.add('active');
                }
            });
        }, { threshold: 0.3 });

        sections.forEach(id => {
            const el = document.getElementById(id);
            if (el) observer.observe(el);
        });
    }

    showSection(sectionId) {
        // Show target section, keep hero/upload/about always visible
        const alwaysVisible = ['hero', 'upload', 'about'];
        const toggleable = ['processing', 'results', 'audit'];

        toggleable.forEach(id => {
            const el = document.getElementById(id);
            if (el) el.style.display = id === sectionId ? '' : 'none';
        });

        // Active nav
        document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
        const link = document.querySelector(`.nav-link[data-section="${sectionId}"]`);
        link?.classList.add('active');
    }

    // ── Health Check ───────────────────────────────────────────
    async checkHealth() {
        const statusDot = document.querySelector('.status-dot');
        const statusText = document.querySelector('.status-text');

        try {
            const response = await fetch(`${this.API_BASE}/api/health`, { signal: AbortSignal.timeout(5000) });
            const data = await response.json();

            if (data.tesseract_installed) {
                statusDot.className = 'status-dot status-dot--connected';
                statusText.textContent = `Connected • Tesseract ${data.tesseract_version || ''}`;
            } else {
                statusDot.className = 'status-dot status-dot--connecting';
                statusText.textContent = 'Connected • Tesseract not found';
                this.showNotification('Tesseract OCR is not installed. OCR features will not work.', 'warning');
            }
        } catch (err) {
            statusDot.className = 'status-dot status-dot--disconnected';
            statusText.textContent = 'Backend offline';
            this.showNotification('Cannot connect to backend. Start the server with: uvicorn main:app --reload --port 8000', 'error');
        }
    }

    // ── Toast Notifications ────────────────────────────────────
    showNotification(message, type = 'info') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast toast--${type}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transform = 'translateX(40px)';
            toast.style.transition = 'all 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }, 5000);
    }

    formatDuration(ms) {
        if (ms < 1000) return `${Math.round(ms)} ms`;
        return `${(ms / 1000).toFixed(2)} s`;
    }
}

// ── Boot ───────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    window.sahayak = new SahayakApp();
});
