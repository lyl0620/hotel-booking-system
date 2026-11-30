/* ==================== admin.js 管理员端页面逻辑 ====================
   依赖 main.js：api() / getStoredUser() / isAdminUser() / showToast() / escapeHtml() / money() / fmtDate()
   接口契约：/api/admin/room-types、/api/admin/rooms、/api/admin/rooms/{id}/images、/api/admin/images/{id}、
   /api/admin/bookings、/api/admin/check-ins、/api/admin/check-ins/{id}/checkout、
   /api/admin/users、/api/admin/payments、/api/admin/dashboard/stats、/api/admin/logs
   ================================================================ */

/* ---------- 守卫：未登录/非管理员跳转 ---------- */
function guardAdmin() {
  if (!isLoggedIn()) { location.href = '/admin/login/'; return false; }
  if (!isAdminUser()) { showToast('无权限访问管理后台', false); location.href = '/'; return false; }
  return true;
}

const ADMIN_ROOM_STATUS = { available: '空闲', maintenance: '维修', disabled: '停用' };
const BOOKING_STATUS = {
  pending: '待支付', paid: '已支付', cancelled: '已取消',
  checked_in: '已入住', completed: '已完成', refunded: '已退款',
};
const STATUS_BADGE = {
  pending: 'warning', paid: 'primary', cancelled: 'secondary',
  checked_in: 'info', completed: 'success', refunded: 'dark',
};

function adminLogout() {
  clearAuth();
  location.href = '/admin/login/';
}

/* ==================== 仪表盘 dashboard.html ==================== */
async function loadDashboard() {
  if (!guardAdmin()) return;
  try {
    const s = await api('/admin/dashboard/stats/');
    document.getElementById('statRevenue').textContent = money(s.total_revenue);
    document.getElementById('statOrders').textContent = s.total_orders;
    document.getElementById('statOccupancy').textContent = s.occupancy_rate + '%';
    document.getElementById('statRooms').textContent = (s.occupied_rooms || 0) + ' / ' + (s.rooms_total || 0);

    // 状态分布（Chart.js 饼图）
    const sc = s.status_counts || {};
    const statusLabels = Object.keys(sc).map(k => BOOKING_STATUS[k] || k);
    const statusData = Object.values(sc);
    new Chart(document.getElementById('statusChart'), {
      type: 'doughnut',
      data: {
        labels: statusLabels,
        datasets: [{ data: statusData, backgroundColor: ['#ffc107', '#0d6efd', '#6c757d', '#0dcaf0', '#198754', '#343a40'] }],
      },
      options: { plugins: { legend: { position: 'bottom' } } },
    });

    // 房型统计（Chart.js 柱状图：订单数/营收）
    const rt = s.room_type_stats || [];
    new Chart(document.getElementById('roomTypeChart'), {
      type: 'bar',
      data: {
        labels: rt.map(x => x.name),
        datasets: [
          { label: '订单数', data: rt.map(x => x.order_count), backgroundColor: '#0d6efd' },
          { label: '营收(元)', data: rt.map(x => x.revenue), backgroundColor: '#d4af37' },
        ],
      },
      options: { plugins: { legend: { position: 'top' } }, scales: { y: { beginAtZero: true } } },
    });

    // 最近订单
    const tb = document.getElementById('recentOrdersTbody');
    tb.innerHTML = (s.recent_orders || []).map(b => `
      <tr>
        <td>${escapeHtml(b.booking_no)}</td>
        <td>${escapeHtml(b.user_name)}</td>
        <td>${escapeHtml(b.room_no)} · ${escapeHtml(b.room_type_name)}</td>
        <td class="text-danger fw-bold">${money(b.total_amount)}</td>
        <td><span class="badge bg-${STATUS_BADGE[b.status] || 'secondary'}">${escapeHtml(b.status_display || b.status)}</span></td>
      </tr>`).join('') || '<tr><td colspan="5" class="text-center text-muted">暂无数据</td></tr>';
  } catch (e) { showToast(e.message, false); }
}

/* ==================== 房型与客房管理 admin_rooms.html ==================== */
let _roomTypeCache = [];

