const API = "http://127.0.0.1:8000/api";
let token = localStorage.getItem("bank_token"),
    role = localStorage.getItem("bank_role"),
    username = localStorage.getItem("bank_user");
const $ = id => document.getElementById(id);
async function api(path, opts = {}) {
    opts.headers = {
        ...(opts.headers || {}),
        ...(token ? { Authorization: "Bearer " + token } : {})
    };
    if (opts.body && typeof opts.body !== "string") {
        opts.headers["Content-Type"] = "application/json";
        opts.body = JSON.stringify(opts.body)
    }
    const r = await fetch(API + path, opts);
    let d = {}; try { d = await r.json() } catch { }
    if (!r.ok) throw Error(d.detail || "حدث خطأ في الاتصال");
    return d
}
function toast(s) {
    $("toast").textContent = s;
    $("toast").style.display = "block";
    setTimeout(() => $("toast").style.display = "none", 2800)
}
function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g,
        c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]))
}
function showApp() {
    $("loginView").classList.add("hidden");
    $("appView").classList.remove("hidden");
    $("userBadge").textContent = username + " • " + role;
    $("appView").querySelectorAll(".admin-only").forEach(x => x.classList.toggle("hidden", role !== "admin"));
    loadPage("dashboard")
}
function showLogin() {
    $("appView").classList.add("hidden");
    $("loginView").classList.remove("hidden")
}
$("loginForm").addEventListener("submit", async e => {
    e.preventDefault();
    $("loginMsg").textContent = "";
    try {
        let d = await api("/auth/login", {
            method: "POST",
            body: {
                username: $("username").value,
                password: $("password").value
            }
        }); token = d.access_token; role = d.role;
        username = d.username;
        localStorage.setItem("bank_token", token);
        localStorage.setItem("bank_role", role);
        localStorage.setItem("bank_user", username);
        showApp()
    } catch (err) { $("loginMsg").textContent = err.message }
});
$("logoutBtn").onclick = () => {
    localStorage.clear();
    token = null;
    showLogin()
};
document.querySelectorAll(".nav").forEach(b => b.onclick = () => {
    document.querySelectorAll(".nav").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    loadPage(b.dataset.page)
});
async function loadPage(page) {
    const titles = {
        dashboard: "لوحة التحكم",
        customers: "إدارة العملاء",
        accounts: "الحسابات المصرفية",
        transactions: "العمليات المصرفية",
        employees: "إدارة الموظفين"
    }; $("pageTitle").textContent = titles[page]; try {
        if (page === "dashboard") await dashboard();
        if (page === "customers") await customers();
        if (page === "accounts") await accounts();
        if (page === "transactions") await transactions();
        if (page === "employees") await employees()
    } catch (e) { $("content").innerHTML = `<div class="panel msg">${esc(e.message)}</div>` }
}
async function dashboard() {
    let d = await api("/dashboard");
    $("content").innerHTML = `<div class="cards"><div class="stat"><small>عدد العملاء</small><strong>
    ${d.customers}</strong></div><div class="stat"><small>عدد الحسابات</small><strong>
    ${d.accounts}</strong></div><div class="stat"><small>إجمالي الأرصدة</small><strong>
    ${d.total_balance.toLocaleString()}</strong></div><div class="stat"><small>عدد العمليات</small><strong>
    ${d.transactions}</strong></div></div><div class="panel"><h3>ملخص النظام</h3><p class="muted">تُحدّث الإحصائيات من قاعدة البيانات عند فتح لوحة التحكم.</p></div>`
}
async function customers() {
    let data = await api("/customers");
    $("content").innerHTML = `<div class="panel"><h3>إضافة عميل</h3><form id="customerForm" class="form-grid"><label>الاسم الكامل<input name="full_name" required>
     </label><label>الهاتف<input name="phone">
     </label><label>البريد الإلكتروني<input name="email" type="email" required>
     </label><label>العنوان<input name="address">
     </label><label>الرقم الوطني<input name="national_id" required>
     </label><button class="primary">حفظ العميل</button></form></div>
     <div class="panel"><h3>قائمة العملاء</h3>
     <div class="toolbar"><input id="customerSearch" placeholder="بحث بالاسم أو البريد"></div>
     <div class="table-wrap"><table><thead><tr><th>الرقم</th>
     <th>الاسم</th>
     <th>الهاتف</th>
     <th>البريد</th>
     <th>الرقم الوطني</th>
     </tr></thead>
     <tbody id="customerRows">
     ${data.map(c => `<tr><td>
        ${c.id}</td><td>
        ${esc(c.full_name)}</td>
        <td>${esc(c.phone)}</td>
        <td>${esc(c.email)}</td>
        <td>${esc(c.national_id)}</td></tr>`)
            .join("")}</tbody></table></div></div>`;
    $("customerForm").onsubmit = async e => {
        e.preventDefault();
        let b = Object.fromEntries(new FormData(e.target));
        try {
            await api("/customers", { method: "POST", body: b });
            toast("تمت إضافة العميل");
            customers()
        } catch (x) { toast(x.message) }
    };
    $("customerSearch").oninput = e => {
        let q = e.target.value.toLowerCase();
        document.querySelectorAll("#customerRows tr").forEach(r => r.style.display = r.textContent.toLowerCase().includes(q) ? "" : "none")
    }
}
async function accounts() {
    let [data, cs] = await Promise.all([api("/accounts"), api("/customers")]);
    $("content").innerHTML = `<div
      class="panel"><h3>إنشاء حساب مصرفي</h3>
      <form id="accountForm" class="form-grid">
      <label>العميل<select name="customer_id" required>
      ${cs.map(c => `<option value="${c.id}">${esc(c.full_name)}
       (#${c.id})</option>`)
            .join("")}</select></label><label>نوع الحساب<select name="account_type">
       <option>Savings</option>
       <option>Current</option>
       </select>
       </label>
       <label>إيداع أولي<input name="initial_deposit" type="number" min="0" step=".01" value="0"></label>
       <button class="primary">إنشاء الحساب</button>
       </form></div>
       <div class="panel"><h3>الحسابات</h3>
       <div class="table-wrap"><table><thead><tr>
       <th>ID</th>
       <th>رقم الحساب</th>
       <th>العميل</th>
       <th>النوع</th>
       <th>الرصيد</th>
       <th>كشف الحساب</th>
       </tr></thead><tbody>
       ${data.map(a => `<tr><td>${a.id}</td>
        <td>${esc(a.account_number)}</td>
       <td>${esc(a.customer_name)}</td>
       <td>${esc(a.account_type)}</td>
       <td>${a.balance.toFixed(2)}</td>
       <td><button class="action" onclick="statement(${a.id})">عرض</button></td></tr>`)
            .join("")}</tbody></table></div></div><div id="statementBox"></div>`;
    $("accountForm").onsubmit = async e => { e.preventDefault(); let b = Object.fromEntries(new FormData(e.target)); b.customer_id = +b.customer_id; b.initial_deposit = +b.initial_deposit; try { await api("/accounts", { method: "POST", body: b }); toast("تم إنشاء الحساب"); accounts() } catch (x) { toast(x.message) } }
}
window.statement = async id => {
    try {
        let d = await api(`/accounts/${id}/statement`);
        $("statementBox").innerHTML = `<div class="panel"><h3>كشف حساب:
           ${esc(d.customer)} – 
           ${esc(d.account_number)}</h3><p>الرصيد الحالي: <b>
           ${d.current_balance.toFixed(2)}</b></p>
           <div class="table-wrap"><table><tr>
           <th>النوع</th>
           <th>المبلغ</th>
           <th>الرصيد بعد العملية</th>
           <th>التاريخ</th>
           <th>الوصف</th></tr>
           ${d.transactions.map(t => `<tr><td>
            ${esc(t.transaction_type)}</td><td>
            ${t.amount.toFixed(2)}</td><td>
            ${t.balance_after.toFixed(2)}</td><td>
            ${esc(t.created_at)}</td><td>
            ${esc(t.description)}</td></tr>`)
                .join("")}</table></div><button class="action" onclick="window.print()">طباعة / حفظ PDF</button></div>`
    } catch (e) { toast(e.message) }
}
async function transactions() {
    let [as, ts] = await Promise.all([api("/accounts"), api("/transactions")]);
    let opts = as.map(a => `<option value="${a.id}">${esc(a.account_number)} – 
    ${esc(a.customer_name)} (الرصيد ${a.balance})</option>`)
        .join("");
    $("content").innerHTML = `<div class="panel"><h3>إيداع / سحب</h3>
     <form id="moneyForm" class="form-grid">
     <label>الحساب<select name="account_id">
     ${opts}</select></label>
     <label>نوع العملية<select name="kind">
     <option value="deposit">إيداع</option>
     <option value="withdraw">سحب</option></select></label>
     <label>المبلغ<input name="amount" type="number" min=".01" step=".01" required></label>
     <label>الوصف<input name="description"></label>
     <button class="primary">تنفيذ العملية</button>
     </form></div>
     <div class="panel"><h3>تحويل بين الحسابات</h3>
     <form id="transferForm" class="form-grid"><label>من الحساب<select name="from_account_id">
     ${opts}</select></label><label>إلى الحساب<select name="to_account_id">
     ${opts}</select></label><label>المبلغ<input name="amount" type="number" min=".01" step=".01" required></label>
     <label>الوصف<input name="description"></label>
     <button class="primary">تنفيذ التحويل</button>
     </form></div>
     <div class="panel"><h3>سجل العمليات</h3>
     <div class="table-wrap"><table>
     <tr><th>رقم</th>
     <th>الحساب</th>
     <th>النوع</th>
     <th>المبلغ</th>
     <th>الرصيد بعد العملية</th>
     <th>المنفذ</th>
     <th>التاريخ</th></tr>
     ${ts.map(t => `<tr><td>${t.id}</td>
        <td>${t.account_id}</td>
        <td>${esc(t.transaction_type)}</td>
        <td>${t.amount.toFixed(2)}</td>
        <td>${t.balance_after.toFixed(2)}</td>
        <td>${esc(t.performed_by)}</td>
        <td>${esc(t.created_at)}</td>
        </tr>`).join("")}</table></div></div>`;
    $("moneyForm").onsubmit = async e => {
        e.preventDefault();
        let b = Object.fromEntries(new FormData(e.target)), kind = b.kind;
        delete b.kind; b.account_id = +b.account_id; b.amount = +b.amount;
        try {
            await api("/transactions/" + kind,
                { method: "POST", body: b });
            toast("تم تنفيذ العملية");
            transactions()
        } catch (x) { toast(x.message) }
    };
    $("transferForm").onsubmit = async e => {
        e.preventDefault();
        let b = Object.fromEntries(new FormData(e.target));
        b.from_account_id = +b.from_account_id; b.to_account_id = +b.to_account_id;
        b.amount = +b.amount;
        try {
            let d = await api("/transactions/transfer",
                { method: "POST", body: b });
            toast(d.message); transactions()
        } catch (x) { toast(x.message) }
    }
}
async function employees() {
    let data = await api("/employees");
    $("content").innerHTML = `<div class="panel"><h3>إضافة موظف</h3>
      <form id="employeeForm" class="form-grid">
      <label>اسم المستخدم<input name="username" required></label>
      <label>كلمة المرور<input name="password" type="password" minlength="8" required></label>
      <label>الاسم الكامل<input name="full_name" required></label>
      <label>البريد<input name="email" type="email" required></label>
      <label>الهاتف<input name="phone"></label>
      <label>المنصب<input name="position" value="Bank Employee"></label>
      <button class="primary">إضافة الموظف</button>
      </form></div>
      <div class="panel"><h3>الموظفون</h3>
      <table><tr><th>ID</th>
      <th>الاسم</th>
      <th>البريد</th>
      <th>الهاتف</th>
      <th>المنصب</th>
      </tr>${data.map(e => `<tr><td>
        ${e.id}</td><td>
        ${esc(e.full_name)}</td><td>
        ${esc(e.email)}</td><td>
        ${esc(e.phone)}</td><td>
        ${esc(e.position)}</td></tr>`)
            .join("")}</table></div>`;
    $("employeeForm").onsubmit = async e => {
        e.preventDefault();
        let b = Object.fromEntries(new FormData(e.target));
        try {
            await api("/employees",
                { method: "POST", body: b });
            toast("تمت إضافة الموظف"); employees()
        } catch (x) { toast(x.message) }
    }
}
if (token) {
    api("/auth/me").then(showApp).catch(() => {
        localStorage.clear();
        token = null; showLogin()
    })
} else showLogin();
