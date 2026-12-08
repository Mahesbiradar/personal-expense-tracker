/* =========================================================
   Personal Expense Tracker – frontend
   Talks to the existing Flask API using relative URLs.
   Sections: config · helpers · api · rendering · form · delete · toasts · nav · init
   ========================================================= */
(() => {
  'use strict';

  /* ---------- Config ---------- */
  const API = {
    expenses: '/api/expenses',
    summary: '/api/expenses/summary',
  };

  // Mirrors the backend validation limits in routes.py / models.py
  const LIMITS = { description: 150, category: 50, notes: 500, amount: 99999999.99 };

  const SUGGESTED_CATEGORIES = [
    'Food', 'Groceries', 'Transport', 'Rent', 'Utilities',
    'Shopping', 'Health', 'Entertainment', 'Travel', 'Education',
  ];

  const FIELD_NAMES = ['description', 'amount', 'expense_date', 'category', 'notes'];
  const VIEWS = ['dashboard', 'transactions'];
  const VIEW_TITLES = { dashboard: 'Dashboard', transactions: 'Transactions' };

  /* ---------- State ---------- */
  const state = {
    expenses: [],
    expensesLoaded: false,
    expensesStatus: 'loading', // loading | ready | error
    expensesError: '',

    summary: null,
    summaryStatus: 'loading',
    summaryError: '',

    editingId: null,
    pendingDelete: null,
    busy: false, // true while a create/update/delete request is in flight
  };

  /* ---------- DOM references ---------- */
  const $ = (id) => document.getElementById(id);
  const els = {
    app: $('app'),
    menuBtn: $('menuBtn'),
    scrim: $('scrim'),
    todayDate: $('todayDate'),

    summaryBanner: $('summaryBanner'),
    summaryBannerText: $('summaryBannerText'),
    statTotal: $('statTotal'),
    statCount: $('statCount'),
    statAverage: $('statAverage'),
    statAverageNote: $('statAverageNote'),
    statLatest: $('statLatest'),
    statLatestNote: $('statLatestNote'),
    categoryList: $('categoryList'),
    recentList: $('recentList'),

    expensesBanner: $('expensesBanner'),
    expensesBannerText: $('expensesBannerText'),
    expensesCount: $('expensesCount'),
    expensesState: $('expensesState'),
    tableWrap: $('tableWrap'),
    expensesBody: $('expensesBody'),

    expenseDialog: $('expenseDialog'),
    expenseForm: $('expenseForm'),
    dialogTitle: $('expenseDialogTitle'),
    formError: $('formError'),
    submitBtn: $('submitBtn'),
    categoryOptions: $('categoryOptions'),

    confirmDialog: $('confirmDialog'),
    confirmSummary: $('confirmSummary'),
    confirmError: $('confirmError'),
    confirmDeleteBtn: $('confirmDeleteBtn'),

    toasts: $('toasts'),
  };

  /* =========================================================
     Helpers
     ========================================================= */

  /** Build a DOM node safely. Text always goes through textContent. */
  function el(tag, props = {}, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(props)) {
      if (value == null || value === false) continue;
      if (key === 'class') node.className = value;
      else if (key === 'text') node.textContent = value;
      else if (key === 'dataset') Object.assign(node.dataset, value);
      else node.setAttribute(key, value === true ? '' : value);
    }
    for (const child of children.flat()) {
      if (child != null) node.append(child);
    }
    return node;
  }

  const inrFormatter = new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  /** API amounts are strings such as "1250.00". */
  function formatCurrency(value) {
    const number = Number(value);
    return Number.isFinite(number) ? inrFormatter.format(number) : '—';
  }

  /** Format an ISO "YYYY-MM-DD" string without timezone shifts. */
  function formatDate(iso) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || '');
    if (!match) return iso || '—';
    const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
    return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
  }

  /** Today's date in the user's local timezone as YYYY-MM-DD. */
  function todayISO() {
    const now = new Date();
    const mm = String(now.getMonth() + 1).padStart(2, '0');
    const dd = String(now.getDate()).padStart(2, '0');
    return `${now.getFullYear()}-${mm}-${dd}`;
  }

  function pluralize(count, singular, plural = `${singular}s`) {
    return `${count} ${count === 1 ? singular : plural}`;
  }

  function findExpense(id) {
    return (
      state.expenses.find((e) => e.id === id) ||
      (state.summary && state.summary.recent_expenses.find((e) => e.id === id)) ||
      null
    );
  }

  /* =========================================================
     API layer – one request helper, one function per endpoint
     ========================================================= */

  class ApiError extends Error {
    constructor(message, status = 0) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
    }
  }

  async function request(url, { method = 'GET', body } = {}) {
    const init = { method, headers: { Accept: 'application/json' } };
    if (body !== undefined) {
      init.headers['Content-Type'] = 'application/json';
      init.body = JSON.stringify(body);
    }

    let response;
    try {
      response = await fetch(url, init);
    } catch (networkError) {
      throw new ApiError('Could not reach the server. Check your connection and try again.');
    }

    let data = null;
    try {
      data = await response.json();
    } catch (parseError) {
      /* Non-JSON body; handled below. */
    }

    if (!response.ok) {
      // The backend always returns { "error": "..." } for failures
      const message = (data && data.error) || `Something went wrong (error ${response.status}).`;
      throw new ApiError(message, response.status);
    }
    if (data === null) {
      throw new ApiError('The server sent an unexpected response.', response.status);
    }
    return data;
  }

  const fetchExpenses = async () => (await request(API.expenses)).expenses;
  const fetchSummary = () => request(API.summary);
  const fetchExpense = (id) => request(`${API.expenses}/${id}`);
  const createExpense = (payload) => request(API.expenses, { method: 'POST', body: payload });
  const updateExpense = (id, payload) => request(`${API.expenses}/${id}`, { method: 'PUT', body: payload });
  const deleteExpense = (id) => request(`${API.expenses}/${id}`, { method: 'DELETE' });

  /* =========================================================
     Data loading
     ========================================================= */

  async function loadSummary() {
    if (!state.summary) {
      state.summaryStatus = 'loading';
      renderSummary();
    }
    try {
      state.summary = await fetchSummary();
      state.summaryStatus = 'ready';
      state.summaryError = '';
    } catch (err) {
      state.summaryStatus = 'error';
      state.summaryError = err.message;
    }
    renderSummary();
    updateCategoryOptions();
  }

  async function loadExpenses() {
    if (!state.expensesLoaded) {
      state.expensesStatus = 'loading';
      renderExpenses();
    }
    try {
      state.expenses = await fetchExpenses();
      state.expensesLoaded = true;
      state.expensesStatus = 'ready';
      state.expensesError = '';
    } catch (err) {
      state.expensesStatus = 'error';
      state.expensesError = err.message;
    }
    renderExpenses();
    updateCategoryOptions();
  }

  function refreshAll() {
    return Promise.all([loadSummary(), loadExpenses()]);
  }

  /* =========================================================
     Rendering
     ========================================================= */

  function stateBlock({ title, text, loading = false, compact = false, action }) {
    return el(
      'div',
      { class: `state${compact ? ' state-compact' : ''}`, role: loading ? 'status' : null },
      loading ? el('div', { class: 'spinner', 'aria-hidden': 'true' }) : null,
      title ? el('p', { class: 'state-title', text: title }) : null,
      text ? el('p', { class: 'state-text', text }) : null,
      action || null
    );
  }

  function categoryChip(category) {
    return el('span', { class: 'chip', text: category });
  }

  function rowActions(expense) {
    return el(
      'div',
      { class: 'row-actions' },
      el('button', {
        type: 'button',
        class: 'btn btn-secondary btn-sm',
        dataset: { action: 'edit', id: String(expense.id) },
        'aria-label': `Edit ${expense.description}`,
        text: 'Edit',
      }),
      el('button', {
        type: 'button',
        class: 'btn btn-danger-quiet btn-sm',
        dataset: { action: 'delete', id: String(expense.id) },
        'aria-label': `Delete ${expense.description}`,
        text: 'Delete',
      })
    );
  }

  /* ----- Dashboard: summary cards, categories, recent ----- */

  function renderSummary() {
    const summary = state.summary;
    const loading = state.summaryStatus === 'loading' && !summary;
    const placeholder = loading ? '…' : '—';

    els.summaryBanner.hidden = state.summaryStatus !== 'error';
    els.summaryBannerText.textContent = state.summaryError;

    if (summary) {
      const count = summary.total_expenses;
      const total = Number(summary.total_amount);
      const latest = summary.recent_expenses[0];

      els.statTotal.textContent = formatCurrency(summary.total_amount);
      els.statCount.textContent = String(count);

      if (count > 0) {
        els.statAverage.textContent = formatCurrency(total / count);
        els.statAverageNote.textContent = 'Total spent divided by expenses';
      } else {
        els.statAverage.textContent = '—';
        els.statAverageNote.textContent = 'Add an expense to see this';
      }

      els.statLatest.textContent = latest ? formatDate(latest.expense_date) : '—';
      els.statLatestNote.textContent = latest ? latest.description : 'No activity yet';
    } else {
      els.statTotal.textContent = placeholder;
      els.statCount.textContent = placeholder;
      els.statAverage.textContent = placeholder;
      els.statLatest.textContent = placeholder;
    }

    renderCategories(loading);
    renderRecent(loading);
  }

  function renderCategories(loading) {
    const box = els.categoryList;
    box.replaceChildren();

    if (loading) {
      box.append(stateBlock({ title: 'Loading categories…', loading: true, compact: true }));
      return;
    }
    const items = state.summary ? state.summary.category_summary : [];
    if (items.length === 0) {
      if (state.summary) {
        box.append(stateBlock({
          title: 'No spending yet',
          text: 'Categories appear here after you add your first expense.',
          compact: true,
        }));
      }
      return;
    }

    const total = Number(state.summary.total_amount);
    const list = el('ul', { class: 'cat-list' });

    for (const item of items) {
      const amount = Number(item.total);
      const percent = total > 0 ? (amount / total) * 100 : 0;
      const fill = el('span', { class: 'bar-fill' });
      fill.style.width = `${Math.min(100, percent).toFixed(1)}%`;

      list.append(el(
        'li',
        {},
        el(
          'div',
          { class: 'cat-row' },
          el('span', { class: 'cat-name', text: item.category }),
          el(
            'span',
            { class: 'cat-figures' },
            el('span', { class: 'cat-amount', text: formatCurrency(item.total) }),
            el('span', { class: 'cat-pct', text: `${percent.toFixed(1)}%` })
          )
        ),
        el(
          'div',
          {
            class: 'bar',
            role: 'progressbar',
            'aria-label': `${item.category} share of total spending`,
            'aria-valuemin': '0',
            'aria-valuemax': '100',
            'aria-valuenow': percent.toFixed(1),
          },
          fill
        )
      ));
    }
    box.append(list);
  }

  function renderRecent(loading) {
    const box = els.recentList;
    box.replaceChildren();

    if (loading) {
      box.append(stateBlock({ title: 'Loading transactions…', loading: true, compact: true }));
      return;
    }
    const items = state.summary ? state.summary.recent_expenses : [];
    if (items.length === 0) {
      if (state.summary) {
        box.append(stateBlock({
          title: 'No transactions yet',
          text: 'Your five most recent expenses will show up here.',
          compact: true,
        }));
      }
      return;
    }

    const list = el('ul', { class: 'recent-list' });
    for (const expense of items) {
      list.append(el(
        'li',
        { class: 'recent-item' },
        el(
          'div',
          {},
          el('p', { class: 'recent-title', text: expense.description }),
          el(
            'p',
            { class: 'recent-meta' },
            categoryChip(expense.category),
            el('span', { text: formatDate(expense.expense_date) })
          )
        ),
        el('p', { class: 'recent-amount', text: formatCurrency(expense.amount) }),
        rowActions(expense)
      ));
    }
    box.append(list);
  }

  /* ----- Transactions table ----- */

  function renderExpenses() {
    const hasData = state.expensesLoaded;
    const loading = state.expensesStatus === 'loading' && !hasData;

    els.expensesBanner.hidden = state.expensesStatus !== 'error';
    els.expensesBannerText.textContent = state.expensesError;
    els.expensesCount.textContent = hasData ? pluralize(state.expenses.length, 'expense') : '';

    els.expensesState.replaceChildren();
    els.expensesBody.replaceChildren();
    els.tableWrap.hidden = !(hasData && state.expenses.length > 0);

    if (loading) {
      els.expensesState.append(stateBlock({ title: 'Loading expenses…', loading: true }));
      return;
    }
    if (hasData && state.expenses.length === 0) {
      els.expensesState.append(stateBlock({
        title: 'No expenses yet',
        text: 'Add your first expense to start tracking where your money goes.',
        action: el('button', { type: 'button', class: 'btn btn-primary', dataset: { action: 'add' }, text: 'Add expense' }),
      }));
      return;
    }

    for (const expense of state.expenses) {
      els.expensesBody.append(el(
        'tr',
        {},
        el('td', { class: 'cell-desc', 'data-label': 'Description', text: expense.description }),
        el('td', { class: 'cell-amount', 'data-label': 'Amount', text: formatCurrency(expense.amount) }),
        el('td', { 'data-label': 'Category' }, categoryChip(expense.category)),
        el('td', { class: 'cell-date', 'data-label': 'Date', text: formatDate(expense.expense_date) }),
        el('td', {
          class: `cell-notes${expense.notes ? '' : ' is-empty'}`,
          'data-label': 'Notes',
          text: expense.notes || '—',
        }),
        el('td', { class: 'cell-actions' }, rowActions(expense))
      ));
    }
  }

  /** Suggest known categories in the form's datalist. */
  function updateCategoryOptions() {
    const names = new Set(SUGGESTED_CATEGORIES);
    if (state.summary) state.summary.category_summary.forEach((c) => names.add(c.category));
    state.expenses.forEach((e) => names.add(e.category));

    els.categoryOptions.replaceChildren(
      ...[...names].sort((a, b) => a.localeCompare(b)).map((name) => el('option', { value: name }))
    );
  }

  /* =========================================================
     Add / edit form
     ========================================================= */

  const field = (name) => $(`field-${name}`);

  function setFieldError(name, message) {
    const input = field(name);
    const error = $(`error-${name}`);
    error.textContent = message || '';
    error.hidden = !message;
    if (message) input.setAttribute('aria-invalid', 'true');
    else input.removeAttribute('aria-invalid');
  }

  function clearFormErrors() {
    FIELD_NAMES.forEach((name) => setFieldError(name, ''));
    els.formError.hidden = true;
    els.formError.textContent = '';
  }

  function showFormError(message) {
    els.formError.textContent = message;
    els.formError.hidden = false;
  }

  function readForm() {
    return Object.fromEntries(FIELD_NAMES.map((name) => [name, field(name).value]));
  }

  function isRealDate(iso) {
    const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
    if (!match) return false;
    const [y, m, d] = match.slice(1).map(Number);
    const date = new Date(y, m - 1, d);
    return date.getFullYear() === y && date.getMonth() === m - 1 && date.getDate() === d;
  }

  /** Returns { errors, payload }. Payload matches the backend's field names. */
  function validateForm(values) {
    const errors = {};

    const description = values.description.trim();
    if (!description) errors.description = 'Enter a description.';
    else if (description.length > LIMITS.description) {
      errors.description = `Keep the description under ${LIMITS.description} characters.`;
    }

    const amountText = values.amount.trim().replace(/,/g, '');
    if (!amountText) {
      errors.amount = 'Enter an amount.';
    } else if (!/^\d+(\.\d{1,2})?$/.test(amountText)) {
      errors.amount = 'Use a positive number with up to 2 decimals, like 250 or 250.50.';
    } else if (Number(amountText) <= 0) {
      errors.amount = 'Amount must be greater than zero.';
    } else if (Number(amountText) > LIMITS.amount) {
      errors.amount = 'Amount is too large. The maximum is ₹9,99,99,999.99.';
    }

    const category = values.category.trim();
    if (!category) errors.category = 'Enter or choose a category.';
    else if (category.length > LIMITS.category) {
      errors.category = `Keep the category under ${LIMITS.category} characters.`;
    }

    const expenseDate = values.expense_date.trim();
    if (!expenseDate) errors.expense_date = 'Choose a date.';
    else if (!isRealDate(expenseDate)) errors.expense_date = 'Choose a valid date.';

    const notes = values.notes.trim();
    if (notes.length > LIMITS.notes) errors.notes = `Keep notes under ${LIMITS.notes} characters.`;

    return {
      errors,
      payload: {
        description,
        amount: amountText, // sent as a string so no float rounding happens in the browser
        category,
        expense_date: expenseDate,
        notes: notes || null,
      },
    };
  }

  function openExpenseDialog(expense = null) {
    state.editingId = expense ? expense.id : null;
    els.dialogTitle.textContent = expense ? 'Edit expense' : 'Add expense';
    els.submitBtn.textContent = expense ? 'Save changes' : 'Add expense';

    clearFormErrors();
    field('description').value = expense ? expense.description : '';
    field('amount').value = expense ? expense.amount : '';
    field('category').value = expense ? expense.category : '';
    field('expense_date').value = expense ? expense.expense_date : todayISO();
    field('notes').value = expense && expense.notes ? expense.notes : '';

    els.expenseDialog.showModal();
  }

  function setSubmitting(isBusy) {
    state.busy = isBusy;
    els.submitBtn.disabled = isBusy;
    els.submitBtn.classList.toggle('is-loading', isBusy);
    if (isBusy) {
      els.submitBtn.textContent = 'Saving';
    } else {
      els.submitBtn.textContent = state.editingId ? 'Save changes' : 'Add expense';
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (state.busy) return; // block duplicate submissions

    clearFormErrors();
    const { errors, payload } = validateForm(readForm());
    const invalid = FIELD_NAMES.filter((name) => errors[name]);
    if (invalid.length > 0) {
      invalid.forEach((name) => setFieldError(name, errors[name]));
      field(invalid[0]).focus();
      return;
    }

    const isEdit = state.editingId !== null;
    let saved = false;
    setSubmitting(true);
    try {
      if (isEdit) await updateExpense(state.editingId, payload);
      else await createExpense(payload);
      saved = true;
    } catch (err) {
      showFormError(err.message);
      if (err.status === 404) refreshAll(); // the expense no longer exists
    } finally {
      setSubmitting(false);
    }

    if (saved) {
      els.expenseDialog.close();
      showToast(isEdit ? 'Expense updated.' : 'Expense added.');
      await refreshAll();
    }
  }

  async function startEdit(id, button) {
    button.disabled = true;
    try {
      // Fetch the latest copy so the form never edits stale data
      openExpenseDialog(await fetchExpense(id));
    } catch (err) {
      showToast(err.message, 'error');
      if (err.status === 404) refreshAll();
    } finally {
      button.disabled = false;
    }
  }

  /* =========================================================
     Delete flow
     ========================================================= */

  function openConfirmDialog(expense) {
    state.pendingDelete = expense;
    els.confirmError.hidden = true;
    els.confirmError.textContent = '';
    els.confirmDeleteBtn.disabled = false;

    const row = (label, value) => [el('dt', { text: label }), el('dd', { text: value })];
    els.confirmSummary.replaceChildren(
      ...row('Description', expense.description),
      ...row('Amount', formatCurrency(expense.amount)),
      ...row('Category', expense.category),
      ...row('Date', formatDate(expense.expense_date))
    );
    els.confirmDialog.showModal();
  }

  async function confirmDelete() {
    const expense = state.pendingDelete;
    if (!expense || state.busy) return;

    state.busy = true;
    els.confirmDeleteBtn.disabled = true;
    els.confirmDeleteBtn.classList.add('is-loading');
    els.confirmError.hidden = true;

    let deleted = false;
    try {
      await deleteExpense(expense.id);
      deleted = true;
    } catch (err) {
      if (err.status === 404) {
        // Already gone: close the dialog and bring the lists up to date
        els.confirmDialog.close();
        showToast(err.message, 'error');
        refreshAll();
      } else {
        els.confirmError.textContent = err.message;
        els.confirmError.hidden = false;
        els.confirmDeleteBtn.disabled = false;
      }
    } finally {
      state.busy = false;
      els.confirmDeleteBtn.classList.remove('is-loading');
    }

    if (deleted) {
      els.confirmDialog.close();
      showToast('Expense deleted.');
      await refreshAll();
    }
  }

  /* =========================================================
     Notifications
     ========================================================= */

  function showToast(message, type = 'success') {
    const toast = el(
      'div',
      { class: `toast toast-${type}` },
      el('span', { class: 'toast-icon', 'aria-hidden': 'true', text: type === 'error' ? '!' : '✓' }),
      el('span', { text: message })
    );
    els.toasts.append(toast);

    const dismiss = () => {
      toast.classList.add('leaving');
      setTimeout(() => toast.remove(), 220);
    };
    setTimeout(dismiss, type === 'error' ? 6500 : 3500);
  }

  /* =========================================================
     Navigation (hash routing between the two views)
     ========================================================= */

  function setNavOpen(open) {
    els.app.classList.toggle('nav-open', open);
    els.scrim.hidden = !open;
    els.menuBtn.setAttribute('aria-expanded', String(open));
    els.menuBtn.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
  }

  function route({ moveFocus = false } = {}) {
    const requested = window.location.hash.slice(1);
    const view = VIEWS.includes(requested) ? requested : 'dashboard';

    VIEWS.forEach((name) => {
      $(`view-${name}`).hidden = name !== view;
    });
    document.querySelectorAll('[data-view-link]').forEach((link) => {
      if (link.dataset.viewLink === view) link.setAttribute('aria-current', 'page');
      else link.removeAttribute('aria-current');
    });

    document.title = `${VIEW_TITLES[view]} – Personal Expense Tracker`;
    setNavOpen(false);
    window.scrollTo(0, 0);
    if (moveFocus) $(`${view}Title`).focus({ preventScroll: true });
  }

  /* =========================================================
     Event wiring
     ========================================================= */

  function closeDialogSafely(dialog) {
    if (!state.busy) dialog.close();
  }

  document.addEventListener('click', (event) => {
    const target = event.target.closest('[data-action]');
    if (!target) return;
    const { action, id } = target.dataset;

    switch (action) {
      case 'add': openExpenseDialog(); break;
      case 'edit': startEdit(Number(id), target); break;
      case 'delete': {
        const expense = findExpense(Number(id));
        if (expense) openConfirmDialog(expense);
        break;
      }
      case 'close-dialog': closeDialogSafely(target.closest('dialog')); break;
      case 'retry-summary': loadSummary(); break;
      case 'retry-expenses': loadExpenses(); break;
      case 'toggle-nav': setNavOpen(!els.app.classList.contains('nav-open')); break;
      case 'close-nav': setNavOpen(false); break;
      default: break;
    }
  });

  els.expenseForm.addEventListener('submit', handleSubmit);
  els.confirmDeleteBtn.addEventListener('click', confirmDelete);

  // Dialogs: Esc is ignored mid-request; backdrop clicks close only if the press also started there
  [els.expenseDialog, els.confirmDialog].forEach((dialog) => {
    let pressStartedOnBackdrop = false;
    dialog.addEventListener('cancel', (event) => { if (state.busy) event.preventDefault(); });
    dialog.addEventListener('mousedown', (event) => { pressStartedOnBackdrop = event.target === dialog; });
    dialog.addEventListener('click', (event) => {
      if (event.target === dialog && pressStartedOnBackdrop) closeDialogSafely(dialog);
    });
  });
  els.confirmDialog.addEventListener('close', () => { state.pendingDelete = null; });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && els.app.classList.contains('nav-open')) {
      setNavOpen(false);
      els.menuBtn.focus();
    }
  });

  window.matchMedia('(min-width: 901px)').addEventListener('change', (event) => {
    if (event.matches) setNavOpen(false);
  });

  window.addEventListener('hashchange', () => route({ moveFocus: true }));

  /* =========================================================
     Init
     ========================================================= */

  function init() {
    const today = new Date();
    els.todayDate.dateTime = todayISO();
    els.todayDate.textContent = new Intl.DateTimeFormat('en-IN', {
      weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
    }).format(today);

    updateCategoryOptions();
    route();
    refreshAll();
  }

  init();
})();