async function loadRoomTypes() {
  if (!guardAdmin()) return;
  try {
    const types = await api('/admin/room-types/');
    _roomTypeCache = types;
    const tb = document.getElementById('roomTypeTbody');
    tb.innerHTML = types.map(t => `
      <tr>
        <td>${escapeHtml(t.name)}</td>
        <td>${t.image ? `<img src="${t.image}" alt="${escapeHtml(t.name)}封面" style="width:72px;height:48px;object-fit:cover;" class="rounded border">` : '<span class="text-muted">未上传</span>'}</td>
        <td>${escapeHtml(t.description || '—')}</td>
        <td class="text-danger fw-bold">${money(t.price_per_night)}</td>
        <td>${escapeHtml(t.bed_type || '—')}</td>
        <td>${t.area || '—'}㎡</td>
        <td>${t.max_people || '—'}人</td>
        <td>${t.room_count || 0}</td>
        <td class="text-nowrap">
          <button class="btn btn-sm btn-outline-primary" onclick="editRoomType(${t.id})">编辑</button>
          <button class="btn btn-sm btn-outline-danger" onclick="deleteRoomType(${t.id})">删除</button>
        </td>
      </tr>`).join('');
    // 客房表单房型下拉
    const sel = document.getElementById('roomRoomType');
    sel.innerHTML = types.map(t => `<option value="${t.id}">${escapeHtml(t.name)}（${money(t.price_per_night)}/晚）</option>`).join('');
  } catch (e) { showToast(e.message, false); }
}

async function saveRoomType() {
  const id = document.getElementById('rtId').value;
  const payload = {
    name: document.getElementById('rtName').value.trim(),
    description: document.getElementById('rtDescription').value.trim(),
    price_per_night: document.getElementById('rtPrice').value,
    bed_type: document.getElementById('rtBedType').value.trim(),
    area: document.getElementById('rtArea').value,
    max_people: document.getElementById('rtMaxPeople').value,
  };
  if (!payload.name || !payload.price_per_night) return showToast('房型名称和价格必填', false);
  try {
    if (id) {
      await api('/admin/room-types/' + id + '/', { method: 'PUT', body: JSON.stringify(payload) });
      showToast('房型已更新');
    } else {
      await api('/admin/room-types/', { method: 'POST', body: JSON.stringify(payload) });
      showToast('房型已创建');
    }
    bootstrap.Modal.getInstance(document.getElementById('roomTypeModal')).hide();
    loadRoomTypes();
  } catch (e) { showToast(e.message, false); }
}

function editRoomType(id) {
  const t = _roomTypeCache.find(x => x.id === id);
  if (!t) return;
  document.getElementById('rtId').value = t.id;
  document.getElementById('rtName').value = t.name;
  document.getElementById('rtDescription').value = t.description || '';
  document.getElementById('rtPrice').value = t.price_per_night;
  document.getElementById('rtBedType').value = t.bed_type || '';
  document.getElementById('rtArea').value = t.area || '';
  document.getElementById('rtMaxPeople').value = t.max_people || '';
  new bootstrap.Modal(document.getElementById('roomTypeModal')).show();
}

function newRoomType() {
  ['rtId', 'rtName', 'rtDescription', 'rtPrice', 'rtBedType', 'rtArea', 'rtMaxPeople'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = id === 'rtPrice' ? '' : '';
  });
  new bootstrap.Modal(document.getElementById('roomTypeModal')).show();
}

async function deleteRoomType(id) {
  if (!confirm('确认删除该房型？若房型下存在客房将无法删除。')) return;
  try {
    await api('/admin/room-types/' + id + '/', { method: 'DELETE' });
    showToast('房型已删除');
    loadRoomTypes();
  } catch (e) { showToast(e.message, false); }
}

