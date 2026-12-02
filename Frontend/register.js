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

// Handle register form submission with inline Email OTP input & Send OTP flow
function initRegisterForm() {
  const form = document.getElementById('registerForm');
  const otpInput = document.getElementById('regOtpInput');
  const otpHint = document.getElementById('regOtpHint');
  const sendOtpBtn = document.getElementById('sendRegOtpBtn');
  const submitBtn = document.getElementById('registerSubmitBtn');

  if (!form) return;

  async function requestRegistrationOtp(fullName, email) {
    const res = await fetch(`${API_BASE}/auth/send-otp`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: email,
        purpose: 'register',
        name: fullName
      })
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new Error(data.detail || 'Could not send verification email.');
    }
    if (otpHint) {
      otpHint.textContent = data.delivery === 'demo'
        ? 'Local/Demo Mode: enter 123456 as OTP.'
        : `6-digit OTP sent to ${email}. Check your inbox or Spam folder.`;
    }
    return data;
  }

  if (sendOtpBtn) {
    sendOtpBtn.addEventListener('click', async () => {
      hideAlert();
      const fullName = document.getElementById('fullNameInput').value.trim();
      const email = document.getElementById('registerEmailInput').value.trim().toLowerCase();
      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

      if (!email || !emailRegex.test(email)) {
        showAlert('Please enter a valid email address first to receive your OTP.');
        document.getElementById('registerEmailInput')?.focus();
        return;
      }

      sendOtpBtn.disabled = true;
      sendOtpBtn.textContent = 'Sending...';
      try {
        const otpRes = await requestRegistrationOtp(fullName, email);
        showAlert(otpRes.message || `Verification code sent to ${email}!`, true);
        if (otpInput) otpInput.focus();
        let cooldown = 15;
        const timer = setInterval(() => {
          cooldown -= 1;
          if (cooldown <= 0) {
            clearInterval(timer);
            sendOtpBtn.disabled = false;
            sendOtpBtn.textContent = 'Resend OTP';
          } else {
            sendOtpBtn.textContent = `Wait ${cooldown}s`;
          }
        }, 1000);
      } catch (err) {
        showAlert(err.message || 'Unable to send OTP email. Please try again.');
        sendOtpBtn.disabled = false;
        sendOtpBtn.textContent = 'Send OTP';
      }
    });
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    hideAlert();

    const fullName = document.getElementById('fullNameInput').value.trim();
    const email = document.getElementById('registerEmailInput').value.trim().toLowerCase();
    const password = document.getElementById('registerPasswordInput').value;
    const confirmPassword = document.getElementById('confirmPasswordInput').value;
    const enteredOtp = otpInput ? otpInput.value.trim() : '';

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

    // If user hasn't entered OTP yet, send OTP automatically and ask them to enter it
    if (!enteredOtp) {
      if (sendOtpBtn && !sendOtpBtn.disabled) {
        sendOtpBtn.click();
      } else {
        showAlert('Please enter the 6-digit OTP sent to your email.');
        if (otpInput) otpInput.focus();
      }
      return;
    }

    if (!/^\d{6}$/.test(enteredOtp)) {
      showAlert('Please enter a valid 6-digit numeric OTP.');
      if (otpInput) otpInput.focus();
      return;
    }

    submitBtn.disabled = true;
    submitBtn.textContent = 'Verifying OTP & Creating Account...';

    try {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email,
          password: password,
          otp: enteredOtp
        })
      });
      if (!res.ok) {
        const errorData = await res.json().catch(() => ({}));
        const detail = errorData.detail || 'Registration failed.';
        showAlert(Array.isArray(detail) ? detail.map(d => d.msg).join(', ') : String(detail));
        submitBtn.disabled = false;
        submitBtn.textContent = 'Create Account';
        return;
      }
    } catch (err) {
      showAlert('Network error contacting backend server. Please try again.');
      submitBtn.disabled = false;
      submitBtn.textContent = 'Create Account';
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
      name: fullName,
      email: email,
      password: password,
      registeredAt: Date.now()
    };

    const existingIdx = registeredUsers.findIndex((u) => u.email.toLowerCase() === email);
    if (existingIdx >= 0) {
      registeredUsers[existingIdx] = newUser;
    } else {
      registeredUsers.push(newUser);
    }
    localStorage.setItem('storyWaveUsers_v1', JSON.stringify(registeredUsers));
    localStorage.setItem('storyBibleUsers_v1', JSON.stringify(registeredUsers));

    showAlert('Email verified and account created! Redirecting to login...', true);
    submitBtn.textContent = 'Account Created ✓';

    setTimeout(() => {
      window.location.href = 'login.html';
    }, 900);
  });
}
