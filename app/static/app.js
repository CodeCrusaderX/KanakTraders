"use strict";

const state = {
  categories: [],
  items: [],
  parties: [],
  workingDates: {
    sale: todayLocalISO(),
    pur: todayLocalISO(),
    rec: todayLocalISO(),
    pay: todayLocalISO(),
  },
};

function $(id) {
  return document.getElementById(id);
}

function showToast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.remove("show"), 2600);
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    if (Array.isArray(data.detail)) {
      detail = data.detail
        .map((err) => {
          const field = Array.isArray(err.loc) ? err.loc[err.loc.length - 1] : "";
          const label = String(field)
            .replace(/_/g, " ")
            .replace(/\b\w/g, (c) => c.toUpperCase());
          return label ? `${label}: ${err.msg}` : err.msg;
        })
        .join("; ");
    } else if (typeof data.detail === "string") {
      detail = data.detail;
    } else if (data.detail) {
      detail = JSON.stringify(data.detail);
    }
    throw new Error(detail);
  }
  return data;
}

function fmt2(val) {
  if (val === "" || val === null || val === undefined) return "";
  const n = Number(val);
  return Number.isFinite(n) ? n.toFixed(2) : "";
}

const _MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
function fmtDate(val) {
  if (!val) return "";
  const s = String(val).trim();
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/);
  if (!m) return s;
  const yy = m[1].slice(2);
  const mm = parseInt(m[2], 10);
  const dd = m[3];
  const mon = _MONTHS_SHORT[mm - 1] || m[2];
  return `${dd}-${mon}-${yy}`;
}

function numVal(id) {
  const v = $(id).value.trim();
  if (!v) return 0;
  const n = Number(v);
  return Number.isFinite(n) ? n : 0;
}

function bindNumericFormatting(root = document) {
  root.addEventListener(
    "blur",
    (e) => {
      if (e.target && e.target.classList && e.target.classList.contains("num-2dec")) {
        const raw = e.target.value.trim();
        if (raw !== "") {
          const n = Number(raw);
          if (Number.isFinite(n)) e.target.value = n.toFixed(2);
        }
      }
    },
    true
  );
}

// Navigation
const VIEW_FIRST_INPUT = {
  sale: "sale-party-input",
  purchase: "pur-party-input",
  item: "item-category-input",
  party: "party-name",
  category: "cat-name",
  receipt: "rec-party-input",
  payment: "pay-party-input",
};

function switchView(viewName) {
  document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
  document.querySelectorAll(".view-panel").forEach((p) => p.classList.remove("active"));
  const btn = document.querySelector(`.nav-btn[data-view="${viewName}"]`);
  if (btn) btn.classList.add("active");
  const panel = $(`view-${viewName}`);
  if (panel) panel.classList.add("active");

  if (viewName === "whatsapp-inbox") loadWhatsAppInbox();
  else if (viewName === "party-statement" || viewName === "item-statement") populateStatementDatalists();
  else if (viewName === "all-party-balance") loadAllPartyBalance();
  else if (viewName === "party-city") loadPartiesByCity();
  else if (viewName === "all-item-stock") loadAllItemStock();

  const firstId = VIEW_FIRST_INPUT[viewName];
  const firstEl = firstId
    ? $(firstId)
    : panel?.querySelector("input:not([type=hidden]):not([disabled]):not([readonly]), select:not([disabled]), textarea:not([disabled])");
  if (firstEl) setTimeout(() => firstEl.focus(), 0);
}

document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    switchView(btn.dataset.view);
  });
});

// Separate Search Modal
let _searchRows = [];
let _searchCols = [];
let _searchOnSelect = null;
let _searchActiveIdx = -1;

function openSearchModal(title, columns, fetchFn, onSelect) {
  $("search-modal-title").textContent = title;
  $("search-modal-input").value = "";
  _searchCols = columns;
  _searchOnSelect = onSelect;
  _searchActiveIdx = -1;
  $("search-modal-head").innerHTML = `<tr>${columns.map((c) => `<th>${c.label}</th>`).join("")}</tr>`;
  $("search-modal-body").innerHTML = `<tr><td colspan="${columns.length}">Loading...</td></tr>`;
  $("search-modal").classList.add("open");

  fetchFn("")
    .then((rows) => {
      _searchRows = rows;
      renderSearchRows("");
      $("search-modal-input").focus();
    })
    .catch((err) => showToast(err.message));
}

function setSearchActiveRow(idx) {
  const rows = Array.from($("search-modal-body").querySelectorAll("tr.clickable"));
  if (!rows.length) {
    _searchActiveIdx = -1;
    return;
  }
  _searchActiveIdx = Math.max(0, Math.min(idx, rows.length - 1));
  rows.forEach((tr, i) => tr.classList.toggle("search-row-active", i === _searchActiveIdx));
  rows[_searchActiveIdx].scrollIntoView({ block: "nearest" });
}

