/* AutoCare Pro — Client-side validation (Level 3) */

document.addEventListener("DOMContentLoaded", () => {
  const forms = document.querySelectorAll("form[data-validate='true']");

  const phoneRegex = /^\+?[0-9\-\(\) ]{7,20}$/;
  const emailRegex = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

  function setError(input, message) {
    const field = input.closest(".form-field");
    if (!field) return;
    let errEl = field.querySelector(".field-error");
    if (!errEl) {
      errEl = document.createElement("span");
      errEl.className = "field-error";
      field.appendChild(errEl);
    }
    if (message) {
      field.classList.add("has-error");
      errEl.textContent = message;
    } else {
      field.classList.remove("has-error");
      errEl.textContent = "";
    }
  }

  function validateInput(input) {
    const value = input.value.trim();
    const rule = input.dataset.rule || "";

    if (input.required && !value) {
      setError(input, "Це поле обов'язкове для заповнення.");
      return false;
    }
    if (!value) {
      setError(input, "");
      return true;
    }

    if (rule === "phone" && !phoneRegex.test(value)) {
      setError(input, "Введіть коректний номер телефону (наприклад, +380671234567).");
      return false;
    }
    if (rule === "email" && !emailRegex.test(value)) {
      setError(input, "Некоректна адреса електронної пошти.");
      return false;
    }
    if (rule === "vin" && value.length !== 17) {
      setError(input, "VIN-код повинен містити рівно 17 символів.");
      return false;
    }
    if (rule === "minlen") {
      const min = parseInt(input.dataset.min || "2", 10);
      if (value.length < min) {
        setError(input, `Мінімальна довжина — ${min} символів.`);
        return false;
      }
    }
    if (rule === "year") {
      const y = parseInt(value, 10);
      const maxYear = new Date().getFullYear() + 1;
      if (Number.isNaN(y) || y < 1950 || y > maxYear) {
        setError(input, `Вкажіть рік у діапазоні 1950–${maxYear}.`);
        return false;
      }
    }

    setError(input, "");
    return true;
  }

  forms.forEach((form) => {
    const inputs = form.querySelectorAll("input, select, textarea");
    inputs.forEach((el) => {
      el.addEventListener("blur", () => validateInput(el));
    });

    form.addEventListener("submit", (event) => {
      let valid = true;
      inputs.forEach((el) => {
        if (!validateInput(el)) {
          valid = false;
        }
      });

      const pwd = form.querySelector("input[name='password']");
      const confirm = form.querySelector("input[name='confirm_password']");
      if (pwd && confirm && pwd.value !== confirm.value) {
        setError(confirm, "Паролі не співпадають.");
        valid = false;
      }

      if (!valid) {
        event.preventDefault();
      }
    });
  });

  // Delete confirmations
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const msg = form.dataset.confirm || "Ви впевнені?";
      if (!window.confirm(msg)) {
        event.preventDefault();
      }
    });
  });
});
