// ===== SHARED JS UTILITIES =====
// 动态获取 API 地址，避免硬编码 localhost 在不同环境下失效
const API = window.location.origin;

// ─── Token helpers ────────────────────────────────────────────────────────────
const auth = {
  get token() { return localStorage.getItem('token'); },
  get role()  { return localStorage.getItem('role'); },
  get name()  { return localStorage.getItem('name'); },
  get sid()   { return localStorage.getItem('student_id'); },
  save(data) {
    localStorage.setItem('token',      data.access_token);
    localStorage.setItem('role',       data.role);
    localStorage.setItem('name',       data.name);
    localStorage.setItem('student_id', data.student_id);
  },
  clear() { ['token','role','name','student_id'].forEach(k => localStorage.removeItem(k)); },
  check(requiredRole) {
    if (!this.token) { location.href = '/'; return false; }
    if (requiredRole && this.role !== requiredRole) {
      toast('权限不足', 'error'); location.href = '/'; return false;
    }
    return true;
  }
};

// ─── HTTP helpers ─────────────────────────────────────────────────────────────
async function api(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (auth.token) headers['Authorization'] = `Bearer ${auth.token}`;
  if (opts.body && typeof opts.body === 'object') opts.body = JSON.stringify(opts.body);
  try {
    const res = await fetch(API + path, { ...opts, headers: { ...headers, ...opts.headers } });
    if (res.status === 401) {
      // 如果是登录接口本身返回 401，说明密码错误，不跳转，让调用方处理
      if (path === '/api/auth/login') {
        const data = await res.json();
        throw new Error(data.detail || '账号或密码错误');
      }
      // 其他接口 401 说明 token 过期，清除并跳转
      auth.clear();
      location.href = location.pathname.startsWith('/admin') ? '/admin' : '/';
      return null;
    }
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || data.message || '请求失败');
    return data;
  } catch (e) {
    if (e.name === 'TypeError' && e.message.includes('fetch')) {
      toast('无法连接服务器，请确认后端已启动', 'error');
    } else {
      toast(e.message, 'error');
    }
    return null;
  }
}

const GET  = (p)    => api(p, { method: 'GET' });
const POST = (p, b) => api(p, { method: 'POST',  body: b });
const PUT  = (p, b) => api(p, { method: 'PUT',   body: b });
const DEL  = (p)    => api(p, { method: 'DELETE' });

// ─── Toast ────────────────────────────────────────────────────────────────────
function toast(msg, type = 'info', duration = 3500) {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    document.body.appendChild(container);
  }
  const icons = { success: '✓', error: '✕', warn: '⚠', info: 'ℹ' };
  const el = document.createElement('div');
  el.className = `toast toast-${type}`;
  el.innerHTML = `<span>${icons[type] || 'ℹ'}</span><span>${msg}</span>`;
  container.appendChild(el);
  setTimeout(() => {
    el.style.opacity = '0';
    el.style.transition = 'opacity .3s';
    setTimeout(() => el.remove(), 300);
  }, duration);
}

// ─── Status helpers ───────────────────────────────────────────────────────────
const STATUS_LABELS = {
  idle: '空闲', occupied: '使用中',
  temp_leave: '短暂离座', hogging: '长期占座', maintenance: '维修中'
};
const STATUS_BADGE  = {
  idle: 'idle', occupied: 'occupied',
  temp_leave: 'temp', hogging: 'hogging', maintenance: 'maint'
};
const RES_LABELS = {
  pending: '待签到', active: '使用中', completed: '已完成',
  cancelled: '已取消', no_show: '未签到'
};
const RES_BADGE = {
  pending: 'warn', active: 'info', completed: 'success',
  cancelled: 'maint', no_show: 'danger'
};
const VIO_LABELS = {
  no_show: '预约未签到', hogging: '占座超时', early_leave: '提前离座'
};

function statusBadge(status) {
  return `<span class="badge badge-${STATUS_BADGE[status]||'maint'}">${STATUS_LABELS[status]||status}</span>`;
}
function resBadge(status) {
  return `<span class="badge badge-${RES_BADGE[status]||'maint'}">${RES_LABELS[status]||status}</span>`;
}

// ─── Time helpers ─────────────────────────────────────────────────────────────
function fmtTime(iso) {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    const pad = n => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  } catch { return iso.slice(0, 16).replace('T', ' '); }
}
function fmtDate(iso) { return iso ? iso.slice(0, 10) : '—'; }

// 将本地 datetime-local 输入值转为后端接受的 ISO 格式（不带 Z，避免时区混乱）
function toLocalISO(datetimeLocalValue) {
  // datetimeLocalValue = "2026-05-20T09:00"
  // 直接返回加秒，不转 UTC，让后端按本地时间处理
  return datetimeLocalValue.length === 16
    ? datetimeLocalValue + ':00'
    : datetimeLocalValue;
}

// 获取本地时间的 datetime-local 格式值（用于设置 input 默认值）
function localDatetimeValue(offsetHours = 0) {
  const d = new Date(Date.now() + offsetHours * 3600 * 1000);
  const pad = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

// ─── Modal helpers ────────────────────────────────────────────────────────────
function openModal(html) {
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.innerHTML = `<div class="modal">${html}</div>`;
  overlay.addEventListener('click', e => { if (e.target === overlay) overlay.remove(); });
  document.body.appendChild(overlay);
  return overlay;
}

// ─── Credit score color ───────────────────────────────────────────────────────
function creditColor(score) {
  if (score >= 80) return 'var(--accent)';
  if (score >= 60) return 'var(--warn)';
  return 'var(--danger)';
}

// ─── Seat legend ──────────────────────────────────────────────────────────────
function renderLegend() {
  const items = [
    ['var(--idle)', '空闲'],
    ['var(--occupied)', '使用中'],
    ['var(--temp)', '短暂离座'],
    ['var(--hogging)', '长期占座'],
    ['var(--maint)', '维修中'],
  ];
  return `<div class="legend">${items.map(([c, l]) =>
    `<div class="legend-item"><div class="legend-dot" style="background:${c}"></div><span>${l}</span></div>`
  ).join('')}</div>`;
}

// ─── WebSocket helper ─────────────────────────────────────────────────────────
function makeWS(path, onMessage) {
  const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
  const url = `${proto}//${location.host}${path}`;
  let ws;
  function connect() {
    ws = new WebSocket(url);
    ws.onmessage = e => { try { onMessage(JSON.parse(e.data)); } catch {} };
    ws.onclose   = () => setTimeout(connect, 3000);  // auto-reconnect
    ws.onerror   = () => ws.close();
  }
  connect();
  return { close: () => ws && ws.close() };
}