function renderSearchRows(filterText) {
  const q = filterText.trim().toLowerCase();
  const filtered = q
    ? _searchRows.filter((r) =>
        _searchCols.some((c) => String(c.get(r) ?? "").toLowerCase().includes(q))
      )
    : _searchRows;

  _searchActiveIdx = -1;
  const tbody = $("search-modal-body");
  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="${_searchCols.length}">No records found</td></tr>`;
    return;
  }
  tbody.innerHTML = "";
  filtered.forEach((row) => {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    tr.innerHTML = _searchCols.map((c) => `<td>${c.get(row) ?? ""}</td>`).join("");
    tr.addEventListener("click", () => {
      $("search-modal").classList.remove("open");
      if (_searchOnSelect) _searchOnSelect(row);
    });
    tbody.appendChild(tr);
  });
}

$("search-modal-input").addEventListener("input", (e) => renderSearchRows(e.target.value));
$("search-modal-close").addEventListener("click", () => $("search-modal").classList.remove("open"));
document.addEventListener("keydown", (e) => {
  if (!$("search-modal").classList.contains("open")) return;
  if (e.key === "ArrowDown") {
    e.preventDefault();
    setSearchActiveRow(_searchActiveIdx + 1);
  } else if (e.key === "ArrowUp") {
    e.preventDefault();
    setSearchActiveRow(_searchActiveIdx <= 0 ? 0 : _searchActiveIdx - 1);
  } else if (e.key === "Enter" && _searchActiveIdx >= 0) {
    const rows = $("search-modal-body").querySelectorAll("tr.clickable");
    if (rows[_searchActiveIdx]) {
      e.preventDefault();
      rows[_searchActiveIdx].click();
    }
  }
});

// Shared Master Data Loaders
async function loadCategories() {
  state.categories = await api("/api/categories");
  const tbody = $("category-list-body");
  if (!tbody) return;
  tbody.innerHTML = "";
  state.categories.forEach((cat, idx) => {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    tr.innerHTML = `<td>${idx + 1}</td><td>${cat.category_name}</td>`;
    tr.addEventListener("click", () => fillCategoryForm(cat));
    tbody.appendChild(tr);
  });
}

async function loadItems() {
  state.items = await api("/api/items");
  const tbody = $("item-list-body");
  tbody.innerHTML = "";
  state.items.forEach((item, idx) => {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    tr.innerHTML = `<td>${idx + 1}</td><td>${item.item_name}</td>`;
    tr.addEventListener("click", () => fillItemForm(item));
    tbody.appendChild(tr);
  });
  $("items-datalist").innerHTML = state.items.map((i) => `<option value="${i.item_name}">`).join("");
  const itemOpts = `<option value="">All Items</option>` + state.items.map((i) => `<option value="${i.id}">${i.item_name}</option>`).join("");
  if ($("sd-item")) $("sd-item").innerHTML = itemOpts;
  if ($("pd-item")) $("pd-item").innerHTML = itemOpts;
}

async function loadParties() {
  state.parties = await api("/api/parties");
  const tbody = $("party-list-body");
  tbody.innerHTML = "";
  state.parties.forEach((party, idx) => {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    tr.innerHTML = `<td>${idx + 1}</td><td>${party.party_name}</td>`;
    tr.addEventListener("click", () => fillPartyForm(party));
    tbody.appendChild(tr);
  });
  $("parties-datalist").innerHTML = state.parties.map((p) => `<option value="${p.party_name}">`).join("");

  const opts = `<option value="">All Parties</option>` + state.parties.map((p) => `<option value="${p.id}">${p.party_name}</option>`).join("");
  $("sr-party").innerHTML = opts;
  $("sd-party").innerHTML = opts;
  $("pr-party").innerHTML = opts;
  $("pd-party").innerHTML = opts;
}

// 0. CATEGORY FORM
function clearCategoryForm() {
  $("category-id").value = "";
  $("category-name").value = "";
  $("category-remark").value = "";
}

function fillCategoryForm(cat) {
  $("category-id").value = cat.id;
  $("category-name").value = cat.category_name || "";
  $("category-remark").value = cat.remark || "";
}

function getCategoryPayload() {
  return {
    category_name: $("category-name").value.trim(),
    remark: $("category-remark").value.trim(),
  };
}

$("category-save").addEventListener("click", async () => {
  try {
    await api("/api/categories", { method: "POST", body: JSON.stringify(getCategoryPayload()) });
    await loadCategories();
    clearCategoryForm();
    showToast("Category saved");
  } catch (e) { showToast(e.message); }
});

$("category-update").addEventListener("click", async () => {
  const id = $("category-id").value;
  if (!id) return showToast("Select a category first");
  try {
    const updated = await api(`/api/categories/${id}`, { method: "PUT", body: JSON.stringify(getCategoryPayload()) });
    await loadCategories();
    fillCategoryForm(updated);
    showToast("Category updated");
  } catch (e) { showToast(e.message); }
});

$("category-delete").addEventListener("click", async () => {
  const id = $("category-id").value;
  if (!id) return showToast("Select a category first");
  if (!confirm("Are you sure you want to delete this category?")) return;
  try {
    await api(`/api/categories/${id}`, { method: "DELETE" });
    await loadCategories();
    clearCategoryForm();
    showToast("Category deleted");
  } catch (e) { showToast(e.message); }
});

$("category-clear").addEventListener("click", clearCategoryForm);
$("category-new").addEventListener("click", () => {
  clearCategoryForm();
  $("category-name").focus();
});
$("category-search").addEventListener("click", () => {
  openSearchModal(
    "Search Category",
    ["SNo.", "Category Name"],
    async (q) => api(`/api/categories${q ? `?q=${encodeURIComponent(q)}` : ""}`),
    (cat, idx) => `<td>${idx + 1}</td><td>${cat.category_name}</td>`,
    fillCategoryForm
  );
});

// 1. ITEM FORM
attachSearchableDropdown(
  $("item-category-input"),
  () => state.categories.map((c) => ({ label: c.category_name, data: c })),
  (found) => {
    $("item-category-id").value = found.id;
  }
);
$("item-category-input").addEventListener("change", () => {
  const txt = $("item-category-input").value.trim().toLowerCase();
  if (!txt) {
    $("item-category-id").value = "";
    return;
  }
  const found = state.categories.find((c) => c.category_name.toLowerCase() === txt);
  $("item-category-id").value = found ? found.id : "";
});

function clearItemForm() {
  $("item-id").value = "";
  $("item-category-input").value = "";
  $("item-category-id").value = "";
  $("item-name").value = "";
  $("item-sale-rate").value = "";
  $("item-opening-stock").value = "";
  $("item-remark").value = "";
}

function fillItemForm(item) {
  $("item-id").value = item.id;
  $("item-category-id").value = item.category_id || "";
  $("item-category-input").value = item.category_name || "";
  $("item-name").value = item.item_name || "";
  $("item-sale-rate").value = fmt2(item.sale_rate);
  $("item-opening-stock").value = fmt2(item.opening_stock);
  $("item-remark").value = item.remark || "";
}

function getItemPayload() {
  const catIdVal = $("item-category-id").value;
  return {
    category_id: catIdVal ? Number(catIdVal) : null,
    item_name: $("item-name").value.trim(),
    sale_rate: numVal("item-sale-rate"),
    opening_stock: numVal("item-opening-stock"),
    remark: $("item-remark").value.trim(),
  };
}

$("item-save").addEventListener("click", async () => {
  const payload = getItemPayload();
  const dup = (state.items || []).find(
    (it) =>
      String(it.item_name || "").trim().toLowerCase() === payload.item_name.toLowerCase() &&
      Number(it.sale_rate) === Number(payload.sale_rate) &&
      Number(it.opening_stock) === Number(payload.opening_stock) &&
      String(it.remark || "").trim() === payload.remark
  );
  if (dup && !confirm("Item with complete same details already exists. Do you still want to add this item?")) {
    return;
  }
  try {
    await api("/api/items", { method: "POST", body: JSON.stringify(payload) });
    await loadCategories();
loadItems();
    clearItemForm();
    showToast("Item saved");
  } catch (e) { showToast(e.message); }
});

$("item-update").addEventListener("click", async () => {
  const id = $("item-id").value;
  if (!id) return showToast("Select an item first");
  try {
    const updated = await api(`/api/items/${id}`, { method: "PUT", body: JSON.stringify(getItemPayload()) });
    await loadCategories();
loadItems();
    fillItemForm(updated);
    showToast("Item updated");
  } catch (e) { showToast(e.message); }
});

$("item-delete").addEventListener("click", async () => {
  const id = $("item-id").value;
  if (!id) return showToast("Select an item first");
  if (!confirm("Are you sure you want to delete this item?")) return;
  try {
    await api(`/api/items/${id}`, { method: "DELETE" });
    await loadCategories();
loadItems();
    clearItemForm();
    showToast("Item deleted");
  } catch (e) { showToast(e.message); }
});

$("item-clear").addEventListener("click", clearItemForm);
$("item-new").addEventListener("click", () => { clearItemForm(); $("item-name").focus(); });
$("item-search").addEventListener("click", () => {
  openSearchModal(
    "Search Items",
    [
      { label: "Item Name", get: (r) => r.item_name },
      { label: "Sale Rate", get: (r) => fmt2(r.sale_rate) },
      { label: "Opening Stock", get: (r) => fmt2(r.opening_stock) },
      { label: "Remark", get: (r) => r.remark || "" },
    ],
    (q) => api(`/api/items?q=${encodeURIComponent(q)}`),
    fillItemForm
  );
});

// 2. PARTY FORM
function clearPartyForm() {
  $("party-id").value = "";
  $("party-name").value = "";
  $("party-address").value = "";
  $("party-address2").value = "";
  $("party-city").value = "";
  $("party-state").value = "";
  $("party-mobile").value = "";
  $("party-opening-debit").value = "";
  $("party-opening-credit").value = "";
  $("party-remark").value = "";
}

function fillPartyForm(p) {
  $("party-id").value = p.id;
  $("party-name").value = p.party_name || "";
  $("party-address").value = p.address || "";
  $("party-address2").value = p.address2 || "";
  $("party-city").value = p.city || "";
  $("party-state").value = p.state || "";
  $("party-mobile").value = p.mobile || "";
  $("party-opening-debit").value = fmt2(p.opening_debit);
  $("party-opening-credit").value = fmt2(p.opening_credit);
  $("party-remark").value = p.remark || "";
}

function getPartyPayload() {
  return {
    party_name: $("party-name").value.trim(),
    address: $("party-address").value.trim(),
    address2: $("party-address2").value.trim(),
    city: $("party-city").value.trim(),
    state: $("party-state").value.trim(),
    mobile: $("party-mobile").value.trim(),
    opening_debit: numVal("party-opening-debit"),
    opening_credit: numVal("party-opening-credit"),
    remark: $("party-remark").value.trim(),
  };
}

$("party-save").addEventListener("click", async () => {
  try {
    await api("/api/parties", { method: "POST", body: JSON.stringify(getPartyPayload()) });
    await loadParties();
    clearPartyForm();
    showToast("Party saved");
  } catch (e) { showToast(e.message); }
});

$("party-update").addEventListener("click", async () => {
  const id = $("party-id").value;
  if (!id) return showToast("Select a party first");
  try {
    const updated = await api(`/api/parties/${id}`, { method: "PUT", body: JSON.stringify(getPartyPayload()) });
    await loadParties();
    fillPartyForm(updated);
    showToast("Party updated");
  } catch (e) { showToast(e.message); }
});

$("party-delete").addEventListener("click", async () => {
  const id = $("party-id").value;
  if (!id) return showToast("Select a party first");
  if (!confirm("Are you sure you want to delete this party?")) return;
  try {
    await api(`/api/parties/${id}`, { method: "DELETE" });
    await loadParties();
    clearPartyForm();
    showToast("Party deleted");
  } catch (e) { showToast(e.message); }
});

$("party-clear").addEventListener("click", clearPartyForm);
$("party-new").addEventListener("click", () => { clearPartyForm(); $("party-name").focus(); });
$("party-search").addEventListener("click", () => {
  openSearchModal(
    "Search Parties",
    [
      { label: "Name", get: (r) => r.party_name },
      { label: "City", get: (r) => r.city || "" },
      { label: "Mobile", get: (r) => r.mobile || "" },
      { label: "Opening Bal", get: (r) => fmt2(r.opening_balance) },
    ],
    (q) => api(`/api/parties?q=${encodeURIComponent(q)}`),
    fillPartyForm
  );
});

// Custom Searchable Dropdown (for 1000+ Items & 100+ Parties)
const _acState = {
  el: null,
  activeInput: null,
  matches: [],
  activeIndex: -1,
  onSelect: null,
};

function _getAcDropdown() {
  if (!_acState.el) {
    const div = document.createElement("div");
    div.id = "autocomplete-dropdown";
    div.className = "autocomplete-dropdown";
    document.body.appendChild(div);
    _acState.el = div;
  }
  return _acState.el;
}

function _closeAcDropdown() {
  const dd = _acState.el;
  if (dd) dd.classList.remove("open");
  _acState.activeInput = null;
  _acState.matches = [];
  _acState.activeIndex = -1;
  _acState.onSelect = null;
}

function attachSearchableDropdown(inputEl, getOptionsFn, onSelectFn) {
  if (!inputEl || inputEl.dataset.acBound) return;
  inputEl.dataset.acBound = "1";
  inputEl.removeAttribute("list");

  function render() {
    const dd = _getAcDropdown();
    const q = inputEl.value.trim().toLowerCase();
    const all = getOptionsFn();
    const filtered = (q ? all.filter((o) => o.label.toLowerCase().includes(q)) : all).slice(0, 50);
    _acState.activeInput = inputEl;
    _acState.matches = filtered;
    _acState.activeIndex = -1;
    _acState.onSelect = onSelectFn;

    if (!filtered.length) {
      dd.classList.remove("open");
      return;
    }

    dd.innerHTML = "";
    filtered.forEach((opt, idx) => {
      const item = document.createElement("div");
      item.className = "autocomplete-item";
      item.textContent = opt.label;
      item.addEventListener("mousedown", (e) => {
        e.preventDefault();
        selectOption(opt);
      });
      dd.appendChild(item);
    });

    const rect = inputEl.getBoundingClientRect();
    dd.style.top = `${rect.bottom + 2}px`;
    dd.style.left = `${rect.left}px`;
    dd.style.minWidth = `${Math.max(rect.width, 220)}px`;
    dd.classList.add("open");
  }

  function selectOption(opt) {
    inputEl.value = opt.label;
    if (onSelectFn) onSelectFn(opt.data);
    _closeAcDropdown();
    inputEl.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function setActive(idx) {
    const dd = _getAcDropdown();
    const items = dd.querySelectorAll(".autocomplete-item");
    if (!items.length) return;
    _acState.activeIndex = Math.max(0, Math.min(idx, items.length - 1));
    items.forEach((el, i) => el.classList.toggle("active", i === _acState.activeIndex));
    items[_acState.activeIndex]?.scrollIntoView({ block: "nearest" });
  }

  inputEl.addEventListener("focus", render);
  inputEl.addEventListener("input", render);
  inputEl.addEventListener("blur", () => {
    setTimeout(() => {
      if (_acState.activeInput === inputEl) _closeAcDropdown();
    }, 100);
  });
  inputEl.addEventListener("keydown", (e) => {
    const dd = _acState.el;
    const isOpen = dd && dd.classList.contains("open") && _acState.activeInput === inputEl;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      if (!isOpen) render();
      setActive(_acState.activeIndex + 1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      if (isOpen) setActive(_acState.activeIndex - 1);
    } else if (e.key === "Enter" && isOpen && _acState.activeIndex >= 0 && _acState.matches[_acState.activeIndex]) {
      e.preventDefault();
      e.stopPropagation();
      selectOption(_acState.matches[_acState.activeIndex]);
      if (inputEl.classList.contains("row-item")) {
        inputEl.closest("tr")?.querySelector(".row-qty")?.focus();
      } else if (inputEl.id === "sale-party-input") {
        ($("sale-items-body")?.querySelector(".row-item") || $("sale-add-item"))?.focus();
      } else if (inputEl.id === "pur-party-input") {
        ($("pur-items-body")?.querySelector(".row-item") || $("pur-add-item"))?.focus();
      } else {
        const scope = inputEl.closest(".view-panel") || document;
        const focusables = Array.from(
          scope.querySelectorAll("input:not([type=hidden]):not([disabled]):not([readonly]), select:not([disabled]), textarea:not([disabled]), button:not([disabled])")
        ).filter((el) => el.offsetParent !== null);
        const idx = focusables.indexOf(inputEl);
        if (idx >= 0 && idx + 1 < focusables.length) focusables[idx + 1].focus();
      }
    } else if (e.key === "Escape" && isOpen) {
      e.preventDefault();
      _closeAcDropdown();
    }
  });
}

// Shared Line Item Helper for Sale & Purchase
function addTxRow(tbodyId, recalcFn, rowData = null) {
  const tbody = $(tbodyId);
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td class="sno-cell"></td>
    <td>
      <input type="text" class="row-item" list="items-datalist" autocomplete="off" />
      <input type="hidden" class="row-item-id" />
    </td>
    <td><input type="text" class="row-qty num-2dec" /></td>
    <td><input type="text" class="row-rate num-2dec" /></td>
    <td><input type="text" class="row-amount num-2dec" readonly /></td>
    <td><button type="button" class="btn-small row-del">X</button></td>
  `;
  const itemInput = tr.querySelector(".row-item");
  const itemIdInput = tr.querySelector(".row-item-id");
  attachSearchableDropdown(
    itemInput,
    () => state.items.map((i) => ({ label: i.item_name, data: i })),
    (it) => {
      itemIdInput.value = it.id;
    }
  );
  const qtyInput = tr.querySelector(".row-qty");
  const rateInput = tr.querySelector(".row-rate");
  const amtInput = tr.querySelector(".row-amount");

  if (rowData) {
    itemInput.value = rowData.item_name || "";
    itemIdInput.value = rowData.item_id || "";
    qtyInput.value = fmt2(rowData.qty);
    rateInput.value = fmt2(rowData.rate);
    amtInput.value = fmt2(rowData.amount);
  }

  itemInput.addEventListener("change", () => {
    const found = state.items.find((i) => i.item_name.toLowerCase() === itemInput.value.trim().toLowerCase());
    if (found) {
      itemIdInput.value = found.id;
      if (!rateInput.value) rateInput.value = fmt2(found.sale_rate);
      recalcFn();
    }
  });
  qtyInput.addEventListener("input", recalcFn);
  rateInput.addEventListener("input", recalcFn);
  tr.querySelector(".row-del").addEventListener("click", () => {
    tr.remove();
    renumberRows(tbodyId);
    recalcFn();
  });

  tbody.appendChild(tr);
  renumberRows(tbodyId);
  return tr;
}

