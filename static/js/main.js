/* ==================== main.js 统一 API 请求封装 ====================
   前后端通过 REST API JSON 交互，JWT 存放 localStorage
   ================================================================ */
const API_BASE = '/api';

/* ---------- JWT 存取 ---------- */
function getToken() { return localStorage.getItem('access_token') || ''; }
function getRefreshToken() { return localStorage.getItem('refresh_token') || ''; }
function setTokens(access, refresh) {
  localStorage.setItem('access_token', access);
  if (refresh) localStorage.setItem('refresh_token', refresh);
}
function getStoredUser() {
  try { return JSON.parse(localStorage.getItem('user_info') || 'null'); } catch (e) { return null; }
}
function setStoredUser(user) {
  if (user) localStorage.setItem('user_info', JSON.stringify(user));
  else localStorage.removeItem('user_info');
}
function isLoggedIn() { return !!getToken(); }
function isAdminUser() { const u = getStoredUser(); return !!(u && u.is_admin); }
function clearAuth() {
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
  localStorage.removeItem('user_info');
}

/* ---------- 统一请求封装 ---------- */
async function api(path, options = {}) {
  const isForm = options.body instanceof FormData;
  const opts = {
    method: options.method || 'GET',
    ...options,
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
  };
  if (isForm) delete opts.headers['Content-Type'];
  const token = getToken();
  if (token) opts.headers['Authorization'] = 'Bearer ' + token;

  let resp;
  try {
    resp = await fetch(API_BASE + path, opts);
  } catch (e) {
    throw new Error('网络连接失败，请检查服务是否已启动');
  }
  let data = null;
  const text = await resp.text();
  try { data = text ? JSON.parse(text) : null; } catch (e) { data = text; }

  if (resp.status === 401) {
    // 尝试刷新 token 后重放一次
    const refreshed = await tryRefresh();
    if (refreshed) {
      opts.headers['Authorization'] = 'Bearer ' + getToken();
      const retry = await fetch(API_BASE + path, opts);
      const retryText = await retry.text();
      let retryData = null;
      try { retryData = retryText ? JSON.parse(retryText) : null; } catch (e) { retryData = retryText; }
      if (retry.ok) return retryData;
      if (retry.status === 401) { clearAuth(); if (location.pathname !== '/login/' && location.pathname !== '/admin/login/') location.href = '/login/'; }
      const err2 = new Error(retryData && retryData.detail || '请求失败');
      err2.status = retry.status;
      throw err2;
    }
    clearAuth();
    if (location.pathname !== '/login/' && location.pathname !== '/admin/login/') location.href = '/login/';
    throw new Error('登录已过期，请重新登录');
  }
  if (!resp.ok) {
    const msg = (data && (data.detail || data.message)) ||
      (data && typeof data === 'object' && data.non_field_errors ? data.non_field_errors.join('；') : null) ||
      (data && typeof data === 'object' ? Object.values(data).flat().join('；') : null) ||
      '请求失败（HTTP ' + resp.status + '）';
    const err = new Error(msg);
    err.status = resp.status;
    err.data = data;
    throw err;
  }
  return data;
}

/* ---------- Token 刷新 ---------- */
async function tryRefresh() {
  const refresh = getRefreshToken();
  if (!refresh) return false;
  try {
    const r = await fetch(API_BASE + '/auth/refresh/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh }),
    });
    if (!r.ok) return false;
    const d = await r.json();
    setTokens(d.access, d.refresh || refresh);
    return true;
  } catch (e) { return false; }
}

/* ---------- 登录 / 登出 ---------- */
async function apiLogin(username, password, adminFlag) {
  const data = await api('/auth/login/', { method: 'POST', body: JSON.stringify({ username, password }) });
  setTokens(data.access, data.refresh);
  // 登录接口直接返回用户信息（含 is_admin）
  setStoredUser(data.user || { username });
  const u = getStoredUser();
  if (adminFlag && !u.is_admin) {
    clearAuth();
    throw new Error('该账号不是管理员，无法进入管理后台');
  }
  return u;
}
function logout() {
  clearAuth();
  location.href = '/login/';
}

/* ---------- 导航栏状态渲染 ---------- */
function renderNavbar() {
  const area = document.getElementById('navUserArea');
  if (!area) return;
  const myOrders = document.getElementById('navMyOrders');
  if (isLoggedIn()) {
    const u = getStoredUser();
    const name = (u && (u.real_name || u.username)) || '用户';
    area.innerHTML = `
      <li class="nav-item dropdown">
        <a class="nav-link dropdown-toggle" href="#" data-bs-toggle="dropdown" role="button">
          <i class="bi bi-person-circle"></i> ${escapeHtml(name)}
        </a>
        <ul class="dropdown-menu dropdown-menu-end">
          <li><a class="dropdown-item" href="/profile/"><i class="bi bi-person"></i> 个人资料</a></li>
          ${u && u.is_admin ? '<li><a class="dropdown-item" href="/admin/dashboard/"><i class="bi bi-speedometer2"></i> 管理后台</a></li>' : ''}
          <li><hr class="dropdown-divider"></li>
          <li><a class="dropdown-item text-danger" href="#" onclick="logout();return false;"><i class="bi bi-box-arrow-right"></i> 退出登录</a></li>
        </ul>
      </li>`;
    if (myOrders) myOrders.classList.remove('d-none');
  } else {
    area.innerHTML = `
      <li class="nav-item"><a class="nav-link" href="/login/"><i class="bi bi-box-arrow-in-right"></i> 登录</a></li>
      <li class="nav-item"><a class="nav-link btn btn-sm btn-gold text-white px-3 ms-1" href="/register/" style="border-radius:.5rem;">注册</a></li>`;
    if (myOrders) myOrders.classList.add('d-none');
  }
}

/* ---------- 通用工具 ---------- */
function escapeHtml(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}
function formToJson(formEl) {
  const obj = {};
  new FormData(formEl).forEach((v, k) => { obj[k] = v; });
  return obj;
}
function money(n) { return '¥' + Number(n || 0).toFixed(2); }
function fmtDate(s) {
  if (!s) return '—';
  return String(s).replace('T', ' ').slice(0, 19);
}
function calcNights(checkIn, checkOut) {
  if (!checkIn || !checkOut) return 0;
  const a = new Date(checkIn), b = new Date(checkOut);
  const diff = (b - a) / 86400000;
  return diff > 0 ? Math.round(diff) : 0;
}
function todayStr(offsetDays = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  return d.toISOString().slice(0, 10);
}
function showToast(msg, ok = true) {
  const box = document.getElementById('toastBox');
  if (!box) {
    const el = document.createElement('div');
    el.id = 'toastBox';
    el.style.cssText = 'position:fixed;top:70px;right:20px;z-index:9999;';
    document.body.appendChild(el);
  }
  const el = document.createElement('div');
  el.className = 'alert alert-' + (ok ? 'success' : 'danger') + ' shadow-sm';
  el.style.cssText = 'min-width:220px;border-radius:.6rem;';
  el.innerHTML = (ok ? '<i class="bi bi-check-circle"></i> ' : '<i class="bi bi-x-circle"></i> ') + escapeHtml(msg);
  document.getElementById('toastBox').appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

/* ---------- 初始化 ---------- */
document.addEventListener('DOMContentLoaded', () => {
  renderNavbar();
});
