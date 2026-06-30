/**
 * Animation utilities for Sahayak.
 * Handles scroll reveals, pipeline animation, count-up effects, and particles.
 */
class AnimationManager {
    constructor() {
        this.prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    }

    init() {
        if (!this.prefersReducedMotion) {
            this.initScrollAnimations();
        } else {
            // Immediately show all elements
            document.querySelectorAll('.animate-on-scroll').forEach(el => el.classList.add('visible'));
        }
    }

    initScrollAnimations() {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('visible');
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });

        document.querySelectorAll('.animate-on-scroll').forEach(el => observer.observe(el));
    }

    animatePipeline(currentLayer) {
        for (let i = 1; i <= 3; i++) {
            const layer = document.getElementById(`pipeline-layer-${i}`);
            const connector = layer?.nextElementSibling;
            if (!layer) continue;

            layer.classList.remove('active', 'completed');

            if (i < currentLayer) {
                layer.classList.add('completed');
                layer.querySelector('.pipeline__status').textContent = 'Completed ✓';
                if (connector?.classList.contains('pipeline__connector')) {
                    connector.classList.add('completed');
                    connector.classList.remove('active');
                }
            } else if (i === currentLayer) {
                layer.classList.add('active');
                layer.querySelector('.pipeline__status').textContent = 'Processing…';
                if (connector?.classList.contains('pipeline__connector')) {
                    connector.classList.add('active');
                    connector.classList.remove('completed');
                }
            } else {
                layer.querySelector('.pipeline__status').textContent = 'Waiting…';
                layer.querySelector('.pipeline__duration').textContent = '';
            }
        }
    }

    resetPipeline() {
        for (let i = 1; i <= 3; i++) {
            const layer = document.getElementById(`pipeline-layer-${i}`);
            if (!layer) continue;
            layer.classList.remove('active', 'completed');
            layer.querySelector('.pipeline__status').textContent = 'Waiting…';
            layer.querySelector('.pipeline__duration').textContent = '';
        }
        document.querySelectorAll('.pipeline__connector').forEach(c => {
            c.classList.remove('active', 'completed');
        });
    }

    completePipeline() {
        for (let i = 1; i <= 3; i++) {
            const layer = document.getElementById(`pipeline-layer-${i}`);
            if (!layer) continue;
            layer.classList.remove('active');
            layer.classList.add('completed');
            layer.querySelector('.pipeline__status').textContent = 'Completed ✓';
        }
        document.querySelectorAll('.pipeline__connector').forEach(c => {
            c.classList.remove('active');
            c.classList.add('completed');
        });
    }

    countUp(element, start, end, duration = 1500) {
        if (this.prefersReducedMotion) {
            element.textContent = Math.round(end);
            return;
        }

        const range = end - start;
        const startTime = performance.now();

        const step = (timestamp) => {
            const elapsed = timestamp - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            const current = start + range * eased;
            element.textContent = Math.round(current);

            if (progress < 1) requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
    }

    pulseElement(element) {
        if (this.prefersReducedMotion) return;
        element.style.animation = 'pulse 0.6s ease';
        setTimeout(() => { element.style.animation = ''; }, 600);
    }

    createParticles(container, count = 20) {
        if (this.prefersReducedMotion) return;
        for (let i = 0; i < count; i++) {
            const particle = document.createElement('div');
            particle.style.cssText = `
                position: absolute;
                width: ${Math.random() * 6 + 2}px;
                height: ${Math.random() * 6 + 2}px;
                background: ${Math.random() > 0.5 ? 'var(--saffron)' : 'var(--green-light)'};
                border-radius: 50%;
                pointer-events: none;
                left: 50%; top: 50%;
                opacity: 0;
                animation: particleBurst 1s ease forwards;
                animation-delay: ${Math.random() * 0.3}s;
                --px: ${(Math.random() - 0.5) * 200}px;
                --py: ${(Math.random() - 0.5) * 200}px;
            `;
            container.style.position = 'relative';
            container.appendChild(particle);
            setTimeout(() => particle.remove(), 1500);
        }

        if (!document.getElementById('particle-style')) {
            const style = document.createElement('style');
            style.id = 'particle-style';
            style.textContent = `
                @keyframes particleBurst {
                    0% { opacity: 1; transform: translate(0, 0) scale(1); }
                    100% { opacity: 0; transform: translate(var(--px), var(--py)) scale(0); }
                }
            `;
            document.head.appendChild(style);
        }
    }

    shakeElement(element) {
        if (this.prefersReducedMotion) return;
        element.style.animation = 'shake 0.5s ease';
        setTimeout(() => { element.style.animation = ''; }, 500);

        if (!document.getElementById('shake-style')) {
            const style = document.createElement('style');
            style.id = 'shake-style';
            style.textContent = `
                @keyframes shake {
                    0%, 100% { transform: translateX(0); }
                    20% { transform: translateX(-8px); }
                    40% { transform: translateX(8px); }
                    60% { transform: translateX(-4px); }
                    80% { transform: translateX(4px); }
                }
            `;
            document.head.appendChild(style);
        }
    }

    revealCards(container, stagger = 100) {
        if (this.prefersReducedMotion) return;
        const cards = container.querySelectorAll('.card');
        cards.forEach((card, i) => {
            card.style.opacity = '0';
            card.style.transform = 'translateY(20px)';
            setTimeout(() => {
                card.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
                card.style.opacity = '1';
                card.style.transform = 'translateY(0)';
            }, i * stagger);
        });
    }
}

// Export globally
window.AnimationManager = AnimationManager;