function renumberRows(tbodyId) {
  $(tbodyId).querySelectorAll("tr").forEach((tr, idx) => {
    tr.querySelector(".sno-cell").textContent = idx + 1;
  });
}

function recalcTx(tbodyId, subId, adjId, netId) {
  let sub = 0;
  $(tbodyId).querySelectorAll("tr").forEach((tr) => {
    const q = Number(tr.querySelector(".row-qty").value) || 0;
    const r = Number(tr.querySelector(".row-rate").value) || 0;
    const amt = q * r;
    tr.querySelector(".row-amount").value = (q || r) ? amt.toFixed(2) : "";
    sub += amt;
  });
  const adj = Number($(adjId).value) || 0;
  $(subId).value = sub ? sub.toFixed(2) : "";
  $(netId).value = (sub || adj) ? (sub + adj).toFixed(2) : "";
}

function collectTxItems(tbodyId) {
  const items = [];
  $(tbodyId).querySelectorAll("tr").forEach((tr, idx) => {
    const name = tr.querySelector(".row-item").value.trim();
    const id = Number(tr.querySelector(".row-item-id").value);
    const qty = Number(tr.querySelector(".row-qty").value) || 0;
    const rate = Number(tr.querySelector(".row-rate").value) || 0;
    if (name && id && qty > 0) {
      items.push({ s_no: idx + 1, item_id: id, item_name: name, qty, rate });
    }
  });
  return items;
}

function bindPartyLookup(inputId, idField, addrId, cityId, stateId, mobId, onSelect) {
  const inputEl = $(inputId);
  const applyParty = (found) => {
    $(idField).value = found.id;
    if (addrId) $(addrId).value = [found.address, found.address2].filter(Boolean).join(", ");
    if (cityId) $(cityId).value = found.city || "";
    if (stateId) $(stateId).value = found.state || "";
    if (mobId) $(mobId).value = found.mobile || "";
    if (onSelect) onSelect(found);
  };
  attachSearchableDropdown(
    inputEl,
    () => state.parties.map((p) => ({ label: p.party_name, data: p })),
    applyParty
  );
  inputEl.addEventListener("change", () => {
    const found = state.parties.find((p) => p.party_name.toLowerCase() === $(inputId).value.trim().toLowerCase());
    if (found) applyParty(found);
  });
}

// 3. SALE FORM
async function fetchSaleOldBalance(partyId) {
  if (!partyId) {
    $("sale-old-balance").value = "";
    recalcSaleTotals();
    return;
  }
  try {
    const res = await api(`/api/parties/${partyId}/balance`);
    $("sale-old-balance").value = fmt2(res.balance);
  } catch (_) {
    $("sale-old-balance").value = "";
  }
  recalcSaleTotals();
}

function recalcSaleTotals() {
  recalcTx("sale-items-body", "sale-sub-total", "sale-adj", "sale-net-total");
  const oldVal = $("sale-old-balance").value;
  const netVal = $("sale-net-total").value;
  if (oldVal !== "" || netVal !== "") {
    const oldBal = Number(oldVal) || 0;
    const net = Number(netVal) || 0;
    $("sale-grand-total").value = fmt2(oldBal + net);
  } else {
    $("sale-grand-total").value = "";
  }
}

bindPartyLookup("sale-party-input", "sale-party-id", "sale-party-address", "sale-party-city", "sale-party-state", "sale-party-mobile", (found) => {
  fetchSaleOldBalance(found.id);
});
$("sale-adj").addEventListener("input", recalcSaleTotals);
$("sale-add-item").addEventListener("click", () => {
  const tr = addTxRow("sale-items-body", recalcSaleTotals);
  tr.querySelector(".row-item")?.focus();
});

function clearSaleForm() {
  $("sale-id").value = "";
  $("sale-party-input").value = "";
  $("sale-party-id").value = "";
  $("sale-party-address").value = "";
  $("sale-party-city").value = "";
  $("sale-party-state").value = "";
  $("sale-party-mobile").value = "";
  $("sale-bill-no").value = "";
  $("sale-bill-date").value = state.workingDates.sale || todayLocalISO();
  $("sale-items-body").innerHTML = "";
  addTxRow("sale-items-body", recalcSaleTotals);
  $("sale-sub-total").value = "";
  $("sale-adj").value = "";
  $("sale-remark").value = "";
  $("sale-net-total").value = "";
  $("sale-old-balance").value = "";
  $("sale-grand-total").value = "";
  $("sale-party-input")?.focus();
}

async function newSaleForm() {
  clearSaleForm();
  try {
    const res = await api("/api/sales/next-bill-no");
    $("sale-bill-no").value = res.next_bill_no;
  } catch (_) {}
}

function fillSaleForm(s) {
  $("sale-id").value = s.id;
  $("sale-party-id").value = s.party_id;
  $("sale-party-input").value = s.party_name || "";
  $("sale-party-address").value = s.party_address || "";
  $("sale-party-city").value = s.party_city || "";
  $("sale-party-state").value = s.party_state || "";
  $("sale-party-mobile").value = s.party_mobile || "";
  $("sale-bill-no").value = s.bill_no || "";
  $("sale-bill-date").value = s.bill_date || "";
  $("sale-items-body").innerHTML = "";
  (s.items || []).forEach((it) => addTxRow("sale-items-body", recalcSaleTotals, it));
  $("sale-sub-total").value = fmt2(s.sub_total);
  $("sale-adj").value = fmt2(s.adj_amount);
  $("sale-remark").value = s.remark || "";
  $("sale-net-total").value = fmt2(s.net_total);
  fetchSaleOldBalance(s.party_id);
}

function validateTxPartyAndItems(partyInputId, partyIdInputId, tbodyId) {
  const partyName = $(partyInputId).value.trim();
  const partyId = Number($(partyIdInputId).value);
  const matchedParty = state.parties.find(
    (p) => p.id === partyId && p.party_name.trim().toLowerCase() === partyName.toLowerCase()
  );
  if (!matchedParty) {
    throw new Error(`No party found like '${partyName}'`);
  }
  const rows = $(tbodyId).querySelectorAll("tr");
  for (const tr of rows) {
    const itemName = tr.querySelector(".tx-item-input")?.value.trim() || "";
    const itemId = Number(tr.querySelector(".tx-item-id")?.value || 0);
    const qty = tr.querySelector(".tx-qty")?.value.trim() || "";
    const rate = tr.querySelector(".tx-rate")?.value.trim() || "";
    if (!itemName && !qty && !rate) continue;
    const matchedItem = state.items.find(
      (it) => it.id === itemId && it.item_name.trim().toLowerCase() === itemName.toLowerCase()
    );
    if (!matchedItem) {
      throw new Error(`No item found like '${itemName}'`);
    }
  }
}

function getSalePayload() {
  validateTxPartyAndItems("sale-party-input", "sale-party-id", "sale-items-body");
  return {
    bill_no: $("sale-bill-no").value.trim(),
    bill_date: $("sale-bill-date").value,
    party_id: Number($("sale-party-id").value),
    party_name: $("sale-party-input").value.trim(),
    party_address: $("sale-party-address").value.trim(),
    party_city: $("sale-party-city").value.trim(),
    party_state: $("sale-party-state").value.trim(),
    party_mobile: $("sale-party-mobile").value.trim(),
    adj_amount: numVal("sale-adj"),
    remark: $("sale-remark").value.trim(),
    items: collectTxItems("sale-items-body"),
  };
}

async function sendSaleWhatsApp(saleId) {
  showToast("Sending Rate Bill to WhatsApp...");
  try {
    const res = await api(`/api/sales/${saleId}/send-whatsapp`, { method: "POST" });
    showToast(`Rate Bill sent on WhatsApp to ${res.to}`);
  } catch (e) {
    showToast(e.message || "Failed to send WhatsApp");
  }
}

$("sale-save").addEventListener("click", async () => {
  try {
    const saved = await api("/api/sales", { method: "POST", body: JSON.stringify(getSalePayload()) });
    state.lastSavedSaleId = saved.id;
    fillSaleForm(saved);
    showToast(saved.whatsapp ? `Sale saved. WhatsApp: ${saved.whatsapp.status}` : "Sale saved");
    openPrintChecklistModal({
      title: "Do you want to print D.Challan or Rate Bill?",
      options: [
        { id: "print-opt-dchallan", label: "D.Challan", url: `/api/sales/${saved.id}/pdf/d_challan`, checked: true },
        { id: "print-opt-ratebill", label: "Rate Bill", url: `/api/sales/${saved.id}/pdf/rate_bill`, checked: true },
        { id: "print-opt-whatsapp", label: "Resend Rate Bill on WhatsApp (already sent automatically)", checked: false },
      ],
      onOk: async () => {
        if ($("print-opt-whatsapp")?.checked) {
          await sendSaleWhatsApp(saved.id);
        }
      },
      onDone: async () => {
        await newSaleForm();
        $("sale-party-input")?.focus();
      },
    });
  } catch (e) { showToast(e.message); }
});
$("sale-update").addEventListener("click", async () => {
  const id = $("sale-id").value;
  if (!id) return showToast("Select a sale bill first");
  try {
    await api(`/api/sales/${id}`, { method: "PUT", body: JSON.stringify(getSalePayload()) });
    await newSaleForm();
    $("sale-party-input")?.focus();
    showToast("Sale updated");
  } catch (e) { showToast(e.message); }
});
$("sale-delete").addEventListener("click", async () => {
  const id = $("sale-id").value;
  if (!id) return showToast("Select a sale bill first");
  if (!confirm("Are you sure you want to delete this sale bill?")) return;
  try {
    await api(`/api/sales/${id}`, { method: "DELETE" });
    clearSaleForm();
    showToast("Sale deleted");
  } catch (e) { showToast(e.message); }
});
$("sale-dchallan").addEventListener("click", () => {
  const id = $("sale-id").value || state.lastSavedSaleId;
  if (!id) return showToast("Save or select a sale bill first");
  printPdfsDirect([`/api/sales/${id}/pdf/d_challan`]);
});
$("sale-ratebill").addEventListener("click", () => {
  const id = $("sale-id").value || state.lastSavedSaleId;
  if (!id) return showToast("Save or select a sale bill first");
  printPdfsDirect([`/api/sales/${id}/pdf/rate_bill`]);
});
$("sale-whatsapp")?.addEventListener("click", () => {
  const id = $("sale-id").value || state.lastSavedSaleId;
  if (!id) return showToast("Save or select a sale bill first");
  sendSaleWhatsApp(id);
});
$("sale-clear").addEventListener("click", clearSaleForm);
$("sale-new").addEventListener("click", newSaleForm);
$("sale-search").addEventListener("click", () => {
  openSearchModal(
    "Search Sales",
    [
      { label: "Bill No.", get: (r) => r.bill_no },
      { label: "Date", get: (r) => r.bill_date },
      { label: "Party", get: (r) => r.party_name },
      { label: "Net Total", get: (r) => fmt2(r.net_total) },
    ],
    (q) => api(`/api/sales?q=${encodeURIComponent(q)}`),
    async (r) => {
      const full = await api(`/api/sales/${r.id}`);
      fillSaleForm(full);
    }
  );
});

