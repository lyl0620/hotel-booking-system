/* ==================== user.js 用户端页面逻辑 ====================
   依赖 main.js：api() / getStoredUser() / isLoggedIn() / showToast() / escapeHtml() / money() / fmtDate() / calcNights() / todayStr()
   接口契约：/api/rooms/list、/api/rooms/available、/api/rooms/{id}、
   /api/bookings/create、/api/payments/pay、/api/my/bookings、/api/my/bookings/{id}/cancel、/api/my/profile
   ================================================================ */

/* ---------- 状态映射 ---------- */
const ROOM_STATUS = { available: '空闲', maintenance: '维修', disabled: '停用' };
const BOOKING_STATUS = {
  pending: '待支付', paid: '已支付', cancelled: '已取消',
  checked_in: '已入住', completed: '已完成', refunded: '已退款',
};
const STATUS_BADGE = {
  pending: 'warning', paid: 'primary', cancelled: 'secondary',
  checked_in: 'info', completed: 'success', refunded: 'dark',
};

/* ---------- 通用：URL 查询参数 ---------- */
function getQuery() {
  const q = {};
  new URLSearchParams(location.search).forEach((v, k) => { q[k] = v; });
  return q;
}

/* ---------- 首页 index.html ---------- */
async function loadIndexData() {
  try {
    const rooms = await api('/rooms/list/');
    // 房型聚合：按 room_type_name 去重
    const typeMap = {};
    rooms.forEach(r => {
      if (!typeMap[r.room_type_name]) {
        typeMap[r.room_type_name] = {
          name: r.room_type_name, price: r.room_type_price,
          image: (r.images && r.images[0] && r.images[0].image_url) || null,
        };
      }
    });
    const types = Object.values(typeMap);
    const hotRooms = rooms.filter(r => r.status === 'available').slice(0, 6);

    // 默认日期
    if (!document.getElementById('qCheckIn').value) {
      document.getElementById('qCheckIn').value = todayStr(1);
      document.getElementById('qCheckOut').value = todayStr(2);
    }

    const typeBox = document.getElementById('roomTypeList');
    typeBox.innerHTML = types.length ? types.map((t, i) => `
      <div class="col-md-6 col-lg-4 col-xl-3">
        <div class="card room-card h-100">
          ${t.image ? `<img src="${t.image}" class="card-img-top" alt="${escapeHtml(t.name)}" style="height:170px;object-fit:cover;">`
            : `<div class="room-img-placeholder d-flex align-items-center justify-content-center">${escapeHtml(t.name)}</div>`}
          <div class="card-body">
            <h5 class="card-title text-primary-dark">${escapeHtml(t.name)}</h5>
            <p class="text-muted mb-1">${money(t.price)} / 晚</p>
            <a href="/rooms/?room_type=${encodeURIComponent(t.name)}" class="btn btn-gold btn-sm w-100">查看客房</a>
          </div>
        </div>
      </div>`).join('') : '<p class="text-muted">暂无房型数据</p>';

    const hotBox = document.getElementById('hotRoomList');
    hotBox.innerHTML = hotRooms.length ? hotRooms.map(r => `
      <div class="col-md-6 col-lg-4">
        <div class="card room-card h-100">
          ${r.images && r.images[0] ? `<img src="${r.images[0].image_url}" class="card-img-top" alt="${escapeHtml(r.room_no)}" style="height:170px;object-fit:cover;">`
            : `<div class="room-img-placeholder d-flex align-items-center justify-content-center">${escapeHtml(r.room_no)}</div>`}
          <div class="card-body">
            <h6 class="card-title text-primary-dark">${escapeHtml(r.room_no)} · ${escapeHtml(r.room_type_name)}</h6>
            <p class="text-muted mb-1">${money(r.room_type_price)}/晚 · ${r.floor}层</p>
            <span class="badge bg-success">${ROOM_STATUS[r.status] || r.status}</span>
            <div class="mt-2">
              <button class="btn btn-outline-primary btn-sm" onclick="showRoomDetail(${r.id})">详情</button>
              <a class="btn btn-gold btn-sm" href="/booking/?room_id=${r.id}">立即预订</a>
            </div>
          </div>
        </div>
      </div>`).join('') : '<p class="text-muted">暂无空闲客房</p>';
  } catch (e) {
    showToast(e.message, false);
  }
}

