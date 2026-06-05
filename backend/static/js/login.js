window.addEventListener('load', () => {
  setTimeout(() => {
    const loader = document.getElementById('loader');
    if (loader) {
      loader.classList.add('fade-out');
      setTimeout(() => loader.remove(), 450);
    }
  }, 1600);
});

document.addEventListener('DOMContentLoaded', () => {
  const yearEl = document.getElementById('year');
  if (yearEl) yearEl.textContent = new Date().getFullYear();
});

document.addEventListener('DOMContentLoaded', () => {
  const revealEls = document.querySelectorAll('.reveal');
  if (!revealEls.length) return;
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.1, rootMargin: '0px 0px -20px 0px' }
  );
  revealEls.forEach(el => observer.observe(el));
});

function loginPageRoot() {
  return {
    darkMode: localStorage.getItem("collabix-theme") === "dark",
    loading: true,
    init() {
      this.$watch("darkMode", (val) => {
        localStorage.setItem("collabix-theme", val ? "dark" : "light");
      });
    }
  };
}

function loginForm() {
  return {
    fields: { email: '', password: '' },
    errors: { email: '', password: '' },
    touched: { email: false, password: false },
    submitting: false,
    showPassword: false,

    validateEmail() {
      this.touched.email = true;
      const val = this.fields.email.trim();
      if (!val) { this.errors.email = 'Work email is required.'; return false; }
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(val)) {
        this.errors.email = 'Please enter a valid email address.';
        return false;
      }
      this.errors.email = '';
      return true;
    },

    validatePassword() {
      this.touched.password = true;
      const val = this.fields.password;
      if (!val) { this.errors.password = 'Password is required.'; return false; }
      if (val.length < 8) { this.errors.password = 'Password must be at least 8 characters.'; return false; }
      this.errors.password = '';
      return true;
    },

    validateAll() {
      return this.validateEmail() && this.validatePassword();
    },
  };
}