const state = {
  items: [],
  parties: [],
  sales: [],
};

function showToast(msg, type = "success") {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = `toast ${type}`;
  el.style.display = "block";
  setTimeout(() => { el.style.display = "none"; }, 3000);
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (Array.isArray(data.detail)) {
        detail = data.detail
          .map((err) => {
            const field = Array.isArray(err.loc)
              ? err.loc[err.loc.length - 1]
              : "";
            const label = String(field)
              .replace(/_/g, " ")
              .replace(/\b\w/g, (c) => c.toUpperCase());
            return label ? `${label}: ${err.msg}` : err.msg;
          })
          .join("; ");
      } else if (typeof data.detail === "string") {
        detail = data.detail;
      } else {
        detail = JSON.stringify(data.detail ?? data);
      }
    } catch {}
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

// Tab Navigation
document.querySelectorAll(".nav-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-view").forEach((v) => v.classList.add("hidden"));
    btn.classList.add("active");
    document.getElementById(btn.dataset.tab).classList.remove("hidden");
  });
});

// ================= ITEM MASTER =================
function clearItemForm() {
  document.getElementById("item-id").value = "";
  document.getElementById("item-code").value = "";
  document.getElementById("item-name").value = "";
  document.getElementById("item-unit").value = "PCS";
  document.getElementById("item-sale-rate").value = "0.00";
  document.getElementById("item-purchase-rate").value = "0.00";
  document.getElementById("item-opening-stock").value = "0.000";
}

async function newItem() {
  clearItemForm();
  const data = await api("/api/items/next-code");
  document.getElementById("item-code").value = data.next_code;
  document.getElementById("item-name").focus();
}