// 4. SALE REPORT
function getReportMode(modeName) {
  const checked = document.querySelector(`input[name="${modeName}"]:checked`);
  return checked ? checked.value : "datewise";
}

function syncReportModeInputs(modeName, fromId, toId, partyId) {
  const mode = getReportMode(modeName);
  const useDates = mode === "datewise" || mode === "datewisepartywise";
  const useParty = mode === "partywise" || mode === "datewisepartywise";
  $(fromId).disabled = !useDates;
  $(toId).disabled = !useDates;
  $(partyId).disabled = !useParty;
}

function bindReportMode(modeName, fromId, toId, partyId) {
  document.querySelectorAll(`input[name="${modeName}"]`).forEach((radio) => {
    radio.addEventListener("change", () => syncReportModeInputs(modeName, fromId, toId, partyId));
  });
  syncReportModeInputs(modeName, fromId, toId, partyId);
}

function buildReportQuery(modeName, fromId, toId, partyId) {
  const mode = getReportMode(modeName);
  const params = new URLSearchParams();
  params.set("report_mode", mode);
  if ((mode === "datewise" || mode === "datewisepartywise") && $(fromId).value) {
    params.set("date_from", $(fromId).value);
  }
  if ((mode === "datewise" || mode === "datewisepartywise") && $(toId).value) {
    params.set("date_to", $(toId).value);
  }
  if ((mode === "partywise" || mode === "datewisepartywise") && $(partyId).value) {
    params.set("party_id", $(partyId).value);
  }
  return params.toString();
}

bindReportMode("sr-mode", "sr-date-from", "sr-date-to", "sr-party");

$("sr-view").addEventListener("click", async () => {
  try {
    const qs = buildReportQuery("sr-mode", "sr-date-from", "sr-date-to", "sr-party");
    const rows = await api(`/api/sales${qs ? "?" + qs : ""}`);
    const tbody = $("sr-body");
    tbody.innerHTML = rows
      .map((r, i) => `<tr><td>${i + 1}</td><td>${fmtDate(r.bill_date)}</td><td><span class="bill-link" data-bill-no="${r.bill_no}">${r.bill_no}</span></td><td>${r.party_name}</td><td>${fmt2(r.net_total)}</td></tr>`)
      .join("");
  } catch (e) { showToast(e.message); }
});
$("sr-print").addEventListener("click", () => {
  const qs = buildReportQuery("sr-mode", "sr-date-from", "sr-date-to", "sr-party");
  window.open(`/api/sales/report/pdf${qs ? "?" + qs : ""}`, "_blank");
});
$("sr-clear").addEventListener("click", () => {
  const def = document.querySelector('input[name="sr-mode"][value="datewise"]');
  if (def) def.checked = true;
  $("sr-date-from").value = "";
  $("sr-date-to").value = "";
  $("sr-party").value = "";
  $("sr-body").innerHTML = "";
  syncReportModeInputs("sr-mode", "sr-date-from", "sr-date-to", "sr-party");
});

// 5. PURCHASE FORM
bindPartyLookup("pur-party-input", "pur-party-id", "pur-party-address", "pur-party-city", "pur-party-state", "pur-party-mobile");
$("pur-adj").addEventListener("input", () => recalcTx("pur-items-body", "pur-sub-total", "pur-adj", "pur-net-total"));
$("pur-add-item").addEventListener("click", () => {
  const tr = addTxRow("pur-items-body", () => recalcTx("pur-items-body", "pur-sub-total", "pur-adj", "pur-net-total"));
  tr.querySelector(".row-item")?.focus();
});

function clearPurchaseForm() {
  $("pur-id").value = "";
  $("pur-party-input").value = "";
  $("pur-party-id").value = "";
  $("pur-party-address").value = "";
  $("pur-party-city").value = "";
  $("pur-party-state").value = "";
  $("pur-party-mobile").value = "";
  $("pur-bill-no").value = "";
  $("pur-bill-date").value = state.workingDates.pur || todayLocalISO();
  $("pur-items-body").innerHTML = "";
  addTxRow("pur-items-body", () => recalcTx("pur-items-body", "pur-sub-total", "pur-adj", "pur-net-total"));
  $("pur-sub-total").value = "";
  $("pur-adj").value = "";
  $("pur-remark").value = "";
  $("pur-net-total").value = "";
  $("pur-party-input")?.focus();
}

async function newPurchaseForm() {
  clearPurchaseForm();
  try {
    const res = await api("/api/purchases/next-bill-no");
    $("pur-bill-no").value = res.next_bill_no;
  } catch (_) {}
}

function fillPurchaseForm(p) {
  $("pur-id").value = p.id;
  $("pur-party-id").value = p.party_id;
  $("pur-party-input").value = p.party_name || "";
  $("pur-party-address").value = p.party_address || "";
  $("pur-party-city").value = p.party_city || "";
  $("pur-party-state").value = p.party_state || "";
  $("pur-party-mobile").value = p.party_mobile || "";
  $("pur-bill-no").value = p.bill_no || "";
  $("pur-bill-date").value = p.bill_date || "";
  $("pur-items-body").innerHTML = "";
  (p.items || []).forEach((it) => addTxRow("pur-items-body", () => recalcTx("pur-items-body", "pur-sub-total", "pur-adj", "pur-net-total"), it));
  $("pur-sub-total").value = fmt2(p.sub_total);
  $("pur-adj").value = fmt2(p.adj_amount);
  $("pur-remark").value = p.remark || "";
  $("pur-net-total").value = fmt2(p.net_total);
}

function getPurchasePayload() {
  validateTxPartyAndItems("pur-party-input", "pur-party-id", "pur-items-body");
  return {
    bill_no: $("pur-bill-no").value.trim(),
    bill_date: $("pur-bill-date").value,
    party_id: Number($("pur-party-id").value),
    party_name: $("pur-party-input").value.trim(),
    party_address: $("pur-party-address").value.trim(),
    party_city: $("pur-party-city").value.trim(),
    party_state: $("pur-party-state").value.trim(),
    party_mobile: $("pur-party-mobile").value.trim(),
    adj_amount: numVal("pur-adj"),
    remark: $("pur-remark").value.trim(),
    items: collectTxItems("pur-items-body"),
  };
}

$("pur-save").addEventListener("click", async () => {
  try {
    await api("/api/purchases", { method: "POST", body: JSON.stringify(getPurchasePayload()) });
    await newPurchaseForm();
    $("pur-party-input")?.focus();
    showToast("Purchase saved");
  } catch (e) { showToast(e.message); }
});
$("pur-update").addEventListener("click", async () => {
  const id = $("pur-id").value;
  if (!id) return showToast("Select a purchase bill first");
  try {
    await api(`/api/purchases/${id}`, { method: "PUT", body: JSON.stringify(getPurchasePayload()) });
    await newPurchaseForm();
    $("pur-party-input")?.focus();
    showToast("Purchase updated");
  } catch (e) { showToast(e.message); }
});
$("pur-delete").addEventListener("click", async () => {
  const id = $("pur-id").value;
  if (!id) return showToast("Select a purchase bill first");
  if (!confirm("Are you sure you want to delete this purchase bill?")) return;
  try {
    await api(`/api/purchases/${id}`, { method: "DELETE" });
    clearPurchaseForm();
    showToast("Purchase deleted");
  } catch (e) { showToast(e.message); }
});
$("pur-print").addEventListener("click", () => {
  const id = $("pur-id").value;
  if (!id) return showToast("Save or select a purchase bill first");
  window.open(`/api/purchases/${id}/pdf`, "_blank");
});
$("pur-clear").addEventListener("click", clearPurchaseForm);
$("pur-new").addEventListener("click", newPurchaseForm);
$("pur-search").addEventListener("click", () => {
  openSearchModal(
    "Search Purchases",
    [
      { label: "Bill No.", get: (r) => r.bill_no },
      { label: "Date", get: (r) => r.bill_date },
      { label: "Party", get: (r) => r.party_name },
      { label: "Net Total", get: (r) => fmt2(r.net_total) },
    ],
    (q) => api(`/api/purchases?q=${encodeURIComponent(q)}`),
    async (r) => {
      const full = await api(`/api/purchases/${r.id}`);
      fillPurchaseForm(full);
    }
  );
});

// 6. PURCHASE REPORT
bindReportMode("pr-mode", "pr-date-from", "pr-date-to", "pr-party");

$("pr-view").addEventListener("click", async () => {
  try {
    const qs = buildReportQuery("pr-mode", "pr-date-from", "pr-date-to", "pr-party");
    const rows = await api(`/api/purchases${qs ? "?" + qs : ""}`);
    $("pr-body").innerHTML = rows
      .map((r, i) => `<tr><td>${i + 1}</td><td>${fmtDate(r.bill_date)}</td><td><span class="bill-link" data-bill-no="${r.bill_no}">${r.bill_no}</span></td><td>${r.party_name}</td><td>${fmt2(r.net_total)}</td></tr>`)
      .join("");
  } catch (e) { showToast(e.message); }
});
$("pr-print").addEventListener("click", () => {
  const qs = buildReportQuery("pr-mode", "pr-date-from", "pr-date-to", "pr-party");
  window.open(`/api/purchases/report/pdf${qs ? "?" + qs : ""}`, "_blank");
});
$("pr-clear").addEventListener("click", () => {
  const def = document.querySelector('input[name="pr-mode"][value="datewise"]');
  if (def) def.checked = true;
  $("pr-date-from").value = "";
  $("pr-date-to").value = "";
  $("pr-party").value = "";
  $("pr-body").innerHTML = "";
  syncReportModeInputs("pr-mode", "pr-date-from", "pr-date-to", "pr-party");
});