async function loadRooms() {
  if (!guardAdmin()) return;
  try {
    const rooms = await api('/admin/rooms/');
    const tb = document.getElementById('roomTbody');
    tb.innerHTML = rooms.map(r => `
      <tr>
        <td>${escapeHtml(r.room_no)}</td>
        <td>${escapeHtml(r.room_type_name)}</td>
        <td class="text-danger fw-bold">${money(r.room_type_price)}</td>
        <td>${r.floor}层</td>
        <td><span class="badge bg-${r.status === 'available' ? 'success' : 'secondary'}">${ADMIN_ROOM_STATUS[r.status] || r.status}</span></td>
        <td>${escapeHtml(r.remark || '—')}</td>
        <td class="text-nowrap">
          <button class="btn btn-sm btn-outline-secondary" onclick="manageRoomImages(${r.id})">图片</button>
          <button class="btn btn-sm btn-outline-primary" onclick="editRoom(${r.id})">编辑</button>
          <button class="btn btn-sm btn-outline-danger" onclick="deleteRoom(${r.id})">删除</button>
        </td>
      </tr>`).join('') || '<tr><td colspan="7" class="text-center text-muted">暂无客房</td></tr>';
  } catch (e) { showToast(e.message, false); }
}

async function saveRoom() {
  const id = document.getElementById('roomId').value;
  const payload = {
    room_no: document.getElementById('roomNo').value.trim(),
    room_type: Number(document.getElementById('roomRoomType').value),
    floor: Number(document.getElementById('roomFloor').value),
    status: document.getElementById('roomStatus').value,
    remark: document.getElementById('roomRemark').value.trim(),
  };
  if (!payload.room_no || !payload.room_type) return showToast('房号和房型必填', false);
  try {
    if (id) {
      await api('/admin/rooms/' + id + '/', { method: 'PUT', body: JSON.stringify(payload) });
      showToast('客房已更新');
    } else {
      await api('/admin/rooms/', { method: 'POST', body: JSON.stringify(payload) });
      showToast('客房已创建');
    }
    bootstrap.Modal.getInstance(document.getElementById('roomModal')).hide();
    loadRooms();
  } catch (e) { showToast(e.message, false); }
}

function editRoom(id) {
  // 从已加载列表中查找
  api('/admin/rooms/').then(rooms => {
    const r = rooms.find(x => x.id === id);
    if (!r) return;
    document.getElementById('roomId').value = r.id;
    document.getElementById('roomNo').value = r.room_no;
    document.getElementById('roomRoomType').value = r.room_type;
    document.getElementById('roomFloor').value = r.floor;
    document.getElementById('roomStatus').value = r.status;
    document.getElementById('roomRemark').value = r.remark || '';
    new bootstrap.Modal(document.getElementById('roomModal')).show();
  }).catch(e => showToast(e.message, false));
}

function newRoom() {
  document.getElementById('roomId').value = '';
  document.getElementById('roomNo').value = '';
  document.getElementById('roomRoomType').selectedIndex = 0;
  document.getElementById('roomFloor').value = 1;
  document.getElementById('roomStatus').value = 'available';
  document.getElementById('roomRemark').value = '';
  new bootstrap.Modal(document.getElementById('roomModal')).show();
}

async function deleteRoom(id) {
  if (!confirm('确认删除该客房？存在订单记录的客房无法删除。')) return;
  try {
    await api('/admin/rooms/' + id + '/', { method: 'DELETE' });
    showToast('客房已删除');
    loadRooms();
  } catch (e) { showToast(e.message, false); }
}

/* ---------- 图片管理 ---------- */
async function manageRoomImages(roomId) {
  try {
    const rooms = await api('/admin/rooms/');
    const r = rooms.find(x => x.id === roomId);
    if (!r) return;
    document.getElementById('imgRoomLabel').textContent = r.room_no + ' · ' + r.room_type_name;
    document.getElementById('imgRoomId').value = r.id;
    const box = document.getElementById('imageList');
    box.innerHTML = (r.images || []).map(img => `
      <div class="position-relative d-inline-block m-2">
        <img src="${img.image_url}" style="width:120px;height:90px;object-fit:cover;" class="rounded border">
        ${img.is_primary ? '<span class="badge bg-gold position-absolute top-0 start-0">主图</span>' : ''}
        <button class="btn btn-sm btn-outline-danger position-absolute bottom-0 end-0" onclick="deleteRoomImage(${img.id})">删除</button>
      </div>`).join('') || '<p class="text-muted">暂无图片</p>';
    new bootstrap.Modal(document.getElementById('imageModal')).show();
  } catch (e) { showToast(e.message, false); }
}

