document.addEventListener('DOMContentLoaded', () => {
  // Mobile menu toggle
  const menuBtn = document.getElementById('mobileMenuBtn');
  const mobileDrawer = document.getElementById('mobileDrawer');
  if (menuBtn && mobileDrawer) {
    menuBtn.addEventListener('click', () => {
      const isOpen = mobileDrawer.classList.toggle('open');
      menuBtn.setAttribute('aria-expanded', String(isOpen));
    });
  }

  // Search overlay
  const searchOpenBtn = document.getElementById('searchOpenBtn');
  const searchOverlay = document.getElementById('searchOverlay');
  const searchInput = document.getElementById('globalSearchInput');
  const closeSearch = () => {
    if (searchOverlay) searchOverlay.classList.remove('open');
  };
  if (searchOpenBtn && searchOverlay) {
    searchOpenBtn.addEventListener('click', () => {
      searchOverlay.classList.add('open');
      if (searchInput) setTimeout(() => searchInput.focus(), 60);
    });
    searchOverlay.addEventListener('click', (e) => {
      if (e.target === searchOverlay) closeSearch();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') closeSearch();
    });
  }

  // Dismiss flash messages
  document.querySelectorAll('.alert-close').forEach((btn) => {
    btn.addEventListener('click', () => {
      const alert = btn.closest('.alert');
      if (alert) alert.remove();
    });
  });

  // Quantity steppers
  document.querySelectorAll('[data-stepper]').forEach((stepper) => {
    const input = stepper.querySelector('input[type="number"]');
    const dec = stepper.querySelector('[data-dec]');
    const inc = stepper.querySelector('[data-inc]');
    if (!input) return;
    const min = parseInt(input.getAttribute('min') || '1', 10);
    const max = parseInt(input.getAttribute('max') || '99', 10);
    if (dec) {
      dec.addEventListener('click', () => {
        const val = parseInt(input.value || '1', 10);
        input.value = Math.max(min, val - 1);
      });
    }
    if (inc) {
      inc.addEventListener('click', () => {
        const val = parseInt(input.value || '1', 10);
        input.value = Math.min(max, val + 1);
      });
    }
  });

  // FAQ accordion
  document.querySelectorAll('.faq-trigger').forEach((trigger) => {
    trigger.addEventListener('click', () => {
      const item = trigger.closest('.faq-item');
      if (item) item.classList.toggle('open');
    });
  });

  // Toast helper
  const toastContainer = document.getElementById('toastContainer');
  function showToast(message, cartUrl) {
    if (!toastContainer) return;
    const el = document.createElement('div');
    el.className = 'toast';
    const text = document.createElement('span');
    text.textContent = message;
    el.appendChild(text);
    if (cartUrl) {
      const link = document.createElement('a');
      link.href = cartUrl;
      link.textContent = 'View bag';
      el.appendChild(link);
    }
    toastContainer.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transition = 'opacity 0.25s ease';
      setTimeout(() => el.remove(), 260);
    }, 3400);
  }

  // AJAX Quick Add to Bag
  document.querySelectorAll('form[data-ajax-cart="true"]').forEach((form) => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = form.querySelector('button[type="submit"]');
      const originalText = btn ? btn.textContent : '';
      if (btn) btn.disabled = true;

      try {
        const formData = new FormData(form);
        const res = await fetch(form.action, {
          method: 'POST',
          headers: { 'X-Requested-With': 'XMLHttpRequest' },
          body: formData,
        });
        const data = await res.json();
        if (data.ok) {
          document.querySelectorAll('[data-cart-badge]').forEach((badge) => {
            badge.textContent = data.cart_count;
          });
          showToast(data.message, form.dataset.cartUrl || '/cart/');
          if (btn) {
            btn.textContent = 'Added ✓';
            setTimeout(() => {
              btn.textContent = originalText;
            }, 1200);
          }
        } else {
          showToast(data.message || 'Could not add item.');
        }
      } catch (err) {
        form.submit();
      } finally {
        if (btn) btn.disabled = false;
      }
    });
  });
});