function submitQuickSearch() {
  const ci = document.getElementById('qCheckIn').value;
  const co = document.getElementById('qCheckOut').value;
  location.href = '/rooms/?check_in=' + ci + '&check_out=' + co;
}

/* ---------- 客房列表 rooms.html ---------- */
async function loadRoomTypes() {
  try {
    const rooms = await api('/rooms/list/');
    const names = [...new Set(rooms.map(r => r.room_type_name))];
    const sel = document.getElementById('filterRoomType');
    sel.innerHTML = '<option value="">全部房型</option>' + names.map(n => `<option value="${escapeHtml(n)}">${escapeHtml(n)}</option>`).join('');
  } catch (e) { showToast(e.message, false); }
}

async function searchRooms() {
  const q = getQuery();
  const roomType = document.getElementById('filterRoomType').value;
  const maxPrice = document.getElementById('filterMaxPrice').value;
  const checkIn = document.getElementById('filterCheckIn').value;
  const checkOut = document.getElementById('filterCheckOut').value;
  const onlyAvailable = document.getElementById('filterOnlyAvailable').checked;
  const listBox = document.getElementById('roomList');

  listBox.innerHTML = '<div class="text-center py-5"><div class="spinner-border text-gold"></div><p class="mt-2 text-muted">加载中…</p></div>';
  try {
    let rooms;
    // 指定日期查空闲：走 /rooms/available/（后端冲突检查）；否则走 /rooms/list/（后端支持房型与价格过滤）
    if (onlyAvailable && checkIn && checkOut) {
      rooms = await api('/rooms/available/?check_in_date=' + checkIn + '&check_out_date=' + checkOut);
    } else {
      const params = new URLSearchParams();
      if (roomType) params.set('room_type', roomType);
      if (maxPrice) params.set('max_price', maxPrice);
      rooms = await api('/rooms/list/?' + params.toString());
      if (onlyAvailable) rooms = rooms.filter(r => r.status === 'available');
    }
    // 前端补充过滤（兼容空房型/价格前端筛选）
    if (!onlyAvailable && roomType) rooms = rooms.filter(r => r.room_type_name === roomType);
    if (!onlyAvailable && maxPrice) rooms = rooms.filter(r => Number(r.room_type_price) <= Number(maxPrice));

    if (!rooms.length) {
      listBox.innerHTML = '<div class="text-center py-5 text-muted"><i class="bi bi-inbox fs-1"></i><p class="mt-2">没有符合条件的客房，请调整筛选条件</p></div>';
      return;
    }
    listBox.innerHTML = rooms.map(r => `
      <div class="col-md-6 col-lg-4">
        <div class="card room-card h-100">
          ${r.images && r.images[0] ? `<img src="${r.images[0].image_url}" class="card-img-top" alt="${escapeHtml(r.room_no)}" style="height:170px;object-fit:cover;">`
            : `<div class="room-img-placeholder d-flex align-items-center justify-content-center">${escapeHtml(r.room_no)}</div>`}
          <div class="card-body">
            <div class="d-flex justify-content-between align-items-start">
              <h6 class="card-title text-primary-dark mb-0">${escapeHtml(r.room_no)} · ${escapeHtml(r.room_type_name)}</h6>
              <span class="badge bg-${r.status === 'available' ? 'success' : 'secondary'}">${ROOM_STATUS[r.status] || r.status}</span>
            </div>
            <p class="text-muted small mb-1">${money(r.room_type_price)}/晚 · ${r.floor}层${r.remark ? ' · ' + escapeHtml(r.remark) : ''}</p>
            <div class="mt-2 d-flex gap-2">
              <button class="btn btn-outline-primary btn-sm flex-fill" onclick="showRoomDetail(${r.id})">详情</button>
              <a class="btn btn-gold btn-sm flex-fill" href="/booking/?room_id=${r.id}&check_in=${checkIn}&check_out=${checkOut}">预订</a>
            </div>
          </div>
        </div>
      </div>`).join('');
  } catch (e) {
    listBox.innerHTML = '';
    showToast(e.message, false);
  }
}