async function uploadRoomImage() {
  const roomId = document.getElementById('imgRoomId').value;
  const file = document.getElementById('imgFile').files[0];
  if (!file) return showToast('请选择图片文件', false);
  const fd = new FormData();
  fd.append('image', file);
  fd.append('is_primary', document.getElementById('imgIsPrimary').checked ? 'true' : 'false');
  try {
    await api('/admin/rooms/' + roomId + '/images/', { method: 'POST', body: fd });
    showToast('图片已上传');
    document.getElementById('imgFile').value = '';
    manageRoomImages(Number(roomId));
  } catch (e) { showToast(e.message, false); }
}

async function deleteRoomImage(id) {
  if (!confirm('确认删除该图片？')) return;
  try {
    await api('/admin/images/' + id + '/', { method: 'DELETE' });
    showToast('图片已删除');
    const roomId = document.getElementById('imgRoomId').value;
    manageRoomImages(Number(roomId));
  } catch (e) { showToast(e.message, false); }
}

/* ==================== 订单管理 admin_bookings.html ==================== */
let _checkinMap = {};   // booking_id -> checkin_id

async function loadCheckinMap() {
  try {
    const list = await api('/admin/check-ins/');
    _checkinMap = {};
    list.forEach(c => { _checkinMap[c.booking] = c.id; });
  } catch (e) { _checkinMap = {}; }
}

async function loadBookings() {
  if (!guardAdmin()) return;
  const status = document.getElementById('bkStatusFilter').value;
  const tb = document.getElementById('bkTbody');
  tb.innerHTML = '<tr><td colspan="8" class="text-center py-4"><div class="spinner-border text-gold"></div></td></tr>';
  try {
    await loadCheckinMap();
    const list = await api('/admin/bookings/' + (status ? '?status=' + status : ''));
    if (!list.length) {
      tb.innerHTML = '<tr><td colspan="8" class="text-center text-muted py-4">暂无订单</td></tr>';
      return;
    }
    tb.innerHTML = list.map(b => {
      let actions = '';
      if (b.status === 'paid') {
        actions = `<button class="btn btn-sm btn-primary" onclick="doCheckIn(${b.id})">入住登记</button>`;
      } else if (b.status === 'checked_in') {
        const ciId = _checkinMap[b.id];
        if (ciId) {
          actions = `<button class="btn btn-sm btn-warning" onclick="doCheckout(${ciId},${b.id})">退房</button>`;
        } else {
          actions = '<span class="text-muted small">入住记录缺失</span>';
        }
      } else {
        actions = '<span class="text-muted">—</span>';
      }
      return `
        <tr>
          <td><a href="#" onclick="showAdminBookingDetail(${b.id});return false;" class="text-decoration-none">${escapeHtml(b.booking_no)}</a></td>
          <td>${escapeHtml(b.user_name)}</td>
          <td>${escapeHtml(b.room_no)} · ${escapeHtml(b.room_type_name)}</td>
          <td>${b.check_in_date} → ${b.check_out_date}<br><small class="text-muted">${b.nights}晚</small></td>
          <td class="text-danger fw-bold">${money(b.total_amount)}</td>
          <td><span class="badge bg-${STATUS_BADGE[b.status] || 'secondary'}">${escapeHtml(b.status_display || b.status)}</span></td>
          <td><small class="text-muted">${fmtDate(b.created_at)}</small></td>
          <td class="text-nowrap">${actions}
            <button class="btn btn-sm btn-outline-secondary" onclick="showAdminBookingDetail(${b.id})">详情</button>
          </td>
        </tr>`;
    }).join('');
  } catch (e) {
    tb.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-4">' + escapeHtml(e.message) + '</td></tr>';
  }
}

