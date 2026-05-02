/**
 * ELTELI — main.js
 * Vanilla JS — kein Framework.
 *   - Sticky header: shrink beim Scrollen
 *   - Mobile-Menü: Toggle
 *   - Scroll-Reveal: IntersectionObserver für .reveal
 *   - Smooth scroll to anchors
 *   - Contact form: Datei-Preview + Async Submit an /api/contact
 *   - Copyright year
 */

(function () {
  'use strict';

  const $  = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /* ----- 1. Copyright year ----- */
  const yearEl = $('#copyright-year');
  if (yearEl) yearEl.textContent = new Date().getFullYear();

  /* ----- 2. Sticky header shrink ----- */
  const header = $('#header');
  if (header) {
    const onScroll = () => {
      if (window.scrollY > 24) header.classList.add('is-scrolled');
      else header.classList.remove('is-scrolled');
    };
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  /* ----- 3. Mobile menu ----- */
  const navToggle = $('#nav-toggle');
  const nav = $('#nav');
  if (navToggle && nav) {
    navToggle.addEventListener('click', () => {
      const open = nav.classList.toggle('is-open');
      navToggle.setAttribute('aria-expanded', String(open));
    });
    // Close on nav link click (mobile)
    $$('.nav__link, .nav__cta', nav).forEach(link => {
      link.addEventListener('click', () => {
        nav.classList.remove('is-open');
        navToggle.setAttribute('aria-expanded', 'false');
      });
    });
  }

  /* ----- 4. Scroll reveal ----- */
  const reveals = $$('.reveal');
  if (reveals.length && 'IntersectionObserver' in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-visible');
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -60px 0px' });
    reveals.forEach(el => io.observe(el));
  } else {
    // Fallback: just show everything
    reveals.forEach(el => el.classList.add('is-visible'));
  }

  /* ----- 5. Smooth scroll for anchor links (respect reduced-motion) ----- */
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  $$('a[href^="#"]').forEach(a => {
    a.addEventListener('click', (e) => {
      const href = a.getAttribute('href');
      if (!href || href === '#') return;
      const target = document.querySelector(href);
      if (!target) return;
      e.preventDefault();
      const top = target.getBoundingClientRect().top + window.scrollY - 70;
      window.scrollTo({ top, behavior: reduceMotion ? 'auto' : 'smooth' });
      history.replaceState(null, '', href);
    });
  });

  /* ----- 6. Contact form ----- */
  const form = $('#contact-form');
  if (!form) return;

  const lang = form.dataset.lang === 'en' ? 'en' : 'de';
  const t = {
    de: {
      sending:  'Wird gesendet…',
      send:     'Anfrage absenden',
      success:  'Danke! Ihre Anfrage wurde gesendet. Wir melden uns zeitnah.',
      error:    'Etwas ist schiefgelaufen. Bitte versuchen Sie es später erneut oder rufen Sie uns an.',
      rateLimit:'Zu viele Anfragen. Bitte versuchen Sie es in einer Stunde erneut.',
      tooBig:   'Eine oder mehrere Dateien sind zu groß (max 5&nbsp;MB pro Bild).',
      tooMany:  'Maximal 5 Bilder erlaubt.',
      noConsent:'Bitte bestätigen Sie die Datenschutzerklärung.',
      noName:   'Bitte geben Sie Ihren Namen an.',
      noMsg:    'Bitte beschreiben Sie Ihr Anliegen.',
    },
    en: {
      sending:  'Sending…',
      send:     'Send request',
      success:  'Thanks! Your request has been sent. We will get back to you shortly.',
      error:    'Something went wrong. Please try again later or give us a call.',
      rateLimit:'Too many requests. Please try again in an hour.',
      tooBig:   'One or more files are too big (max 5&nbsp;MB per image).',
      tooMany:  'Maximum 5 images allowed.',
      noConsent:'Please agree to the privacy policy.',
      noName:   'Please enter your name.',
      noMsg:    'Please describe your request.',
    }
  }[lang];

  const status = $('#form-status', form);
  const submitBtn = $('#submit-btn', form);
  const fileInput = $('#photos', form);
  const fileList = $('#file-list', form);

  const MAX_FILES = 5;
  const MAX_SIZE = 5 * 1024 * 1024; // 5 MB

  /* Datei-Preview (chips) */
  if (fileInput && fileList) {
    fileInput.addEventListener('change', () => {
      fileList.innerHTML = '';
      const files = Array.from(fileInput.files || []);
      files.slice(0, MAX_FILES).forEach(file => {
        const chip = document.createElement('span');
        chip.className = 'form__file-chip';
        const sizeKB = Math.round(file.size / 1024);
        chip.textContent = `${file.name} · ${sizeKB} KB`;
        fileList.appendChild(chip);
      });
    });
  }

  /* Show status helper */
  const showStatus = (msg, isError = false) => {
    status.innerHTML = msg;
    status.classList.remove('is-success', 'is-error');
    status.classList.add(isError ? 'is-error' : 'is-success');
  };
  const clearStatus = () => {
    status.innerHTML = '';
    status.classList.remove('is-success', 'is-error');
  };

  /* Submit */
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearStatus();

    const name    = ($('#name', form).value || '').trim();
    const email   = ($('#email', form).value || '').trim();
    const phone   = ($('#phone', form).value || '').trim();
    const message = ($('#message', form).value || '').trim();
    const privacy = $('input[name="privacy"]', form).checked;
    const files   = Array.from((fileInput && fileInput.files) || []);

    // Basic client-side validation
    if (!name) { showStatus(t.noName, true); return; }
    if (!message) { showStatus(t.noMsg, true); return; }
    if (!privacy) { showStatus(t.noConsent, true); return; }
    if (files.length > MAX_FILES) { showStatus(t.tooMany, true); return; }
    for (const f of files) {
      if (f.size > MAX_SIZE) { showStatus(t.tooBig, true); return; }
    }

    const fd = new FormData(form);
    fd.set('lang', lang);

    submitBtn.disabled = true;
    submitBtn.textContent = t.sending;

    try {
      const res = await fetch('/api/contact', {
        method: 'POST',
        body: fd,
        headers: { 'X-Lang': lang },
      });

      if (res.status === 429) {
        showStatus(t.rateLimit, true);
      } else if (!res.ok) {
        showStatus(t.error, true);
      } else {
        showStatus(t.success, false);
        form.reset();
        if (fileList) fileList.innerHTML = '';
      }
    } catch (err) {
      showStatus(t.error, true);
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = t.send;
    }
  });
})();
