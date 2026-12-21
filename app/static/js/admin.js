/* VYRO Admin Dashboard Enhancements */

document.addEventListener("DOMContentLoaded", () => {
  // Confirmation prompt for destructive actions (delete product/category/video/message)
  document.querySelectorAll("[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const msg = form.getAttribute("data-confirm") || "Are you sure you want to proceed?";
      if (!window.confirm(msg)) {
        event.preventDefault();
      }
    });
  });

  // Dynamic Price field state based on Price Verification Status
  const priceStatusSelect = document.getElementById("price_verification_status");
  const priceInput = document.getElementById("price");
  const syncPriceControlState = () => {
    if (!priceStatusSelect || !priceInput) return;
    const isVerified = priceStatusSelect.value === "verified";
    priceInput.required = isVerified;
    priceInput.closest(".form-group")?.classList.toggle("is-dimmed", !isVerified);
  };
  if (priceStatusSelect && priceInput) {
    priceStatusSelect.addEventListener("change", syncPriceControlState);
    syncPriceControlState();
  }

  // Auto-extract ASIN if admin pastes full Amazon India URL into ASIN or URL box
  const amazonUrlInput = document.getElementById("amazon_url");
  const asinInput = document.getElementById("asin");
  if (amazonUrlInput && asinInput) {
    amazonUrlInput.addEventListener("blur", () => {
      if (asinInput.value.trim()) return;
      const match = amazonUrlInput.value.match(/\/(?:dp|gp\/product)\/([A-Z0-9]{10})/i);
      if (match) {
        asinInput.value = match[1].toUpperCase();
      }
    });
  }
});

const reply = document.querySelector('[data-reply-form]');
if (reply) {
  const body = reply.querySelector('textarea');
  const status = reply.querySelector('[data-reply-status]');
  reply.querySelector('[data-open-mail]').onclick = () => {
    if (!reply.reportValidity()) return;
    const to = encodeURIComponent(reply.dataset.to).replace('%40', '@');
    const subject = encodeURIComponent('Re: ' + reply.dataset.subject.replace(/[\r\n]+/g, ' '));
    const text = encodeURIComponent(body.value.replace(/\r?\n/g, '\r\n'));
    window.location.href = 'mailto:' + to + '?subject=' + subject + '&body=' + text;
    status.textContent = 'Send from your email app. If it did not open, use Copy reply.';
  };
  reply.querySelector('[data-copy-reply]').onclick = async () => {
    try {
      await navigator.clipboard.writeText(body.value);
      status.textContent = 'Reply copied.';
    } catch {
      body.select();
      status.textContent = 'Text selected. Use your device’s Copy command.';
    }
  };
  reply.addEventListener('submit', () => {
    reply.querySelector('button[type=submit]')?.setAttribute('disabled','');
  });
}

const loginPassword = document.querySelector('.login-panel #password');
if (loginPassword) {
  const hint = document.getElementById('password-hint');
  const checkInput = event => {
    hint.textContent = loginPassword.value !== loginPassword.value.trim()
      ? 'Check for extra spaces at the beginning or end of the password.'
      : event.getModifierState?.('CapsLock') ? 'Caps Lock is on.' : '';
  };
  loginPassword.addEventListener('keyup', checkInput);
  loginPassword.addEventListener('input', checkInput);
}

const videoProduct = document.getElementById('vid-product');
if (videoProduct) {
  const preview = document.getElementById('linked-product-preview');
  function showLinkedProduct() {
    const template = document.getElementById('product-preview-' + videoProduct.value);
    preview.replaceChildren(template ? template.content.cloneNode(true) : '');
  }
  videoProduct.addEventListener('change', showLinkedProduct);
  showLinkedProduct();
}