async function showAdminBookingDetail(id) {
  try {
    const b = await api('/admin/bookings/' + id + '/');
    const details = (b.details || []).map(d => `
      <tr><td>${escapeHtml(d.room_no)} · ${escapeHtml(d.room_type_name)}</td><td>${money(d.unit_price)}</td><td>${d.nights}晚</td><td class="text-danger fw-bold">${money(d.subtotal)}</td></tr>`).join('');
    const body = `
      <table class="table table-sm table-bordered mb-3">
        <tr><th class="bg-light" style="width:110px;">订单号</th><td>${escapeHtml(b.booking_no)}</td></tr>
        <tr><th class="bg-light">用户</th><td>${escapeHtml(b.user_name)}</td></tr>
        <tr><th class="bg-light">状态</th><td><span class="badge bg-${STATUS_BADGE[b.status] || 'secondary'}">${escapeHtml(b.status_display || b.status)}</span></td></tr>
        <tr><th class="bg-light">客房</th><td>${escapeHtml(b.room_no)} · ${escapeHtml(b.room_type_name)}</td></tr>
        <tr><th class="bg-light">入住</th><td>${b.check_in_date} ${b.nights}晚 → ${b.check_out_date}</td></tr>
        <tr><th class="bg-light">入住人数</th><td>${b.guests || 1} 人</td></tr>
        <tr><th class="bg-light">联系电话</th><td>${escapeHtml(b.contact_phone || '—')}</td></tr>
        <tr><th class="bg-light">备注</th><td>${escapeHtml(b.remark || '—')}</td></tr>
        <tr><th class="bg-light">金额</th><td class="text-danger fw-bold">${money(b.total_amount)}</td></tr>
        <tr><th class="bg-light">下单时间</th><td>${fmtDate(b.created_at)}</td></tr>
      </table>
      <h6 class="text-primary-dark">订单明细</h6>
      <table class="table table-sm table-bordered">
        <thead class="table-light"><tr><th>客房</th><th>单价</th><th>晚数</th><th>小计</th></tr></thead>
        <tbody>${details || '<tr><td colspan="4" class="text-muted">无明细</td></tr>'}</tbody>
      </table>`;
    document.getElementById('adminBkModalBody').innerHTML = body;
    new bootstrap.Modal(document.getElementById('adminBkModal')).show();
  } catch (e) { showToast(e.message, false); }
}

async function doCheckIn(bookingId) {
  if (!confirm('确认为该订单办理入住登记？')) return;
  try {
    await api('/admin/check-ins/', { method: 'POST', body: JSON.stringify({ booking_id: bookingId }) });
    showToast('入住登记成功');
    loadBookings();
  } catch (e) { showToast(e.message, false); }
}

async function doCheckout(checkinId, bookingId) {
  if (!confirm('确认退房结算？将按实际入住晚数计算金额。')) return;
  try {
    const d = await api('/admin/check-ins/' + checkinId + '/checkout/', { method: 'POST' });
    showToast(d.message || '退房成功');
    loadBookings();
  } catch (e) { showToast(e.message, false); }
}

/* ==================== 用户管理 admin_users.html ==================== */
async function loadAdminUsers() {
  if (!guardAdmin()) return;
  const kw = document.getElementById('userKeyword').value;
  const tb = document.getElementById('userTbody');
  tb.innerHTML = '<tr><td colspan="6" class="text-center py-4"><div class="spinner-border text-gold"></div></td></tr>';
  try {
    const list = await api('/admin/users/' + (kw ? '?keyword=' + encodeURIComponent(kw) : ''));
    tb.innerHTML = list.map(u => `
      <tr>
        <td>${escapeHtml(u.username)}</td>
        <td>${escapeHtml(u.real_name || '—')}</td>
        <td>${escapeHtml(u.phone || '—')}</td>
        <td>${u.is_admin ? '<span class="badge bg-gold">管理员</span>' : '<span class="badge bg-secondary">普通用户</span>'}</td>
        <td><small class="text-muted">${fmtDate(u.created_at)}</small></td>
        <td><button class="btn btn-sm btn-outline-primary" onclick="editUser(${u.id})">编辑</button></td>
      </tr>`).join('') || '<tr><td colspan="6" class="text-center text-muted">暂无用户</td></tr>';
  } catch (e) {
    tb.innerHTML = '<tr><td colspan="6" class="text-center text-danger py-4">' + escapeHtml(e.message) + '</td></tr>';
  }
}

