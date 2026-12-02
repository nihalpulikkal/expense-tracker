const monthFilter = document.getElementById("month-filter");
const categoryFilter = document.getElementById("category-filter");
const exportBtn = document.getElementById("export-btn");
const budgetAlert = document.getElementById("budget-alert");
const totalSpentEl = document.getElementById("total-spent");
const budgetLimitEl = document.getElementById("budget-limit");
const remainingEl = document.getElementById("remaining-amount");
const breakdownEl = document.getElementById("category-breakdown");
const expensesBody = document.getElementById("expenses-body");

const expenseForm = document.getElementById("expense-form");
const formHeading = document.getElementById("form-heading");
const editingIdInput = document.getElementById("editing-id");
const titleInput = document.getElementById("title-input");
const amountInput = document.getElementById("amount-input");
const categoryInput = document.getElementById("category-input");
const dateInput = document.getElementById("date-input");
const notesInput = document.getElementById("notes-input");
const saveBtn = document.getElementById("save-btn");
const cancelEditBtn = document.getElementById("cancel-edit");

const budgetForm = document.getElementById("budget-form");
const budgetInput = document.getElementById("budget-input");

const today = new Date();
const defaultMonth = today.toISOString().slice(0, 7);
monthFilter.value = defaultMonth;
dateInput.value = today.toISOString().slice(0, 10);

let cachedExpenses = [];

function formatCurrency(val) {
  return `₹${Number(val).toFixed(2)}`;
}

function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}

function updateExportLink() {
  const params = new URLSearchParams();
  if (monthFilter.value) params.set("month", monthFilter.value);
  if (categoryFilter.value && categoryFilter.value !== "All") {
    params.set("category", categoryFilter.value);
  }
  exportBtn.href = `/api/expenses/export?${params.toString()}`;
}

async function refreshDashboard() {
  const month = monthFilter.value;
  const category = categoryFilter.value;
  updateExportLink();

  const [summaryRes, expRes] = await Promise.all([
    fetch(`/api/summary?month=${encodeURIComponent(month)}`),
    fetch(
      `/api/expenses?month=${encodeURIComponent(month)}&category=${encodeURIComponent(category)}`
    ),
  ]);
  const summary = await summaryRes.json();
  const expData = await expRes.json();
  cachedExpenses = expData.expenses || [];

  totalSpentEl.textContent = formatCurrency(summary.total_spent || 0);
  if (summary.budget_limit !== null) {
    budgetLimitEl.textContent = formatCurrency(summary.budget_limit);
    remainingEl.textContent = formatCurrency(summary.remaining);
  } else {
    budgetLimitEl.textContent = "Not set";
    remainingEl.textContent = "—";
  }

  if (summary.over_budget) {
    budgetAlert.textContent = `Budget Alert: Spending (${formatCurrency(
      summary.total_spent
    )}) exceeded your ${month} limit of ${formatCurrency(summary.budget_limit)}.`;
    budgetAlert.classList.remove("hidden");
  } else {
    budgetAlert.classList.add("hidden");
  }

  if (!summary.by_category || summary.by_category.length === 0) {
    breakdownEl.innerHTML = '<p class="muted">No spending logged for this month yet.</p>';
  } else {
    breakdownEl.innerHTML = summary.by_category
      .map((item) => {
        const pct = summary.total_spent > 0 ? Math.round((item.total / summary.total_spent) * 100) : 0;
        return `
          <div class="breakdown-item">
            <div class="breakdown-top">
              <span>${escapeHtml(item.category)}</span>
              <span>${formatCurrency(item.total)} (${pct}%)</span>
            </div>
            <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
          </div>
        `;
      })
      .join("");
  }

  if (cachedExpenses.length === 0) {
    expensesBody.innerHTML =
      '<tr><td colspan="6" class="empty-state">No expenses found for the selected filters.</td></tr>';
  } else {
    expensesBody.innerHTML = cachedExpenses
      .map(
        (exp) => `
        <tr>
          <td>${escapeHtml(exp.expense_date)}</td>
          <td>${escapeHtml(exp.title)}</td>
          <td>${escapeHtml(exp.category)}</td>
          <td>${formatCurrency(exp.amount)}</td>
          <td>${escapeHtml(exp.notes || "—")}</td>
          <td>
            <button class="btn-secondary btn-sm" data-edit="${exp.id}">Edit</button>
            <button class="btn-danger btn-sm" data-delete="${exp.id}">Delete</button>
          </td>
        </tr>
      `
      )
      .join("");
  }
}

function resetFormMode() {
  editingIdInput.value = "";
  formHeading.textContent = "Add Expense";
  saveBtn.textContent = "Add Expense";
  cancelEditBtn.classList.add("hidden");
  expenseForm.reset();
  dateInput.value = today.toISOString().slice(0, 10);
}

expenseForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    title: titleInput.value.trim(),
    amount: Number(amountInput.value),
    category: categoryInput.value,
    expense_date: dateInput.value,
    notes: notesInput.value.trim(),
  };

  const editingId = editingIdInput.value;
  const url = editingId ? `/api/expenses/${editingId}` : "/api/expenses";
  const method = editingId ? "PUT" : "POST";

  const res = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (res.ok) {
    resetFormMode();
    await refreshDashboard();
  } else {
    const err = await res.json();
    alert(err.error || "Unable to save expense.");
  }
});

cancelEditBtn.addEventListener("click", resetFormMode);

budgetForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const res = await fetch("/api/budget", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      month: monthFilter.value,
      limit_amount: Number(budgetInput.value),
    }),
  });
  if (res.ok) {
    budgetInput.value = "";
    await refreshDashboard();
  }
});

expensesBody.addEventListener("click", async (event) => {
  const target = event.target;
  if (!(target instanceof HTMLButtonElement)) return;

  if (target.dataset.edit) {
    const exp = cachedExpenses.find((item) => String(item.id) === target.dataset.edit);
    if (!exp) return;
    editingIdInput.value = String(exp.id);
    titleInput.value = exp.title;
    amountInput.value = exp.amount;
    categoryInput.value = exp.category;
    dateInput.value = exp.expense_date;
    notesInput.value = exp.notes || "";
    formHeading.textContent = "Edit Expense";
    saveBtn.textContent = "Update Expense";
    cancelEditBtn.classList.remove("hidden");
  } else if (target.dataset.delete) {
    await fetch(`/api/expenses/${target.dataset.delete}`, { method: "DELETE" });
    await refreshDashboard();
  }
});

monthFilter.addEventListener("change", refreshDashboard);
categoryFilter.addEventListener("change", refreshDashboard);

refreshDashboard();