function bindTxDetailReport(prefix, endpoint, viewName, sourceBodyId) {
  const getMode = () => document.querySelector(`input[name="${prefix}-mode"]:checked`)?.value || "date_party_item";

  const syncModeInputs = () => {
    const mode = getMode();
    const partyEl = $(`${prefix}-party`);
    const itemEl = $(`${prefix}-item`);
    if (mode === "complete") {
      partyEl.disabled = true;
      itemEl.disabled = true;
    } else if (mode === "date_party") {
      partyEl.disabled = false;
      itemEl.disabled = true;
    } else if (mode === "date_item") {
      partyEl.disabled = true;
      itemEl.disabled = false;
    } else {
      partyEl.disabled = false;
      itemEl.disabled = false;
    }
  };

  document.querySelectorAll(`input[name="${prefix}-mode"]`).forEach((radio) => {
    radio.addEventListener("change", syncModeInputs);
  });
  syncModeInputs();

  const buildQs = () => {
    const params = new URLSearchParams();
    const mode = getMode();
    params.set("mode", mode);
    const billNo = $(`${prefix}-bill-no`).value.trim();
    const dateFrom = $(`${prefix}-date-from`).value;
    const dateTo = $(`${prefix}-date-to`).value;
    const partyEl = $(`${prefix}-party`);
    const itemEl = $(`${prefix}-item`);
    if (billNo) params.set("bill_no", billNo);
    if (dateFrom) params.set("date_from", dateFrom);
    if (dateTo) params.set("date_to", dateTo);
    if (!partyEl.disabled && partyEl.value) params.set("party_id", partyEl.value);
    if (!itemEl.disabled && itemEl.value) params.set("item_id", itemEl.value);
    return params.toString();
  };

  const loadDetails = async () => {
    try {
      const qs = buildQs();
      const data = await api(`${endpoint}${qs ? "?" + qs : ""}`);
      const rows = data.rows || [];

      const parties = new Map();
      for (const r of rows) {
        const pName = r.party_name || "";
        const iName = r.item_name || "";
        if (!parties.has(pName)) parties.set(pName, new Map());
        const itemsMap = parties.get(pName);
        if (!itemsMap.has(iName)) itemsMap.set(iName, []);
        itemsMap.get(iName).push(r);
      }

      const htmlParts = [];
      let grandQty = 0;
      let grandAmt = 0;

      for (const [pName, itemsMap] of parties.entries()) {
        let partyQty = 0;
        let partyAmt = 0;

        for (const [iName, itemRows] of itemsMap.entries()) {
          let itemQty = 0;
          let itemAmt = 0;

          for (const r of itemRows) {
            const q = Number(r.qty || 0);
            const a = Number(r.amount || 0);
            itemQty += q;
            itemAmt += a;
            htmlParts.push(
              `<tr><td>${r.bill_no}</td><td>${fmtDate(r.bill_date)}</td><td>${pName}</td><td>${iName}</td><td>${fmt2(q)}</td><td>${fmt2(r.rate)}</td><td>${fmt2(a)}</td></tr>`
            );
          }

          partyQty += itemQty;
          partyAmt += itemAmt;
          htmlParts.push(
            `<tr style="color: #0000b4; font-weight: 700;"><td colspan="4" style="text-align:right;">Item Total ${iName}</td><td>${fmt2(itemQty)}</td><td></td><td>${fmt2(itemAmt)}</td></tr>`
          );
        }

        grandQty += partyQty;
        grandAmt += partyAmt;
        htmlParts.push(
          `<tr style="color: #b40000; font-weight: 700;"><td colspan="4" style="text-align:right;">Party Total ${pName}</td><td>${fmt2(partyQty)}</td><td></td><td>${fmt2(partyAmt)}</td></tr>`
        );
      }

      $(`${prefix}-body`).innerHTML = htmlParts.join("");
      $(`${prefix}-foot`).innerHTML = rows.length
        ? `<tr style="font-weight: 700;"><td colspan="4" style="text-align:right;">Grand Total</td><td>${fmt2(grandQty)}</td><td></td><td>${fmt2(grandAmt)}</td></tr>`
        : "";
    } catch (e) { showToast(e.message); }
  };

  $(`${prefix}-view`).addEventListener("click", loadDetails);
  $(`${prefix}-print`).addEventListener("click", async () => {
    try {
      const qs = buildQs();
      const res = await api(`${endpoint}/pdf${qs ? "?" + qs : ""}`);
      window.open(res.url, "_blank");
    } catch (e) { showToast(e.message); }
  });
  $(`${prefix}-clear`).addEventListener("click", () => {
    const def = document.querySelector(`input[name="${prefix}-mode"][value="date_party_item"]`);
    if (def) def.checked = true;
    $(`${prefix}-bill-no`).value = "";
    $(`${prefix}-date-from`).value = "";
    $(`${prefix}-date-to`).value = "";
    $(`${prefix}-party`).value = "";
    $(`${prefix}-item`).value = "";
    $(`${prefix}-body`).innerHTML = "";
    $(`${prefix}-foot`).innerHTML = "";
    syncModeInputs();
  });

  $(sourceBodyId).addEventListener("click", (e) => {
    const link = e.target.closest(".bill-link");
    if (!link) return;
    const billNo = link.dataset.billNo || "";
    const def = document.querySelector(`input[name="${prefix}-mode"][value="date_party_item"]`);
    if (def) def.checked = true;
    $(`${prefix}-bill-no`).value = billNo;
    $(`${prefix}-date-from`).value = "";
    $(`${prefix}-date-to`).value = "";
    $(`${prefix}-party`).value = "";
    $(`${prefix}-item`).value = "";
    syncModeInputs();
    switchView(viewName);
    loadDetails();
  });
}

bindTxDetailReport("sd", "/api/reports/sale-details", "sale-detail", "sr-body");
bindTxDetailReport("pd", "/api/reports/purchase-details", "purchase-detail", "pr-body");

// 7. RECEIPT ENTRY
bindPartyLookup("rec-party-input", "rec-party-id");
function clearReceiptForm() {
  $("rec-id").value = "";
  $("rec-no").value = "";
  $("rec-date").value = state.workingDates.rec || todayLocalISO();
  $("rec-party-input").value = "";
  $("rec-party-id").value = "";
  $("rec-amount").value = "";
  $("rec-mode").value = "";
  $("rec-remark").value = "";
}
function fillReceiptForm(r) {
  $("rec-id").value = r.id;
  $("rec-no").value = r.receipt_no || "";
  $("rec-date").value = r.receipt_date || "";
  $("rec-party-id").value = r.party_id;
  $("rec-party-input").value = r.party_name || "";
  $("rec-amount").value = fmt2(r.amount);
  $("rec-mode").value = r.payment_mode || "";
  $("rec-remark").value = r.remark || "";
}
function getReceiptPayload() {
  return {
    receipt_no: $("rec-no").value.trim(),
    receipt_date: $("rec-date").value,
    party_id: Number($("rec-party-id").value),
    party_name: $("rec-party-input").value.trim(),
    amount: numVal("rec-amount"),
    payment_mode: $("rec-mode").value || "Cash",
    remark: $("rec-remark").value.trim(),
  };
}
$("rec-save").addEventListener("click", async () => {
  try {
    await api("/api/receipts", { method: "POST", body: JSON.stringify(getReceiptPayload()) });
    clearReceiptForm();
    await loadNextBillNumbers();
    $("rec-party-input").focus();
    showToast("Receipt saved");
  } catch (e) { showToast(e.message); }
});
$("rec-update").addEventListener("click", async () => {
  const id = $("rec-id").value;
  if (!id) return showToast("Select a receipt first");
  try {
    const updated = await api(`/api/receipts/${id}`, { method: "PUT", body: JSON.stringify(getReceiptPayload()) });
    fillReceiptForm(updated);
    showToast("Receipt updated");
  } catch (e) { showToast(e.message); }
});
$("rec-delete").addEventListener("click", async () => {
  const id = $("rec-id").value;
  if (!id) return showToast("Select a receipt first");
  if (!confirm("Are you sure you want to delete this receipt?")) return;
  try {
    await api(`/api/receipts/${id}`, { method: "DELETE" });
    clearReceiptForm();
    showToast("Receipt deleted");
  } catch (e) { showToast(e.message); }
});
$("rec-print").addEventListener("click", () => {
  const id = $("rec-id").value;
  if (!id) return showToast("Save or select a receipt first");
  window.open(`/api/receipts/${id}/pdf`, "_blank");
});
$("rec-clear").addEventListener("click", clearReceiptForm);
$("rec-new").addEventListener("click", async () => {
  clearReceiptForm();
  try {
    const res = await api("/api/receipts/next-no");
    $("rec-no").value = res.next_no;
  } catch (_) {}
});
$("rec-search").addEventListener("click", () => {
  openSearchModal(
    "Search Receipts",
    [
      { label: "Receipt No.", get: (r) => r.receipt_no },
      { label: "Date", get: (r) => r.receipt_date },
      { label: "Party", get: (r) => r.party_name },
      { label: "Amount", get: (r) => fmt2(r.amount) },
    ],
    (q) => api(`/api/receipts?q=${encodeURIComponent(q)}`),
    fillReceiptForm
  );
});

// 8. PAYMENT ENTRY
bindPartyLookup("pay-party-input", "pay-party-id");
function clearPaymentForm() {
  $("pay-id").value = "";
  $("pay-no").value = "";
  $("pay-date").value = state.workingDates.pay || todayLocalISO();
  $("pay-party-input").value = "";
  $("pay-party-id").value = "";
  $("pay-amount").value = "";
  $("pay-mode").value = "";
  $("pay-remark").value = "";
}
function fillPaymentForm(p) {
  $("pay-id").value = p.id;
  $("pay-no").value = p.payment_no || "";
  $("pay-date").value = p.payment_date || "";
  $("pay-party-id").value = p.party_id;
  $("pay-party-input").value = p.party_name || "";
  $("pay-amount").value = fmt2(p.amount);
  $("pay-mode").value = p.payment_mode || "";
  $("pay-remark").value = p.remark || "";
}
function getPaymentPayload() {
  return {
    payment_no: $("pay-no").value.trim(),
    payment_date: $("pay-date").value,
    party_id: Number($("pay-party-id").value),
    party_name: $("pay-party-input").value.trim(),
    amount: numVal("pay-amount"),
    payment_mode: $("pay-mode").value || "Cash",
    remark: $("pay-remark").value.trim(),
  };
}
$("pay-save").addEventListener("click", async () => {
  try {
    await api("/api/payments", { method: "POST", body: JSON.stringify(getPaymentPayload()) });
    clearPaymentForm();
    await loadNextBillNumbers();
    $("pay-party-input").focus();
    showToast("Payment saved");
  } catch (e) { showToast(e.message); }
});
$("pay-update").addEventListener("click", async () => {
  const id = $("pay-id").value;
  if (!id) return showToast("Select a payment first");
  try {
    const updated = await api(`/api/payments/${id}`, { method: "PUT", body: JSON.stringify(getPaymentPayload()) });
    fillPaymentForm(updated);
    showToast("Payment updated");
  } catch (e) { showToast(e.message); }
});
$("pay-delete").addEventListener("click", async () => {
  const id = $("pay-id").value;
  if (!id) return showToast("Select a payment first");
  if (!confirm("Are you sure you want to delete this payment?")) return;
  try {
    await api(`/api/payments/${id}`, { method: "DELETE" });
    clearPaymentForm();
    showToast("Payment deleted");
  } catch (e) { showToast(e.message); }
});
$("pay-print").addEventListener("click", () => {
  const id = $("pay-id").value;
  if (!id) return showToast("Save or select a payment first");
  window.open(`/api/payments/${id}/pdf`, "_blank");
});
$("pay-clear").addEventListener("click", clearPaymentForm);
$("pay-new").addEventListener("click", async () => {
  clearPaymentForm();
  try {
    const res = await api("/api/payments/next-no");
    $("pay-no").value = res.next_no;
  } catch (_) {}
});
$("pay-search").addEventListener("click", () => {
  openSearchModal(
    "Search Payments",
    [
      { label: "Payment No.", get: (r) => r.payment_no },
      { label: "Date", get: (r) => r.payment_date },
      { label: "Party", get: (r) => r.party_name },
      { label: "Amount", get: (r) => fmt2(r.amount) },
    ],
    (q) => api(`/api/payments?q=${encodeURIComponent(q)}`),
    fillPaymentForm
  );
});

// Init
bindNumericFormatting();
loadCategories();
loadItems();
loadParties();

// Enforce numeric-only input on mobile fields
["party-mobile", "sale-party-mobile", "pur-party-mobile"].forEach((id) => {
  const el = $(id);
  if (el) {
    el.setAttribute("inputmode", "numeric");
    el.addEventListener("input", () => {
      el.value = el.value.replace(/\D/g, "").slice(0, 15);
    });
  }
});