async function loadItems(q = "") {
  const url = q ? `/api/items?q=${encodeURIComponent(q)}` : "/api/items";
  state.items = await api(url);
  const tbody = document.getElementById("items-table-body");
  tbody.innerHTML = "";
  const dl = document.getElementById("item-datalist");
  dl.innerHTML = "";

  state.items.forEach((item) => {
    const opt = document.createElement("option");
    opt.value = item.item_name;
    dl.appendChild(opt);

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${item.item_code}</td>
      <td>${item.item_name}</td>
      <td>${item.unit}</td>
      <td class="num">${Number(item.sale_rate).toFixed(2)}</td>
      <td class="num">${Number(item.purchase_rate).toFixed(2)}</td>
      <td class="num">${Number(item.opening_stock).toFixed(3)}</td>
    `;
    tr.addEventListener("click", () => {
      document.getElementById("item-id").value = item.id;
      document.getElementById("item-code").value = item.item_code;
      document.getElementById("item-name").value = item.item_name;
      document.getElementById("item-unit").value = item.unit;
      document.getElementById("item-sale-rate").value = Number(item.sale_rate).toFixed(2);
      document.getElementById("item-purchase-rate").value = Number(item.purchase_rate).toFixed(2);
      document.getElementById("item-opening-stock").value = Number(item.opening_stock).toFixed(3);
    });
    tbody.appendChild(tr);
  });
}

function getItemPayload() {
  return {
    item_code: document.getElementById("item-code").value.trim(),
    item_name: document.getElementById("item-name").value.trim(),
    unit: document.getElementById("item-unit").value.trim() || "PCS",
    sale_rate: Number(document.getElementById("item-sale-rate").value || 0),
    purchase_rate: Number(document.getElementById("item-purchase-rate").value || 0),
    opening_stock: Number(document.getElementById("item-opening-stock").value || 0),
  };
}

document.getElementById("item-new").addEventListener("click", () => newItem().catch((e) => showToast(e.message, "error")));
document.getElementById("item-clear").addEventListener("click", clearItemForm);
document.getElementById("item-close").addEventListener("click", () => document.querySelector('[data-tab="sales-view"]').click());
document.getElementById("item-refresh").addEventListener("click", () => loadItems());
document.getElementById("item-search-btn").addEventListener("click", () => {
  loadItems(document.getElementById("item-search-input").value);
});
document.getElementById("item-search-input").addEventListener("input", (e) => loadItems(e.target.value));

document.getElementById("item-save").addEventListener("click", async () => {
  try {
    await api("/api/items", { method: "POST", body: JSON.stringify(getItemPayload()) });
    showToast("Item saved");
    clearItemForm();
    await loadItems();
  } catch (e) { showToast(e.message, "error"); }
});

document.getElementById("item-update").addEventListener("click", async () => {
  const id = document.getElementById("item-id").value;
  if (!id) return showToast("Select an item from the table first", "error");
  try {
    await api(`/api/items/${id}`, { method: "PUT", body: JSON.stringify(getItemPayload()) });
    showToast("Item updated");
    clearItemForm();
    await loadItems();
  } catch (e) { showToast(e.message, "error"); }
});

document.getElementById("item-delete").addEventListener("click", async () => {
  const id = document.getElementById("item-id").value;
  if (!id) return showToast("Select an item from the table first", "error");
  if (!confirm("Delete this item?")) return;
  try {
    await api(`/api/items/${id}`, { method: "DELETE" });
    showToast("Item deleted");
    clearItemForm();
    await loadItems();
  } catch (e) { showToast(e.message, "error"); }
});

// ================= PARTY MASTER =================
function clearPartyForm() {
  document.getElementById("party-id").value = "";
  document.getElementById("party-code").value = "";
  document.getElementById("party-name").value = "";
  document.getElementById("party-address").value = "";
  document.getElementById("party-city-state").value = "";
  document.getElementById("party-mobile").value = "";
  document.getElementById("party-gstin").value = "";
  document.getElementById("party-opening-balance").value = "0.00";
  document.getElementById("party-type").value = "Customer";
}

async function newParty() {
  clearPartyForm();
  const data = await api("/api/parties/next-code");
  document.getElementById("party-code").value = data.next_code;
  document.getElementById("party-name").focus();
}

async function loadParties(q = "") {
  const url = q ? `/api/parties?q=${encodeURIComponent(q)}` : "/api/parties";
  state.parties = await api(url);
  const tbody = document.getElementById("parties-table-body");
  tbody.innerHTML = "";
  const dl = document.getElementById("party-datalist");
  dl.innerHTML = "";

  state.parties.forEach((p) => {
    const opt = document.createElement("option");
    opt.value = p.party_name;
    dl.appendChild(opt);

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${p.party_code}</td>
      <td>${p.party_name}</td>
      <td>${p.city_state}</td>
      <td>${p.mobile}</td>
      <td>${p.gstin}</td>
      <td>${p.party_type}</td>
      <td class="num">${Number(p.opening_balance).toFixed(2)}</td>
    `;
    tr.addEventListener("click", () => {
      document.getElementById("party-id").value = p.id;
      document.getElementById("party-code").value = p.party_code;
      document.getElementById("party-name").value = p.party_name;
      document.getElementById("party-address").value = p.address;
      document.getElementById("party-city-state").value = p.city_state;
      document.getElementById("party-mobile").value = p.mobile;
      document.getElementById("party-gstin").value = p.gstin;
      document.getElementById("party-opening-balance").value = Number(p.opening_balance).toFixed(2);
      document.getElementById("party-type").value = p.party_type;
    });
    tbody.appendChild(tr);
  });
}

function getPartyPayload() {
  return {
    party_code: document.getElementById("party-code").value.trim(),
    party_name: document.getElementById("party-name").value.trim(),
    address: document.getElementById("party-address").value.trim(),
    city_state: document.getElementById("party-city-state").value.trim(),
    mobile: document.getElementById("party-mobile").value.trim(),
    gstin: document.getElementById("party-gstin").value.trim(),
    opening_balance: Number(document.getElementById("party-opening-balance").value || 0),
    party_type: document.getElementById("party-type").value,
  };
}

