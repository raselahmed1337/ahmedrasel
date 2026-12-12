// --- FLUID NEURAL NETWORK ANIMATION ---
// Decorative only. Skipped entirely for visitors who ask for reduced motion.
const canvas = document.getElementById('neural-canvas');
const ctx = canvas.getContext('2d');
const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
let neurons = [];
let colors = { neuron: '', synapse: '' };
let animationId = null;
const connectionDistance = 160;

function neuronCount() {
    // Fewer points on small screens: the pairwise check grows with n².
    return window.innerWidth < 768 ? 22 : 40;
}

function readColors() {
    // Read CSS variables once (and again on theme change), not on every frame.
    const style = getComputedStyle(document.documentElement);
    colors.neuron = style.getPropertyValue('--neuron-color').trim();
    colors.synapse = style.getPropertyValue('--synapse-rgb').trim();
}

function resizeCanvas() {
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
}

class Neuron {
    constructor() {
        this.x = Math.random() * canvas.width;
        this.y = Math.random() * canvas.height;
        this.vx = (Math.random() - 0.5) * 0.3;
        this.vy = (Math.random() - 0.5) * 0.3;
        this.radius = Math.random() * 2 + 1.5;
    }

    update() {
        this.x += this.vx;
        this.y += this.vy;
        if (this.x < 0 || this.x > canvas.width) this.vx *= -1;
        if (this.y < 0 || this.y > canvas.height) this.vy *= -1;
    }
}

function initNeurons() {
    neurons = Array.from({ length: neuronCount() }, () => new Neuron());
}

function drawFrame() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.lineWidth = 0.8;
    const maxSq = connectionDistance * connectionDistance;

    for (let i = 0; i < neurons.length; i++) {
        const a = neurons[i];
        a.update();
        ctx.beginPath();
        ctx.arc(a.x, a.y, a.radius, 0, Math.PI * 2);
        ctx.fillStyle = colors.neuron;
        ctx.fill();

        // Each pair is checked once (j > i), not twice.
        for (let j = i + 1; j < neurons.length; j++) {
            const b = neurons[j];
            const dx = a.x - b.x;
            const dy = a.y - b.y;
            const distSq = dx * dx + dy * dy;
            if (distSq < maxSq) {
                const opacity = (1 - Math.sqrt(distSq) / connectionDistance) * 0.35;
                ctx.strokeStyle = `rgba(${colors.synapse}, ${opacity.toFixed(3)})`;
                ctx.beginPath();
                ctx.moveTo(a.x, a.y);
                ctx.lineTo(b.x, b.y);
                ctx.stroke();
            }
        }
    }
    animationId = requestAnimationFrame(drawFrame);
}

function startAnimation() {
    if (reduceMotion.matches || animationId !== null) return;
    resizeCanvas();
    initNeurons();
    animationId = requestAnimationFrame(drawFrame);
}

function stopAnimation() {
    if (animationId !== null) cancelAnimationFrame(animationId);
    animationId = null;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
}

reduceMotion.addEventListener('change', () => (reduceMotion.matches ? stopAnimation() : startAnimation()));

let resizeTimer;
window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
        if (animationId === null) return;
        resizeCanvas();
        initNeurons();
    }, 200);
});

// --- DARK MODE ---
// The initial theme is set by an inline script in <head> (saved choice, else system setting).
const themeToggle = document.getElementById('theme-toggle');

function syncToggle() {
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    themeToggle.textContent = dark ? '☀️' : '🌙';
    themeToggle.setAttribute('aria-label', dark ? 'Switch to light mode' : 'Switch to dark mode');
}

themeToggle.addEventListener('click', () => {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
    syncToggle();
    readColors();
});

// --- MOBILE MENU ---
const navToggle = document.getElementById('nav-toggle');
const navMenu = document.getElementById('nav-menu');

function setMenu(open) {
    navMenu.classList.toggle('open', open);
    navToggle.setAttribute('aria-expanded', String(open));
    navToggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
}

navToggle.addEventListener('click', () => setMenu(!navMenu.classList.contains('open')));
navMenu.addEventListener('click', (e) => { if (e.target.closest('a')) setMenu(false); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') setMenu(false); });

// --- COPY BIBTEX ---
document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.copy-bib');
    if (!btn) return;
    const text = btn.parentElement.querySelector('pre').textContent;
    try {
        await navigator.clipboard.writeText(text);
        btn.textContent = 'Copied!';
    } catch {
        btn.textContent = 'Select and copy the text above';
    }
    setTimeout(() => { btn.textContent = 'Copy BibTeX'; }, 2000);
});

// --- SORT PUBLICATIONS ---
document.querySelectorAll('.pub-sort button').forEach(btn => {
    btn.addEventListener('click', () => {
        const key = btn.dataset.sort;
        const list = document.getElementById('publications-list');
        const cards = [...list.children];
        const num = (el, k) => Number(el.dataset[k]) || 0;
        cards.sort((a, b) => key === 'citations'
            ? num(b, 'citations') - num(a, 'citations') || num(b, 'year') - num(a, 'year')
            : num(b, 'year') - num(a, 'year') || num(b, 'citations') - num(a, 'citations'));
        cards.forEach(c => list.appendChild(c));
        document.querySelectorAll('.pub-sort button').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
    });
});

// --- INITIALIZATION ---
document.addEventListener('DOMContentLoaded', () => {
    document.getElementById('year').textContent = new Date().getFullYear();
    syncToggle();
    readColors();
    startAnimation();

    // Fade sections in as they scroll into view.
    const faders = document.querySelectorAll('.fade-in');
    if (reduceMotion.matches || !('IntersectionObserver' in window)) {
        faders.forEach(f => f.classList.add('visible'));
        return;
    }
    const appearOnScroll = new IntersectionObserver((entries, observer) => {
        entries.forEach(entry => {
            if (!entry.isIntersecting) return;
            entry.target.classList.add('visible');
            observer.unobserve(entry.target);
        });
    }, { threshold: 0.1, rootMargin: '0px 0px -50px 0px' });
    faders.forEach(f => appearOnScroll.observe(f));
});
