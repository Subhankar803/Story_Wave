// Register page validation and demonstration account creation script for Story Wave

const API_BASE = (window.STORY_WAVE_API_URL || '').trim().replace(/\/+$/, '') || (
  (window.location.protocol.startsWith('http') && !window.location.origin.includes('file:'))
    ? window.location.origin
    : 'http://localhost:8000'
);

// Load theme state from localStorage
let currentTheme = localStorage.getItem('storyWaveTheme_v1') || localStorage.getItem('storyBibleTheme_v1') || 'dark';

// Initialize on DOMContentLoaded
document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  initThemeToggle();
  initPasswordVisibilityToggles();
  initRegisterForm();
  initCopyrightYear();
});

// Dynamic copyright year
function initCopyrightYear() {
  const el = document.getElementById('copyrightYear');
  if (el) el.textContent = new Date().getFullYear();
}

// Apply initial theme
function initTheme() {
  applyTheme(currentTheme);
}

// Apply dark or light theme
function applyTheme(theme) {
  currentTheme = theme;
  const htmlEl = document.documentElement;
  const sunIcon = document.getElementById('themeSunIcon');
  const moonIcon = document.getElementById('themeMoonIcon');

  if (theme === 'dark') {
    htmlEl.classList.add('dark');
    if (sunIcon) sunIcon.style.display = 'block';
    if (moonIcon) moonIcon.style.display = 'none';
  } else {
    htmlEl.classList.remove('dark');
    if (sunIcon) sunIcon.style.display = 'none';
    if (moonIcon) moonIcon.style.display = 'block';
  }

  localStorage.setItem('storyWaveTheme_v1', theme); localStorage.setItem('storyBibleTheme_v1', theme);
}

// Bind theme toggle button
function initThemeToggle() {
  const toggleBtn = document.getElementById('themeToggleBtn');
  if (!toggleBtn) return;

  toggleBtn.addEventListener('click', () => {
    const nextTheme = currentTheme === 'dark' ? 'light' : 'dark';
    applyTheme(nextTheme);
  });
}

// Show/Hide password toggle logic for both password inputs
function initPasswordVisibilityToggles() {
  // Password field toggle
  const regToggle = document.getElementById('toggleRegisterPasswordBtn');
  const regInput = document.getElementById('registerPasswordInput');
  const regEye = document.getElementById('regEyeIcon');
  const regEyeOff = document.getElementById('regEyeOffIcon');

  if (regToggle && regInput) {
    regToggle.addEventListener('click', () => {
      const isPassword = regInput.type === 'password';
      regInput.type = isPassword ? 'text' : 'password';
      regEye.style.display = isPassword ? 'none' : 'block';
      regEyeOff.style.display = isPassword ? 'block' : 'none';
    });
  }

  // Confirm password field toggle
  const confToggle = document.getElementById('toggleConfirmPasswordBtn');
  const confInput = document.getElementById('confirmPasswordInput');
  const confEye = document.getElementById('confirmEyeIcon');
  const confEyeOff = document.getElementById('confirmEyeOffIcon');

  if (confToggle && confInput) {
    confToggle.addEventListener('click', () => {
      const isPassword = confInput.type === 'password';
      confInput.type = isPassword ? 'text' : 'password';
      confEye.style.display = isPassword ? 'none' : 'block';
      confEyeOff.style.display = isPassword ? 'block' : 'none';
    });
  }
}

// Display error or success alert box
function showAlert(message, isSuccess = false) {
  const alertBox = document.getElementById('registerAlertBox');
  if (!alertBox) return;

  alertBox.textContent = message;
  alertBox.className = isSuccess ? 'alert-box alert-success' : 'alert-box alert-danger';
  alertBox.style.display = 'block';
}

// Hide alert box
function hideAlert() {
  const alertBox = document.getElementById('registerAlertBox');
  if (alertBox) alertBox.style.display = 'none';
}

// Pending registration details while awaiting email OTP verification
let pendingRegistration = null;