document.getElementById("party-new").addEventListener("click", () => newParty().catch((e) => showToast(e.message, "error")));
document.getElementById("party-clear").addEventListener("click", clearPartyForm);
document.getElementById("party-close").addEventListener("click", () => document.querySelector('[data-tab="sales-view"]').click());
document.getElementById("party-refresh").addEventListener("click", () => loadParties());
document.getElementById("party-search-btn").addEventListener("click", () => {
  loadParties(document.getElementById("party-search-input").value);
});
document.getElementById("party-search-input").addEventListener("input", (e) => loadParties(e.target.value));

document.getElementById("party-save").addEventListener("click", async () => {
  try {
    await api("/api/parties", { method: "POST", body: JSON.stringify(getPartyPayload()) });
    showToast("Party saved");
    clearPartyForm();
    await loadParties();
  } catch (e) { showToast(e.message, "error"); }
});

document.getElementById("party-update").addEventListener("click", async () => {
  const id = document.getElementById("party-id").value;
  if (!id) return showToast("Select a party from the table first", "error");
  try {
    await api(`/api/parties/${id}`, { method: "PUT", body: JSON.stringify(getPartyPayload()) });
    showToast("Party updated");
    clearPartyForm();
    await loadParties();
  } catch (e) { showToast(e.message, "error"); }
});

document.getElementById("party-delete").addEventListener("click", async () => {
  const id = document.getElementById("party-id").value;
  if (!id) return showToast("Select a party from the table first", "error");
  if (!confirm("Delete this party?")) return;
  try {
    await api(`/api/parties/${id}`, { method: "DELETE" });
    showToast("Party deleted");
    clearPartyForm();
    await loadParties();
  } catch (e) { showToast(e.message, "error"); }
});

// ================= SALE FORM =================
function recalcSaleTotals() {
  let totalQty = 0;
  let subTotal = 0;
  document.querySelectorAll("#sale-items-body tr").forEach((tr, idx) => {
    tr.querySelector(".row-sno").textContent = idx + 1;
    const qty = Number(tr.querySelector(".row-qty").value || 0);
    const rate = Number(tr.querySelector(".row-rate").value || 0);
    const amt = qty * rate;
    tr.querySelector(".row-amount").textContent = amt.toFixed(2);
    totalQty += qty;
    subTotal += amt;
  });
  const discount = Number(document.getElementById("sale-discount").value || 0);
  const other = Number(document.getElementById("sale-other-charges").value || 0);
  const net = Math.max(0, subTotal - discount + other);
  document.getElementById("sale-total-qty").value = totalQty.toFixed(3);
  document.getElementById("sale-sub-total").value = subTotal.toFixed(2);
  document.getElementById("sale-net-total").value = net.toFixed(2);
}

function addSaleRow(line = null) {
  const tbody = document.getElementById("sale-items-body");
  const tr = document.createElement("tr");
  tr.innerHTML = `
    <td class="row-sno" style="text-align:center;"></td>
    <td>
      <input type="hidden" class="row-item-id" value="${line ? line.item_id : ""}" />
      <input type="text" class="row-item-name" list="item-datalist" style="width:100%;" value="${line ? line.item_name : ""}" placeholder="Search item..." />
    </td>
    <td><input type="text" class="row-unit" style="width:100%;" value="${line ? line.unit : "PCS"}" /></td>
    <td><input type="number" step="0.001" class="row-qty num" style="width:100%;" value="${line ? Number(line.qty).toFixed(3) : "1.000"}" /></td>
    <td><input type="number" step="0.01" class="row-rate num" style="width:100%;" value="${line ? Number(line.rate).toFixed(2) : "0.00"}" /></td>
    <td class="row-amount num">0.00</td>
    <td style="text-align:center;"><button type="button" class="btn btn-danger row-del" style="padding:3px 8px;">X</button></td>
  `;
  tr.querySelector(".row-item-name").addEventListener("input", (e) => {
    const match = state.items.find((it) => it.item_name.toLowerCase() === e.target.value.trim().toLowerCase());
    if (match) {
      tr.querySelector(".row-item-id").value = match.id;
      tr.querySelector(".row-unit").value = match.unit;
      tr.querySelector(".row-rate").value = Number(match.sale_rate).toFixed(2);
      recalcSaleTotals();
    }
  });
  tr.querySelector(".row-qty").addEventListener("input", recalcSaleTotals);
  tr.querySelector(".row-rate").addEventListener("input", recalcSaleTotals);
  tr.querySelector(".row-del").addEventListener("click", () => {
    tr.remove();
    recalcSaleTotals();
  });
  tbody.appendChild(tr);
  recalcSaleTotals();
}