async function refreshPartyBalance(partyId, targetId) {
  const el = $(targetId);
  if (!el) return;
  if (!partyId) {
    el.textContent = "Current Bal: --";
    return;
  }
  try {
    const res = await api(`/api/parties/${partyId}/balance`);
    el.textContent = `Current Bal: ${fmt2(res.balance)}`;
  } catch {
    el.textContent = "Current Bal: --";
  }
}

$("rec-party-input")?.addEventListener("change", () => {
  refreshPartyBalance($("rec-party-id")?.value, "rec-current-bal");
});
$("pay-party-input")?.addEventListener("change", () => {
  refreshPartyBalance($("pay-party-id")?.value, "pay-current-bal");
});


function todayLocalISO() {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

[
  { id: "sale-bill-date", key: "sale" },
  { id: "pur-bill-date", key: "pur" },
  { id: "rec-date", key: "rec" },
  { id: "pay-date", key: "pay" },
].forEach(({ id, key }) => {
  const el = $(id);
  if (!el) return;
  if (!el.value) el.value = state.workingDates[key] || todayLocalISO();
  el.addEventListener("change", () => {
    if (el.value) state.workingDates[key] = el.value;
  });
});

let addItemModalHandlers = null;
function openAddItemModal(onYes, onNo) {
  const modal = $("add-item-modal");
  if (!modal) return;
  addItemModalHandlers = { onYes, onNo };
  modal.classList.add("open");
  $("add-item-yes")?.focus();
}

function closeAddItemModal(confirmed) {
  const modal = $("add-item-modal");
  if (!modal || !modal.classList.contains("open")) return;
  modal.classList.remove("open");
  const handlers = addItemModalHandlers;
  addItemModalHandlers = null;
  if (confirmed) handlers?.onYes?.();
  else handlers?.onNo?.();
}

$("add-item-yes")?.addEventListener("click", () => closeAddItemModal(true));
$("add-item-no")?.addEventListener("click", () => closeAddItemModal(false));

let printChecklistState = null;
function openPrintChecklistModal({ title, options, onOk, onDone }) {
  const modal = $("print-checklist-modal");
  if (!modal) return;
  $("print-checklist-title").textContent = title;
  const container = $("print-checklist-options");
  container.innerHTML = "";
  options.forEach((opt) => {
    const label = document.createElement("label");
    label.className = "print-checklist-option";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.id = opt.id;
    cb.checked = opt.checked !== false;
    label.appendChild(cb);
    label.appendChild(document.createTextNode(opt.label));
    container.appendChild(label);
  });
  printChecklistState = { options, onOk, onDone };
  modal.classList.add("open");
  $("print-checklist-ok")?.focus();
}

function printPdfsDirect(urls) {
  if (!urls || !urls.length) return;
  let idx = 0;
  function printNext() {
    if (idx >= urls.length) return;
    const url = urls[idx++];
    const iframe = document.createElement("iframe");
    iframe.style.position = "fixed";
    iframe.style.right = "0";
    iframe.style.bottom = "0";
    iframe.style.width = "0";
    iframe.style.height = "0";
    iframe.style.border = "0";
    iframe.src = url;
    iframe.onload = () => {
      try {
        iframe.contentWindow.focus();
        iframe.contentWindow.print();
      } catch {
        window.open(url, "_blank");
      }
      setTimeout(() => {
        printNext();
      }, 800);
      setTimeout(() => {
        iframe.remove();
      }, 60000);
    };
    document.body.appendChild(iframe);
  }
  printNext();
}

function closePrintChecklistModal(confirmed) {
  const modal = $("print-checklist-modal");
  if (!modal || !modal.classList.contains("open")) return;
  modal.classList.remove("open");
  const stateCopy = printChecklistState;
  printChecklistState = null;
  if (!stateCopy) return;
  if (confirmed) {
    const urls = stateCopy.options
      .filter((opt) => $(opt.id)?.checked && opt.url)
      .map((opt) => opt.url);
    printPdfsDirect(urls);
    stateCopy.onOk?.();
  }
  stateCopy.onDone?.();
}

$("print-checklist-ok")?.addEventListener("click", () => closePrintChecklistModal(true));
$("print-checklist-cancel")?.addEventListener("click", () => closePrintChecklistModal(false));

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if ($("add-item-modal")?.classList.contains("open")) {
      e.preventDefault();
      closeAddItemModal(false);
      return;
    }
    if ($("print-checklist-modal")?.classList.contains("open")) {
      e.preventDefault();
      closePrintChecklistModal(false);
      return;
    }
  }
  if (e.key !== "Enter") return;
  const el = e.target;
  if (!el) return;
  if ($("print-checklist-modal")?.classList.contains("open")) {
    e.preventDefault();
    if (el.id === "print-checklist-cancel") {
      closePrintChecklistModal(false);
    } else {
      closePrintChecklistModal(true);
    }
    return;
  }
  if (el.matches("button")) {
    e.preventDefault();
    el.click();
    return;
  }
  if (!el.matches("input, select, textarea")) return;
  if (el.matches("[type='button'], [type='submit']")) return;
  const panel = el.closest(".view-panel");
  if (!panel) return;
  if (panel.id === "view-sale" || panel.id === "view-purchase") {
    const isSale = panel.id === "view-sale";
    const partyId = isSale ? "sale-party-input" : "pur-party-input";
    const addBtnId = isSale ? "sale-add-item" : "pur-add-item";
    const adjId = isSale ? "sale-adj" : "pur-adj";
    const remarkId = isSale ? "sale-remark" : "pur-remark";
    const saveId = isSale ? "sale-save" : "pur-save";

    if (el.id === partyId) {
      e.preventDefault();
      const val = el.value.trim();
      const match = state.parties.find((p) => p.party_name.toLowerCase() === val.toLowerCase());
      if (!match) {
        showToast(`No party found like '${val}'`);
        el.focus();
        return;
      }
      $(addBtnId)?.focus();
      return;
    }
    if (el.classList.contains("row-item")) {
      e.preventDefault();
      const val = el.value.trim();
      const match = state.items.find((it) => it.item_name.toLowerCase() === val.toLowerCase());
      if (!match) {
        showToast(`No item found like '${val}'`);
        el.focus();
        return;
      }
      el.closest("tr")?.querySelector(".row-qty")?.focus();
      return;
    }
    if (el.classList.contains("row-qty")) {
      e.preventDefault();
      el.closest("tr")?.querySelector(".row-rate")?.focus();
      return;
    }
    if (el.classList.contains("row-rate")) {
      e.preventDefault();
      openAddItemModal(
        () => $(addBtnId)?.click(),
        () => $(adjId)?.focus()
      );
      return;
    }
    if (el.id === adjId) {
      e.preventDefault();
      $(remarkId)?.focus();
      return;
    }
    if (el.id === remarkId) {
      e.preventDefault();
      $(saveId)?.focus();
      return;
    }
  }
  const fields = Array.from(panel.querySelectorAll("input, select, textarea")).filter(
    (f) => !f.disabled && f.type !== "hidden" && f.offsetParent !== null
  );
  const idx = fields.indexOf(el);
  if (idx !== -1 && idx + 1 < fields.length) {
    e.preventDefault();
    fields[idx + 1].focus();
  } else if (idx !== -1 && idx === fields.length - 1) {
    const saveBtn = panel.querySelector(
      "#item-save, #party-save, #sale-save, #pur-save, #rec-save, #pay-save"
    );
    if (saveBtn && !saveBtn.disabled && saveBtn.offsetParent !== null) {
      e.preventDefault();
      saveBtn.focus();
    }
  }
});

document.addEventListener("focusin", (e) => {
  const el = e.target;
  if (el && el.matches("input, textarea") && typeof el.select === "function") {
    setTimeout(() => el.select(), 0);
  }
});


// ============================================================================
// Phase 3: Authentication, Grouped Dropdowns & Ledger/Stock Reports
// ============================================================================

function showLoginScreen() {
  const loginScreen = $("login-screen");
  const appShell = $("app-shell");
  if (loginScreen) loginScreen.classList.remove("hidden");
  if (appShell) appShell.classList.add("hidden");
}

function showAppShell(username) {
  const loginScreen = $("login-screen");
  const appShell = $("app-shell");
  const userLabel = $("nav-current-user");
  if (loginScreen) loginScreen.classList.add("hidden");
  if (appShell) appShell.classList.remove("hidden");
  if (userLabel && username) userLabel.textContent = `User: ${username}`;
  switchView("sale");
  if ($("sale-items-body") && !$("sale-items-body").children.length) addTxRow("sale-items-body", recalcSaleTotals);
  if ($("pur-items-body") && !$("pur-items-body").children.length) {
    addTxRow("pur-items-body", () => recalcTx("pur-items-body", "pur-sub-total", "pur-adj", "pur-net-total"));
  }
  loadNextBillNumbers();
}

async function checkAuthOnLoad() {
  try {
    await fetch("/api/auth/logout", { method: "POST" });
  } catch (_) {}
  showLoginScreen();
}

const loginForm = $("login-form");
if (loginForm) {
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = $("login-error");
    if (errEl) {
      errEl.textContent = "";
      errEl.classList.add("hidden");
    }
    const username = $("login-username") ? $("login-username").value.trim() : "";
    const password = $("login-password").value;
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        if (errEl) {
          errEl.textContent = data.detail || "Login failed";
          errEl.classList.remove("hidden");
        }
        return;
      }
      $("login-password").value = "";
      showAppShell(data.username);
      loadCategories();
loadItems();
      loadParties();
    } catch (err) {
      if (errEl) {
        errEl.textContent = "Network error";
        errEl.classList.remove("hidden");
      }
    }
  });
}

const logoutBtn = $("logout-btn");
if (logoutBtn) {
  logoutBtn.addEventListener("click", async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    showLoginScreen();
  });
}

const changePasswordBtn = $("change-password-btn");
const changePasswordModal = $("change-password-modal");
const changePasswordForm = $("change-password-form");
const cpCancelBtn = $("cp-cancel-btn");
const cpError = $("cp-error");

function closeChangePasswordModal() {
  if (changePasswordModal) changePasswordModal.classList.remove("open");
  if (changePasswordForm) changePasswordForm.reset();
  if (cpError) {
    cpError.textContent = "";
    cpError.style.display = "none";
  }
}

if (changePasswordBtn && changePasswordModal) {
  changePasswordBtn.addEventListener("click", () => {
    closeChangePasswordModal();
    changePasswordModal.classList.add("open");
    const curInput = $("cp-current");
    if (curInput) curInput.focus();
  });
}

if (cpCancelBtn) {
  cpCancelBtn.addEventListener("click", closeChangePasswordModal);
}

if (changePasswordForm) {
  changePasswordForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (cpError) {
      cpError.textContent = "";
      cpError.style.display = "none";
    }
    const current_password = $("cp-current")?.value || "";
    const new_password = $("cp-new")?.value || "";
    const confirm_password = $("cp-confirm")?.value || "";
    try {
      const res = await fetch("/api/auth/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_password, new_password, confirm_password }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (cpError) {
          cpError.textContent = data.detail || "Failed to change password";
          cpError.style.display = "block";
        }
        return;
      }
      closeChangePasswordModal();
      if (typeof showToast === "function") {
        showToast("Password updated successfully");
      }
    } catch (_) {
      if (cpError) {
        cpError.textContent = "Network error";
        cpError.style.display = "block";
      }
    }
  });
}

const importMdbBtn = $("import-mdb-btn");
const importMdbModal = $("import-mdb-modal");
const importMdbForm = $("import-mdb-form");
const importMdbCancelBtn = $("import-mdb-cancel-btn");
const importMdbError = $("import-mdb-error");