// Handle register form submission -> send email OTP -> verify & create account
function initRegisterForm() {
  const form = document.getElementById('registerForm');
  const otpForm = document.getElementById('registerOtpForm');
  const otpInput = document.getElementById('regOtpInput');
  const otpHint = document.getElementById('regOtpHint');
  const submitBtn = document.getElementById('registerSubmitBtn');
  const otpSubmitBtn = document.getElementById('regOtpSubmitBtn');
  const backBtn = document.getElementById('backToRegisterBtn');
  const resendBtn = document.getElementById('resendRegOtpBtn');
  const heading = document.getElementById('regAuthHeading');
  const subheading = document.getElementById('regAuthSubheading');

  if (!form) return;

  async function requestRegistrationOtp() {
    if (!pendingRegistration) return false;
    const res = await fetch(`${API_BASE}/auth/send-otp`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: pendingRegistration.email,
        purpose: 'register',
        name: pendingRegistration.fullName
      })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || 'Could not send verification email.');
    }
    if (otpHint) {
      otpHint.textContent = data.delivery === 'demo'
        ? 'Demo / Local Mode: enter 123456 to complete registration.'
        : `We sent a 6-digit code to ${pendingRegistration.email}. Check your inbox or Spam folder.`;
    }
    return data;
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    hideAlert();

    const fullName = document.getElementById('fullNameInput').value.trim();
    const email = document.getElementById('registerEmailInput').value.trim().toLowerCase();
    const password = document.getElementById('registerPasswordInput').value;
    const confirmPassword = document.getElementById('confirmPasswordInput').value;

    if (!fullName || !email || !password || !confirmPassword) {
      showAlert('All fields are required. Please fill in all information.');
      return;
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      showAlert('Please enter a valid email address.');
      return;
    }

    if (password.length < 6) {
      showAlert('Password must be at least 6 characters long.');
      return;
    }

    if (password !== confirmPassword) {
      showAlert('Passwords do not match. Please re-enter your password.');
      return;
    }

    pendingRegistration = { fullName, email, password };
    submitBtn.disabled = true;
    submitBtn.textContent = 'Sending Verification Code...';

    try {
      const otpRes = await requestRegistrationOtp();
      if (otpForm) {
        form.style.display = 'none';
        otpForm.style.display = 'block';
        if (heading) heading.textContent = 'Verify Your Email';
        if (subheading) subheading.textContent = `Enter the 6-digit OTP sent to ${email}.`;
        if (otpInput) {
          otpInput.value = '';
          otpInput.focus();
        }
        showAlert(otpRes.message || `Verification code sent to ${email}`, true);
      }
    } catch (err) {
      showAlert(err.message || 'Unable to send OTP email. Please try again.');
    } finally {
      submitBtn.disabled = false;
      submitBtn.textContent = 'Create Account';
    }
  });

  if (otpForm) {
    otpForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      hideAlert();

      if (!pendingRegistration) {
        showAlert('Registration session expired. Please fill in your details again.');
        return;
      }

      const enteredOtp = otpInput ? otpInput.value.trim() : '';
      if (!/^\d{6}$/.test(enteredOtp)) {
        showAlert('Please enter the valid 6-digit numeric code.');
        if (otpInput) otpInput.focus();
        return;
      }

      otpSubmitBtn.disabled = true;
      otpSubmitBtn.textContent = 'Verifying & Creating Account...';

      try {
        const res = await fetch(`${API_BASE}/auth/register`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: pendingRegistration.email,
            password: pendingRegistration.password,
            otp: enteredOtp
          })
        });
        if (!res.ok) {
          const errorData = await res.json().catch(() => ({}));
          const detail = errorData.detail || 'Registration failed.';
          showAlert(Array.isArray(detail) ? detail.map(d => d.msg).join(', ') : String(detail));
          otpSubmitBtn.disabled = false;
          otpSubmitBtn.textContent = 'Verify & Create Account';
          return;
        }
      } catch (err) {
        showAlert('Network error contacting backend server. Please try again.');
        otpSubmitBtn.disabled = false;
        otpSubmitBtn.textContent = 'Verify & Create Account';
        return;
      }

      let registeredUsers = [];
      try {
        const stored = localStorage.getItem('storyWaveUsers_v1') || localStorage.getItem('storyBibleUsers_v1');
        if (stored) registeredUsers = JSON.parse(stored);
      } catch (err) {
        registeredUsers = [];
      }

      const newUser = {
        name: pendingRegistration.fullName,
        email: pendingRegistration.email,
        password: pendingRegistration.password,
        registeredAt: Date.now()
      };

      const existingIdx = registeredUsers.findIndex((u) => u.email.toLowerCase() === pendingRegistration.email);
      if (existingIdx >= 0) {
        registeredUsers[existingIdx] = newUser;
      } else {
        registeredUsers.push(newUser);
      }
      localStorage.setItem('storyWaveUsers_v1', JSON.stringify(registeredUsers));
      localStorage.setItem('storyBibleUsers_v1', JSON.stringify(registeredUsers));

      showAlert('Email verified and account created! Redirecting to login...', true);
      otpSubmitBtn.textContent = 'Account Created ✓';

      setTimeout(() => {
        window.location.href = 'login.html';
      }, 900);
    });
  }

  if (backBtn && otpForm) {
    backBtn.addEventListener('click', () => {
      otpForm.style.display = 'none';
      form.style.display = 'block';
      if (heading) heading.textContent = 'Create Account';
      if (subheading) subheading.textContent = 'Start building your story universe with Story Wave and writing contradiction-free fiction.';
      hideAlert();
    });
  }

  if (resendBtn) {
    resendBtn.addEventListener('click', async () => {
      if (!pendingRegistration) return;
      hideAlert();
      resendBtn.disabled = true;
      resendBtn.textContent = 'Sending...';
      try {
        const res = await requestRegistrationOtp();
        showAlert(res.message || 'New verification code sent!', true);
      } catch (err) {
        showAlert(err.message || 'Failed to resend code.');
      } finally {
        setTimeout(() => {
          resendBtn.disabled = false;
          resendBtn.textContent = 'Resend Code';
        }, 15000);
      }
    });
  }
}