function clearSaleForm() {
  document.getElementById("sale-id").value = "";
  document.getElementById("sale-party-id").value = "";
  document.getElementById("sale-bill-no").value = "";
  document.getElementById("sale-date").value = new Date().toISOString().slice(0, 10);
  document.getElementById("sale-party-name").value = "";
  document.getElementById("sale-party-address").value = "";
  document.getElementById("sale-party-mobile").value = "";
  document.getElementById("sale-party-gstin").value = "";
  document.getElementById("sale-payment-mode").value = "Cash";
  document.getElementById("sale-remarks").value = "";
  document.getElementById("sale-discount").value = "0.00";
  document.getElementById("sale-other-charges").value = "0.00";
  document.getElementById("sale-items-body").innerHTML = "";
  addSaleRow();
}

async function newSale() {
  clearSaleForm();
  const data = await api("/api/sales/next-bill-no");
  document.getElementById("sale-bill-no").value = data.next_bill_no;
}

document.getElementById("sale-party-name").addEventListener("input", (e) => {
  const match = state.parties.find((p) => p.party_name.toLowerCase() === e.target.value.trim().toLowerCase());
  if (match) {
    document.getElementById("sale-party-id").value = match.id;
    document.getElementById("sale-party-address").value = match.address;
    document.getElementById("sale-party-mobile").value = match.mobile;
    document.getElementById("sale-party-gstin").value = match.gstin;
  }
});

document.getElementById("sale-discount").addEventListener("input", recalcSaleTotals);
document.getElementById("sale-other-charges").addEventListener("input", recalcSaleTotals);
document.getElementById("sale-add-row").addEventListener("click", () => addSaleRow());

function getSalePayload() {
  const partyId = Number(document.getElementById("sale-party-id").value);
  if (!partyId) throw new Error("Please select a valid Party from the searchable dropdown");

  const items = [];
  document.querySelectorAll("#sale-items-body tr").forEach((tr, idx) => {
    const itemId = Number(tr.querySelector(".row-item-id").value);
    const itemName = tr.querySelector(".row-item-name").value.trim();
    if (!itemId || !itemName) throw new Error(`Row ${idx + 1}: Please select a valid Item`);
    items.push({
      s_no: idx + 1,
      item_id: itemId,
      item_name: itemName,
      unit: tr.querySelector(".row-unit").value.trim() || "PCS",
      qty: Number(tr.querySelector(".row-qty").value || 0),
      rate: Number(tr.querySelector(".row-rate").value || 0),
    });
  });
  if (items.length === 0) throw new Error("Add at least one line item");

  return {
    bill_no: document.getElementById("sale-bill-no").value.trim(),
    bill_date: document.getElementById("sale-date").value,
    party_id: partyId,
    party_name: document.getElementById("sale-party-name").value.trim(),
    party_address: document.getElementById("sale-party-address").value.trim(),
    party_mobile: document.getElementById("sale-party-mobile").value.trim(),
    party_gstin: document.getElementById("sale-party-gstin").value.trim(),
    payment_mode: document.getElementById("sale-payment-mode").value,
    remarks: document.getElementById("sale-remarks").value.trim(),
    discount_amount: Number(document.getElementById("sale-discount").value || 0),
    other_charges: Number(document.getElementById("sale-other-charges").value || 0),
    items,
  };
}