function closeImportMdbModal() {
  if (importMdbModal) importMdbModal.classList.remove("open");
  if (importMdbForm) importMdbForm.reset();
  if (importMdbError) {
    importMdbError.textContent = "";
    importMdbError.style.display = "none";
  }
}

if (importMdbBtn && importMdbModal) {
  importMdbBtn.addEventListener("click", () => {
    closeImportMdbModal();
    importMdbModal.classList.add("open");
    const pwdInput = $("import-dev-password");
    if (pwdInput) pwdInput.focus();
  });
}

if (importMdbCancelBtn) {
  importMdbCancelBtn.addEventListener("click", closeImportMdbModal);
}

if (importMdbForm) {
  importMdbForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (importMdbError) {
      importMdbError.textContent = "";
      importMdbError.style.display = "none";
    }
    const devPassword = $("import-dev-password")?.value || "";
    const fileInput = $("import-mdb-file");
    const formData = new FormData();
    formData.append("developer_password", devPassword);
    if (fileInput && fileInput.files && fileInput.files[0]) {
      formData.append("file", fileInput.files[0]);
    }
    try {
      const res = await fetch("/api/auth/import-mdb", {
        method: "POST",
        body: formData,
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (importMdbError) {
          importMdbError.textContent = data.detail || "Import failed";
          importMdbError.style.display = "block";
        }
        return;
      }
      closeImportMdbModal();
      if (typeof showToast === "function") {
        const c = data.counts || {};
        showToast(
          `Imported: ${c.categories || 0} categories, ${c.items || 0} items, ${c.parties || 0} parties, ${c.sales || 0} sales, ${c.purchases || 0} purchases`
        );
      }
      if (typeof loadCategories === "function") await loadCategories();
      if (typeof loadItems === "function") await loadItems();
      if (typeof loadParties === "function") await loadParties();
    } catch (_) {
      if (importMdbError) {
        importMdbError.textContent = "Network error";
        importMdbError.style.display = "block";
      }
    }
  });
}

// Populate datalists for Party Statement & Item Statement
async function populateStatementDatalists() {
  try {
    const parties = await api("/api/parties");
    const psList = $("ps-party-list");
    if (psList) {
      psList.innerHTML = parties.map((p) => `<option value="${p.party_name}" data-id="${p.id}"></option>`).join("");
    }
    window._psParties = parties;
  } catch (_) {}
  try {
    const items = await api("/api/items");
    const isList = $("is-item-list");
    if (isList) {
      isList.innerHTML = items.map((i) => `<option value="${i.item_name}" data-id="${i.id}"></option>`).join("");
    }
    window._isItems = items;
  } catch (_) {}
}

function resolvePartyIdFromInput(inputVal) {
  const list = window._psParties || [];
  const match = list.find((p) => p.party_name.toLowerCase() === inputVal.trim().toLowerCase());
  return match ? match.id : null;
}

function resolveItemIdFromInput(inputVal) {
  const list = window._isItems || [];
  const match = list.find((i) => i.item_name.toLowerCase() === inputVal.trim().toLowerCase());
  return match ? match.id : null;
}

// Party Statement
async function loadPartyStatement() {
  const partyName = ($("ps-party-input")?.value || "").trim();
  if (!partyName) return showToast("Select a party first");
  if (!window._psParties) await populateStatementDatalists();
  const partyId = resolvePartyIdFromInput(partyName);
  if (!partyId) return showToast("Party not found");

  const params = new URLSearchParams({ party_id: partyId });
  if ($("ps-from")?.value) params.set("from_date", $("ps-from").value);
  if ($("ps-to")?.value) params.set("to_date", $("ps-to").value);

  try {
    const data = await api(`/api/reports/party-statement?${params.toString()}`);
    $("ps-summary").textContent = `Party: ${data.party.party_name} | Opening Balance: ${data.opening_balance} | Closing Balance: ${data.closing_balance}`;
    const tbody = $("ps-tbody");
    tbody.innerHTML = data.rows
      .map(
        (r) => `<tr>
          <td>${r.ref_no}</td>
          <td>${fmtDate(r.date)}</td>
          <td>${r.type}</td>
          <td>${r.remark || ""}</td>
          <td class="num">${r.debit}</td>
          <td class="num">${r.credit}</td>
          <td class="num">${r.running_balance}</td>
        </tr>`
      )
      .join("");
  } catch (e) {
    showToast(e.message);
  }
}

$("ps-view-btn")?.addEventListener("click", loadPartyStatement);
$("ps-pdf-btn")?.addEventListener("click", async () => {
  const partyName = ($("ps-party-input")?.value || "").trim();
  if (!partyName) return showToast("Select a party first");
  if (!window._psParties) await populateStatementDatalists();
  const partyId = resolvePartyIdFromInput(partyName);
  if (!partyId) return showToast("Party not found");
  const params = new URLSearchParams({ party_id: partyId });
  if ($("ps-from")?.value) params.set("from_date", $("ps-from").value);
  if ($("ps-to")?.value) params.set("to_date", $("ps-to").value);
  try {
    const res = await api(`/api/reports/party-statement/pdf?${params.toString()}`);
    window.open(res.url, "_blank");
  } catch (e) {
    showToast(e.message);
  }
});

// All Party Balance
async function loadAllPartyBalance(notify = false) {
  try {
    const sortBy = $("apb-sort")?.value || "name";
    const data = await api(`/api/reports/party-balances?sort=${encodeURIComponent(sortBy)}`);
    const tbody = $("apb-tbody");
    tbody.innerHTML = data.rows
      .map(
        (r) => `<tr>
          <td>${r.s_no}</td>
          <td>${r.party_name}</td>
          <td>${r.city}</td>
          <td>${r.mobile}</td>
          <td class="num">${r.opening_balance}</td>
          <td class="num">${r.total_sale}</td>
          <td class="num">${r.total_receipt}</td>
          <td class="num">${r.total_purchase}</td>
          <td class="num">${r.total_payment}</td>
          <td class="num">${r.current_balance}</td>
        </tr>`
      )
      .join("");
    if (notify) {
      tbody.classList.remove("refreshed-flash");
      void tbody.offsetWidth;
      tbody.classList.add("refreshed-flash");
      showToast("Refreshed");
    }
  } catch (e) {
    showToast(e.message);
  }
}

$("apb-sort")?.addEventListener("change", () => loadAllPartyBalance(false));
$("apb-view-btn")?.addEventListener("click", () => loadAllPartyBalance(true));
$("apb-pdf-btn")?.addEventListener("click", async () => {
  try {
    const sortBy = $("apb-sort")?.value || "name";
    const res = await api(`/api/reports/party-balances/pdf?sort=${encodeURIComponent(sortBy)}`);
    window.open(res.url, "_blank");
  } catch (e) {
    showToast(e.message);
  }
});

// Party by City
async function loadPartiesByCity() {
  try {
    const select = $("pc-city");
    const selectedCity = select?.value || "";
    const qs = selectedCity ? `?city=${encodeURIComponent(selectedCity)}` : "";
    const data = await api(`/api/reports/parties-by-city${qs}`);

    if (select && Array.isArray(data.cities)) {
      const currentVal = select.value;
      select.innerHTML = `<option value="">All Cities</option>` +
        data.cities.map((c) => `<option value="${_esc(c)}">${_esc(c)}</option>`).join("");
      select.value = data.cities.includes(currentVal) ? currentVal : "";
    }

    const tbody = $("pc-tbody");
    if (!tbody) return;
    if (!data.rows || !data.rows.length) {
      tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:#64748b;">No parties found</td></tr>`;
      return;
    }
    tbody.innerHTML = data.rows.map((r) => `
      <tr>
        <td>${r.s_no}</td>
        <td>${_esc(r.party_name)}</td>
        <td>${_esc(r.address)}</td>
        <td>${_esc(r.city)}</td>
        <td>${_esc(r.state)}</td>
        <td>${_esc(r.mobile)}</td>
        <td class="num">${_esc(r.current_balance)}</td>
      </tr>
    `).join("") + `
      <tr style="font-weight:700;background:#f8fafc;">
        <td colspan="6" style="text-align:right;">Total Balance</td>
        <td class="num">${_esc(data.total_balance)}</td>
      </tr>
    `;
  } catch (e) {
    showToast(e.message);
  }
}

$("pc-view-btn")?.addEventListener("click", () => loadPartiesByCity());
$("pc-city")?.addEventListener("change", () => loadPartiesByCity());
$("pc-pdf-btn")?.addEventListener("click", async () => {
  try {
    const city = $("pc-city")?.value || "";
    const qs = city ? `?city=${encodeURIComponent(city)}` : "";
    const res = await api(`/api/reports/parties-by-city/pdf${qs}`);
    window.open(res.url, "_blank");
  } catch (e) {
    showToast(e.message);
  }
});

// Item Statement
async function loadItemStatement() {
  const itemName = ($("is-item-input")?.value || "").trim();
  if (!itemName) return showToast("Select an item first");
  if (!window._isItems) await populateStatementDatalists();
  const itemId = resolveItemIdFromInput(itemName);
  if (!itemId) return showToast("Item not found");

  const params = new URLSearchParams({ item_id: itemId });
  if ($("is-from")?.value) params.set("from_date", $("is-from").value);
  if ($("is-to")?.value) params.set("to_date", $("is-to").value);

  try {
    const data = await api(`/api/reports/item-statement?${params.toString()}`);
    $("is-summary").textContent = `Item: ${data.item.item_name} | Opening Stock: ${data.opening_stock} | Closing Stock: ${data.closing_stock}`;
    const tbody = $("is-tbody");
    tbody.innerHTML = data.rows
      .map(
        (r) => `<tr>
          <td>${fmtDate(r.date)}</td>
          <td>${r.type}</td>
          <td>${r.bill_no}</td>
          <td>${r.party_name}</td>
          <td class="num">${r.in_qty}</td>
          <td class="num">${r.out_qty}</td>
          <td class="num">${r.running_stock}</td>
        </tr>`
      )
      .join("");
  } catch (e) {
    showToast(e.message);
  }
}

$("is-view-btn")?.addEventListener("click", loadItemStatement);
$("is-pdf-btn")?.addEventListener("click", async () => {
  const itemName = ($("is-item-input")?.value || "").trim();
  if (!itemName) return showToast("Select an item first");
  if (!window._isItems) await populateStatementDatalists();
  const itemId = resolveItemIdFromInput(itemName);
  if (!itemId) return showToast("Item not found");
  const params = new URLSearchParams({ item_id: itemId });
  if ($("is-from")?.value) params.set("from_date", $("is-from").value);
  if ($("is-to")?.value) params.set("to_date", $("is-to").value);
  try {
    const res = await api(`/api/reports/item-statement/pdf?${params.toString()}`);
    window.open(res.url, "_blank");
  } catch (e) {
    showToast(e.message);
  }
});

// All Item Stock
function populateAllItemStockCategories() {
  const sel = $("ais-category");
  if (!sel) return;
  const current = sel.value;
  sel.innerHTML =
    '<option value="">All Categories</option>' +
    state.categories.map((c) => `<option value="${c.id}">${c.category_name}</option>`).join("");
  if (current) sel.value = current;
}