async function showRoomDetail(id) {
  try {
    const r = await api('/rooms/' + id + '/');
    const imgList = (r.images || []).map(img => `<img src="${img.image_url}" class="img-fluid rounded mb-2" alt="客房图片" style="max-height:220px;object-fit:cover;">`).join('') || '<p class="text-muted">暂无图片</p>';
    const modalBody = `
      <div class="row g-3">
        <div class="col-md-6">${imgList}</div>
        <div class="col-md-6">
          <table class="table table-sm table-bordered mb-0">
            <tr><th class="bg-light" style="width:110px;">房号</th><td>${escapeHtml(r.room_no)}</td></tr>
            <tr><th class="bg-light">房型</th><td>${escapeHtml(r.room_type_name)}</td></tr>
            <tr><th class="bg-light">价格</th><td class="text-danger fw-bold">${money(r.room_type_price)} / 晚</td></tr>
            <tr><th class="bg-light">楼层</th><td>${r.floor} 层</td></tr>
            <tr><th class="bg-light">状态</th><td><span class="badge bg-${r.status === 'available' ? 'success' : 'secondary'}">${ROOM_STATUS[r.status] || r.status}</span></td></tr>
            <tr><th class="bg-light">备注</th><td>${escapeHtml(r.remark || '—')}</td></tr>
          </table>
          <a class="btn btn-gold w-100 mt-3" href="/booking/?room_id=${r.id}">立即预订</a>
        </div>
      </div>`;
    document.getElementById('roomModalBody').innerHTML = modalBody;
    new bootstrap.Modal(document.getElementById('roomModal')).show();
  } catch (e) {
    showToast(e.message, false);
  }
}

/* ---------- 预订页 booking.html ---------- */
async function initBookingPage() {
  const q = getQuery();
  if (q.room_id) {
    document.getElementById('bookingRoomId').value = q.room_id;
    try {
      const r = await api('/rooms/' + q.room_id + '/');
      const img = (r.images && r.images[0]) ? `<img src="${r.images[0].image_url}" class="img-fluid rounded" style="height:160px;object-fit:cover;" alt="客房">` : '';
      document.getElementById('bookingRoomInfo').innerHTML = `
        <div class="d-flex gap-3 align-items-center">
          ${img}
          <div>
            <h5 class="text-primary-dark mb-1">${escapeHtml(r.room_no)} · ${escapeHtml(r.room_type_name)}</h5>
            <p class="text-muted mb-1">${r.floor}层 · ${ROOM_STATUS[r.status] || r.status}</p>
            <p class="text-danger fw-bold mb-0">${money(r.room_type_price)} / 晚</p>
          </div>
        </div>`;
      window._bookingPrice = Number(r.room_type_price);
    } catch (e) {
      showToast(e.message, false);
      document.getElementById('bookingRoomInfo').innerHTML =
        `<div class="py-4 text-center"><div class="text-danger mb-2">客房信息加载失败：${escapeHtml(e.message)}</div>` +
        `<a href="/rooms/" class="btn btn-sm btn-outline-secondary">返回客房列表</a></div>`;
    }
  }
  if (q.check_in) document.getElementById('bookingCheckIn').value = q.check_in;
  if (q.check_out) document.getElementById('bookingCheckOut').value = q.check_out;
  // 未携带日期时给出默认的明天入住、后天离店，避免晚数与合计一直显示「—」
  const ciEl = document.getElementById('bookingCheckIn');
  const coEl = document.getElementById('bookingCheckOut');
  if (!ciEl.value) ciEl.value = todayStr(1);
  if (!coEl.value) coEl.value = todayStr(2);
  // 已登录用户自动带出资料里的手机号
  const user = getStoredUser();
  const phoneEl = document.getElementById('bookingPhone');
  if (user && user.phone && !phoneEl.value) phoneEl.value = user.phone;
  recalcBooking();
}