async function loadSales(q = "") {
  const url = q ? `/api/sales?q=${encodeURIComponent(q)}` : "/api/sales";
  state.sales = await api(url);
  const tbody = document.getElementById("sales-table-body");
  tbody.innerHTML = "";
  state.sales.forEach((s) => {
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${s.bill_no}</td>
      <td>${s.bill_date}</td>
      <td>${s.party_name}</td>
      <td>${s.payment_mode}</td>
      <td class="num">${Number(s.total_qty).toFixed(3)}</td>
      <td class="num">${Number(s.net_total).toFixed(2)}</td>
    `;
    tr.addEventListener("click", () => {
      document.getElementById("sale-id").value = s.id;
      document.getElementById("sale-bill-no").value = s.bill_no;
      document.getElementById("sale-date").value = s.bill_date;
      document.getElementById("sale-party-id").value = s.party_id;
      document.getElementById("sale-party-name").value = s.party_name;
      document.getElementById("sale-party-address").value = s.party_address;
      document.getElementById("sale-party-mobile").value = s.party_mobile;
      document.getElementById("sale-party-gstin").value = s.party_gstin;
      document.getElementById("sale-payment-mode").value = s.payment_mode;
      document.getElementById("sale-remarks").value = s.remarks;
      document.getElementById("sale-discount").value = Number(s.discount_amount).toFixed(2);
      document.getElementById("sale-other-charges").value = Number(s.other_charges).toFixed(2);
      document.getElementById("sale-items-body").innerHTML = "";
      s.items.forEach((line) => addSaleRow(line));
      recalcSaleTotals();
    });
    tbody.appendChild(tr);
  });
}

document.getElementById("sale-new").addEventListener("click", () => newSale().catch((e) => showToast(e.message, "error")));
document.getElementById("sale-clear").addEventListener("click", clearSaleForm);
document.getElementById("sale-close").addEventListener("click", () => document.querySelector('[data-tab="items-view"]').click());
document.getElementById("sale-refresh").addEventListener("click", () => loadSales());
document.getElementById("sale-search-btn").addEventListener("click", () => {
  loadSales(document.getElementById("sale-search-input").value);
});
document.getElementById("sale-search-input").addEventListener("input", (e) => loadSales(e.target.value));

document.getElementById("sale-save").addEventListener("click", async () => {
  try {
    const saved = await api("/api/sales", { method: "POST", body: JSON.stringify(getSalePayload()) });
    document.getElementById("sale-id").value = saved.id;
    showToast("Sale bill saved");
    await loadSales();
  } catch (e) { showToast(e.message, "error"); }
});

document.getElementById("sale-update").addEventListener("click", async () => {
  const id = document.getElementById("sale-id").value;
  if (!id) return showToast("Select a sale bill from the table first", "error");
  try {
    await api(`/api/sales/${id}`, { method: "PUT", body: JSON.stringify(getSalePayload()) });
    showToast("Sale bill updated");
    await loadSales();
  } catch (e) { showToast(e.message, "error"); }
});

document.getElementById("sale-delete").addEventListener("click", async () => {
  const id = document.getElementById("sale-id").value;
  if (!id) return showToast("Select a sale bill from the table first", "error");
  if (!confirm("Delete this sale bill?")) return;
  try {
    await api(`/api/sales/${id}`, { method: "DELETE" });
    showToast("Sale bill deleted");
    clearSaleForm();
    await loadSales();
  } catch (e) { showToast(e.message, "error"); }
});

function openSalePdf(mode) {
  const id = document.getElementById("sale-id").value;
  if (!id) return showToast("Save or select a sale bill first", "error");
  window.open(`/api/sales/${id}/pdf/${mode}`, "_blank");
}

document.getElementById("sale-pdf-challan").addEventListener("click", () => openSalePdf("delivery_challan"));
document.getElementById("sale-pdf-rate").addEventListener("click", () => openSalePdf("challan_rate"));

// Initial Load
(async () => {
  await Promise.all([loadItems(), loadParties(), loadSales()]);
  clearSaleForm();
})();