async function editUser(id) {
  const username = prompt('请输入要修改的用户名（用于确认）：');
  if (!username) return;
  const list = await api('/admin/users/');
  const u = list.find(x => x.id === id);
  if (!u) return showToast('用户不存在', false);
  const realName = prompt('真实姓名（留空不修改）：', u.real_name || '');
  const phone = prompt('手机号（留空不修改）：', u.phone || '');
  try {
    await api('/admin/users/' + id + '/', {
      method: 'PUT',
      body: JSON.stringify({ real_name: realName, phone: phone }),
    });
    showToast('用户资料已更新');
    loadAdminUsers();
  } catch (e) { showToast(e.message, false); }
}

/* ==================== 支付记录 admin_payments.html ==================== */
async function loadPayments() {
  if (!guardAdmin()) return;
  const status = document.getElementById('payStatusFilter').value;
  const tb = document.getElementById('payTbody');
  tb.innerHTML = '<tr><td colspan="8" class="text-center py-4"><div class="spinner-border text-gold"></div></td></tr>';
  try {
    const list = await api('/admin/payments/' + (status ? '?status=' + status : ''));
    tb.innerHTML = list.map(p => `
      <tr>
        <td>${escapeHtml(p.payment_no)}</td>
        <td>${escapeHtml(p.booking_no)}</td>
        <td>${escapeHtml(p.user_name)}</td>
        <td class="text-danger fw-bold">${money(p.amount)}</td>
        <td>${escapeHtml(p.method)}</td>
        <td><span class="badge bg-${p.status === 'success' ? 'success' : 'secondary'}">${escapeHtml(p.status_display || p.status)}</span></td>
        <td><small class="text-muted">${fmtDate(p.paid_at || p.created_at)}</small></td>
        <td><small class="text-muted">${p.refunded_at ? fmtDate(p.refunded_at) : '—'}</small></td>
      </tr>`).join('') || '<tr><td colspan="8" class="text-center text-muted">暂无支付记录</td></tr>';
  } catch (e) {
    tb.innerHTML = '<tr><td colspan="8" class="text-center text-danger py-4">' + escapeHtml(e.message) + '</td></tr>';
  }
}

/* ==================== 操作日志 admin_logs.html ==================== */
async function loadLogs() {
  if (!guardAdmin()) return;
  const action = document.getElementById('logActionFilter').value;
  const tb = document.getElementById('logTbody');
  tb.innerHTML = '<tr><td colspan="6" class="text-center py-4"><div class="spinner-border text-gold"></div></td></tr>';
  try {
    const list = await api('/admin/logs/' + (action ? '?action=' + action : ''));
    tb.innerHTML = list.map(l => `
      <tr>
        <td>${l.id}</td>
        <td>${escapeHtml(l.user_name || '—')}</td>
        <td><span class="badge bg-info text-dark">${escapeHtml(l.action)}</span></td>
        <td>${escapeHtml(l.target || '—')}</td>
        <td>${escapeHtml(l.detail || '—')}</td>
        <td><small class="text-muted">${fmtDate(l.created_at)}</small></td>
      </tr>`).join('') || '<tr><td colspan="6" class="text-center text-muted">暂无日志</td></tr>';
  } catch (e) {
    tb.innerHTML = '<tr><td colspan="6" class="text-center text-danger py-4">' + escapeHtml(e.message) + '</td></tr>';
  }
}

/* ---------- 页面初始化 ---------- */
document.addEventListener('DOMContentLoaded', () => {
  const page = document.body.dataset.page;
  if (page === 'dashboard') { loadDashboard(); }
  if (page === 'admin-rooms') { loadRoomTypes(); loadRooms(); }
  if (page === 'admin-bookings') { loadBookings(); }
  if (page === 'admin-users') { loadAdminUsers(); }
  if (page === 'admin-payments') { loadPayments(); }
  if (page === 'admin-logs') { loadLogs(); }
});