function recalcBooking() {
  const ci = document.getElementById('bookingCheckIn').value;
  const co = document.getElementById('bookingCheckOut').value;
  const nights = calcNights(ci, co);
  document.getElementById('bookingNights').textContent = nights ? nights + ' 晚' : '—';
  const price = window._bookingPrice || 0;
  document.getElementById('bookingTotal').textContent = money(price * nights);
}

async function submitBooking() {
  const roomId = document.getElementById('bookingRoomId').value;
  const ci = document.getElementById('bookingCheckIn').value;
  const co = document.getElementById('bookingCheckOut').value;
  if (!roomId) return showToast('请先选择客房', false);
  if (!ci || !co) return showToast('请选择入住和离店日期', false);
  if (calcNights(ci, co) < 1) return showToast('离店日期必须晚于入住日期', false);

  if (!isLoggedIn()) {
    showToast('请先登录后再预订', false);
    location.href = '/login/?next=' + encodeURIComponent('/booking/?room_id=' + roomId + '&check_in=' + ci + '&check_out=' + co);
    return;
  }
  const btn = document.getElementById('btnSubmitBooking');
  btn.disabled = true;
  try {
    const data = await api('/bookings/create/', {
      method: 'POST',
      body: JSON.stringify({
        room_id: Number(roomId),
        check_in_date: ci,
        check_out_date: co,
        contact_phone: (document.getElementById('bookingPhone').value || '').trim(),
        guests: Number(document.getElementById('bookingGuests').value || 1),
        remark: (document.getElementById('bookingRemark').value || '').trim(),
      }),
    });
    showToast('预订成功，订单号 ' + data.booking_no);
    setTimeout(() => { location.href = '/my-orders/'; }, 800);
  } catch (e) {
    showToast(e.message, false);
    btn.disabled = false;
  }
}

/* ---------- 我的订单 my_orders.html ---------- */
async function loadMyOrders() {
  const status = document.getElementById('orderStatusFilter').value;
  const tbody = document.getElementById('myOrdersTbody');
  tbody.innerHTML = '<tr><td colspan="7" class="text-center py-4"><div class="spinner-border text-gold"></div></td></tr>';
  try {
    const list = await api('/my/bookings/' + (status ? '?status=' + status : ''));
    if (!list.length) {
      tbody.innerHTML = '<tr><td colspan="7" class="text-center text-muted py-4">暂无订单，去 <a href="/rooms/">客房列表</a> 逛逛吧</td></tr>';
      return;
    }
    tbody.innerHTML = list.map(b => {
      let actions = '';
      if (b.status === 'pending') {
        actions = `
          <button class="btn btn-sm btn-primary" onclick="payBooking(${b.id})">去支付</button>
          <button class="btn btn-sm btn-outline-danger" onclick="cancelBooking(${b.id})">取消</button>`;
      } else if (b.status === 'paid' || b.status === 'checked_in') {
        actions = `<button class="btn btn-sm btn-outline-danger" onclick="cancelBooking(${b.id})" ${b.status === 'checked_in' ? 'disabled' : ''}>取消</button>`;
      } else {
        actions = '<span class="text-muted">—</span>';
      }
      return `
        <tr>
          <td><a href="#" onclick="showMyOrderDetail(${b.id});return false;" class="text-decoration-none">${escapeHtml(b.booking_no)}</a></td>
          <td>${escapeHtml(b.room_no)} · ${escapeHtml(b.room_type_name)}</td>
          <td>${b.check_in_date} → ${b.check_out_date}<br><small class="text-muted">${b.nights}晚</small></td>
          <td class="text-danger fw-bold">${money(b.total_amount)}</td>
          <td><span class="badge bg-${STATUS_BADGE[b.status] || 'secondary'}">${escapeHtml(b.status_display || BOOKING_STATUS[b.status] || b.status)}</span></td>
          <td><small class="text-muted">${fmtDate(b.created_at)}</small></td>
          <td class="text-nowrap">${actions}
            <button class="btn btn-sm btn-outline-secondary" onclick="showMyOrderDetail(${b.id})">详情</button>
          </td>
        </tr>`;
    }).join('');
  } catch (e) {
    tbody.innerHTML = '<tr><td colspan="7" class="text-center text-danger py-4">' + escapeHtml(e.message) + '</td></tr>';
  }
}