async function loadAllItemStock(notify = false) {
  try {
    populateAllItemStockCategories();
    const catId = $("ais-category")?.value || "";
    const sortBy = $("ais-sort")?.value || "name";
    const params = new URLSearchParams();
    if (catId) params.set("category_id", catId);
    if (sortBy) params.set("sort", sortBy);
    const data = await api(`/api/reports/item-stock?${params.toString()}`);
    const tbody = $("ais-tbody");
    const groups = data.groups || [];
    if (!catId) {
      const parts = [];
      for (const g of groups) {
        parts.push(`<tr class="cat-subtotal-row">
          <td></td>
          <td>${g.category_name} (Subtotal)</td>
          <td class="num">${g.subtotal.opening_stock}</td>
          <td class="num">${g.subtotal.purchased}</td>
          <td class="num">${g.subtotal.sold}</td>
          <td class="num">${g.subtotal.current_stock}</td>
        </tr>`);
        for (const r of g.items) {
          parts.push(`<tr>
            <td>${r.s_no}</td>
            <td class="cat-item-indent">${r.item_name}</td>
            <td class="num">${r.opening_stock}</td>
            <td class="num">${r.total_purchased}</td>
            <td class="num">${r.total_sold}</td>
            <td class="num">${r.current_stock}</td>
          </tr>`);
        }
      }
      if (data.grand_total && groups.length > 0) {
        parts.push(`<tr class="grand-total-row">
          <td></td>
          <td>Grand Total</td>
          <td class="num">${data.grand_total.opening_stock}</td>
          <td class="num">${data.grand_total.purchased}</td>
          <td class="num">${data.grand_total.sold}</td>
          <td class="num">${data.grand_total.current_stock}</td>
        </tr>`);
      }
      tbody.innerHTML = parts.join("");
    } else {
      const parts = (data.rows || []).map(
        (r) => `<tr>
          <td>${r.s_no}</td>
          <td>${r.item_name}</td>
          <td class="num">${r.opening_stock}</td>
          <td class="num">${r.total_purchased}</td>
          <td class="num">${r.total_sold}</td>
          <td class="num">${r.current_stock}</td>
        </tr>`
      );
      if (groups.length > 0) {
        const g = groups[0];
        parts.push(`<tr class="cat-subtotal-row">
          <td></td>
          <td>${g.category_name} (Subtotal)</td>
          <td class="num">${g.subtotal.opening_stock}</td>
          <td class="num">${g.subtotal.purchased}</td>
          <td class="num">${g.subtotal.sold}</td>
          <td class="num">${g.subtotal.current_stock}</td>
        </tr>`);
      }
      tbody.innerHTML = parts.join("");
    }
    if (notify) {
      tbody.classList.remove("refreshed-flash");
      void tbody.offsetWidth;
      tbody.classList.add("refreshed-flash");
      showToast("Refreshed");
    }
  } catch (e) {
    showToast(e.message);
  }
}

$("ais-category")?.addEventListener("change", () => loadAllItemStock(false));
$("ais-sort")?.addEventListener("change", () => loadAllItemStock(false));
$("ais-view-btn")?.addEventListener("click", () => loadAllItemStock(true));
$("ais-pdf-btn")?.addEventListener("click", async () => {
  try {
    const catId = $("ais-category")?.value || "";
    const sortBy = $("ais-sort")?.value || "name";
    const params = new URLSearchParams();
    if (catId) params.set("category_id", catId);
    if (sortBy) params.set("sort", sortBy);
    const res = await api(`/api/reports/item-stock/pdf?${params.toString()}`);
    window.open(res.url, "_blank");
  } catch (e) {
    showToast(e.message);
  }
});

// Run auth check on startup
checkAuthOnLoad();

async function loadNextBillNumbers() {
  try {
    const s = await api("/api/sales/next-bill-no");
    if ($("sale-bill-no") && !$("sale-id")?.value) $("sale-bill-no").value = s.next_bill_no;
  } catch {}
  try {
    const p = await api("/api/purchases/next-bill-no");
    if ($("pur-bill-no") && !$("pur-id")?.value) $("pur-bill-no").value = p.next_bill_no;
  } catch {}
  try {
    const r = await api("/api/receipts/next-no");
    if ($("rec-no") && !$("rec-id")?.value) $("rec-no").value = r.next_no;
  } catch {}
  try {
    const pay = await api("/api/payments/next-no");
    if ($("pay-no") && !$("pay-id")?.value) $("pay-no").value = pay.next_no;
  } catch {}
}

$("sale-save")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 200));
$("sale-clear")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
$("sale-new")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
$("pur-save")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 200));
$("pur-clear")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
$("pur-new")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
$("rec-save")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 200));
$("rec-clear")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
$("rec-new")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
$("pay-save")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 200));
$("pay-clear")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
$("pay-new")?.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
document.addEventListener("DOMContentLoaded", () => {
  loadNextBillNumbers();
  attachSearchableDropdown($("ps-party-input"), () => state.parties.map((p) => ({ label: p.party_name, data: p })));
  attachSearchableDropdown($("is-item-input"), () => state.items.map((i) => ({ label: i.item_name, data: i })));
});

function attachBillNoLookup(inputId, idFieldId, apiPath, fillFn, fieldKey = "bill_no") {
  const input = $(inputId);
  if (!input) return;

  async function lookupBill() {
    const billNo = input.value.trim();
    if (!billNo) return false;
    try {
      const rows = await api(`${apiPath}?q=${encodeURIComponent(billNo)}`);
      const match = (rows || []).find(
        (r) => String(r[fieldKey] || "").trim().toLowerCase() === billNo.toLowerCase()
      );
      if (match) {
        if ($(idFieldId)?.value !== String(match.id)) {
          const full = fieldKey === "bill_no" ? await api(`${apiPath}/${match.id}`) : match;
          fillFn(full);
          showToast(`Loaded #${match[fieldKey]}`);
        }
        return true;
      }
    } catch {}
    return false;
  }

  input.addEventListener("keydown", async (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    e.stopPropagation();
    const loaded = await lookupBill();
    if (!loaded) {
      const panel = input.closest(".view-panel");
      if (!panel) return;
      const fields = Array.from(panel.querySelectorAll("input, select, textarea")).filter(
        (f) => !f.disabled && f.type !== "hidden" && f.offsetParent !== null
      );
      const idx = fields.indexOf(input);
      if (idx !== -1 && idx + 1 < fields.length) {
        fields[idx + 1].focus();
      }
    }
  });

  input.addEventListener("change", () => {
    lookupBill();
  });
}

attachBillNoLookup("sale-bill-no", "sale-id", "/api/sales", fillSaleForm, "bill_no");
attachBillNoLookup("pur-bill-no", "pur-id", "/api/purchases", fillPurchaseForm, "bill_no");
attachBillNoLookup("rec-no", "rec-id", "/api/receipts", fillReceiptForm, "receipt_no");
attachBillNoLookup("pay-no", "pay-id", "/api/payments", fillPaymentForm, "payment_no");

// Refresh auto-numbered Bill/Purchase/Receipt/Payment numbers whenever navigating or after login
document.querySelectorAll(".nav-dropdown-item").forEach((btn) => {
  btn.addEventListener("click", () => setTimeout(loadNextBillNumbers, 50));
});


// WhatsApp Inbox
let _waCurrentMobile = null;

function _esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function refreshWhatsAppUnreadBadge() {
  try {
    const data = await api("/api/whatsapp/inbox-unread-count");
    const badge = $("wa-unread-badge");
    if (badge) badge.textContent = data.unread ? `(${data.unread})` : "";
  } catch (e) { /* badge is best-effort */ }
}

async function loadWhatsAppInbox() {
  try {
    const conversations = await api("/api/whatsapp/inbox");
    const tbody = $("wa-conversations-tbody");
    tbody.innerHTML = conversations.length ? "" :
      '<tr><td colspan="3">No WhatsApp replies yet. Customer replies to bills will appear here.</td></tr>';
    conversations.forEach((conv) => {
      const tr = document.createElement("tr");
      tr.style.cursor = "pointer";
      if (conv.unread) tr.style.fontWeight = "700";
      tr.innerHTML = `<td>${_esc(conv.party_name || conv.mobile)}<br><small>${_esc(conv.mobile)}</small></td>` +
        `<td>${conv.last_direction === "out" ? "You: " : ""}${_esc(conv.last_body)}</td>` +
        `<td>${conv.unread || ""}</td>`;
      tr.addEventListener("click", () => openWhatsAppThread(conv.mobile));
      tbody.appendChild(tr);
    });
    refreshWhatsAppUnreadBadge();
  } catch (e) { showToast(e.message); }
}

async function openWhatsAppThread(mobile) {
  _waCurrentMobile = mobile;
  try {
    const thread = await api(`/api/whatsapp/inbox/${encodeURIComponent(mobile)}`);
    $("wa-thread-title").textContent =
      `${thread.party_name || "Unknown party"} (${thread.mobile})`;
    $("wa-thread").innerHTML = thread.messages.map((m) =>
      `<div style="align-self:${m.direction === "out" ? "flex-end" : "flex-start"};` +
      `background:${m.direction === "out" ? "#dcf8c6" : "#f1f1f1"};color:#111;` +
      `border-radius:8px;padding:6px 10px;max-width:80%;">${_esc(m.body)}` +
      `<div style="font-size:10px;opacity:.6;">${_esc((m.created_at || "").replace("T", " ").slice(0, 16))}</div></div>`
    ).join("") || "<div>No messages</div>";
    $("wa-thread").scrollTop = $("wa-thread").scrollHeight;
    $("wa-window-note").textContent = thread.window_open
      ? "Reply window open (customer messaged within 24 hours)."
      : "Reply window closed: customer last messaged over 24 hours ago, only template messages can be sent.";
    $("wa-reply-input").disabled = !thread.window_open;
    $("wa-reply-send").disabled = !thread.window_open;
    loadWhatsAppInbox();
  } catch (e) { showToast(e.message); }
}

$("wa-inbox-refresh")?.addEventListener("click", loadWhatsAppInbox);
$("wa-reply-send")?.addEventListener("click", async () => {
  const text = $("wa-reply-input").value.trim();
  if (!_waCurrentMobile || !text) return;
  try {
    await api(`/api/whatsapp/inbox/${encodeURIComponent(_waCurrentMobile)}/reply`, {
      method: "POST", body: JSON.stringify({ text }),
    });
    $("wa-reply-input").value = "";
    openWhatsAppThread(_waCurrentMobile);
  } catch (e) { showToast(e.message); }
});
$("wa-reply-input")?.addEventListener("keydown", (e) => {
  if (e.key === "Enter") $("wa-reply-send").click();
});
refreshWhatsAppUnreadBadge();

// Toggle Yes/No in Add Item modal using Left/Right arrow keys
document.addEventListener("keydown", (e) => {
  if (!$("add-item-modal")?.classList.contains("open")) return;
  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    e.preventDefault();
    if (document.activeElement === $("add-item-yes")) {
      $("add-item-no")?.focus();
    } else {
      $("add-item-yes")?.focus();
    }
  }
});

// Ensure Clear buttons always trigger on the very first click (prevent blur/change race)
["sale-clear", "pur-clear", "rec-clear", "pay-clear", "item-clear", "party-clear", "cat-clear"].forEach((id) => {
  $(id)?.addEventListener("mousedown", (e) => e.preventDefault());
});

// Toggle OK/Cancel in Print Checklist modal using Left/Right arrow keys
document.addEventListener("keydown", (e) => {
  if (!$("print-checklist-modal")?.classList.contains("open")) return;
  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    e.preventDefault();
    if (document.activeElement === $("print-checklist-ok")) {
      $("print-checklist-cancel")?.focus();
    } else {
      $("print-checklist-ok")?.focus();
    }
  }
});