async function showMyOrderDetail(id) {
  try {
    const b = await api('/my/bookings/' + id + '/');
    const details = (b.details || []).map(d => `
      <tr>
        <td>${escapeHtml(d.room_no)} · ${escapeHtml(d.room_type_name)}</td>
        <td>${money(d.unit_price)}</td>
        <td>${d.nights} 晚</td>
        <td class="text-danger fw-bold">${money(d.subtotal)}</td>
      </tr>`).join('');
    const body = `
      <table class="table table-sm table-bordered mb-3">
        <tr><th class="bg-light" style="width:110px;">订单号</th><td>${escapeHtml(b.booking_no)}</td></tr>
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
    document.getElementById('orderModalBody').innerHTML = body;
    new bootstrap.Modal(document.getElementById('orderModal')).show();
  } catch (e) { showToast(e.message, false); }
}

async function payBooking(id) {
  if (!confirm('确认支付该订单？')) return;
  try {
    const d = await api('/payments/pay/', { method: 'POST', body: JSON.stringify({ booking_id: id, method: '模拟支付' }) });
    showToast(d.message || '支付成功');
    loadMyOrders();
  } catch (e) { showToast(e.message, false); }
}

async function cancelBooking(id) {
  if (!confirm('确认取消该订单？已支付的订单将自动退款。')) return;
  try {
    const d = await api('/my/bookings/' + id + '/cancel/', { method: 'POST' });
    showToast(d.message || '订单已取消');
    loadMyOrders();
  } catch (e) { showToast(e.message, false); }
}

/* ---------- 个人资料 profile.html ---------- */
async function loadProfile() {
  if (!isLoggedIn()) { location.href = '/login/'; return; }
  try {
    const u = await api('/my/profile/');
    document.getElementById('pfUsername').value = u.username || '';
    document.getElementById('pfRealName').value = u.real_name || '';
    document.getElementById('pfPhone').value = u.phone || '';
    if (document.getElementById('pfAdmin')) {
      document.getElementById('pfAdmin').textContent = u.is_admin ? '是（管理员）' : '否';
    }
  } catch (e) { showToast(e.message, false); }
}

async function saveProfile() {
  try {
    const data = await api('/my/profile/', {
      method: 'PUT',
      body: JSON.stringify({ real_name: document.getElementById('pfRealName').value, phone: document.getElementById('pfPhone').value }),
    });
    // 同步本地用户信息
    const stored = getStoredUser() || {};
    setStoredUser({ ...stored, real_name: data.real_name, phone: data.phone });
    showToast('资料已保存');
  } catch (e) { showToast(e.message, false); }
}

/* ---------- 页面初始化 ---------- */
document.addEventListener('DOMContentLoaded', () => {
  const page = document.body.dataset.page;
  if (page === 'index') { loadIndexData(); }
  if (page === 'rooms') { loadRoomTypes(); searchRooms(); }
  if (page === 'booking') { initBookingPage(); }
  if (page === 'my-orders') { loadMyOrders(); }
  if (page === 'profile') { loadProfile(); }
});
