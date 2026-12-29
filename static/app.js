"use strict";

const state = {
  books: [],
  meta: null,
  widgets: [],
  stats: new Map(),
  summary: null,
  // The dashboard opens on the current year.
  filters: { status: "read", year: String(new Date().getFullYear()), category: "", genre: "", country: "" },
  mapViews: new Map(),
  libStatus: "all",
  libQuery: "",
  libSort: { field: "recent", down: true },
  libRange: { from: "", to: "", min: "", max: "" },
  libPicked: { genre: new Set(), language: new Set(), format: new Set() },
  // Ids of the checked books. Always a subset of the books in view.
  selected: new Set(),
  visibleIds: [],
  tableOpen: new Set(),
  editingBook: null,
};

const TOP_BARS = 10;
const KEYBOARD_MARK_LIMIT = 40;
const NO_ORIGIN = "none";
const EARLIEST_DATE = "1900-01-01";

const $ = (selector) => document.querySelector(selector);

// Dropdowns list their choices alphabetically, as the user asked.
const alphabetical = (values) => [...values].sort((a, b) => a.localeCompare(b));
const byLabel = (options) => [...options].sort((a, b) => a.label.localeCompare(b.label));

// All text goes through textContent, so titles from the catalog can't inject markup.
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "class") node.className = value;
    else if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child !== null && child !== undefined));
  return node;
}

function s(tag, attrs = {}, ...children) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children);
  return node;
}

// --- Icons -----------------------------------------------------------------
//
// Drawn here on a 24-unit grid, stroked with the text color, so they follow the theme.

function gearPath() {
  const points = [];
  for (let i = 0; i < 16; i++) {
    const angle = (i / 16) * Math.PI * 2 - Math.PI / 16;
    const radius = i % 2 ? 7.2 : 9.6;
    const spread = i % 2 ? 0.16 : 0.14;
    for (const side of [-1, 1]) {
      const a = angle + side * spread;
      points.push(`${(12 + radius * Math.cos(a)).toFixed(2)},${(12 + radius * Math.sin(a)).toFixed(2)}`);
    }
  }
  return `M${points.join("L")}Z`;
}

function sunRays() {
  return Array.from({ length: 8 }, (_, i) => {
    const a = (i / 8) * Math.PI * 2;
    const at = (r) => `${(12 + r * Math.cos(a)).toFixed(2)},${(12 + r * Math.sin(a)).toFixed(2)}`;
    return `M${at(7.5)}L${at(10)}`;
  }).join("");
}

const ICONS = {
  book: ["M3 5.5C6 4.5 9 4.8 12 6.5c3-1.7 6-2 9-1v13c-3-1-6-.7-9 1-3-1.7-6-2-9-1z", "M12 6.5v13"],
  plus: ["M12 5v14", "M5 12h14"],
  close: ["M6 6l12 12", "M18 6L6 18"],
  gear: [gearPath(), "M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6z"],
  sun: ["M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8z", sunRays()],
  moon: ["M20 14.5A8.5 8.5 0 1 1 9.5 4a6.8 6.8 0 0 0 10.5 10.5z"],
  sync: ["M4.5 12a7.5 7.5 0 0 1 13-5.1", "M19.5 12a7.5 7.5 0 0 1-13 5.1", "M17.5 3v4h-4", "M6.5 21v-4h4"],
  search: ["M11 4.5a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13z", "M16 16l4.5 4.5"],
  trash: ["M4 7h16", "M9.5 7V4.5h5V7", "M6.5 7l1 13h9l1-13", "M10 11v5.5", "M14 11v5.5"],
  table: ["M4 5h16v14H4z", "M4 10h16", "M4 14.5h16", "M10 10v9"],
  chart: ["M4 20h16", "M7 20v-7", "M12 20V6", "M17 20v-10"],
  edit: ["M4 20l1-4.5L15.5 5a2.1 2.1 0 0 1 3 3L8 18.5z", "M13.5 7l3 3"],
  left: ["M15 6l-6 6 6 6"],
  right: ["M9 6l6 6-6 6"],
  down: ["M6 9l6 6 6-6"],
  check: ["M5 12.5l4.5 4.5L19 7.5"],
  warning: ["M12 4l9 16H3z", "M12 10v4.5", "M12 17.2v.3"],
  calendar: ["M4 6h16v14H4z", "M4 10.5h16", "M8.5 3.5v5", "M15.5 3.5v5"],
  download: ["M12 4v11", "M7 10.5l5 5 5-5", "M5 20h14"],
  filter: ["M4 7h9", "M17 7h3", "M4 17h3", "M11 17h9", "M15 4.8a2.2 2.2 0 1 0 0 4.4a2.2 2.2 0 1 0 0-4.4z", "M9 14.8a2.2 2.2 0 1 0 0 4.4a2.2 2.2 0 1 0 0-4.4z"],
  up: ["M12 19V5", "M6 11l6-6 6 6"],
  back: ["M19 12H5", "M11 6l-6 6 6 6"],
  medal: ["M12 9.5a5.5 5.5 0 1 0 0 11a5.5 5.5 0 1 0 0-11z", "M12 12.3l.9 1.8 2 .3-1.45 1.4.35 2-1.8-.95-1.8.95.35-2-1.45-1.4 2-.3z", "M8.5 10.5L6 3.5h4l2 4.5", "M15.5 10.5L18 3.5h-4l-1.1 2.5"],
  star: ["M12 3.8l2.5 5.2 5.7.8-4.1 4 1 5.6-5.1-2.7-5.1 2.7 1-5.6-4.1-4 5.7-.8z"],
};

function icon(name) {
  return s("svg", { class: `icon icon-${name}`, viewBox: "0 0 24 24", "aria-hidden": "true", focusable: "false" },
    ...ICONS[name].map((d) => s("path", { d })));
}

function fillIcons(root = document) {
  root.querySelectorAll("[data-icon]").forEach((slot) => {
    slot.replaceWith(icon(slot.dataset.icon));
  });
}

// A button that shows only an icon. Its name is read aloud and shown on hover.
function iconButton(name, label, onclick, extra = {}) {
  return h("button", { type: "button", class: "icon-button", "aria-label": label, "data-tip": label, onclick, ...extra }, icon(name));
}

// --- In-page confirmation ---------------------------------------------------
//
// Replaces the browser's own confirm box. Resolves true only when confirmed.

function askConfirm({ title, message, items = [], confirmLabel = t("OK"), cancelLabel = t("Cancel"), danger = false }) {
  const dialog = $("#confirm-dialog");
  $("#confirm-title").textContent = title;
  $("#confirm-message").textContent = message;
  const list = $("#confirm-list");
  list.replaceChildren(...items.map((text) => h("li", { text })));
  list.hidden = !items.length;
  const ok = $("#confirm-ok");
  ok.textContent = confirmLabel;
  ok.className = danger ? "primary danger-fill" : "primary";
  $("#confirm-cancel").textContent = cancelLabel;
  dialog.returnValue = "";
  dialog.showModal();
  $("#confirm-cancel").focus();
  return new Promise((resolve) => {
    dialog.addEventListener("close", () => resolve(dialog.returnValue === "ok"), { once: true });
  });
}

async function api(path, method = "GET", body) {
  const options = { method };
  if (body !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(t(data.error || "Request failed"));
    // Batch actions list the books that broke a rule.
    error.problems = data.problems || [];
    throw error;
  }
  return data;
}

let toastTimer;
function toast(message) {
  const box = $("#toast");
  box.replaceChildren(icon("check"), h("span", { text: message }));
  box.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { box.hidden = true; }, 5000);
}

const today = () => {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 10);
};
const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);
// A status like "read" as the reader sees it, in their language.
const statusName = (status) => tv(capitalize(status));
const num = (value) => Number(value).toLocaleString(locale());

function formatValue(value, metric) {
  if (value === null || value === undefined) return "–";
  if (metric === "avg_rating") return Number(value).toLocaleString(locale(), { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return num(value);
}

function metricUnit(value, metric) {
  if (metric === "books") return t(value === 1 ? "book" : "books");
  if (metric === "reads") return t(value === 1 ? "reading" : "readings");
  if (metric === "pages" || metric === "avg_pages") return t(value === 1 ? "page" : "pages");
  return "★";
}

// --- Navigation ------------------------------------------------------------

const VIEWS = ["dashboard", "library", "sagas", "challenges", "suggestions", "book"];

// The dashboard is the home page. A book's own page is #book/<id>.
function currentView() {
  const view = location.hash.slice(1);
  if (/^book\/\d+$/.test(view)) return "book";
  if (view === "suggestions" && !(state.meta && state.meta.suggestions_on)) return "dashboard";
  return VIEWS.includes(view) && view !== "book" ? view : "dashboard";
}

const currentBookId = () => Number(location.hash.split("/")[1]);
const goToBook = (book) => { location.hash = `#book/${book.id}`; };

function showView() {
  const view = currentView();
  for (const name of VIEWS) $("#" + name).hidden = name !== view;
  // A book's page belongs to the library.
  const section = view === "book" ? "library" : view;
  document.querySelectorAll("nav a").forEach((link) => {
    link.classList.toggle("active", link.dataset.view === section);
  });
  $('nav a[data-view="suggestions"]').hidden = !(state.meta && state.meta.suggestions_on);
  if (view !== "book") document.title = "Book Tracker";
  if (view === "dashboard") loadDashboard();
  else if (view === "sagas") renderSagas();
  else if (view === "book") renderBookPage();
  else if (view === "challenges") renderChallenges();
  else if (view === "suggestions") renderSuggestions();
  else renderLibrary();
}

async function refresh() {
  [state.books, state.meta] = await Promise.all([api("/api/books"), api("/api/meta")]);
  fillDatalists();
  fillFilterOptions();
  showView();
}

function fillDatalists() {
  form.elements.language.replaceChildren(
    h("option", { value: "", text: t("Not set") }),
    ...byLabel(state.meta.languages.map((value) => ({ value, label: tv(value) }))).map(({ value, label }) => h("option", { value, text: label })));
}

// Coming back to the tab brings in what changed elsewhere, like in another tab.
// The page is only drawn again if something did change, and never under an open
// dialog or panel, so nothing being written is lost.
async function refreshIfChanged() {
  const busy = () => document.hidden || !state.meta || recsAsking || openFloat || document.querySelector("dialog[open]");
  if (busy()) return;
  try {
    const [books, meta] = await Promise.all([api("/api/books"), api("/api/meta")]);
    if (busy() || JSON.stringify([books, meta]) === JSON.stringify([state.books, state.meta])) return;
    [state.books, state.meta] = [books, meta];
    fillDatalists();
    fillFilterOptions();
    showView();
  } catch {
    // The app may be closed. The next action says so.
  }
}

// --- Library ---------------------------------------------------------------

// When a book was last started, or added if it's pending. A book with no start
// date counts from when it was finished, and one with no dates has none.
function recentDate(book) {
  if (book.status === "pending") return book.created_at.slice(0, 10);
  const latest = (field) => book.readings.map((reading) => reading[field] || "").sort().pop() || "";
  return latest("started_on") || latest("finished_on");
}

// Dates and ratings are ranges with either end open. A book without the date
// or rating asked about is left out.
function inRanges(book) {
  const { from, to, min, max } = state.libRange;
  const date = from || to ? recentDate(book) : "";
  if ((from || to) && (!date || (from && date < from) || (to && date > to))) return false;
  if ((min || max) && (!book.rating || (min && book.rating < Number(min)) || (max && book.rating > Number(max)))) return false;
  return true;
}

// What each filter in the panel looks at. A book can have been read in several formats.
const FACETS = {
  genre: (book) => [book.genre],
  language: (book) => [book.language],
  format: (book) => book.readings.map((reading) => reading.format),
};

function matchesPicked(book) {
  return Object.entries(FACETS).every(([key, valuesOf]) => {
    const picked = state.libPicked[key];
    return !picked.size || valuesOf(book).some((value) => picked.has(value));
  });
}

const SORT_KEYS = {
  recent: recentDate,
  rating: (book) => book.rating || "",
  title: (book) => book.title,
  author: (book) => book.author || "",
  pages: (book) => book.pages || "",
  year: (book) => book.pub_year || "",
};
// Where each order starts: names from A, the rest from the latest or largest.
const SORT_DOWN_FIRST = ["recent", "rating", "pages", "year"];

// Books without the value asked about go last in both directions.
function sortBooks(books, { field, down }) {
  const keyOf = SORT_KEYS[field];
  const compare = (a, b) => (typeof a === "number" && typeof b === "number" ? a - b : String(a).localeCompare(String(b)));
  return [...books].sort((a, b) => {
    const [first, second] = [keyOf(a), keyOf(b)];
    if (first === "" || second === "") return (first === "") - (second === "");
    return down ? compare(second, first) : compare(first, second);
  });
}

// A list of choices to tick, several at once. Used by the library's filter
// panel and by the suggestions form.
function checkList(options, picked, onchange) {
  return h("div", { class: "check-list" }, ...options.map(({ value, label, count }) =>
    h("label", {},
      h("input", { type: "checkbox", checked: picked.has(value), onchange: (event) => {
        if (event.target.checked) picked.add(value);
        else picked.delete(value);
        onchange();
      } }),
      h("span", { text: label }),
      count === undefined ? null : h("span", { class: "check-count", text: num(count) }))));
}

function drawFilterSheet() {
  const books = state.books.filter(inCurrentTab);
  for (const [key, id] of [["genre", "#lib-genres"], ["language", "#lib-languages"], ["format", "#lib-formats"]]) {
    const counts = new Map();
    for (const book of books) for (const value of new Set(FACETS[key](book))) if (value) counts.set(value, (counts.get(value) || 0) + 1);
    // One ticked before stays in the list, so it can be unticked.
    for (const value of state.libPicked[key]) if (!counts.has(value)) counts.set(value, 0);
    $(id).replaceChildren(checkList(byLabel([...counts].map(([value, count]) => ({ value, count, label: tv(value) }))), state.libPicked[key], renderLibrary));
  }
  for (const key of ["from", "to", "min", "max"]) $(`#lib-${key}`).value = state.libRange[key];
}

function clearLibraryFilters() {
  for (const key of Object.keys(state.libRange)) state.libRange[key] = "";
  for (const picked of Object.values(state.libPicked)) picked.clear();
  drawFilterSheet();
  renderLibrary();
}

// The filters in use, each with its own way out.
function drawAppliedFilters() {
  const { from, to, min, max } = state.libRange;
  const applied = [];
  const range = (label, low, high, show, keys) => {
    if (!low && !high) return;
    const text = low && high ? `${show(low)} – ${show(high)}` : t(low ? "from {value}" : "up to {value}", { value: show(low || high) });
    applied.push([`${label}: ${text}`, () => keys.forEach((key) => { state.libRange[key] = ""; })]);
  };
  range(t("Date"), from, to, shortDate, ["from", "to"]);
  range(t("Rating"), min, max, (value) => formatValue(Number(value), "avg_rating"), ["min", "max"]);
  for (const picked of Object.values(state.libPicked)) for (const value of picked) applied.push([tv(value), () => picked.delete(value)]);
  $("#lib-filter-label").textContent = applied.length ? t("Filter ({n})", { n: applied.length }) : t("Filter");
  const box = $("#lib-applied");
  box.hidden = !applied.length;
  box.replaceChildren(...applied.map(([label, remove]) => h("button", {
    type: "button", "aria-label": t("Remove the filter {filter}", { filter: label }),
    onclick: () => { remove(); renderLibrary(); },
  }, label, icon("close"))),
  h("button", { type: "button", class: "ghost", text: t("Clear all"), onclick: clearLibraryFilters }));
}

function renderLibrary() {
  renderStatusTabs();

  // Ignores capitals and accents, so "circulo" finds "Círculo".
  const query = nameKey(state.libQuery);
  const visible = sortBooks(state.books
    .filter(inCurrentTab)
    .filter(inRanges)
    .filter(matchesPicked)
    .filter((book) => !query || nameKey(`${book.title} ${book.author || ""} ${book.saga || ""}`).includes(query)), state.libSort);

  drawAppliedFilters();
  const direction = $("#lib-direction");
  const directionText = t(state.libSort.down ? "Descending. Click for ascending." : "Ascending. Click for descending.");
  direction.classList.toggle("down", state.libSort.down);
  direction.dataset.tip = directionText;
  direction.setAttribute("aria-label", directionText);
  $("#filter-done").textContent = t(visible.length === 1 ? "See 1 book" : "See {n} books", { n: num(visible.length) });

  const pages = visible.reduce((sum, book) => sum + (book.pages || 0), 0);
  $("#lib-summary").textContent = visible.length
    ? t(visible.length === 1 ? "{n} book · {pages} pages" : "{n} books · {pages} pages", { n: num(visible.length), pages: num(pages) })
    : "";
  // Books that leave the view are unchecked, so an action never reaches a book you can't see.
  state.visibleIds = visible.map((book) => book.id);
  const inView = new Set(state.visibleIds);
  for (const id of state.selected) if (!inView.has(id)) state.selected.delete(id);
  $("#book-list").replaceChildren(...visible.map(bookRow));
  updateSelection();

  const empty = $("#lib-empty");
  empty.hidden = visible.length > 0;
  empty.textContent = t(state.books.length ? "No books match this view." : "Your library is empty. Add your first book to get started.");
}

// --- Selecting several books ---------------------------------------------------

function selectedBooks() {
  return state.books.filter((book) => state.selected.has(book.id));
}

function updateSelection() {
  const count = state.selected.size;
  const all = $("#select-all");
  all.disabled = !state.visibleIds.length;
  all.checked = count > 0 && count === state.visibleIds.length;
  all.indeterminate = count > 0 && count < state.visibleIds.length;
  $("#selection-bar").hidden = count === 0;
  $("#selection-count").textContent = t("{n} selected", { n: num(count) });
  document.querySelectorAll("#book-list .book").forEach((row) => {
    row.classList.toggle("selected", state.selected.has(Number(row.dataset.id)));
  });
}

function toggleBook(id, checked) {
  if (checked) state.selected.add(id);
  else state.selected.delete(id);
  updateSelection();
}

function selectAllVisible(checked) {
  for (const id of state.visibleIds) {
    if (checked) state.selected.add(id);
    else state.selected.delete(id);
  }
  document.querySelectorAll("#book-list .book-check").forEach((box) => { box.checked = checked; });
  updateSelection();
}

function clearSelection() {
  state.selected.clear();
  renderLibrary();
}

// The first few titles and "and 9 more", so a confirmation shows what it is about.
function someTitles(books, shown = 3) {
  const names = books.slice(0, shown).map((book) => book.title);
  return books.length > shown ? [...names, t("and {n} more", { n: num(books.length - shown) })] : names;
}

async function deleteSelected() {
  const books = selectedBooks();
  if (!books.length) return;
  const several = books.length > 1;
  const confirmed = await askConfirm({
    title: several ? t("Delete {n} books?", { n: num(books.length) }) : t("Delete this book?"),
    message: several ? t("These books and their readings will be removed. This can't be undone.") : t("“{title}” and its readings will be removed. This can't be undone.", { title: books[0].title }),
    items: several ? someTitles(books, 5) : [],
    confirmLabel: several ? t("Delete {n} books", { n: num(books.length) }) : t("Delete book"),
    danger: true,
  });
  if (!confirmed) return;
  try {
    const { deleted } = await api("/api/books/batch/delete", "POST", { ids: books.map((book) => book.id) });
    state.selected.clear();
    toast(t(deleted === 1 ? "Deleted 1 book." : "Deleted {n} books.", { n: num(deleted) }));
  } catch (error) {
    toast(error.message);
  }
  await refresh();
}

const batchForm = $("#batch-form");
const BATCH_HINTS = {
  read: "Fills in the finish date of each book's unfinished reading, or adds a reading to books with none. Leave it empty to change only the status, but books without a finish date don't appear in charts by month or year.",
  reading: "Books without an unfinished reading get one starting today.",
  pending: "Start and finish dates are kept, as a record of past readings.",
};

function openBatchDialog() {
  const count = state.selected.size;
  if (!count) return;
  batchForm.reset();
  batchForm.elements.finished_on.max = today();
  $("#batch-title").textContent = t(count === 1 ? "Change status of 1 book" : "Change status of {n} books", { n: num(count) });
  showBatchProblems([]);
  batchStatusChanged();
  $("#batch-dialog").showModal();
}

function batchStatusChanged() {
  const status = batchForm.elements.status.value;
  $("#batch-date").hidden = status !== "read";
  const already = selectedBooks().filter((book) => book.status === status).length;
  const notes = [t(BATCH_HINTS[status])];
  if (already) notes.push(t(already === 1 ? "1 already has this status and won't change." : "{n} already have this status and won't change.", { n: num(already) }));
  $("#batch-hint").textContent = status ? notes.join(" ") : "";
  showBatchProblems([]);
}

let batchProblems = [];

function showBatchProblems(problems, message) {
  batchProblems = problems;
  const box = $("#batch-problems");
  box.hidden = !problems.length;
  $("#batch-skip").hidden = !problems.length || problems.length >= state.selected.size;
  if (!problems.length) return box.replaceChildren();
  const shown = 8;
  const items = problems.slice(0, shown).map((problem) =>
    h("li", {}, h("strong", { text: problem.title }), ` · ${problem.error}`));
  if (problems.length > shown) items.push(h("li", { text: t("and {n} more", { n: num(problems.length - shown) }) }));
  box.replaceChildren(h("p", { text: message }), h("ul", {}, ...items));
}

function showBatchError(message) {
  showBatchProblems([]);
  const box = $("#batch-problems");
  box.replaceChildren(h("p", { text: message }));
  box.hidden = false;
}

async function applyBatchStatus(event) {
  if (event) event.preventDefault();
  const status = batchForm.elements.status.value;
  if (!status) {
    showBatchError(t("Choose the new status first."));
    return;
  }
  const body = { ids: [...state.selected], status };
  if (status === "read" && batchForm.elements.finished_on.value) body.finished_on = batchForm.elements.finished_on.value;
  try {
    const { updated, unchanged } = await api("/api/books/batch/status", "POST", body);
    $("#batch-dialog").close();
    state.selected.clear();
    const vars = { n: num(updated), status: statusName(status), kept: num(unchanged) };
    toast(t(unchanged ? "Marked {n} as {status}, {kept} already had it." : "Marked {n} as {status}.", vars));
    await refresh();
  } catch (error) {
    if (error.problems && error.problems.length) showBatchProblems(error.problems, `${error.message}:`);
    else showBatchError(error.message);
  }
}

// Unchecks the books that broke a rule and tries again with the rest.
async function skipBatchProblems() {
  for (const problem of batchProblems) state.selected.delete(problem.id);
  renderLibrary();
  const count = state.selected.size;
  $("#batch-title").textContent = t(count === 1 ? "Change status of 1 book" : "Change status of {n} books", { n: num(count) });
  await applyBatchStatus();
}

function inCurrentTab(book) {
  if (state.libStatus === "all") return true;
  return state.libStatus === "review" ? Boolean(book.needs_review) : book.status === state.libStatus;
}

function renderStatusTabs() {
  const counts = { all: state.books.length, review: state.books.filter((book) => book.needs_review).length };
  for (const status of state.meta.statuses) {
    counts[status] = state.books.filter((book) => book.status === status).length;
  }
  const tabs = ["all", ...state.meta.statuses, "review"].map((status) => h("button", {
    text: `${status === "review" ? t("To review") : status === "all" ? t("All") : statusName(status)} ${counts[status]}`,
    "aria-pressed": String(state.libStatus === status),
    onclick: () => { state.libStatus = status; renderLibrary(); },
  }));
  $("#status-tabs").replaceChildren(...tabs);
}

// A book without a cover gets a plain drawn one: its initial on a warm tone,
// the tone chosen from the title so the same book always looks the same.
function drawnCover(title) {
  const text = (title || "").trim();
  let hash = 0;
  for (const char of text) hash = (hash * 31 + char.codePointAt(0)) % 9973;
  const initial = text ? [...text.replace(/^(the|el|la|los|las|un|una|a|o|os|as)\s+/i, "")][0].toUpperCase() : "";
  return h("div", { class: `cover drawn tone-${hash % TRACKER_TONES}`, "aria-hidden": "true" }, h("span", { text: initial }));
}

function coverImage(url, title) {
  if (!url) return drawnCover(title);
  const image = h("img", { class: "cover", src: url, alt: "", loading: "lazy" });
  image.addEventListener("error", () => image.replaceWith(drawnCover(title)));
  return image;
}

// One line of facts, a row of tags, and the latest reading. Everything else
// is on the book's own page.
function bookRow(book) {
  const facts = [book.author, book.pub_year, book.pages ? t("{n} pages", { n: num(book.pages) }) : null].filter(Boolean).join(" · ");
  const tags = [tv(book.genre), sagaText(book), tv(book.language)].filter(Boolean);
  const history = readingSummary(book);

  const statusSelect = h("select", {
    "aria-label": t("Status of {title}", { title: book.title }),
    onchange: (event) => changeStatus(book, event.target.value),
  }, ...statusOptions(book.status));

  const check = h("input", {
    type: "checkbox",
    class: "book-check",
    checked: state.selected.has(book.id),
    "aria-label": t("Select {title}", { title: book.title }),
    onchange: (event) => toggleBook(book.id, event.target.checked),
  });

  return h("li", { class: "book", "data-id": String(book.id) },
    check,
    h("a", { class: "cover-link", href: `#book/${book.id}`, tabIndex: -1, "aria-hidden": "true" }, coverImage(book.cover_url, book.title)),
    h("div", { class: "row-main" },
      h("div", { class: "book-line" },
        h("a", { class: "book-title", text: book.title, href: `#book/${book.id}` }),
        book.needs_review ? h("span", { class: "review-badge", text: t("To review") }) : null),
      facts ? h("div", { class: "book-meta" }, facts,
        book.author_nobel ? h("span", { class: "nobel-dot", "data-tip": t("Nobel Prize winner") }, icon("medal")) : null) : null,
      tags.length || history ? h("div", { class: "book-tags" },
        ...tags.map((tag) => h("span", { class: "tag", text: tag })),
        history ? h("span", { class: "book-history", text: history }) : null) : null),
    h("div", { class: "book-side-info" },
      book.rating ? h("span", { class: "rating" }, icon("star"), formatValue(book.rating, "avg_rating")) : h("span", { class: "rating no-rating" }),
      statusSelect));
}

// The statuses as options, in alphabetical order of the reader's language.
function statusOptions(selected) {
  return byLabel(state.meta.statuses.map((value) => ({ value, label: statusName(value) })))
    .map(({ value, label }) => h("option", { value, text: label, selected: value === selected }));
}

function originText(book) {
  const kind = book.origin && book.origin !== NO_ORIGIN ? tv(capitalize(book.origin)) : "";
  const detail = book.origin_detail === NO_ORIGIN ? null : book.origin_detail;
  if (!detail) return kind || null;
  return kind ? t("{kind} from {who}", { kind, who: detail }) : t("From {who}", { who: detail });
}

function readingSummary(book) {
  const finished = book.readings.filter((reading) => reading.finished_on);
  if (!finished.length) return null;
  const last = finished[finished.length - 1];
  const count = finished.length > 1
    ? t("Read {n} times, last on {date}", { n: finished.length, date: shortDate(last.finished_on) })
    : t("Finished {date}", { date: shortDate(last.finished_on) });
  return [count, last.place, tv(last.format)].filter(Boolean).join(" · ");
}

async function changeStatus(book, status) {
  const readings = book.readings.map((reading) => ({ ...reading }));
  const open = readings.find((reading) => !reading.finished_on);
  // Marking as read never makes up a finish date: the reader adds it if they know it.
  // Going back to "reading" on a finished book starts a re-read, also when the
  // past reading has no dates.
  const past = book.status === "read" && open && !open.started_on;
  if (status === "reading" && (!open || past)) readings.push({ started_on: today() });
  const updated = { ...book, status, readings };
  try {
    await api(`/api/books/${book.id}`, "PUT", updated);
  } catch (error) {
    toast(error.message);
  }
  await refresh();
}

// --- Challenges --------------------------------------------------------------
//
// A sticker album: one slot per Nobel laureate in Literature, oldest first.
// Reading a book by that author sticks its cover in the slot.

let nobelList = null;
let nobelLoading = false;
let albumFilter = "all";

const nameTokens = (name) => nameKey(name || "").replace(/[^\p{L}\p{N} ]+/gu, " ").split(" ").filter(Boolean);

// A book is by a laureate when the names match, ignoring accents, middle names
// in either direction and the order of nothing else. "Author B" matches
// "Author B" and a full name that contains it.
function writesAs(authorTokens, laureate) {
  if (!authorTokens.length) return false;
  const known = nameTokens(laureate.name);
  const full = nameTokens(laureate.full_name);
  const has = (words, inside) => words.every((word) => inside.includes(word));
  return has(known, authorTokens) || (authorTokens.length >= 2 && (has(authorTokens, full) || has(authorTokens, known)));
}

// Read books first, then the one being read, then any other.
const STICKER_ORDER = { read: 0, reading: 1, pending: 2, abandoned: 3 };

function laureateBooks(laureate, authors) {
  return state.books
    .filter((book) => writesAs(authors.get(book.id), laureate))
    .sort((a, b) => STICKER_ORDER[a.status] - STICKER_ORDER[b.status]);
}

async function loadNobelList(refresh) {
  if (nobelLoading) return;
  nobelLoading = true;
  try {
    nobelList = await api(`/api/challenges/nobel${refresh ? "?refresh=1" : ""}`);
  } catch (error) {
    nobelList = { error: error.message };
  } finally {
    nobelLoading = false;
  }
  if (currentView() === "challenges") renderChallenges();
}

function renderChallenges() {
  if (!nobelList && !nobelLoading) loadNobelList(false);
  $("#challenge-list").replaceChildren(nobelChallenge());
}

function stickerSlot(laureate, books) {
  const book = books[0];
  const read = book && book.status === "read";
  const number = h("span", { class: "sticker-number", text: String(laureate.year) });
  const caption = h("span", { class: "sticker-name", text: laureate.name });
  if (read) {
    const face = book.cover_url
      ? coverImage(book.cover_url)
      : h("div", { class: "sticker-cover" }, h("span", { class: "sticker-cover-title", text: book.title }), h("span", { class: "sticker-cover-author", text: book.author || "" }));
    face.classList.add("sticker-face");
    // Each sticker sits a little crooked, as if stuck by hand. The tilt comes from the year, so it stays put.
    const tilt = (((laureate.year * 37) % 7) - 3) * 0.45;
    return h("a", { class: "sticker filled", href: `#book/${book.id}`, "data-tip": book.title, style: `--tilt:${tilt}deg`,
      "aria-label": t("{year}, {name}: read “{title}”", { year: laureate.year, name: laureate.name, title: book.title }) },
      face, h("span", { class: "sticker-label" }, number, caption));
  }
  const note = book ? h("span", { class: `sticker-note status-${book.status}`, text: statusName(book.status) }) : null;
  return h(book ? "a" : "div", {
    class: "sticker open", ...(book ? { href: `#book/${book.id}`, "data-tip": book.title } : {}),
    "aria-label": book ? t("{year}, {name}: “{title}”, {status}", { year: laureate.year, name: laureate.name, title: book.title, status: statusName(book.status) })
      : t("{year}, {name}: not read yet", { year: laureate.year, name: laureate.name }),
  }, h("span", { class: "sticker-year", text: String(laureate.year) }), note, caption);
}

function nobelChallenge() {
  const head = h("div", { class: "challenge-head" },
    h("div", {},
      h("h3", { text: t("A book by every Nobel laureate in Literature") }),
      h("p", { class: "muted", text: t("Read at least one book by each winner. Each one you read sticks its cover in the album.") })));
  if (!nobelList || nobelLoading) {
    return h("section", { class: "card challenge" }, head, h("p", { class: "chart-empty", text: t("Getting the list of laureates…") }));
  }
  if (nobelList.error) {
    return h("section", { class: "card challenge" }, head, h("p", { class: "chart-empty", text: t("Couldn't get the list of laureates: {error}", { error: t(nobelList.error) }) }),
      h("button", { type: "button", class: "secondary", text: t("Try again"), onclick: () => loadNobelList(true) }));
  }
  const authors = new Map(state.books.map((book) => [book.id, nameTokens(book.author)]));
  const slots = nobelList.items.map((laureate) => ({ laureate, books: laureateBooks(laureate, authors) }));
  const done = slots.filter((slot) => slot.books[0] && slot.books[0].status === "read").length;
  const total = slots.length;
  const shown = slots.filter((slot) => {
    const read = slot.books[0] && slot.books[0].status === "read";
    return albumFilter === "all" || (albumFilter === "read" ? read : !read);
  });
  const tab = (id, label, count) => h("button", {
    type: "button", "aria-pressed": String(albumFilter === id), text: `${label} ${num(count)}`,
    onclick: () => { albumFilter = id; renderChallenges(); },
  });
  return h("section", { class: "card challenge" },
    head,
    h("div", { class: "challenge-progress" },
      h("p", {}, h("strong", { text: num(done) }), ` ${t("of {total} laureates read", { total: num(total) })}`),
      h("div", { class: "saga-progress", role: "img", "aria-label": t("{done} of {total} laureates read", { done, total }) },
        h("div", { class: "saga-progress-bar", style: `width:${total ? (done / total) * 100 : 0}%` }))),
    h("div", { class: "challenge-bar" },
      h("div", { class: "tabs", role: "group", "aria-label": t("Show") },
        tab("all", t("All"), total), tab("read", t("Already read"), done), tab("missing", t("Missing"), total - done))),
    shown.length
      ? h("div", { class: "album" }, ...shown.map((slot) => stickerSlot(slot.laureate, slot.books)))
      : h("p", { class: "chart-empty", text: t(albumFilter === "read" ? "None read yet. The first one is waiting." : "All read. Congratulations!") }),
    h("p", { class: "saga-source" }, t("List from the Nobel Prize, checked {date}. ", { date: shortDate(nobelList.fetched_at) }),
      h("button", { type: "button", class: "ghost saga-refresh", text: t("Refresh"), onclick: () => loadNobelList(true) })));
}

// --- What to read ------------------------------------------------------------
//
// Suggestions from Claude, asked for only when the button is pressed. The last
// ones stay until the next request, and dismissed ones never come back.

const recForm = $("#rec-form");
let recs = null;
let recsLoading = false;
let recsAsking = false;

const REC_MODES = [
  { id: "taste", label: "Based on my reading", hint: "Three safe bets and three to explore, from what you have read and how you rated it." },
  { id: "similar", label: "Like one book", hint: "Books close to one you choose." },
  { id: "trends", label: "What's trending", hint: "What people are reading and talking about now. Claude searches the web." },
  { id: "surprise", label: "Surprise me", hint: "Nothing to do with what you usually read." },
];
const REC_LENGTHS = [
  { id: "short", label: "Short, under 250 pages" },
  { id: "medium", label: "Medium, 250 to 450 pages" },
  { id: "long", label: "Long, over 450 pages" },
];
const REC_PRIVACY = {
  taste: "When you press the button, Claude gets the title, author, genre, language, rating, finish date and notes of the books you have read, and the title and author of the rest. The phrases, places and who gave you each book are never sent.",
  similar: "When you press the button, Claude gets the title, author, genre, language, rating, finish date and notes of the book you choose, and nothing about the others.",
  other: "When you press the button, Claude gets only what you ask for here, and nothing about your books. The ones you already have are taken out afterwards, on this computer.",
};
const recChoice = { mode: "taste", genres: new Set(), lengths: new Set() };

// Where to get a book. The shops open on a search for this title and author.
// Free copies are added only when Open Library knows one of this very book.
const freeCopies = new Map();
let freeQueue = Promise.resolve();

function placesToGet({ title, original_title: original, author, ol_key: olKey }) {
  const both = encodeURIComponent([title, author].filter(Boolean).join(" "));
  const link = (href, label, tip) => h("a", { href, target: "_blank", rel: "noopener noreferrer", "data-tip": tip, text: label });
  const box = h("div", { class: "get-links" },
    link(`https://www.amazon.es/s?k=${both}&i=stripbooks`, "Amazon", t("Look for this book on Amazon")),
    link(`https://www.casadellibro.com/?query=${both}`, "Casa del Libro", t("Look for this book in Casa del Libro")));
  const params = new URLSearchParams({ title, original_title: original || "", author: author || "", ol_key: olKey || "" }).toString();
  if (!freeCopies.has(params)) {
    // One at a time, so a page full of books isn't a burst of requests.
    freeQueue = freeQueue.then(() => api(`/api/lookup/free?${params}`)).catch(() => []);
    freeCopies.set(params, freeQueue);
  }
  freeCopies.get(params).then((links) => box.append(...links.map(({ name, url }) =>
    link(url, name, t(name === "Open Library" ? "Read or borrow this book online, free" : "Download this book free, usually in English")))));
  return box;
}

// A dropdown with several choices ticked at once.
function openChecks(button, groups, picked) {
  if (openFloat && openFloat.anchor === button) { closeFloat(); return; }
  const name = button.parentElement.firstElementChild.textContent;
  const panel = h("div", { class: "combo-panel checks-panel", role: "dialog", "aria-label": name },
    h("div", { class: "checks-body" }, ...groups.map(({ label, options }) => h("div", {},
      label ? h("p", { class: "combo-group", text: label }) : null,
      checkList(options, picked, renderSuggestionForm)))),
    h("div", { class: "date-foot" },
      h("button", { type: "button", class: "ghost", text: t("Clear"), onclick: () => {
        picked.clear();
        panel.querySelectorAll("input").forEach((box) => { box.checked = false; });
        renderSuggestionForm();
      } }),
      h("button", { type: "button", class: "ghost", text: t("Done"), onclick: () => closeFloat(true) })));
  panel.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); closeFloat(true); }
  });
  showFloat(button, panel, () => button.setAttribute("aria-expanded", "false"));
  button.setAttribute("aria-expanded", "true");
  panel.querySelector("input").focus();
}

function openGenreChecks() {
  openChecks($("#rec-genres"), Object.entries(state.meta.genre_options).map(([category, genres]) => ({
    label: tv(category), options: byLabel(genres.map((value) => ({ value, label: tv(value) }))),
  })), recChoice.genres);
}

function openLengthChecks() {
  openChecks($("#rec-lengths"), [{ options: REC_LENGTHS.map(({ id, label }) => ({ value: id, label: t(label) })) }], recChoice.lengths);
}

function renderSuggestionForm() {
  const modes = $("#rec-modes");
  // Drawing the choices again would lose the keyboard's place.
  const at = [...modes.children].indexOf(document.activeElement);
  modes.replaceChildren(...REC_MODES.map(({ id, label }) => h("button", {
    type: "button", "aria-pressed": String(recChoice.mode === id), text: t(label),
    onclick: () => { recChoice.mode = id; renderSuggestionForm(); },
  })));
  if (at >= 0) modes.children[at].focus();
  const summary = (button, labels, none) => button.replaceChildren(
    h("span", { class: "combo-text", text: labels.length > 3 ? t("{n} chosen", { n: labels.length }) : labels.join(", ") || none }), icon("down"));
  summary($("#rec-genres"), [...recChoice.genres].map(tv), t("Any genre"));
  summary($("#rec-lengths"), REC_LENGTHS.filter(({ id }) => recChoice.lengths.has(id)).map(({ label }) => t(label).split(",")[0]), t("Any length"));
  $("#rec-privacy").textContent = `${t(REC_MODES.find(({ id }) => id === recChoice.mode).hint)} ${t(REC_PRIVACY[recChoice.mode] || REC_PRIVACY.other)}`;
  $("#rec-book-field").hidden = recChoice.mode !== "similar";
  const books = $("#rec-book");
  const chosen = books.value;
  books.replaceChildren(h("option", { value: "", text: t("Choose a book") }),
    ...sortBooks(state.books, { field: "title", down: false }).map((book) => h("option", { value: String(book.id), text: book.author ? `${book.title} · ${book.author}` : book.title })));
  books.value = state.books.some((book) => String(book.id) === chosen) ? chosen : "";
}

// A clock whose hands turn while Claude chooses, with the seconds so far.
let waitTimer = null;

function showWait(waiting) {
  clearInterval(waitTimer);
  const box = $("#rec-wait");
  box.hidden = !waiting;
  if (!waiting) return;
  const started = Date.now();
  const web = recChoice.mode === "trends";
  // Hidden from screen readers, which would read out every second.
  const seconds = h("p", { class: "muted small", "aria-hidden": "true" });
  const tick = () => { seconds.textContent = t("{n} seconds", { n: Math.round((Date.now() - started) / 1000) }); };
  tick();
  waitTimer = setInterval(tick, 1000);
  box.replaceChildren(
    s("svg", { viewBox: "0 0 64 64", class: "rec-clock", "aria-hidden": "true" },
      s("circle", { cx: 32, cy: 32, r: 28 }),
      ...[0, 90, 180, 270].map((turn) => s("line", { x1: 32, y1: 8, x2: 32, y2: 12, transform: `rotate(${turn} 32 32)` })),
      s("line", { x1: 32, y1: 32, x2: 32, y2: 20, class: "rec-hour" }),
      s("line", { x1: 32, y1: 32, x2: 32, y2: 14, class: "rec-minute" })),
    h("div", {},
      h("p", { class: "rec-wait-title", text: t("Claude is choosing your books…") }),
      h("p", { class: "muted small", text: t(web ? "It is searching the web, and then each book is checked in the catalogs. It can take a couple of minutes."
        : "Then each book is checked in the catalogs. It usually takes under a minute.") }),
      seconds));
}

async function loadSuggestions() {
  if (recsLoading) return;
  recsLoading = true;
  try {
    recs = await api("/api/recommendations");
  } catch (error) {
    toast(error.message);
  } finally {
    recsLoading = false;
  }
  if (recs && currentView() === "suggestions") renderSuggestions();
}

async function askForSuggestions(event) {
  event.preventDefault();
  if (recsAsking) return;
  const problem = $("#rec-error");
  problem.hidden = true;
  const bookId = Number($("#rec-book").value) || null;
  if (recChoice.mode === "similar" && !bookId) {
    problem.textContent = t("Choose the book the suggestions should be like");
    problem.hidden = false;
    return;
  }
  recsAsking = true;
  $("#rec-ask").disabled = true;
  showWait(true);
  try {
    recs = await api("/api/recommendations", "POST", {
      mode: recChoice.mode, book_id: bookId, mood: recForm.elements.mood.value,
      genres: [...recChoice.genres], lengths: [...recChoice.lengths], interface: LANG,
    });
    if (currentView() === "suggestions") renderSuggestions();
    else toast(t("Your suggestions are ready in What to read."));
  } catch (error) {
    problem.textContent = error.message;
    problem.hidden = false;
  } finally {
    recsAsking = false;
    $("#rec-ask").disabled = !(recs && recs.available);
    showWait(false);
  }
}

// Keeps, dismisses or restores a suggestion, then shows the lists as saved.
async function answerSuggestion(item, action, message) {
  try {
    await api(`/api/recommendations/${action}`, "POST", { id: item.id });
    recs = await api("/api/recommendations");
    toast(t(message, { title: item.title }));
    if (action === "keep") await refresh();
    else if (currentView() === "suggestions") renderSuggestions();
  } catch (error) {
    toast(error.message);
  }
}

function suggestionCard(item) {
  const facts = [item.author, item.pub_year, item.pages ? t("{n} pages", { n: num(item.pages) }) : null].filter(Boolean).join(" · ");
  return h("li", { class: "card rec-card" },
    coverImage(item.cover_url, item.title),
    h("div", { class: "rec-text" },
      h("h4", { text: item.title }),
      h("p", { class: "book-meta", text: facts }),
      h("div", { class: "book-tags" },
        item.genre ? h("span", { class: "tag", text: tv(item.genre) }) : null,
        item.checked ? null : h("span", { class: "review-badge", "data-tip": t("The catalogs couldn't confirm this book, so check that it exists."), tabIndex: 0, text: t("Not checked") })),
      h("p", { class: "rec-reason", text: item.reason }),
      placesToGet(item),
      h("div", { class: "rec-actions" },
        h("button", { type: "button", class: "primary", text: t("I'm interested"), onclick: () => answerSuggestion(item, "keep", "Added “{title}” as Pending.") }),
        h("button", { type: "button", class: "secondary", text: t("Not interested"), onclick: () => answerSuggestion(item, "dismiss", "“{title}” won't be suggested again.") }))));
}

function suggestionGroup(mode, kind, title, hint) {
  const items = recs.suggestions.filter((item) => item.mode === mode && item.kind === kind);
  if (!items.length) return null;
  return h("section", { class: "rec-group" },
    h("h3", { text: t(title) }), h("p", { class: "muted small", text: t(hint) }),
    h("ul", { class: "rec-list" }, ...items.map(suggestionCard)));
}

function tasteCard() {
  const { text, edited } = recs.taste;
  const box = h("textarea", { rows: 8, maxLength: 1500, value: text, "aria-label": t("Your taste") });
  const save = async (value, message) => {
    try {
      recs.taste = await api("/api/recommendations/taste", "PUT", { text: value });
      toast(t(message));
      renderSuggestions();
    } catch (error) {
      toast(error.message);
    }
  };
  return h("section", { class: "card rec-taste" },
    h("h3", { text: t("Your taste") }),
    h("p", { class: "muted small", text: t(edited ? "In your own words. Claude follows this in every suggestion."
      : "What Claude sees in your books. Correct anything that's wrong and it will follow your version.") }),
    box,
    h("div", { class: "rec-actions" },
      h("button", { type: "button", class: "secondary", text: t("Save my version"), onclick: () => save(box.value, "Saved. The next suggestions will follow it.") }),
      edited ? h("button", { type: "button", class: "ghost", text: t("Let Claude write it again"), onclick: () => save("", "Claude will write it with the next suggestions.") }) : null));
}

function dismissedList() {
  if (!recs.dismissed.length) return null;
  return h("details", { class: "rec-dismissed" },
    h("summary", { text: t("Not interested · {n}", { n: num(recs.dismissed.length) }) }),
    h("ul", {}, ...recs.dismissed.map((item) => h("li", {}, `${item.title} · ${item.author} `,
      h("button", { type: "button", class: "ghost", text: t("Bring back"), onclick: () => answerSuggestion(item, "restore", "“{title}” is back in your suggestions.") })))));
}

function renderSuggestions() {
  renderSuggestionForm();
  if (!recs) {
    $("#rec-ask").disabled = true;
    loadSuggestions();
    return;
  }
  $("#rec-ask").disabled = recsAsking || !recs.available;
  if (!recs.available) {
    $("#rec-error").textContent = t("Claude Code isn't installed on this computer");
    $("#rec-error").hidden = false;
  }
  const groups = [
    suggestionGroup("taste", "safe", "Safe bets", "Close to what you rate highest."),
    suggestionGroup("taste", "explore", "To explore", "Something new, with a link to what you like."),
    ...REC_MODES.slice(1).map(({ id, label, hint }) => suggestionGroup(id, "explore", label, hint)),
  ].filter(Boolean);
  $("#rec-results").replaceChildren(...[
    ...(groups.length ? groups : [h("div", { class: "empty card", text: t("No suggestions yet. Press Suggest books to get some.") })]),
    // It only plays a part in suggestions based on the reader's books.
    recs.taste.text ? tasteCard() : null,
    dismissedList(),
  ].filter(Boolean));
}

// --- A book's own page -----------------------------------------------------

function detailRow(label, value) {
  if (value === null || value === undefined || value === "") return null;
  return h("div", { class: "detail" }, h("dt", { text: label }), h("dd", { text: String(value) }));
}

function readingDays(reading) {
  if (!reading.started_on || !reading.finished_on) return null;
  return Math.round((parseDay(reading.finished_on) - parseDay(reading.started_on)) / DAY_MS) + 1;
}

function readingItem(reading, index, read) {
  const days = readingDays(reading);
  let when;
  if (reading.started_on && reading.finished_on) when = `${shortDate(reading.started_on)} – ${shortDate(reading.finished_on)}`;
  else if (reading.finished_on) when = t("Finished {date}", { date: shortDate(reading.finished_on) });
  else if (reading.started_on) when = t(read ? "Started {date}, no finish date" : "Started {date}, not finished", { date: shortDate(reading.started_on) });
  else when = t("No dates");
  const extra = [days ? t(days === 1 ? "1 day" : "{n} days", { n: num(days) }) : null, reading.place, tv(reading.format)].filter(Boolean).join(" · ");
  return h("li", { class: "reading-item" },
    h("span", { class: "reading-index", text: String(index + 1) }),
    h("div", {}, h("div", { class: "reading-when", text: when }), extra ? h("div", { class: "muted", text: extra }) : null));
}

// Each star is filled as far as the rating reaches, so 4.5 shows four and a half.
function ratingStars(rating) {
  return h("span", { class: "stars", role: "img", "aria-label": t("Rated {rating} out of 5", { rating: formatValue(rating, "avg_rating") }) },
    ...Array.from({ length: 5 }, (_, i) => {
      const filled = Math.max(0, Math.min(1, rating - i));
      const top = h("span", { class: "star-fill", style: `width:${filled * 100}%` }, icon("star"));
      return h("span", { class: "star" }, icon("star"), top);
    }),
    h("span", { class: "stars-value", text: formatValue(rating, "avg_rating") }));
}

async function deleteFromPage(book) {
  const confirmed = await askConfirm({
    title: t("Delete this book?"),
    message: t("“{title}” and its readings will be removed. This can't be undone.", { title: book.title }),
    confirmLabel: t("Delete book"),
    danger: true,
  });
  if (!confirmed) return;
  try {
    await api(`/api/books/${book.id}`, "DELETE");
    location.hash = "#library";
    toast(t("Deleted “{title}”.", { title: book.title }));
    await refresh();
  } catch (error) {
    toast(error.message);
  }
}

function renderBookPage() {
  const page = $("#book-page");
  const book = state.books.find((item) => item.id === currentBookId());
  const back = h("a", { class: "back-link", href: "#library" }, icon("back"), t("Library"));
  if (!book) {
    page.replaceChildren(back, h("div", { class: "empty card", text: t("This book isn't in your library any more.") }));
    return;
  }
  document.title = `${book.title} · Book Tracker`;
  const status = h("select", {
    "aria-label": t("Status"),
    onchange: (event) => changeStatus(book, event.target.value),
  }, ...statusOptions(book.status));

  const saga = book.saga
    ? h("a", { class: "book-saga", href: "#sagas" }, book.saga_number === null ? book.saga : t("{saga} · Book {number}", { saga: book.saga, number: formatSagaNumber(book.saga_number) }))
    : null;
  const byline = [book.author, book.pub_year].filter(Boolean).join(", ");
  const finished = book.readings.filter((reading) => reading.finished_on).length;

  const details = [
    detailRow(t("Type"), tv(book.category)),
    detailRow(t("Genre"), tv(book.genre)),
    detailRow(t("Language"), tv(book.language)),
    detailRow(t("Pages"), book.pages ? num(book.pages) : null),
    detailRow(t("Published"), book.pub_year),
    detailRow(t("Author's country"), book.country),
    detailRow(t("Nobel Prize"), book.author_nobel === null ? null : t(book.author_nobel ? "Yes" : "No")),
    detailRow(t("How it came to me"), originText(book)),
    detailRow(t("ISBN"), book.isbn),
  ].filter(Boolean);

  // One card that fits on screen: actions top right, the book on the left,
  // its readings and notes in a column on the right.
  const readings = book.readings.length
    ? h("ol", { class: "reading-items" }, ...book.readings.map((reading, index) => readingItem(reading, index, book.status === "read")))
    : h("p", { class: "muted small", text: t("No readings yet. Use Edit to add when you started and finished it.") });
  page.replaceChildren(
    h("div", { class: "sheet-bar" },
      back,
      h("div", { class: "sheet-actions" },
        h("label", { class: "status-change" }, h("span", { class: "visually-hidden", text: t("Status") }), status),
        h("button", { type: "button", class: "primary", onclick: () => openBookDialog(book) }, icon("edit"), t("Edit")),
        iconButton("trash", t("Delete this book"), () => deleteFromPage(book), { class: "icon-button danger" }))),
    h("article", { class: "book-sheet" },
      h("div", { class: "book-main" },
        h("div", { class: "book-top" },
          h("div", { class: "book-cover" }, coverImage(book.cover_url, book.title)),
          h("div", { class: "book-heading" },
            saga,
            h("h2", { text: book.title }),
            byline ? h("p", { class: "book-byline" }, t("by {author}", { author: byline }),
              book.author_nobel ? h("span", { class: "nobel-badge", "data-tip": t("Nobel Prize winner") }, icon("medal"), t("Nobel Prize")) : null) : null,
            h("div", { class: "book-badges" },
              h("span", { class: `status-pill status-${book.status}`, text: statusName(book.status) }),
              book.rating ? ratingStars(book.rating) : null,
              finished > 1 ? h("span", { class: "muted small", text: t("Read {n} times", { n: num(finished) }) }) : null,
              book.needs_review ? h("span", { class: "review-badge", text: t("To review") }) : null),
            book.quote ? h("blockquote", { class: "book-quote-large", text: `“${book.quote}”` }) : null)),
        details.length
          ? h("dl", { class: "details" }, ...details)
          : h("p", { class: "muted small details-empty", text: t("No details yet. Use Edit to add them.") }),
        h("section", { class: "book-notes book-synopsis" }, h("h3", { class: "side-title", text: t("Synopsis") }),
          book.synopsis
            ? h("p", { text: book.synopsis })
            : h("button", { type: "button", class: "secondary synopsis-button", onclick: (event) => synopsisIntoBook(book, event.currentTarget) }, icon("download"), t("Get a synopsis")))),
      h("aside", { class: "book-side" },
        h("section", {},
          h("h3", { class: "side-title", text: book.readings.length > 1 ? t("Readings · {n}", { n: book.readings.length }) : t("Readings") }),
          readings),
        h("section", {}, h("h3", { class: "side-title", text: t("Where to get it") }), placesToGet(book)),
        h("section", { class: "book-notes" }, h("h3", { class: "side-title", text: t("Notes") }),
          book.notes ? h("p", { text: book.notes }) : h("p", { class: "muted small", text: t("No notes yet.") })))));
}

// --- Synopses ------------------------------------------------------------------
//
// A short description from the catalogs, to remember what a book is about,
// handy for the ones still pending. It has its own place and never touches the notes.

function fetchSynopsis({ title, author, ol_key: olKey }) {
  const params = new URLSearchParams({ title });
  if (author) params.set("author", author);
  if (olKey) params.set("ol_key", olKey);
  return api(`/api/lookup/synopsis?${params}`);
}

// In the edit form. One that's already there is only replaced after asking.
// Like the saga lookup, an answer for a dialog that has since been closed or
// opened on another book is dropped.
let synopsisToken = 0;

async function synopsisIntoForm() {
  const status = $("#synopsis-status");
  const title = form.elements.title.value.trim();
  if (!title) {
    status.textContent = t("Add a title first.");
    return;
  }
  const button = $("#get-synopsis");
  const token = ++synopsisToken;
  button.disabled = true;
  status.textContent = t("Looking for a synopsis…");
  try {
    // The catalog key only helps while the title is still the one it belongs to.
    const base = picked || state.editingBook || {};
    const olKey = base.ol_key && nameKey(base.title || "") === nameKey(title) ? base.ol_key : null;
    const { synopsis, source, note } = await fetchSynopsis({ title, author: form.elements.author.value.trim(), ol_key: olKey });
    if (token !== synopsisToken) return;
    if (!synopsis) {
      status.textContent = note ? t(note) : t("No synopsis found for this book. You can write one yourself.");
      return;
    }
    const written = form.elements.synopsis.value.trim();
    if (written && written !== synopsis && !(await askConfirm({
      title: t("Replace the synopsis?"),
      message: t("This book already has one. Your notes stay as they are."),
      confirmLabel: t("Replace"),
    }))) {
      status.textContent = "";
      return;
    }
    if (token !== synopsisToken) return;
    form.elements.synopsis.value = synopsis;
    status.textContent = t("Synopsis from {source}. Check it before saving.", { source });
  } catch (error) {
    if (token === synopsisToken) status.textContent = t("{error}. You can write one yourself.", { error: error.message });
  } finally {
    if (token === synopsisToken) button.disabled = false;
  }
}

// On the book's page: saved straight away, only when the book has none.
// The book is read again after the wait, so a change saved meanwhile is kept,
// and nothing is written if a synopsis was added in the meantime.
async function synopsisIntoBook(book, button) {
  button.disabled = true;
  try {
    const { synopsis, source, note } = await fetchSynopsis(book);
    if (!synopsis) {
      toast(note ? t(note) : t("No synopsis found for this book. You can write one yourself."));
      return;
    }
    await refresh();
    const current = state.books.find((item) => item.id === book.id);
    if (!current) return;
    if (current.synopsis) return;
    await api(`/api/books/${book.id}`, "PUT", { ...current, synopsis });
    toast(t("Synopsis from {source} saved.", { source }));
    await refresh();
  } catch (error) {
    toast(error.message);
  } finally {
    button.disabled = false;
  }
}

// --- Book dialog -----------------------------------------------------------

const form = $("#book-form");
let lookupToken = 0;
let picked = null;
// True or false once known. Null means the author hasn't been looked up.
let nobelState = null;

function setField(name, value) {
  form.elements[name].value = value === null || value === undefined ? "" : value;
}

function setNobel(value) {
  nobelState = value;
  form.elements.author_nobel.checked = Boolean(value);
}

// Only the chosen type's genres are offered, or all of them, grouped, if no type is set.
function fillGenreOptions(selected) {
  const groups = state.meta.genre_options;
  const category = form.elements.category.value;
  const option = (value) => h("option", { value, text: tv(value) });
  const sorted = (genres) => [...genres].sort((a, b) => tv(a).localeCompare(tv(b)));
  const choices = category
    ? sorted(groups[category]).map(option)
    : Object.entries(groups).map(([label, genres]) => h("optgroup", { label: tv(label) }, ...sorted(genres).map(option)));
  form.elements.genre.replaceChildren(h("option", { value: "", text: t("Not set") }), ...choices);
  setField("genre", selected);
}

function setDetailNone(isNone) {
  const input = form.elements.origin_detail;
  $("#no-origin-detail").checked = isNone;
  input.disabled = isNone;
  input.placeholder = isNone ? tv("None") : " ";
  if (isNone) input.value = "";
}

function originChanged() {
  const box = $("#no-origin-detail");
  if (form.elements.origin.value === NO_ORIGIN) {
    box.disabled = true;
    setDetailNone(true);
  } else if (box.disabled) {
    // It was only None because the answer above was, so it's open again.
    box.disabled = false;
    setDetailNone(false);
  }
}

function genreChanged() {
  const genre = form.elements.genre.value;
  if (!genre || form.elements.category.value) return;
  const groups = state.meta.genre_options;
  setField("category", Object.keys(groups).find((name) => groups[name].includes(genre)));
  fillGenreOptions(genre);
}

function authorChanged() {
  const name = form.elements.author.value.trim();
  setNobel(null);
  if (name) {
    lookUpAuthor(name);
  } else {
    lookupToken++;
    $("#lookup-status").textContent = "";
  }
}

// What the form held when it was opened, to know if anything would be lost.
let formAtStart = "";
const formContent = () => JSON.stringify(bookFromForm());
const hasUnsavedChanges = () => $("#book-dialog").open && formContent() !== formAtStart;

// Every way out of the form without saving comes through here.
async function leaveBookDialog() {
  if ($("#confirm-dialog").open) return;
  if (hasUnsavedChanges() && !(await askConfirm({
    title: t("Leave without saving?"),
    message: t("What you changed in this book will be lost."),
    confirmLabel: t("Leave without saving"),
    cancelLabel: t("Keep editing"),
    danger: true,
  }))) return;
  $("#book-dialog").close();
}

function openBookDialog(book) {
  state.editingBook = book;
  lookupToken++;
  form.reset();
  $("#form-error").hidden = true;
  $("#lookup-results").replaceChildren();
  $("#lookup-status").textContent = "";
  $("#lookup-q").value = "";
  $("#dialog-title").textContent = t(book ? "Edit book" : "Add book");
  // The catalog search is always there, also for saved books. It only runs by
  // itself for books still to review, which arrive with little more than a title.
  const needsDetails = Boolean(book && book.needs_review);
  $("#lookup-form").hidden = false;
  $("#delete-book").hidden = !book;
  picked = null;
  if (book) {
    for (const field of form.elements) {
      if (field.name && field.type !== "checkbox") setField(field.name, book[field.name]);
    }
  }
  fillGenreOptions(book ? book.genre : null);
  setNobel(book ? book.author_nobel : null);
  setDetailNone(Boolean(book) && book.origin_detail === NO_ORIGIN);
  $("#no-origin-detail").disabled = form.elements.origin.value === NO_ORIGIN;
  $("#readings-list").replaceChildren();
  if (book) book.readings.forEach(addReadingRow);
  sagaToken++;
  synopsisToken++;
  $("#detect-saga").disabled = false;
  $("#get-synopsis").disabled = false;
  $("#synopsis-status").textContent = "";
  $("#saga-status").textContent = "";
  updateWarnings();
  formAtStart = formContent();
  $("#book-dialog").showModal();
  (book ? form.elements.title : $("#lookup-q")).focus();
  // Books saved before Nobel marking existed get checked when they are opened.
  if (book) $("#lookup-q").value = book.title;
  if (needsDetails) {
    searchCatalog();
  } else if (book && book.author && book.author_nobel === null) {
    lookUpAuthor(book.author);
  }
}

function titleChanged() {
  const title = form.elements.title.value.trim();
  if ($("#lookup-form").hidden || !title) return;
  $("#lookup-q").value = title;
  searchCatalog();
}

// CSS can spot every other empty field by itself, but not an empty date.
function markDate(input) {
  input.classList.toggle("unset", !input.value);
}

function addReadingRow(reading = {}) {
  const dateInput = (field) => {
    // The same limits the server enforces: nothing in the future or before 1900.
    const input = h("input", {
      type: "date", value: reading[field] || "", min: EARLIEST_DATE, max: today(),
      "data-field": field, oninput: () => markDate(input),
    });
    markDate(input);
    return input;
  };
  const place = h("input", { type: "text", value: reading.place || "", placeholder: " ", "data-field": "place", "data-suggest": "places", autocomplete: "off" });
  const format = h("select", { "data-field": "format" },
    h("option", { value: "", text: t("Not set") }),
    ...byLabel(state.meta.formats.map((value) => ({ value, label: tv(value) }))).map(({ value, label }) => h("option", { value, text: label, selected: value === reading.format })));
  const row = h("div", { class: "reading-row" },
    h("label", {}, t("Started"), dateInput("started_on")),
    h("label", {}, t("Finished"), dateInput("finished_on")),
    h("label", {}, t("Place"), place),
    h("label", {}, t("Format"), format),
    iconButton("close", t("Remove this reading"), () => { row.remove(); updateWarnings(); }));
  $("#readings-list").append(row);
  return row;
}

function readingsFromForm() {
  return [...document.querySelectorAll(".reading-row")].map((row) => {
    const reading = {};
    row.querySelectorAll("[data-field]").forEach((input) => { reading[input.dataset.field] = input.value || null; });
    return reading;
  }).filter((reading) => Object.values(reading).some(Boolean));
}

function runLookup(event) {
  event.preventDefault();
  searchCatalog();
}

async function searchCatalog() {
  const query = $("#lookup-q").value.trim();
  if (!query) return;
  const token = ++lookupToken;
  const status = $("#lookup-status");
  status.textContent = t("Searching…");
  $("#lookup-results").replaceChildren();
  try {
    const { results, notes } = await api(`/api/lookup/search?q=${encodeURIComponent(query)}`);
    if (token !== lookupToken) return;
    const prompt = state.editingBook ? t("Click the matching book to fill in its details.") : "";
    // A catalog that failed is mentioned, but the others' results still show.
    status.textContent = [results.length ? prompt : t("Nothing found. You can fill in the details below."), ...notes.map((note) => t(note))].filter(Boolean).join(" ");
    $("#lookup-results").replaceChildren(...results.map(resultRow));
  } catch (error) {
    if (token !== lookupToken) return;
    status.textContent = t("{error}. You can fill in the details below.", { error: error.message });
  }
}

function resultRow(result) {
  // The publisher and year tell one edition from another.
  const details = [result.author, result.pub_year, result.publisher, result.pages ? t("{n} pages", { n: num(result.pages) }) : null, result.source]
    .filter(Boolean).join(" · ");
  return h("li", {},
    h("button", { type: "button", class: "result", onclick: () => pickResult(result) },
      coverImage(result.cover_url, result.title),
      h("span", {},
        h("div", { class: "result-title", text: result.title }),
        h("div", { class: "result-meta", text: details }))));
}

async function pickResult(result) {
  picked = result;
  // An existing book keeps its title, because that is how the Kobo sync recognizes it.
  const fields = state.editingBook ? ["author", "pages", "pub_year"] : ["title", "author", "pages", "pub_year"];
  for (const field of fields) setField(field, result[field]);
  if (result.language && !form.elements.language.value) setField("language", result.language);
  setField("country", "");
  setNobel(null);
  $("#lookup-results").replaceChildren();
  form.elements.title.focus();
  // Spain's ISBN agency has pages and language only on the book's own page.
  if (result.spain_id) await fillSpainDetails(result);

  updateWarnings();
  // One Wikidata lookup at a time: the author first, then the saga.
  if (result.author) await lookUpAuthor(result.author);
  else $("#lookup-status").textContent = "";
  if (!form.elements.saga.value) detectSaga(true);
}

async function fillSpainDetails(result) {
  const status = $("#lookup-status");
  status.textContent = t("Getting the edition's details…");
  try {
    const { pages, language } = await api(`/api/lookup/spain?id=${encodeURIComponent(result.spain_id)}`);
    if (picked !== result) return;
    if (pages && !form.elements.pages.value) setField("pages", pages);
    if (language && !form.elements.language.value) setField("language", language);
    status.textContent = "";
  } catch (error) {
    if (picked === result) status.textContent = t("Couldn't get the number of pages for this edition. You can add it yourself.");
  }
}

// --- Warnings and sagas in the form -----------------------------------------

// Warnings don't stop saving: they point out something that is probably a mistake.
function updateWarnings() {
  const notes = [];
  const title = form.elements.title.value.trim();
  if (title) {
    const editing = state.editingBook ? state.editingBook.id : null;
    const twin = state.books.find((book) => book.id !== editing && nameKey(book.title) === nameKey(title));
    if (twin) notes.push(t("“{title}” is already in your library ({status}). Saving adds it a second time.", { title: twin.title, status: statusName(twin.status) }));
  }
  if (form.elements.status.value === "read" && !readingsFromForm().some((reading) => reading.finished_on)) {
    notes.push(t("Marked as Read without a finish date, so it won't appear in charts by month or year."));
  }
  const box = $("#form-warnings");
  box.replaceChildren(...notes.map((text) => h("div", { text })));
  box.hidden = !notes.length;
}

let sagaToken = 0;

async function detectSaga(automatic) {
  const title = form.elements.title.value.trim();
  const status = $("#saga-status");
  if (!title) {
    status.textContent = t("Add a title first.");
    return;
  }
  const token = ++sagaToken;
  const button = $("#detect-saga");
  button.disabled = true;
  status.textContent = t("Looking for a saga…");
  try {
    const { saga, number } = await api(`/api/lookup/saga?title=${encodeURIComponent(title)}`);
    if (token !== sagaToken) return;
    // When it runs by itself, it never replaces a saga the user already typed.
    if (!saga || (automatic && form.elements.saga.value)) {
      status.textContent = automatic ? "" : t("No saga found for this title. You can type it in.");
      return;
    }
    setField("saga", saga);
    if (number !== null) setField("saga_number", number);
    status.textContent = number !== null
      ? t("Found: {saga}, book {number}. Check it before saving.", { saga, number: formatSagaNumber(number) })
      : t("Found the saga {saga}. Its number wasn't found, so add it yourself.", { saga });
  } catch (error) {
    if (token === sagaToken) status.textContent = automatic ? "" : t("{error}. You can type the saga in.", { error: error.message });
  } finally {
    if (token === sagaToken) button.disabled = false;
  }
}

// Saga numbers are whole numbers. Math.trunc covers anything older that still has a decimal.
function formatSagaNumber(number) {
  return String(Math.trunc(number));
}

function sagaText(book) {
  if (!book.saga) return null;
  return book.saga_number === null ? book.saga : `${book.saga} #${formatSagaNumber(book.saga_number)}`;
}

// --- Sagas page ------------------------------------------------------------

function sagaGroups() {
  const groups = new Map();
  for (const book of state.books) {
    if (!book.saga) continue;
    const key = nameKey(book.saga);
    if (!groups.has(key)) groups.set(key, { name: book.saga, books: [] });
    groups.get(key).books.push(book);
  }
  const order = (book) => (book.saga_number === null ? Infinity : book.saga_number);
  for (const group of groups.values()) {
    group.books.sort((a, b) => (order(a) - order(b)) || a.title.localeCompare(b.title));
  }
  return [...groups.values()];
}

// Each saga's full list from Wikidata, by nameKey: the server's answer, or
// { loading: true } or { error }. Kept while the page is open.
const sagaCatalogs = new Map();
let sagaCatalogsLoading = false;
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function renderSagas() {
  drawSagas();
  loadSagaCatalogs();
}

// One saga at a time, with a pause after each real lookup, because Wikidata
// refuses bursts. Lists saved on the server come back without asking Wikidata.
async function loadSagaCatalogs() {
  if (sagaCatalogsLoading) return;
  sagaCatalogsLoading = true;
  try {
    for (const group of sagaGroups()) {
      const key = nameKey(group.name);
      if (sagaCatalogs.has(key)) continue;
      const fresh = await fetchSagaCatalog(group.name, false);
      if (fresh) await pause(800);
    }
  } finally {
    sagaCatalogsLoading = false;
  }
}

async function fetchSagaCatalog(name, refresh) {
  const key = nameKey(name);
  sagaCatalogs.set(key, { loading: true });
  if (currentView() === "sagas") drawSagas();
  let fresh = false;
  try {
    const params = new URLSearchParams({ name });
    if (refresh) params.set("refresh", "1");
    const info = await api(`/api/sagas/catalog?${params}`);
    sagaCatalogs.set(key, info);
    fresh = !info.cached;
  } catch (error) {
    sagaCatalogs.set(key, { error: error.message });
  }
  if (currentView() === "sagas") drawSagas();
  return fresh;
}

// Your books, plus the saga's books you don't have, matched by number or title.
function sagaRows(group, info) {
  const rows = group.books.map((book) => ({ book, number: book.saga_number, title: book.title }));
  if (info && info.books) {
    const matched = new Set();
    for (const member of info.books) {
      const match = group.books.find((book) => !matched.has(book) && (
        (member.number !== null && book.saga_number === member.number) || nameKey(book.title) === nameKey(member.title)));
      if (match) matched.add(match);
      else rows.push({ member, number: member.number, title: member.title });
    }
  }
  const order = (row) => (row.number === null ? Infinity : row.number);
  return rows.sort((a, b) => (order(a) - order(b)) || a.title.localeCompare(b.title));
}

function drawSagas() {
  // In progress first, then not started, then finished.
  const groups = sagaGroups().map((group) => {
    const info = sagaCatalogs.get(nameKey(group.name));
    const rows = sagaRows(group, info);
    const read = rows.filter((row) => row.book && row.book.status === "read").length;
    const next = rows.find((row) => row.book && row.book.status === "reading")
      || rows.find((row) => !row.book || row.book.status === "pending");
    const started = read > 0 || rows.some((row) => row.book && row.book.status === "reading");
    const stage = read === rows.length ? 2 : started ? 0 : 1;
    return { ...group, info, rows, read, next, stage };
  }).sort((a, b) => (a.stage - b.stage) || a.name.localeCompare(b.name));

  const finished = groups.filter((group) => group.stage === 2).length;
  $("#sagas-summary").textContent = groups.length
    ? t(groups.length === 1 ? "1 saga · {finished} finished" : "{n} sagas · {finished} finished", { n: num(groups.length), finished: num(finished) })
    : "";
  $("#saga-list").replaceChildren(...groups.map(sagaCard));
  $("#sagas-empty").hidden = groups.length > 0;
  const toggle = $("#sagas-toggle-all");
  toggle.hidden = !groups.length;
  toggle.textContent = t(groups.length && groups.every((group) => openSagas.has(nameKey(group.name))) ? "Collapse all" : "Expand all");
}

// Sagas start collapsed. These are the ones opened while the page is open.
const openSagas = new Set();

function toggleSaga(group) {
  const key = nameKey(group.name);
  if (openSagas.has(key)) openSagas.delete(key);
  else openSagas.add(key);
  drawSagas();
}

function toggleAllSagas() {
  const keys = sagaGroups().map((group) => nameKey(group.name));
  const expand = !keys.every((key) => openSagas.has(key));
  openSagas.clear();
  if (expand) keys.forEach((key) => openSagas.add(key));
  drawSagas();
}

function sagaSource(group) {
  const { info } = group;
  const refresh = h("button", { type: "button", class: "ghost saga-refresh", text: t("Refresh"), onclick: () => fetchSagaCatalog(group.name, true) });
  if (!info || info.loading) return h("p", { class: "saga-source", text: t("Looking up this saga's other books…") });
  if (info.error) return h("p", { class: "saga-source" }, t("Couldn't reach Wikidata: {error}. ", { error: info.error }), refresh);
  if (!info.found || !info.books.length) {
    return h("p", { class: "saga-source" }, t("Wikidata doesn't list this saga's books yet, so only yours are shown. "), refresh);
  }
  return h("p", { class: "saga-source" }, t("Missing books from Wikidata, checked {date}. ", { date: info.fetched_at }), refresh);
}

async function addSagaBook(group, member) {
  const authors = group.books.map((book) => book.author).filter(Boolean);
  try {
    await api("/api/books", "POST", {
      title: member.title, status: "pending", saga: group.name, saga_number: member.number,
      author: authors[0] || null, pub_year: member.year,
    });
    await refresh();
    toast(t("Added “{title}” as Pending.", { title: member.title }));
  } catch (error) {
    toast(error.message);
  }
}

function sagaRow(group, row) {
  const number = h("span", { class: "saga-number", text: row.number === null ? "–" : `#${formatSagaNumber(row.number)}` });
  const isNext = row === group.next;
  if (row.book) {
    const label = statusName(row.book.status);
    return h("li", { class: `saga-book status-${row.book.status}` }, number,
      h("a", { class: "book-title", text: row.book.title, href: `#book/${row.book.id}` }),
      h("span", { class: "saga-state", text: isNext ? t("{status} · next", { status: label }) : label }));
  }
  const year = row.member.year ? ` (${row.member.year})` : "";
  return h("li", { class: "saga-book missing" }, number,
    h("span", { class: "saga-missing-title", text: `${row.title}${year}`, "data-tip": t("Not in your library") }),
    h("span", { class: "saga-state" }, t(isNext ? "Not yet yours · next " : "Not yet yours "),
      h("button", { type: "button", class: "ghost saga-add", text: t("Add"), "aria-label": t("Add {title} as pending", { title: row.title }), onclick: () => addSagaBook(group, row.member) })));
}

function sagaCard(group) {
  const authors = [...new Set(group.books.map((book) => book.author).filter(Boolean))].join(", ");
  const total = group.rows.length;
  const nextTitle = group.next ? (group.next.book ? group.next.title : t("{title} (not yet yours)", { title: group.next.title })) : "";
  const readCount = t("{read} of {total} read", { read: num(group.read), total: num(total) });
  const count = nextTitle ? t("{count} · Next: {next}", { count: readCount, next: nextTitle }) : readCount;
  const open = openSagas.has(nameKey(group.name));
  const listId = `saga-books-${nameKey(group.name).replace(/[^a-z0-9]+/g, "-")}`;
  return h("article", { class: `card saga${open ? " open" : ""}` },
    h("button", {
      type: "button", class: "saga-toggle", "aria-expanded": String(open), "aria-controls": listId,
      onclick: () => toggleSaga(group),
    },
      h("span", { class: "saga-head" },
        h("h3", { text: group.name }),
        authors ? h("span", { class: "saga-authors muted", text: authors, "data-tip": authors }) : null),
      icon("down")),
    h("div", { class: "saga-progress", role: "img", "aria-label": readCount },
      h("div", { class: "saga-progress-bar", style: `width:${(group.read / total) * 100}%` })),
    h("p", { class: "saga-count", text: count }),
    open ? h("div", { id: listId },
      h("ol", { class: "saga-books" }, ...group.rows.map((row) => sagaRow(group, row))),
      sagaSource(group)) : null);
}

async function lookUpAuthor(name) {
  const status = $("#lookup-status");
  const token = ++lookupToken;
  status.textContent = t("Looking up {name}…", { name });
  let message = t("Couldn't find details for {name}. You can add them yourself.", { name });
  try {
    const { country, nobel } = await api(`/api/lookup/author?author=${encodeURIComponent(name)}`);
    if (token !== lookupToken) return;
    // Details filled in by the app alone don't count as the reader's changes.
    const untouched = !hasUnsavedChanges();
    if (country && !form.elements.country.value) setField("country", country);
    // A tick the user changed while this was loading stays as they left it.
    if (nobelState === null && nobel !== null) setNobel(nobel);
    if (untouched) formAtStart = formContent();
    if (country || nobel !== null) message = "";
  } catch (error) {
    if (token !== lookupToken) return;
  }
  status.textContent = message;
}

function bookFromForm() {
  const base = picked || state.editingBook || {};
  const book = { cover_url: base.cover_url, ol_key: base.ol_key, isbn: base.isbn, readings: readingsFromForm() };
  for (const field of form.elements) {
    if (field.name) book[field.name] = field.value === "" ? null : field.value;
  }
  book.author_nobel = nobelState;
  if ($("#no-origin-detail").checked) book.origin_detail = NO_ORIGIN;
  return book;
}

async function saveBook(event) {
  event.preventDefault();
  const error = $("#form-error");
  error.hidden = true;
  if (!validateForm(form)) return;
  try {
    const book = { ...bookFromForm(), reviewed: true };
    if (state.editingBook) {
      // Saving writes every field, so a form opened before a change elsewhere would undo it.
      const now = (await api("/api/books")).find((item) => item.id === state.editingBook.id);
      if (now && JSON.stringify(now) !== JSON.stringify(state.editingBook)) {
        const overwrite = await askConfirm({
          title: t("Overwrite the newer data?"),
          message: t("This book changed somewhere else after you opened this form. If you save, those changes are replaced by what you see here."),
          confirmLabel: t("Overwrite"),
          danger: true,
        });
        if (!overwrite) return;
      }
    }
    const saved = state.editingBook
      ? await api(`/api/books/${state.editingBook.id}`, "PUT", book)
      : await api("/api/books", "POST", book);
    $("#book-dialog").close();
    toast(state.editingBook ? t("Changes saved.") : t("Added “{title}”.", { title: saved.title }));
    await refresh();
  } catch (problem) {
    error.textContent = problem.message;
    error.hidden = false;
  }
}

async function deleteBook() {
  const book = state.editingBook;
  if (!book) return;
  const confirmed = await askConfirm({
    title: t("Delete this book?"),
    message: t("“{title}” and its readings will be removed. This can't be undone.", { title: book.title }),
    confirmLabel: t("Delete book"),
    danger: true,
  });
  if (!confirmed) return;
  try {
    await api(`/api/books/${book.id}`, "DELETE");
    $("#book-dialog").close();
    if (currentView() === "book") location.hash = "#library";
    toast(t("Deleted “{title}”.", { title: book.title }));
    await refresh();
  } catch (error) {
    toast(error.message);
  }
}

function prefillDates() {
  const status = form.elements.status.value;
  const rows = [...document.querySelectorAll(".reading-row")];
  const finishedInput = (row) => row.querySelector('[data-field="finished_on"]');
  const open = rows.find((row) => !finishedInput(row).value);
  // A row for the place and format. The dates stay empty until the reader fills them in.
  if (status === "read" && !rows.length) addReadingRow();
  const past = state.editingBook && state.editingBook.status === "read" && open && !open.querySelector('[data-field="started_on"]').value;
  if (status === "reading" && (!open || past)) addReadingRow({ started_on: today() });
}

// --- Kobo sync -------------------------------------------------------------

let koboRows = [];

async function openKoboDialog() {
  const button = $("#sync-kobo");
  button.disabled = true;
  try {
    renderKoboPreview(await api("/api/kobo/preview"));
    $("#kobo-dialog").showModal();
  } catch (error) {
    toast(error.message);
  } finally {
    button.disabled = false;
  }
}

function koboRow(item, detail, kind) {
  const box = h("input", { type: "checkbox", checked: item.selected });
  koboRows.push({ item, kind, box });
  return h("li", {},
    h("label", {}, box,
      h("span", {},
        `${item.title} · ${detail}`,
        item.note ? h("span", { class: "kobo-note", text: item.note }) : null)));
}

function koboSection(title, rows) {
  if (!rows.length) return [];
  return [h("h3", { text: `${title} (${num(rows.length)})` }), h("ul", { class: "kobo-list" }, ...rows)];
}

function renderKoboPreview({ additions, changes, unchanged }) {
  koboRows = [];
  $("#kobo-error").hidden = true;
  const added = additions.map((item) => koboRow(item, statusName(item.status), "addition"));
  const changed = changes.map((item) => koboRow(item, `${statusName(item.from)} → ${statusName(item.to)}`, "change"));
  $("#kobo-sections").replaceChildren(
    ...koboSection(t("New books"), added),
    ...koboSection(t("Status changes"), changed));
  const nothing = !additions.length && !changes.length;
  $("#kobo-summary").textContent = nothing
    ? t("Your library already matches your Kobo.")
    : t("{n} already up to date. Nothing is saved until you press Apply selected.", { n: num(unchanged) });
  for (const id of ["#kobo-all", "#kobo-none", "#kobo-apply"]) $(id).hidden = nothing;
}

function selectAllKobo(checked) {
  for (const row of koboRows) row.box.checked = checked;
}

async function applyKobo() {
  const chosen = koboRows.filter((row) => row.box.checked);
  const additions = chosen.filter((row) => row.kind === "addition")
    .map(({ item }) => ({ title: item.title, status: item.status }));
  const changes = chosen.filter((row) => row.kind === "change")
    .map(({ item }) => ({ book_id: item.book_id, status: item.to }));
  const error = $("#kobo-error");
  error.hidden = true;
  try {
    const { added, updated } = await api("/api/kobo/apply", "POST", { additions, changes });
    $("#kobo-dialog").close();
    if (added) state.libStatus = "review";
    location.hash = "#library";
    await refresh();
    toast(t("Added {added} and updated {updated}.", { added: num(added), updated: num(updated) }));
  } catch (problem) {
    error.textContent = problem.message;
    error.hidden = false;
  }
}

// --- Dashboard filters -----------------------------------------------------

const ALL_VALUE = "";

function fillSelect(id, key, options, allLabel) {
  const select = $(id);
  // A book edit can remove the last book with the selected genre or country.
  if (!options.some((option) => option.value === state.filters[key])) state.filters[key] = ALL_VALUE;
  select.replaceChildren(
    h("option", { value: ALL_VALUE, text: allLabel }),
    ...options.map((option) => h("option", { value: option.value, text: option.label })));
  select.value = state.filters[key];
}

function fillFilterOptions() {
  const asOptions = (values) => values.map((value) => ({ value, label: value }));
  const translated = (values) => byLabel(values.map((value) => ({ value, label: tv(value) })));
  const statuses = byLabel(state.meta.statuses.map((value) => ({ value, label: statusName(value) })));
  fillSelect("#f-year", "year", asOptions(yearChoices()), t("Any year"));
  fillSelect("#f-status", "status", statuses, t("All statuses"));
  fillSelect("#f-category", "category", translated(state.meta.categories), t("All types"));
  fillSelect("#f-genre", "genre", translated(state.meta.genres), t("All genres"));
  fillSelect("#f-country", "country", asOptions(alphabetical(state.meta.countries)), t("All countries"));
}

function filterQuery() {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(state.filters)) {
    if (value) params.set(key, value);
  }
  return params;
}

// --- Dashboard loading -----------------------------------------------------

let loadSequence = 0;

async function loadDashboard() {
  const sequence = ++loadSequence;
  const grid = $("#widgets");
  grid.classList.add("loading");
  try {
    const widgets = await api("/api/widgets");
    const filters = filterQuery();
    const [summary, ...results] = await Promise.all([
      api(`/api/summary?${filters}`),
      ...widgets.map((widget) => widgetRequest(widget, filters)),
    ]);
    if (sequence !== loadSequence) return;
    state.widgets = widgets;
    state.summary = summary;
    state.stats = new Map(widgets.map((widget, index) => [widget.id, results[index]]));
    drawDashboard();
  } catch (error) {
    if (sequence === loadSequence) toast(error.message);
  } finally {
    if (sequence === loadSequence) grid.classList.remove("loading");
  }
}

function drawDashboard() {
  const { summary } = state;
  // Readings only differ from books across years, so they show with Any year.
  $("#kpis").replaceChildren(...[
    kpi(t("Books"), formatValue(summary.books, "books")),
    state.filters.year ? null : kpi(t("Readings"), formatValue(summary.reads, "reads")),
    kpi(t("Pages"), formatValue(summary.pages, "pages")),
    kpi(t("Average length"), summary.avg_pages === null ? "–" : t("{n} pages", { n: num(summary.avg_pages) })),
    kpi(t("Average rating"), summary.avg_rating === null ? "–" : `${formatValue(summary.avg_rating, "avg_rating")} ★`),
    kpi(t("Time to read a book"), summary.avg_days === null ? "–" : t(summary.avg_days === 1 ? "1 day" : "{n} days", { n: num(summary.avg_days) })),
    kpi(t("Nobel authors"), num(summary.nobel_authors)),
  ].filter(Boolean));

  const grid = $("#widgets");
  if (!state.widgets.length) {
    grid.replaceChildren(h("div", { class: "empty card full", text: t("No charts to show.") }));
    return;
  }
  // The daily tracker needs one year. With Any year it steps aside, and the
  // other charts close up around the space.
  const shown = state.widgets.filter((widget) => !(widget.kind === "calendar" && state.stats.get(widget.id).noYear));
  // The map and the people share the last row.
  const place = (widget) => (isMap(widget) ? 1 : widget.kind === "people" ? 2 : 0);
  shown.sort((a, b) => place(a) - place(b));
  grid.classList.toggle("no-tracker", shown.length < state.widgets.length);
  grid.replaceChildren(...shown.map(widgetCard));
  // Column charts need the card's real width, known only once it is in the page.
  shown.forEach((widget) => drawWidgetBody(widget));
}

function kpi(label, value) {
  return h("div", { class: "kpi" },
    h("div", { class: "kpi-label", text: label }),
    h("div", { class: "kpi-value", text: value }));
}

const labelOf = (list, id) => list.find((item) => item.id === id).label;

const isComparison = (widget) => widget.kind === "years" || widget.kind === "values";
// Drawings of each book count books, so their title says Books whatever the measure.
const BOOK_KINDS = ["stack", "shelf", "dots", "heat", "people", "calendar"];
const GROUP_KINDS = ["stack", "shelf", "dots", "heat"];

function yearChoices() {
  const current = String(new Date().getFullYear());
  return [...new Set([current, ...state.meta.years])].sort().reverse();
}

function widgetRequest(widget, filters) {
  // The daily tracker shows one year: the one chosen in "Finished in".
  if (widget.kind === "calendar") {
    if (!state.filters.year) return Promise.resolve({ kind: "calendar", noYear: true });
    const params = new URLSearchParams(filters);
    params.delete("status");
    return api(`/api/calendar?${params}`);
  }
  if (widget.kind === "people") return api(`/api/people?${filters}`);
  const params = new URLSearchParams(filters);
  if (GROUP_KINDS.includes(widget.kind)) {
    params.set("dimension", widget.dimension);
    return api(`/api/groups?${params}`);
  }
  params.set("dimension", mapDimension(widget));
  params.set("metric", widget.metric);
  if (isComparison(widget)) {
    const [a, b] = widget.kind === "years" ? widget.options.years : widget.options.values;
    params.set("a", a);
    params.set("b", b);
    return api(`/api/compare/${widget.kind}?${params}`);
  }
  return api(`/api/stats?${params}`);
}

function widgetTitle(widget, data) {
  if (widget.kind === "calendar") {
    return state.filters.year ? t("Daily reading tracker, {year}", { year: state.filters.year }) : t("Daily reading tracker");
  }
  if (widget.kind === "people") return t("Who gave or recommended books");
  if (widget.kind === "values") {
    const [a, b] = data ? data.series : widget.options.values;
    return t("{a} vs {b}", { a: tv(a), b: tv(b) });
  }
  const metric = BOOK_KINDS.includes(widget.kind) ? t("Books") : tv(labelOf(state.meta.metrics, widget.metric));
  const dimension = tv(labelOf(state.meta.dimensions, widget.dimension));
  const title = t("{metric} by {dimension}", { metric, dimension: dimension.charAt(0).toLowerCase() + dimension.slice(1) });
  return widget.kind === "years" ? `${title}, ${widget.options.years.join(` ${t("vs")} `)}` : title;
}

// Where each chart sits in the fixed layout: the tracker in a tall column on
// the left, the rest around it.
// Where each card goes in the dashboard's grid of twelve columns. Rows are
// always full: the tracker stands beside the first two.
const AREAS = { calendar: "area-tracker", donut: "area-small", people: "area-side", heat: "area-full" };

const isMap = (widget) => state.stats.get(widget.id).kind === "map";

function layoutClass(widget) {
  if (isMap(widget)) return "area-map";
  if (widget.kind === "stack") return widget.dimension === "genre" ? "area-main" : "area-half";
  return AREAS[widget.kind] || "area-half";
}

function widgetCard(widget) {
  const data = state.stats.get(widget.id);
  const showingTable = state.tableOpen.has(widget.id);
  const title = widgetTitle(widget, data);
  const toggleTable = () => {
    if (showingTable) state.tableOpen.delete(widget.id);
    else state.tableOpen.add(widget.id);
    drawDashboard();
  };
  // The charts are fixed. The only control is seeing the numbers as a table.
  // Books left out for missing data are counted quietly beside the title.
  const missing = data.excluded > 0 && !["calendar", "people"].includes(data.kind)
    ? h("span", { class: "missing-badge", tabIndex: 0, "data-tip": t(data.excluded === 1 ? "1 book isn't shown because of missing data." : "{n} books aren't shown because of missing data.", { n: num(data.excluded) }) },
      t("{n} without data", { n: num(data.excluded) }))
    : null;
  return h("article", { class: `card chart-card ${layoutClass(widget)}`, id: `widget-${widget.id}` },
    h("div", { class: "card-head" },
      h("h3", { text: title }),
      missing,
      h("div", { class: "card-actions" },
        iconButton(showingTable ? "chart" : "table", t(showingTable ? "Show as chart" : "Show as table"), toggleTable))),
    h("div", { class: "card-body" }),
    cardNote(data));
}

function cardNote(data) {
  if (["calendar", "people"].includes(data.kind)) return null;
  if (data.kind === "groups") return null;
  if (data.kind === "values") {
    return h("p", { class: "card-note", text: t("Each measure has its own scale, so compare the two bars within a row.") });
  }
  if (data.kind === "years") {
    const shown = !data.ordered && data.rows.length > TOP_BARS ? t("Top {n} of {total}. The table shows all.", { n: TOP_BARS, total: data.rows.length }) : "";
    return shown ? h("p", { class: "card-note", text: shown }) : null;
  }
  const notes = [];
  if (data.kind === "category" && data.rows.length > TOP_BARS) {
    notes.push(t("Top {n} of {total}. The table shows all.", { n: TOP_BARS, total: data.rows.length }));
  }

  return notes.length ? h("p", { class: "card-note", text: notes.join(" ") }) : null;
}

function drawWidgetBody(widget) {
  const data = state.stats.get(widget.id);
  const body = document.querySelector(`#widget-${widget.id} .card-body`);
  const table = state.tableOpen.has(widget.id);
  if (widget.kind === "calendar") {
    body.replaceChildren(trackerView(data, widget));
  } else if (widget.kind === "people") {
    body.replaceChildren(table ? peopleTable(data) : peopleChart(data));
  } else if (GROUP_KINDS.includes(widget.kind)) {
    if (table) body.replaceChildren(groupsTable(data));
    else if (widget.kind === "stack") body.replaceChildren(stackChart(data));
    else if (widget.kind === "shelf") body.replaceChildren(shelfChart(data));
    else if (widget.kind === "heat") body.replaceChildren(heatChart(data, body.clientWidth || 1100));
    else body.replaceChildren(decadeChart(data, body.clientWidth || 700));
  } else if ((widget.kind === "donut" || widget.kind === "split") && !table) {
    body.replaceChildren(widget.kind === "donut" ? donutChart(data) : splitChart(data));
  } else if (isComparison(widget)) {
    body.replaceChildren(state.tableOpen.has(widget.id) ? compareTable(data) : compareChart(data));
  } else if (!data.rows.length) {
    body.replaceChildren(h("div", { class: "chart-empty", text: t("No data for this selection.") }));
  } else if (state.tableOpen.has(widget.id)) {
    body.replaceChildren(dataTable(data, widget));
  } else if (data.kind === "category") {
    body.replaceChildren(rankedBars(data));
  } else if (data.kind === "map") {
    body.replaceChildren(h("div", { class: "chart-empty", text: t("Loading the map…") }));
    loadWorld()
      .then((world) => body.replaceChildren(mapChart(data, widget, world)))
      .catch(() => body.replaceChildren(h("div", { class: "chart-empty", text: t("The map couldn't load. The Table button shows the values.") })));
  } else {
    body.replaceChildren(columnChart(data, body.clientWidth || 520));
  }
}

// The map's Country and Continent switch is a view, kept while the page is open.
const mapLevels = new Map();
const mapDimension = (widget) => mapLevels.get(widget.id) || widget.dimension;

function setMapLevel(widget, level) {
  mapLevels.set(widget.id, level);
  loadDashboard();
}

// --- Charts ----------------------------------------------------------------

function showTip(x, y, row, metric) {
  const value = row.value === null ? t("No data") : `${formatValue(row.value, metric)} ${metricUnit(row.value, metric)}`;
  const share = row.share === undefined ? null : h("span", { class: "tip-share", text: t("{share} of the total", { share: shareText(row.share) }) });
  showTipContent(x, y, [h("strong", { text: value }), tv(row.label), share].filter(Boolean));
}

function showTipContent(x, y, children) {
  const tip = $("#tip");
  tip.replaceChildren(...children);
  tip.hidden = false;
  const box = tip.getBoundingClientRect();
  const left = Math.min(x + 14, window.innerWidth - box.width - 8);
  const top = Math.max(8, y - box.height - 10);
  tip.style.left = `${Math.max(8, left)}px`;
  tip.style.top = `${top}px`;
}

function shareText(share) {
  return share > 0 && share < 1 ? t("Under 1%") : `${Math.round(share)}${LANG === "es" ? " %" : "%"}`;
}

function hideTip() {
  $("#tip").hidden = true;
}

function attachTip(element, row, metric) {
  element.addEventListener("pointermove", (event) => showTip(event.clientX, event.clientY, row, metric));
  element.addEventListener("pointerleave", hideTip);
  element.addEventListener("blur", hideTip);
  element.addEventListener("focus", () => {
    const box = element.getBoundingClientRect();
    showTip(box.left + box.width / 2, box.top, row, metric);
  });
}

function rankedBars(data) {
  const rows = data.rows.slice(0, TOP_BARS);
  const peak = Math.max(...rows.map((row) => row.value), 0) || 1;
  return h("div", { class: "hbars" }, ...rows.map((row) => {
    const share = row.value / peak;
    const item = h("div", {
      class: "hbar", tabIndex: 0,
      "aria-label": `${tv(row.label)}: ${formatValue(row.value, data.metric)} ${metricUnit(row.value, data.metric)}`,
    },
      h("div", { class: "hbar-label", text: tv(row.label), "data-tip": tv(row.label) }),
      h("div", { class: "hbar-track" },
        // Leave room beside the longest bar for its value.
        h("div", { class: "hbar-bar", style: `width:calc((100% - 56px) * ${share})` }),
        h("span", { class: "hbar-value", text: formatValue(row.value, data.metric) })));
    attachTip(item, row, data.metric);
    return item;
  }));
}

function niceTicks(peak, wholeOnly) {
  const target = 4;
  const rough = peak / target;
  const magnitude = Math.pow(10, Math.floor(Math.log10(rough || 1)));
  let step = [1, 2, 5, 10].map((m) => m * magnitude).find((m) => m >= rough);
  if (wholeOnly) step = Math.max(1, Math.ceil(step));
  const ticks = [];
  for (let value = 0; value < peak + step; value += step) {
    ticks.push(value);
    if (value >= peak) break;
  }
  return ticks;
}

function compactTick(value, top) {
  return top >= 10000 ? `${Math.round(value / 100) / 10}K` : num(value);
}

function columnPath(x, y, width, base) {
  const radius = Math.min(4, width / 2, base - y);
  return `M${x},${base}V${y + radius}Q${x},${y} ${x + radius},${y}H${x + width - radius}Q${x + width},${y} ${x + width},${y + radius}V${base}Z`;
}

function columnChart(data, width) {
  const rows = data.rows;
  const height = 230;
  const margin = { top: 22, right: 22, bottom: 26, left: 46 };
  const plotWidth = width - margin.left - margin.right;
  const base = height - margin.bottom;
  const plotHeight = base - margin.top;

  const values = rows.map((row) => row.value || 0);
  const peak = Math.max(...values) || 1;
  const wholeOnly = data.metric !== "avg_rating";
  const ticks = niceTicks(peak, wholeOnly);
  const top = ticks[ticks.length - 1];
  const yOf = (value) => base - (value / top) * plotHeight;

  const slot = plotWidth / rows.length;
  const barWidth = Math.max(2, Math.min(24, slot - 2));
  const chart = s("svg", {
    class: "column-chart", width, height, viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": t("Column chart. Use the Table button for the values."),
  });

  for (const tick of ticks) {
    const y = yOf(tick);
    if (tick !== 0) chart.append(s("line", { class: "grid", x1: margin.left, x2: width - margin.right, y1: y, y2: y }));
    const label = s("text", { x: margin.left - 8, y: y + 4, "text-anchor": "end" });
    label.textContent = compactTick(tick, top);
    chart.append(label);
  }

  const longest = Math.max(...rows.map((row) => tv(row.label).length));
  const labelEvery = Math.max(1, Math.ceil((longest * 7 + 14) / slot));
  const peakIndex = values.indexOf(peak);
  const focusable = rows.length <= KEYBOARD_MARK_LIMIT;

  rows.forEach((row, index) => {
    const center = margin.left + slot * (index + 0.5);
    const group = s("g", { class: "slot" });
    if (row.value) {
      const y = yOf(row.value);
      group.append(s("path", { class: "bar", d: columnPath(center - barWidth / 2, y, barWidth, base) }));
      // A pale band near the top, like the title band on a book's spine.
      if (base - y > 16 && barWidth >= 6) {
        group.append(s("rect", { class: "spine-band", x: center - barWidth / 2 + 2, y: y + 7, width: barWidth - 4, height: 2 }));
      }
    }
    if (index === peakIndex && row.value) {
      const peakLabel = s("text", { class: "peak", x: center, y: yOf(row.value) - 6, "text-anchor": "middle" });
      peakLabel.textContent = formatValue(row.value, data.metric);
      group.append(peakLabel);
    }
    const hit = s("rect", { class: "hit", x: margin.left + slot * index, y: margin.top, width: slot, height: plotHeight + 4 });
    if (focusable) {
      hit.setAttribute("tabindex", "0");
      hit.setAttribute("aria-label", `${tv(row.label)}: ${formatValue(row.value, data.metric)}`);
    }
    attachTip(hit, row, data.metric);
    group.append(hit);
    chart.append(group);

    if (index % labelEvery === 0) {
      const label = s("text", { x: center, y: height - 6, "text-anchor": "middle" });
      label.textContent = tv(row.label);
      chart.append(label);
    }
  });
  // The books stand on a wooden shelf.
  chart.append(s("rect", { class: "shelf", x: margin.left - 4, y: base, width: plotWidth + 8, height: 5, rx: 1.5 }));
  return chart;
}

// --- Map -------------------------------------------------------------------

const MAP_STEPS = 5;
const AVERAGES = ["avg_pages", "avg_rating"];
let worldRequest = null;

function loadWorld() {
  worldRequest = worldRequest || api("/world.json").catch((error) => {
    worldRequest = null;
    throw error;
  });
  return worldRequest;
}

// Must match name_key in places.py, so the map and the server agree on names.
function nameKey(name) {
  return name.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().split(/\s+/).filter(Boolean).join(" ");
}

function mapRows(data, level, world) {
  const byArea = new Map();
  const offMap = [];
  const additive = !AVERAGES.includes(data.metric);
  for (const row of withShares(data)) {
    const ids = level === "continent"
      ? world.features.filter((feature) => feature.continent === row.label).map((feature) => feature.id)
      : [world.aliases[nameKey(row.label)]].filter(Boolean);
    if (!ids.length) offMap.push(row);
    for (const id of ids) {
      const known = byArea.get(id);
      // Two spellings of one country, like Spain and España, share its shape.
      if (known && additive) {
        byArea.set(id, { label: known.label, value: known.value + row.value, share: known.share + row.share });
      }
      else if (!known) byArea.set(id, row);
    }
  }
  return { byArea, offMap };
}

// Shares only make sense for counts and sums, not for averages like rating.
function withShares(data) {
  if (AVERAGES.includes(data.metric)) return data.rows;
  const total = data.rows.reduce((sum, row) => sum + (row.value || 0), 0);
  return data.rows.map((row) => ({ ...row, share: total ? (row.value / total) * 100 : 0 }));
}

const MAP_MAX_ZOOM = 8;
const MAP_ZOOM_STEP = 1.6;

// Zoom buttons, and dragging to move around once zoomed in. Each chart keeps its view.
function mapZoom(svg, widget, world) {
  const full = { x: 0, y: 0, w: world.width, h: world.height };
  let view = state.mapViews.get(widget.id) || full;
  const button = (text, label, onclick) => h("button", { type: "button", class: "ghost", text, "aria-label": label, onclick });
  const zoomOut = button("−", t("Zoom out"), () => zoomBy(1 / MAP_ZOOM_STEP));
  const zoomIn = button("+", t("Zoom in"), () => zoomBy(MAP_ZOOM_STEP));
  const reset = button(t("Reset"), t("Show the whole world"), () => show(full));

  function show(next) {
    const w = Math.min(full.w, Math.max(full.w / MAP_MAX_ZOOM, next.w));
    const height = (w * full.h) / full.w;
    view = {
      x: Math.min(full.w - w, Math.max(0, next.x)),
      y: Math.min(full.h - height, Math.max(0, next.y)),
      w,
      h: height,
    };
    state.mapViews.set(widget.id, view);
    svg.setAttribute("viewBox", `${view.x} ${view.y} ${view.w} ${view.h}`);
    const zoomed = view.w < full.w - 0.01;
    svg.classList.toggle("zoomed", zoomed);
    zoomIn.disabled = view.w <= full.w / MAP_MAX_ZOOM + 0.01;
    zoomOut.disabled = !zoomed;
    reset.disabled = !zoomed;
  }

  function zoomBy(factor) {
    const w = view.w / factor;
    const height = (w * full.h) / full.w;
    show({ x: view.x + (view.w - w) / 2, y: view.y + (view.h - height) / 2, w });
  }

  let drag = null;
  svg.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || view.w >= full.w - 0.01) return;
    drag = { x: event.clientX, y: event.clientY, view };
    svg.setPointerCapture(event.pointerId);
    hideTip();
  });
  svg.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const scale = drag.view.w / svg.getBoundingClientRect().width;
    show({ x: drag.view.x - (event.clientX - drag.x) * scale, y: drag.view.y - (event.clientY - drag.y) * scale, w: drag.view.w });
    hideTip();
  });
  const stop = () => { drag = null; };
  svg.addEventListener("pointerup", stop);
  svg.addEventListener("pointercancel", stop);

  show(view);
  return h("div", { class: "map-zoom", role: "group", "aria-label": t("Zoom") }, zoomOut, zoomIn, reset);
}

function areaLabel(row, metric) {
  const share = row.share === undefined ? "" : `, ${t("{share} of the total", { share: shareText(row.share) })}`;
  return `${tv(row.label)}: ${formatValue(row.value, metric)} ${metricUnit(row.value, metric)}${share}`;
}

function mapLevelSwitch(widget, level) {
  const option = (value, label) => h("button", {
    type: "button", class: "ghost", text: label, "aria-pressed": String(level === value),
    onclick: () => { if (level !== value) setMapLevel(widget, value); },
  });
  return h("div", { class: "map-controls", role: "group", "aria-label": t("Show by") },
    option("country", t("Country")), option("continent", t("Continent")));
}

function mapLegend(low, high, metric) {
  // With a single value there is no range to show, only the one shade used.
  const steps = low === high ? [MAP_STEPS - 1] : Array.from({ length: MAP_STEPS }, (_, step) => step);
  const swatches = steps.map((step) => h("span", { class: `map-swatch step-${step}` }));
  return h("div", { class: "map-legend" },
    low === high ? null : h("span", { text: formatValue(low, metric) }), ...swatches,
    h("span", { text: `${formatValue(high, metric)} ${metricUnit(high, metric)}` }),
    h("span", { class: "map-swatch no-data map-legend-gap" }), h("span", { text: t("No data") }));
}

function mapChart(data, widget, world) {
  const level = mapDimension(widget) === "continent" ? "continent" : "country";
  const { byArea, offMap } = mapRows(data, level, world);
  const values = [...byArea.values()].map((row) => row.value).filter((value) => value !== null);
  const high = Math.max(...values);
  // Counts start from zero. Averages, like ratings, spread over the range they actually have.
  const low = AVERAGES.includes(data.metric) ? Math.min(...values) : 0;
  const stepOf = (value) => (high === low ? MAP_STEPS - 1
    : Math.min(MAP_STEPS - 1, Math.floor(((value - low) / (high - low)) * MAP_STEPS)));

  const svg = s("svg", {
    class: "map", viewBox: `0 0 ${world.width} ${world.height}`, role: "img",
    "aria-label": t("World map of {title}. Use the Table button for the values.", { title: widgetTitle(widget).toLowerCase() }),
  });
  const zoom = mapZoom(svg, widget, world);
  const area = (feature) => {
    const row = byArea.get(feature.id);
    const shade = row && row.value !== null ? `step-${stepOf(row.value)}` : "no-data";
    return s("path", { class: `map-area ${shade}`, d: feature.d });
  };

  if (level === "continent") {
    const continents = [...new Set(world.features.map((feature) => feature.continent))];
    for (const name of continents) {
      const members = world.features.filter((feature) => feature.continent === name);
      const row = byArea.get(members[0].id) || { label: name, value: null };
      const group = s("g", { class: "map-group" }, ...members.map(area));
      if (row.value !== null) {
        group.setAttribute("tabindex", "0");
        group.setAttribute("aria-label", areaLabel(row, data.metric));
      }
      attachTip(group, row, data.metric);
      svg.append(group);
    }
  } else {
    for (const feature of world.features) {
      const path = area(feature);
      const row = byArea.get(feature.id) || { label: feature.name, value: null };
      if (byArea.has(feature.id)) {
        path.setAttribute("tabindex", "0");
        path.setAttribute("aria-label", areaLabel(row, data.metric));
      }
      attachTip(path, row, data.metric);
      svg.append(path);
    }
  }

  const missing = offMap.map((row) => `${row.label} (${formatValue(row.value, data.metric)})`).join(", ");
  return h("div", { class: "map-chart" },
    h("div", { class: "map-toolbar" }, mapLevelSwitch(widget, level), zoom),
    svg,
    values.length ? mapLegend(Math.min(...values), high, data.metric) : null,
    offMap.length ? h("p", { class: "card-note", text: t("Not on the map: {list}.", { list: missing }) }) : null);
}

// --- Reading dates ----------------------------------------------------------------

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAY_MS = 86400000;

const daysInMonth = (year, month) => new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
const parseDay = (text) => new Date(`${text}T00:00:00Z`);
const shortDate = (text) => parseDay(text).toLocaleDateString(locale(), { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const monthName = (month) => new Date(Date.UTC(2026, month, 1)).toLocaleDateString(locale(), { month: "long", timeZone: "UTC" });

function calendarTable(data) {
  return h("div", { class: "table-wrap" },
    h("table", { class: "data-table" },
      h("thead", {}, h("tr", {}, ...["Book", "Started", "Finished", "Days"].map((text, index) => h("th", { class: index === 3 ? "num" : "", text: t(text) })))),
      h("tbody", {}, ...data.readings.map((reading) => {
        const days = Math.round((parseDay(reading.end) - parseDay(reading.start)) / DAY_MS) + 1;
        return h("tr", {},
          h("td", { text: reading.title }),
          h("td", { text: shortDate(reading.start) }),
          h("td", { text: reading.ongoing ? t("Still reading") : shortDate(reading.end) }),
          h("td", { class: "num", text: num(days) }));
      }))));
}


// --- Charts that draw each book ---------------------------------------------------
//
// Piles, shelves, dots and the daily tracker draw one mark per book or day,
// colored by the format it was read in. Each has a legend and a hover label.

const FORMAT_CLASSES = { Paper: "fmt-paper", Ebook: "fmt-ebook", Audiobook: "fmt-audio" };
const formatClass = (format) => FORMAT_CLASSES[format] || "fmt-none";

function formatLegend(formats) {
  const present = new Set(formats);
  const keys = [...Object.keys(FORMAT_CLASSES).filter((format) => present.has(format))];
  if ([...present].some((format) => !FORMAT_CLASSES[format])) keys.push(null);
  return h("div", { class: "fmt-legend" }, ...keys.map((format) => h("span", { class: "fmt-key" },
    h("span", { class: `fmt-swatch ${formatClass(format)}` }), format ? tv(format) : t("Format not set"))));
}

function bookTipLines(book) {
  const details = [book.author, book.pub_year, book.pages ? t("{n} pages", { n: num(book.pages) }) : null, book.format ? tv(book.format) : null];
  return [h("strong", { text: book.title }), details.filter(Boolean).join(" · ")];
}

function attachBookTip(element, book, focusable) {
  element.addEventListener("pointermove", (event) => showTipContent(event.clientX, event.clientY, bookTipLines(book)));
  element.addEventListener("pointerleave", hideTip);
  element.addEventListener("click", () => goToBook(book));
  if (focusable) {
    element.tabIndex = 0;
    element.setAttribute("role", "link");
    element.setAttribute("aria-label", [book.title, book.author].filter(Boolean).join(", "));
    element.addEventListener("focus", () => {
      const box = element.getBoundingClientRect();
      showTipContent(box.left + box.width / 2, box.top, bookTipLines(book));
    });
    element.addEventListener("blur", hideTip);
    element.addEventListener("keydown", (event) => { if (event.key === "Enter") goToBook(book); });
  }
}

const allBooks = (data) => data.groups.flatMap((group) => group.books);
const noBooks = () => h("div", { class: "chart-empty", text: t("No data for this selection.") });

// One pile per group, each book a slab lying on the shelf. Longer books are wider slabs.
function stackChart(data) {
  const books = allBooks(data);
  if (!books.length) return noBooks();
  const groups = data.ordered ? data.groups : data.groups.filter((group) => group.books.length);
  const most = Math.max(...groups.map((group) => group.books.length));
  if (groups.length > 8) return bookRows(groups, most, books.length <= KEYBOARD_MARK_LIMIT);
  const slab = Math.max(3, Math.min(9, Math.floor((150 - most * 2) / most)));
  const longest = Math.max(...books.map((book) => book.pages || 0)) || 1;
  const focusable = books.length <= KEYBOARD_MARK_LIMIT;
  const piles = groups.map((group) => h("div", { class: "pile" },
    h("span", { class: "pile-count", text: group.books.length ? num(group.books.length) : "" }),
    h("div", { class: "pile-books" }, ...group.books.map((book) => {
      const width = book.pages ? 55 + 45 * Math.min(1, book.pages / longest) : 75;
      const element = h("div", {
        class: `slab ${formatClass(book.format)}`,
        style: `height:${slab}px;width:${width}%`,
      });
      attachBookTip(element, book, focusable);
      return element;
    })),
    h("span", { class: "pile-label", text: tv(group.label), "data-tip": tv(group.label) })));
  return h("div", { class: "stack-chart" },
    h("div", { class: "piles", style: `grid-template-columns:repeat(${piles.length}, minmax(0, 1fr))`, role: "img", "aria-label": t("Each book is a slab in its group's pile. Use the Table button for the numbers.") }, ...piles),
    formatLegend(books.map((book) => book.format)));
}

// Many groups, like genres: a line each, so every name reads straight. All
// blocks are the same width, so the lines can be compared at a glance.
function bookRows(groups, most, focusable) {
  return h("div", { class: "stack-chart" },
    h("div", { class: "book-rows", role: "group", "aria-label": t("Each block is a book, in its group's line. Use the Table button for the numbers.") },
      ...groups.map((group) => h("div", { class: "book-row" },
        h("span", { class: "book-row-name", text: tv(group.label), "data-tip": tv(group.label) }),
        h("div", { class: "book-row-books" },
          ...group.books.map((book) => {
            const block = h("span", { class: `block ${formatClass(book.format)}`, style: `width:min(20px, calc((100% - 26px) / ${most}))` });
            attachBookTip(block, book, focusable);
            return block;
          }),
          h("span", { class: "book-row-count", text: num(group.books.length) }))))),
    formatLegend(groups.flatMap((group) => group.books.map((book) => book.format))));
}

// A bookcase per group: standing spines, taller for longer books, ten to a shelf.
function shelfChart(data) {
  const books = allBooks(data);
  if (!books.length) return noBooks();
  const longest = Math.max(...books.map((book) => book.pages || 0)) || 1;
  const focusable = books.length <= KEYBOARD_MARK_LIMIT;
  const PER_SHELF = 10;
  const cases = data.groups.map((group) => {
    const rows = [];
    for (let i = 0; i < Math.max(1, group.books.length); i += PER_SHELF) rows.push(group.books.slice(i, i + PER_SHELF));
    return h("div", { class: `bookcase${group.books.length ? "" : " empty"}` },
      h("span", { class: "case-count", text: group.books.length ? num(group.books.length) : "–" }),
      ...rows.reverse().map((row) => h("div", { class: "case-shelf" }, ...row.map((book) => {
        const height = book.pages ? 34 + 30 * Math.min(1, book.pages / longest) : 46;
        const spine = h("div", { class: `spine ${formatClass(book.format)}`, style: `height:${height}px` });
        attachBookTip(spine, book, focusable);
        return spine;
      }))),
      h("span", { class: "case-label", text: tv(group.label) }));
  });
  return h("div", { class: "shelf-chart" },
    h("div", { class: "bookcases", role: "img", "aria-label": t("Each book is a spine on its group's shelf. Use the Table button for the numbers.") }, ...cases),
    formatLegend(books.map((book) => book.format)));
}

// Books by publication decade: a column of small squares per decade, one
// square per book, three to a row. Labels are the decade's first year, and
// only every few are written when the columns are narrow, so none overlap.
function decadeChart(data, width) {
  const groups = data.groups;
  if (!groups.some((group) => group.books.length)) return noBooks();
  const margin = { top: 18, right: 4, bottom: 36, left: 4 };
  const band = (width - margin.left - margin.right) / groups.length;
  const perRow = band >= 44 ? 3 : band >= 30 ? 2 : 1;
  const size = Math.max(5, Math.min(9, Math.floor((band - 6) / perRow) - 2));
  const step = size + 2;
  const rowsOf = (count) => Math.ceil(count / perRow);
  const tallest = Math.max(1, ...groups.map((group) => rowsOf(group.books.length)));
  const height = margin.top + tallest * step + margin.bottom + 4;
  const base = height - margin.bottom;
  // A label needs about 34px. Narrower columns label every second or third decade.
  const labelEvery = Math.max(1, Math.ceil(34 / band));
  const svg = s("svg", { class: "units-chart", width, height, viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": t("Each square is a book, in the column of its publication decade. Use the Table button for the numbers.") });
  svg.append(s("rect", { class: "shelf", x: margin.left, y: base + 1, width: width - margin.left - margin.right, height: 2 }));
  const focusable = groups.reduce((sum, group) => sum + group.books.length, 0) <= KEYBOARD_MARK_LIMIT;
  groups.forEach((group, position) => {
    const center = margin.left + band * (position + 0.5);
    group.books.forEach((book, index) => {
      const row = Math.floor(index / perRow);
      const inRow = Math.min(perRow, group.books.length - row * perRow);
      const x = center + ((index % perRow) - inRow / 2) * step + 1;
      const unit = s("rect", { class: `unit ${formatClass(book.format)}`, x, y: base - (row + 1) * step + 1, width: size, height: size });
      attachBookTip(unit, book, focusable);
      svg.append(unit);
    });
    if (group.books.length) {
      const count = s("text", { class: "units-count", x: center, y: base - rowsOf(group.books.length) * step - 4, "text-anchor": "middle" });
      count.textContent = num(group.books.length);
      svg.append(count);
    }
    if (position % labelEvery === 0) {
      const label = s("text", { class: "units-label", x: center, y: base + 17, "text-anchor": "middle" });
      label.textContent = String(group.key);
      svg.append(label);
    }
  });
  return h("div", {}, svg, formatLegend(groups.flatMap((group) => group.books.map((book) => book.format))));
}

// Books by publication year as a grid: a row per century (18, 19, 20) and a
// column per year within it (00 to 99). The darker a square, the more books
// published that year. Years still to come aren't drawn.
const HEAT_STEPS = 5;

function heatChart(data, width) {
  const byYear = new Map(data.groups.filter((group) => group.books.length).map((group) => [Number(group.key), group.books]));
  if (!byYear.size) return noBooks();
  const years = [...byYear.keys()];
  const firstCentury = Math.floor(Math.min(...years) / 100);
  const lastCentury = Math.floor(Math.max(...years) / 100);
  const thisYear = new Date().getFullYear();
  const left = 28;
  const top = 18;
  // Not rounded, so the row ends exactly where the card does.
  const cell = Math.max(6, Math.min(16, (width - left - 4) / 100));
  const gridWidth = cell * 100;
  const rows = lastCentury - firstCentury + 1;
  const height = top + rows * (cell + 6) + 4;
  const svg = s("svg", { class: "heat-chart", width: left + gridWidth + 4, height, viewBox: `0 0 ${left + gridWidth + 4} ${height}`, role: "img",
    "aria-label": t("Each square is a year, darker with more books. Use the Table button for the numbers.") });
  for (let tens = 0; tens < 100; tens += 10) {
    const label = s("text", { class: "heat-axis", x: left + tens * cell + cell / 2, y: 11, "text-anchor": "middle" });
    label.textContent = String(tens).padStart(2, "0");
    svg.append(label);
  }
  const stepOf = (count) => Math.min(HEAT_STEPS, count) - 1;
  for (let century = firstCentury; century <= lastCentury; century++) {
    const y = top + (century - firstCentury) * (cell + 6);
    const label = s("text", { class: "heat-axis century", x: left - 6, y: y + cell / 2 + 4, "text-anchor": "end" });
    label.textContent = String(century);
    svg.append(label);
    for (let digits = 0; digits < 100; digits++) {
      const year = century * 100 + digits;
      if (year > thisYear) break;
      const books = byYear.get(year) || [];
      const square = s("rect", {
        class: books.length ? `heat-cell step-${stepOf(books.length)}` : "heat-cell empty",
        x: left + digits * cell + 0.5, y: y + 0.5, width: cell - 1, height: cell - 1,
      });
      if (books.length) {
        // The year's books as a list, one per line, with the author when known.
        const lines = () => [h("strong", { text: `${year} · ${t(books.length === 1 ? "1 book" : "{n} books", { n: num(books.length) })}` }),
          h("ul", { class: "tip-list" }, ...books.slice(0, 8).map((book) => h("li", { text: book.author ? `${book.title} · ${book.author}` : book.title }))),
          books.length > 8 ? h("span", { class: "tip-more", text: t("and {n} more", { n: num(books.length - 8) }) }) : null].filter(Boolean);
        square.addEventListener("pointermove", (event) => showTipContent(event.clientX, event.clientY, lines()));
        square.addEventListener("pointerleave", hideTip);
        if (books.length === 1) square.addEventListener("click", () => goToBook(books[0]));
      }
      svg.append(square);
    }
  }
  const legend = h("div", { class: "heat-legend" },
    h("span", { text: t("Books a year") }),
    ...Array.from({ length: HEAT_STEPS }, (_, step) => h("span", { class: "heat-key" },
      h("span", { class: `heat-swatch step-${step}` }), step === HEAT_STEPS - 1 ? `${HEAT_STEPS}+` : String(step + 1))));
  return h("div", { class: "heat-wrap" }, svg, legend);
}

function groupsTable(data) {
  const rows = data.groups.filter((group) => group.books.length);
  return h("div", { class: "table-wrap" },
    h("table", { class: "data-table" },
      h("thead", {}, h("tr", {}, h("th", { text: tv(labelOf(state.meta.dimensions, data.dimension)) }), h("th", { class: "num", text: t("Books") }), h("th", { text: t("Titles") }))),
      h("tbody", {}, ...rows.map((group) => h("tr", {},
        h("td", { text: tv(group.label) }),
        h("td", { class: "num", text: num(group.books.length) }),
        h("td", { class: "titles", text: group.books.map((book) => book.title).join(", ") }))))));
}

// Arcs of a ring, with a gap between them. Angles start at the top, clockwise.
function arcPath(cx, cy, outer, inner, start, end) {
  const point = (radius, angle) => [cx + radius * Math.sin(angle), cy - radius * Math.cos(angle)];
  const large = end - start > Math.PI ? 1 : 0;
  const [x1, y1] = point(outer, start);
  const [x2, y2] = point(outer, end);
  const [x3, y3] = point(inner, end);
  const [x4, y4] = point(inner, start);
  return `M${x1},${y1}A${outer},${outer} 0 ${large} 1 ${x2},${y2}L${x3},${y3}A${inner},${inner} 0 ${large} 0 ${x4},${y4}Z`;
}

// Each language keeps its color whatever else is shown.
function categoryClass(data, row, index) {
  if (data.dimension === "language") {
    const position = state.meta.languages.indexOf(row.key);
    if (position >= 0 && position < 3) return `cat-${position}`;
  }
  return index < 3 ? `cat-${index}` : "fmt-none";
}

// Formats keep their own colors here too, as in every other chart.
function donutClass(data, row, index) {
  return data.dimension === "format" ? formatClass(row.key) : categoryClass(data, row, index);
}

function donutChart(data) {
  const rows = data.rows.filter((row) => row.value > 0);
  if (!rows.length) return noBooks();
  const total = rows.reduce((sum, row) => sum + row.value, 0);
  const size = 128;
  const center = size / 2;
  const outer = 62;
  const inner = 43;
  const svg = s("svg", { class: "donut", width: size, height: size, viewBox: `0 0 ${size} ${size}`, role: "img", "aria-label": t("Donut chart. The list beside it has the values.") });
  let angle = 0;
  rows.forEach((row, index) => {
    const share = row.value / total;
    const end = angle + share * Math.PI * 2;
    const shape = rows.length === 1
      ? s("circle", { cx: center, cy: center, r: (outer + inner) / 2, class: `ring ${donutClass(data, row, index)}`, "stroke-width": outer - inner, fill: "none" })
      : s("path", { class: `arc ${donutClass(data, row, index)}`, d: arcPath(center, center, outer, inner, angle, end) });
    attachTip(shape, { ...row, label: tv(row.label), share: share * 100 }, data.metric);
    svg.append(shape);
    angle = end;
  });
  const middle = s("text", { class: "donut-total", x: center, y: center + 4, "text-anchor": "middle" });
  middle.textContent = num(total);
  const unit = s("text", { class: "donut-unit", x: center, y: center + 19, "text-anchor": "middle" });
  unit.textContent = metricUnit(total, data.metric);
  svg.append(middle, unit);
  return h("div", { class: "donut-chart" }, svg,
    h("ul", { class: "donut-legend" }, ...rows.map((row, index) => h("li", {},
      h("span", { class: `fmt-swatch ${donutClass(data, row, index)}` }),
      h("span", { class: "donut-name", text: tv(row.label) })))));
}

// One bar split by format, to see at a glance which one wins.
function splitChart(data) {
  const rows = data.rows.filter((row) => row.value > 0);
  if (!rows.length) return noBooks();
  const order = Object.keys(FORMAT_CLASSES);
  const sorted = data.dimension === "format"
    ? [...rows].sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key))
    : rows;
  const total = sorted.reduce((sum, row) => sum + row.value, 0);
  const lead = [...sorted].sort((a, b) => b.value - a.value)[0];
  const classOf = (row, index) => (data.dimension === "format" ? formatClass(row.key) : categoryClass(data, row, index));
  return h("div", { class: "split-chart" },
    h("p", { class: "split-lead" },
      h("strong", { text: shareText((lead.value / total) * 100) }),
      " ", t("of your {unit} are {value}", { unit: metricUnit(2, data.metric), value: tv(lead.label).toLowerCase() })),
    h("div", { class: "split-bar", role: "img", "aria-label": sorted.map((row) => `${tv(row.label)} ${shareText((row.value / total) * 100)}`).join(", ") },
      ...sorted.map((row, index) => {
        const share = (row.value / total) * 100;
        const part = h("div", { class: `split-part ${classOf(row, index)}`, style: `flex:${row.value}` },
          share >= 9 ? h("span", { text: shareText(share) }) : null);
        attachTip(part, { ...row, label: tv(row.label), share }, data.metric);
        return part;
      })),
    h("ul", { class: "split-legend" }, ...sorted.map((row, index) => h("li", {},
      h("span", { class: `fmt-swatch ${classOf(row, index)}` }),
      h("span", { class: "donut-name", text: tv(row.label) }),
      h("span", { class: "donut-value", text: `${formatValue(row.value, data.metric)} ${metricUnit(row.value, data.metric)}` })))));
}

// Everyone who gave or recommended books, with how many and how good they were.
function peopleChart(data) {
  if (!data.people.length) {
    return h("div", { class: "chart-empty", text: t("Nobody yet. Fill in “Who or where it came from” on a book.") });
  }
  return h("div", { class: "people" },
    ...data.people.map((person) => {
      const kinds = [
        person.gifts ? t(person.gifts === 1 ? "1 gift" : "{n} gifts", { n: num(person.gifts) }) : null,
        person.recommendations ? t(person.recommendations === 1 ? "1 recommendation" : "{n} recommendations", { n: num(person.recommendations) }) : null,
      ].filter(Boolean).join(" · ");
      return h("div", { class: "person" },
        h("div", { class: "person-name" }, h("strong", { text: person.name }), h("span", { class: "muted", text: kinds })),
        h("div", { class: "person-books", text: t(person.books === 1 ? "1 book" : "{n} books", { n: num(person.books) }) }),
        person.avg_rating === null
          ? h("span", { class: "muted small", text: t("Not rated") })
          : ratingStars(person.avg_rating));
    }));
}

function peopleTable(data) {
  return h("div", { class: "table-wrap" },
    h("table", { class: "data-table" },
      h("thead", {}, h("tr", {}, ...[t("Person"), t("Gifts"), t("Recommendations"), t("Books"), t("Average rating")].map((text, index) => h("th", { class: index ? "num" : "", text })))),
      h("tbody", {}, ...data.people.map((person) => h("tr", {},
        h("td", { text: person.name }),
        h("td", { class: "num", text: num(person.gifts) }),
        h("td", { class: "num", text: num(person.recommendations) }),
        h("td", { class: "num", text: num(person.books) }),
        h("td", { class: "num", text: person.avg_rating === null ? "–" : Number(person.avg_rating).toFixed(1) }))))));
}

// The daily tracker: a square per day, months across and days down, like a
// paper reading log. Each reading is a block of squares in a soft tone, the
// tones taking turns from one book to the next, outlined boldly around the
// whole period with fine lines between its days. Books read at the same time
// sit side by side within the month.
const TRACKER_TONES = 6;

function trackerSegments(data, year) {
  const months = Array.from({ length: 12 }, () => []);
  data.readings.forEach((reading, index) => {
    const first = new Date(Math.max(parseDay(reading.start).getTime(), Date.UTC(year, 0, 1)));
    const last = new Date(Math.min(parseDay(reading.end).getTime(), Date.UTC(year, 11, 31)));
    if (last < first) return;
    for (let month = first.getUTCMonth(); month <= last.getUTCMonth(); month++) {
      const from = month === first.getUTCMonth() ? first.getUTCDate() : 1;
      const to = month === last.getUTCMonth() ? last.getUTCDate() : daysInMonth(year, month);
      months[month].push({ index, from, to });
    }
  });
  // Overlapping readings get lanes, so each keeps its own column inside the month.
  return months.map((segments) => {
    const ends = [];
    segments.sort((a, b) => a.from - b.from || b.to - a.to).forEach((segment) => {
      let lane = ends.findIndex((end) => end < segment.from);
      if (lane === -1) lane = ends.length;
      ends[lane] = segment.to;
      segment.lane = lane;
    });
    return { segments, lanes: Math.max(1, ends.length) };
  });
}

function trackerChart(data) {
  const year = Number(data.year);
  const cell = 21;
  const tall = 12;
  const gap = 6;
  const left = 22;
  const top = 20;
  const width = left + 12 * cell + 11 * gap + 2;
  const height = top + 31 * tall + 2;
  const xOf = (month) => left + month * (cell + gap) + 1;
  const yOf = (day) => top + (day - 1) * tall + 1;
  const svg = s("svg", {
    class: "tracker", width, height, viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": t("Daily reading tracker for {year}. Use the Table button for the dates.", { year }),
  });
  const initials = t("J F M A M J J A S O N D").split(" ");
  initials.forEach((letter, month) => {
    const label = s("text", { class: "tracker-month", x: xOf(month) + cell / 2, y: 12, "text-anchor": "middle" });
    label.textContent = letter;
    svg.append(label);
    // The empty grid: one box per day of the month.
    const days = daysInMonth(year, month);
    svg.append(s("rect", { class: "tracker-paper", x: xOf(month), y: yOf(1), width: cell, height: days * tall }));
    for (let day = 2; day <= days; day++) {
      svg.append(s("line", { class: "tracker-rule", x1: xOf(month), x2: xOf(month) + cell, y1: yOf(day), y2: yOf(day) }));
    }
  });
  for (const day of [1, 5, 10, 15, 20, 25, 30]) {
    const label = s("text", { class: "tracker-day", x: left - 6, y: yOf(day) + tall / 2 + 3.5, "text-anchor": "end" });
    label.textContent = day;
    svg.append(label);
  }

  const pieces = new Map();
  trackerSegments(data, year).forEach(({ segments, lanes }, month) => {
    const laneWidth = cell / lanes;
    for (const segment of segments) {
      const reading = data.readings[segment.index];
      const x = xOf(month) + segment.lane * laneWidth;
      const y = yOf(segment.from);
      const h2 = (segment.to - segment.from + 1) * tall;
      const group = s("g", { class: `tracker-reading tone-${segment.index % TRACKER_TONES}${reading.ongoing ? " ongoing" : ""}` },
        s("rect", { class: "tracker-fill", x, y, width: laneWidth, height: h2 }));
      for (let day = segment.from + 1; day <= segment.to; day++) {
        group.append(s("line", { class: "tracker-inner", x1: x, x2: x + laneWidth, y1: yOf(day), y2: yOf(day) }));
      }
      group.append(s("rect", { class: "tracker-outline", x, y, width: laneWidth, height: h2 }));
      if (!pieces.has(segment.index)) pieces.set(segment.index, []);
      pieces.get(segment.index).push(group);
      svg.append(group);
    }
  });

  // Hovering any piece of a reading lights up the whole of it, across months.
  pieces.forEach((groups, index) => {
    const reading = data.readings[index];
    const lines = () => [h("strong", { text: reading.title }),
      reading.ongoing ? t("Since {date}, still reading", { date: shortDate(reading.start) }) : `${shortDate(reading.start)} – ${shortDate(reading.end)}`];
    const light = (on) => groups.forEach((group) => group.classList.toggle("active", on));
    groups.forEach((group, position) => {
      group.addEventListener("pointermove", (event) => { light(true); showTipContent(event.clientX, event.clientY, lines()); });
      group.addEventListener("pointerleave", () => { light(false); hideTip(); });
      group.addEventListener("click", () => goToBook({ id: reading.book_id }));
      if (position === 0 && data.readings.length <= KEYBOARD_MARK_LIMIT) {
        group.setAttribute("tabindex", "0");
        group.setAttribute("role", "link");
        group.setAttribute("aria-label", `${reading.title}: ${lines()[1]}`);
        group.addEventListener("focus", () => { const box = group.getBoundingClientRect(); light(true); showTipContent(box.right, box.top, lines()); });
        group.addEventListener("blur", () => { light(false); hideTip(); });
        group.addEventListener("keydown", (event) => { if (event.key === "Enter") goToBook({ id: reading.book_id }); });
      }
    });
  });

  const days = new Set();
  data.readings.forEach((reading) => {
    const first = Math.max(parseDay(reading.start).getTime(), Date.UTC(year, 0, 1));
    const last = Math.min(parseDay(reading.end).getTime(), Date.UTC(year, 11, 31));
    for (let time = first; time <= last; time += DAY_MS) days.add(time);
  });
  return h("div", { class: "tracker-wrap" },
    h("p", { class: "tracker-summary" }, h("strong", { text: num(days.size) }),
      ` ${t(days.size === 1 ? "day with a book open in {year}" : "days with a book open in {year}", { year })}`),
    svg);
}

function trackerView(data, widget) {
  if (data.noYear) {
    return h("div", { class: "chart-empty", text: t("Choose a year in “Finished in” above to see its daily tracker.") });
  }
  const notes = [];
  if (data.readings.some((reading) => reading.ongoing)) notes.push(t("Dashed outlines are books you're still reading."));
  if (data.without_start) {
    notes.push(t(data.without_start === 1 ? "1 reading finished this year has no start date, so it isn't drawn." : "{n} readings finished this year have no start date, so they aren't drawn.", { n: num(data.without_start) }));
  }
  let content;
  if (state.tableOpen.has(widget.id)) content = calendarTable(data);
  else if (!data.readings.length) content = h("div", { class: "chart-empty", text: t("No readings with a start date in {year}.", { year: data.year }) });
  else content = trackerChart(data);
  return h("div", {}, content, notes.length ? h("p", { class: "card-note", text: notes.join(" ") }) : null);
}

// --- Comparisons -------------------------------------------------------------

function compareItems(data) {
  if (data.kind === "values") {
    return data.metrics.map((metric) => ({ label: tv(metric.label), values: metric.values, metric: metric.id }));
  }
  return data.rows.map((row) => ({ label: tv(row.label), values: row.values, metric: data.metric }));
}

function compareLegend(series) {
  return h("div", { class: "cmp-legend" }, ...series.map((name, index) => h("span", { class: `cmp-key cmp-${index}` },
    h("span", { class: `cmp-swatch cmp-${index}` }), tv(name))));
}

// Outlined bars with the values written in each series' color, as the user chose.
function compareRows(items, series, ownScale) {
  const peakOf = (values) => Math.max(0, ...values.map((value) => value || 0)) || 1;
  const shared = peakOf(items.flatMap((item) => item.values));
  return h("div", { class: "cmp-rows" }, ...items.map((item) => {
    const peak = ownScale ? peakOf(item.values) : shared;
    return h("div", { class: "cmp-row" },
      h("div", { class: "cmp-label", text: item.label, "data-tip": item.label }),
      h("div", { class: "cmp-pair" }, ...item.values.map((value, index) => {
        const line = h("div", {
          class: "cmp-line", tabIndex: 0,
          "aria-label": `${item.label}, ${series[index]}: ${formatValue(value, item.metric)}`,
        },
          value ? h("div", { class: `cmp-bar cmp-${index}`, style: `width:calc((100% - 64px) * ${value / peak})` }) : null,
          h("span", { class: `cmp-value cmp-${index}`, text: formatValue(value, item.metric) }));
        attachTip(line, { label: `${item.label} · ${series[index]}`, value }, item.metric);
        return line;
      })));
  }));
}

function compareChart(data) {
  let items = compareItems(data);
  if (data.kind === "years" && !data.ordered) items = items.slice(0, TOP_BARS);
  if (!items.length || items.every((item) => item.values.every((value) => !value))) {
    return h("div", { class: "chart-empty", text: t("No data for this selection.") });
  }
  return h("div", {}, compareLegend(data.series), compareRows(items, data.series, data.kind === "values"));
}

function compareTable(data) {
  const items = compareItems(data).filter((item) => item.values.some(Boolean));
  const first = data.kind === "values" ? t("Measure") : tv(labelOf(state.meta.dimensions, data.dimension));
  return h("div", { class: "table-wrap" },
    h("table", { class: "data-table" },
      h("thead", {}, h("tr", {}, h("th", { text: first }),
        ...data.series.map((name) => h("th", { class: "num", text: tv(name) })))),
      h("tbody", {}, ...items.map((item) => h("tr", {},
        h("td", { text: item.label }),
        ...item.values.map((value) => h("td", { class: "num", text: formatValue(value, item.metric) })))))));
}

function dataTable(data, widget) {
  // Empty periods only exist to space the axis, so the table leaves them out.
  const rows = (data.kind === "map" ? withShares(data) : data.rows).filter((row) => row.value);
  const shares = rows.some((row) => row.share !== undefined);
  return h("div", { class: "table-wrap" },
    h("table", { class: "data-table" },
      h("thead", {}, h("tr", {},
        h("th", { text: tv(labelOf(state.meta.dimensions, widget.dimension)) }),
        h("th", { class: "num", text: tv(labelOf(state.meta.metrics, widget.metric)) }),
        shares ? h("th", { class: "num", text: t("% of total") }) : null)),
      h("tbody", {}, ...rows.map((row) => h("tr", {},
        h("td", { text: tv(row.label) }),
        h("td", { class: "num", text: formatValue(row.value, data.metric) }),
        shares ? h("td", { class: "num", text: shareText(row.share) }) : null)))));
}

// --- Searchable dropdowns ------------------------------------------------------
//
// Every <select> gets a button that opens a list with a search box. The select
// stays in the page, hidden, as the source of truth: forms read it, code sets
// it, and picking an option fires its change event as before.

const nativeValue = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");
const nativeIndex = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "selectedIndex");
const combos = new Set();
let openCombo = null;

function comboName(select) {
  if (select.getAttribute("aria-label")) return select.getAttribute("aria-label");
  const label = select.closest("label");
  if (!label) return "";
  // Only the label's own words, not the option texts inside it.
  return [...label.childNodes].filter((node) => node.nodeType === Node.TEXT_NODE).map((node) => node.textContent).join(" ").trim();
}

function syncCombo(select) {
  const combo = select.combo;
  if (!combo) return;
  const option = select.options[nativeIndex.get.call(select)];
  combo.text.textContent = option ? option.textContent : "";
  combo.button.disabled = select.disabled;
  // An empty choice is highlighted in the book form, like other empty fields.
  combo.button.classList.toggle("is-empty", nativeValue.get.call(select) === "");
}

function enhanceSelect(select) {
  if (select.combo || select.multiple) return;
  const text = h("span", { class: "combo-text" });
  const button = h("button", {
    type: "button", class: "combo-button", "aria-haspopup": "listbox", "aria-expanded": "false",
  }, text, icon("down"));
  const name = comboName(select);
  if (name) button.setAttribute("aria-label", name);
  button.addEventListener("click", () => (openCombo && openCombo.select === select ? closeCombo() : openComboFor(select)));
  button.addEventListener("keydown", (event) => {
    if (["ArrowDown", "ArrowUp", "Enter", " "].includes(event.key)) {
      event.preventDefault();
      openComboFor(select);
    }
  });
  select.combo = { button, text };
  select.classList.add("combo-native");
  select.tabIndex = -1;
  select.after(button);
  // Code that sets the value or changes the options keeps the button in step.
  Object.defineProperty(select, "value", {
    configurable: true,
    get() { return nativeValue.get.call(this); },
    set(value) { nativeValue.set.call(this, value); syncCombo(this); },
  });
  Object.defineProperty(select, "selectedIndex", {
    configurable: true,
    get() { return nativeIndex.get.call(this); },
    set(index) { nativeIndex.set.call(this, index); syncCombo(this); },
  });
  new MutationObserver(() => syncCombo(select)).observe(select, { childList: true, subtree: true, attributes: true });
  select.addEventListener("change", () => syncCombo(select));
  combos.add(select);
  syncCombo(select);
}

// Dropdowns, date fields and fields with suggestions, all drawn by the page.
function enhanceSelects(root) {
  if (!root.querySelectorAll) return;
  const all = (selector) => [...(root.matches && root.matches(selector) ? [root] : []), ...root.querySelectorAll(selector)];
  all("select").forEach(enhanceSelect);
  all('input[type="date"]').forEach(enhanceDate);
  all("input[data-suggest]").forEach(enhanceSuggest);
}

function comboEntries(select) {
  const entries = [];
  for (const child of select.children) {
    if (child.tagName === "OPTGROUP") {
      entries.push({ group: child.label });
      for (const option of child.children) entries.push({ option });
    } else if (child.tagName === "OPTION") {
      entries.push({ option: child });
    }
  }
  return entries;
}

function openComboFor(select) {
  closeCombo();
  closeFloat();
  const { button } = select.combo;
  const search = h("input", { type: "search", class: "combo-search", placeholder: t("Search…"), "aria-label": t("Search {name}", { name: comboName(select) || t("options") }), autocomplete: "off" });
  const list = h("ul", { class: "combo-list", role: "listbox", tabIndex: -1 });
  const panel = h("div", { class: "combo-panel" }, h("div", { class: "combo-search-wrap" }, icon("search"), search), list);
  // Inside a dialog the panel must live in the dialog, or it would sit under it.
  (select.closest("dialog") || document.body).append(panel);
  const state = { select, panel, search, list, items: [], active: -1 };
  openCombo = state;
  button.setAttribute("aria-expanded", "true");

  const render = () => {
    const query = nameKey(search.value);
    const current = nativeValue.get.call(select);
    const rows = [];
    state.items = [];
    let group = null;
    for (const entry of comboEntries(select)) {
      if (entry.group !== undefined) {
        group = h("li", { class: "combo-group", role: "presentation", text: entry.group });
        continue;
      }
      const { option } = entry;
      if (query && !nameKey(option.textContent).includes(query)) continue;
      if (group) { rows.push(group); group = null; }
      const item = h("li", {
        class: "combo-option", role: "option", id: `combo-${combos.size}-${state.items.length}`,
        "aria-selected": String(option.value === current),
      }, h("span", { text: option.textContent }), option.value === current ? icon("check") : null);
      if (option.disabled) item.setAttribute("aria-disabled", "true");
      item.addEventListener("pointerdown", (event) => event.preventDefault());
      item.addEventListener("click", () => choose(option));
      state.items.push({ item, option });
      rows.push(item);
    }
    list.replaceChildren(...(rows.length ? rows : [h("li", { class: "combo-none", text: t("No matches") })]));
    const selected = state.items.findIndex((entry) => entry.option.value === current);
    setActive(query ? 0 : Math.max(0, selected));
  };

  const setActive = (index) => {
    state.items.forEach(({ item }) => item.classList.remove("active"));
    state.active = state.items.length ? Math.max(0, Math.min(index, state.items.length - 1)) : -1;
    const entry = state.items[state.active];
    if (entry) {
      entry.item.classList.add("active");
      search.setAttribute("aria-activedescendant", entry.item.id);
      entry.item.scrollIntoView({ block: "nearest" });
    }
  };

  const choose = (option) => {
    if (option.disabled) return;
    const changed = nativeValue.get.call(select) !== option.value;
    select.value = option.value;
    closeCombo(true);
    if (changed) {
      select.dispatchEvent(new Event("input", { bubbles: true }));
      select.dispatchEvent(new Event("change", { bubbles: true }));
    }
  };

  search.setAttribute("role", "combobox");
  search.setAttribute("aria-expanded", "true");
  search.setAttribute("aria-controls", list.id = `combo-list-${combos.size}`);
  search.addEventListener("input", render);
  search.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") { event.preventDefault(); setActive(state.active + 1); }
    else if (event.key === "ArrowUp") { event.preventDefault(); setActive(state.active - 1); }
    else if (event.key === "Enter") {
      event.preventDefault();
      if (state.items[state.active]) choose(state.items[state.active].option);
    } else if (event.key === "Escape") {
      // Closes only the list, not the dialog around it.
      event.preventDefault();
      event.stopPropagation();
      closeCombo(true);
    } else if (event.key === "Tab") closeCombo();
  });
  render();
  placeCombo();
  search.focus();
}

function placeCombo() {
  if (!openCombo) return;
  const { panel, select } = openCombo;
  const box = select.combo.button.getBoundingClientRect();
  const width = Math.max(box.width, 220);
  panel.style.width = `${width}px`;
  panel.style.left = `${Math.max(8, Math.min(box.left, window.innerWidth - width - 8))}px`;
  const below = window.innerHeight - box.bottom - 12;
  const height = Math.min(panel.scrollHeight, 340);
  if (below < Math.min(height, 220) && box.top > below) {
    panel.style.top = "";
    panel.style.bottom = `${window.innerHeight - box.top + 4}px`;
  } else {
    panel.style.bottom = "";
    panel.style.top = `${box.bottom + 4}px`;
  }
}

function closeCombo(refocus) {
  if (!openCombo) return;
  const { panel, select } = openCombo;
  openCombo = null;
  panel.remove();
  select.combo.button.setAttribute("aria-expanded", "false");
  if (refocus) select.combo.button.focus();
}

// Selects added later, like the chart editor's, get the same treatment.
new MutationObserver((changes) => {
  for (const change of changes) {
    for (const node of change.addedNodes) if (node.nodeType === Node.ELEMENT_NODE) enhanceSelects(node);
  }
}).observe(document.body, { childList: true, subtree: true });
document.addEventListener("pointerdown", (event) => {
  if (openCombo && !openCombo.panel.contains(event.target) && !openCombo.select.combo.button.contains(event.target)) closeCombo();
});
window.addEventListener("resize", () => closeCombo());
document.addEventListener("scroll", (event) => {
  if (openCombo && !openCombo.panel.contains(event.target)) placeCombo();
}, true);
// Resetting a form puts its fields back without telling anyone.
document.addEventListener("reset", () => setTimeout(() => {
  combos.forEach(syncCombo);
  dateFields.forEach(syncDate);
  document.querySelectorAll(".field-error").forEach((note) => note.remove());
  document.querySelectorAll(".invalid").forEach((field) => field.classList.remove("invalid"));
}));

// --- Floating panels shared by dates and suggestions ----------------------------

let openFloat = null;

function closeFloat(refocus) {
  if (!openFloat) return;
  const { panel, anchor, onClose } = openFloat;
  openFloat = null;
  panel.remove();
  if (onClose) onClose();
  if (refocus) anchor.focus();
}

function showFloat(anchor, panel, onClose) {
  closeFloat();
  closeCombo();
  (anchor.closest("dialog") || document.body).append(panel);
  openFloat = { anchor, panel, onClose };
  placeFloat();
}

function placeFloat() {
  if (!openFloat) return;
  const { anchor, panel } = openFloat;
  const box = anchor.getBoundingClientRect();
  const width = panel.offsetWidth;
  panel.style.left = `${Math.max(8, Math.min(box.left, window.innerWidth - width - 8))}px`;
  const height = panel.offsetHeight;
  if (window.innerHeight - box.bottom - 8 < height && box.top > height + 8) {
    panel.style.top = `${box.top - height - 4}px`;
  } else {
    panel.style.top = `${box.bottom + 4}px`;
  }
}

document.addEventListener("pointerdown", (event) => {
  if (openFloat && !openFloat.panel.contains(event.target) && !openFloat.anchor.contains(event.target)) closeFloat();
});
window.addEventListener("resize", () => closeFloat());
document.addEventListener("scroll", (event) => {
  if (openFloat && !openFloat.panel.contains(event.target)) placeFloat();
}, true);

// --- Suggestions as you type ---------------------------------------------------
//
// Fields like saga or country suggest what the library already has. The values
// come from state.meta, named by the field's data-suggest.

function enhanceSuggest(input) {
  if (input.suggest) return;
  input.suggest = true;
  input.removeAttribute("list");
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-expanded", "false");
  let items = [];
  let active = -1;

  const setActive = (index) => {
    items.forEach(({ item }) => item.classList.remove("active"));
    active = items.length ? (index + items.length) % items.length : -1;
    if (items[active]) {
      items[active].item.classList.add("active");
      input.setAttribute("aria-activedescendant", items[active].item.id);
      items[active].item.scrollIntoView({ block: "nearest" });
    }
  };
  const pick = (value) => {
    input.value = value;
    closeFloat();
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
  };
  const open = () => {
    const values = (state.meta && state.meta[input.dataset.suggest]) || [];
    const query = nameKey(input.value);
    const matches = alphabetical(values.filter((value) => (!query || nameKey(value).includes(query)) && nameKey(value) !== query)).slice(0, 50);
    if (!matches.length) {
      if (openFloat && openFloat.anchor === input) closeFloat();
      return;
    }
    const list = h("ul", { class: "combo-list", role: "listbox", id: `suggest-${Math.random().toString(36).slice(2)}` });
    items = matches.map((value, index) => {
      const item = h("li", { class: "combo-option", role: "option", id: `${list.id}-${index}`, text: value });
      item.addEventListener("pointerdown", (event) => event.preventDefault());
      item.addEventListener("click", () => pick(value));
      return { item, value };
    });
    list.replaceChildren(...items.map(({ item }) => item));
    const panel = h("div", { class: "combo-panel suggest-panel" }, list);
    panel.style.width = `${input.getBoundingClientRect().width}px`;
    showFloat(input, panel, () => { input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); items = []; });
    input.setAttribute("aria-expanded", "true");
    input.setAttribute("aria-controls", list.id);
    active = -1;
  };
  input.addEventListener("focus", open);
  input.addEventListener("input", (event) => { if (event.isTrusted) open(); });
  input.addEventListener("blur", () => { if (openFloat && openFloat.anchor === input) closeFloat(); });
  input.addEventListener("keydown", (event) => {
    const showing = openFloat && openFloat.anchor === input;
    if (event.key === "ArrowDown") { event.preventDefault(); if (!showing) open(); else setActive(active + 1); }
    else if (event.key === "ArrowUp" && showing) { event.preventDefault(); setActive(active - 1); }
    else if (event.key === "Enter" && showing && items[active]) { event.preventDefault(); pick(items[active].value); }
    else if (event.key === "Escape" && showing) { event.preventDefault(); event.stopPropagation(); closeFloat(); }
  });
}

// --- Date fields ------------------------------------------------------------------
//
// The real date input stays hidden and keeps the value as YYYY-MM-DD. A button
// shows the date and opens a calendar drawn by the page, which respects the
// input's min and max. A typed date also works, in the calendar's own box.

const nativeInputValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value");
const dateFields = new Set();
const WEEKDAYS = t("Mo Tu We Th Fr Sa Su").split(" ");
const isoDay = (date) => date.toISOString().slice(0, 10);

function syncDate(input) {
  const value = nativeInputValue.get.call(input);
  input.dateButton.text.textContent = value ? shortDate(value) : t("Pick a date");
  input.dateButton.button.classList.toggle("is-empty", !value);
  input.dateButton.button.disabled = input.disabled;
}

function enhanceDate(input) {
  if (input.dateButton) return;
  const text = h("span", { class: "combo-text" });
  const button = h("button", { type: "button", class: "combo-button date-button", "aria-haspopup": "dialog" }, text, icon("calendar"));
  const name = comboName(input);
  if (name) button.setAttribute("aria-label", name);
  input.dateButton = { button, text };
  input.classList.add("combo-native");
  input.tabIndex = -1;
  input.after(button);
  Object.defineProperty(input, "value", {
    configurable: true,
    get() { return nativeInputValue.get.call(this); },
    set(value) { nativeInputValue.set.call(this, value); syncDate(this); },
  });
  button.addEventListener("click", () => (openFloat && openFloat.anchor === button ? closeFloat() : openCalendar(input)));
  dateFields.add(input);
  syncDate(input);
}

function openCalendar(input) {
  const { button } = input.dateButton;
  const min = input.min || "0001-01-01";
  const max = input.max || "9999-12-31";
  const chosen = input.value;
  const start = parseDay(chosen || (today() <= max ? today() : max));
  let shown = new Date(Date.UTC(start.getUTCFullYear(), start.getUTCMonth(), 1));
  let focusDay = isoDay(start);

  const typed = h("input", { type: "text", class: "date-typed", placeholder: LANG === "es" ? "AAAA-MM-DD" : "YYYY-MM-DD", value: chosen, inputMode: "numeric", "aria-label": t("Type a date"), autocomplete: "off" });
  const note = h("p", { class: "date-note", role: "status" });
  const title = h("span", { class: "date-title", "aria-live": "polite" });
  const grid = h("div", { class: "date-grid", role: "grid" });
  const nav = (label, iconName, months) => iconButton(iconName, label, () => { shown = new Date(Date.UTC(shown.getUTCFullYear(), shown.getUTCMonth() + months, 1)); draw(); });
  const panel = h("div", { class: "combo-panel date-panel", role: "dialog", "aria-label": t("Choose a date") },
    h("div", { class: "date-typed-row" }, typed),
    note,
    h("div", { class: "date-head" },
      nav(t("Previous year"), "left", -12), nav(t("Previous month"), "left", -1),
      title,
      nav(t("Next month"), "right", 1), nav(t("Next year"), "right", 12)),
    grid,
    h("div", { class: "date-foot" },
      h("button", { type: "button", class: "ghost", text: t("Clear"), onclick: () => choose("") }),
      h("button", { type: "button", class: "ghost", text: t("Today"), disabled: today() < min || today() > max, onclick: () => choose(today()) })));
  // The year arrows are doubled chevrons.
  panel.querySelectorAll(".date-head .icon-button")[0].append(icon("left"));
  panel.querySelectorAll(".date-head .icon-button")[3].append(icon("right"));

  const choose = (value) => {
    const changed = input.value !== value;
    input.value = value;
    closeFloat(true);
    if (changed) {
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
  };

  function draw() {
    const year = shown.getUTCFullYear();
    const month = shown.getUTCMonth();
    title.textContent = `${capitalize(monthName(month))} ${year}`;
    const offset = (shown.getUTCDay() + 6) % 7;
    const cells = WEEKDAYS.map((day) => h("span", { class: "date-weekday", role: "columnheader", text: day }));
    for (let i = 0; i < offset; i++) cells.push(h("span", { class: "date-blank" }));
    for (let day = 1; day <= daysInMonth(year, month); day++) {
      const iso = isoDay(new Date(Date.UTC(year, month, day)));
      const cell = h("button", {
        type: "button", class: "date-day", text: String(day), tabIndex: iso === focusDay ? 0 : -1,
        disabled: iso < min || iso > max, "aria-label": shortDate(iso), "data-day": iso,
        onclick: () => choose(iso),
      });
      if (iso === chosen) { cell.classList.add("chosen"); cell.setAttribute("aria-pressed", "true"); }
      if (iso === today()) cell.classList.add("today");
      cells.push(cell);
    }
    grid.replaceChildren(...cells);
  }

  grid.addEventListener("keydown", (event) => {
    const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
    if (!(event.key in moves)) return;
    event.preventDefault();
    const next = new Date(parseDay(event.target.dataset.day || focusDay).getTime() + moves[event.key] * DAY_MS);
    focusDay = isoDay(next);
    shown = new Date(Date.UTC(next.getUTCFullYear(), next.getUTCMonth(), 1));
    draw();
    const cell = grid.querySelector(`[data-day="${focusDay}"]`);
    if (cell) cell.focus();
  });
  panel.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { event.preventDefault(); event.stopPropagation(); closeFloat(true); }
  });
  typed.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    event.preventDefault();
    const value = typed.value.trim();
    if (!value) return choose("");
    const valid = /^\d{4}-\d{2}-\d{2}$/.test(value) && isoDay(parseDay(value)) === value;
    if (!valid) note.textContent = t("Use the form YYYY-MM-DD, like 2026-03-14.");
    else if (value < min) note.textContent = t("The earliest date allowed is {date}.", { date: shortDate(min) });
    else if (value > max) note.textContent = t("The latest date allowed is {date}.", { date: shortDate(max) });
    else choose(value);
  });

  draw();
  showFloat(button, panel, () => button.setAttribute("aria-expanded", "false"));
  button.setAttribute("aria-expanded", "true");
  const focus = grid.querySelector(`[data-day="${focusDay}"]`);
  (focus && !focus.disabled ? focus : typed).focus();
}

// --- Tooltips ------------------------------------------------------------------------
//
// Anything with data-tip shows it in a small label drawn by the page, after a
// short pause on hover, or at once on keyboard focus.

let hintTimer = null;

function showHint(target) {
  const hint = $("#hint");
  hint.textContent = target.dataset.tip;
  hint.hidden = false;
  const box = target.getBoundingClientRect();
  const width = hint.offsetWidth;
  hint.style.left = `${Math.max(8, Math.min(box.left + box.width / 2 - width / 2, window.innerWidth - width - 8))}px`;
  const below = box.bottom + 8 + hint.offsetHeight < window.innerHeight;
  hint.style.top = `${below ? box.bottom + 6 : box.top - hint.offsetHeight - 6}px`;
  // Inside an open dialog the hint must be in the dialog to be seen above it.
  const dialog = target.closest("dialog");
  if (dialog && hint.parentElement !== dialog) dialog.append(hint);
  else if (!dialog && hint.parentElement !== document.body) document.body.append(hint);
}

function hideHint() {
  clearTimeout(hintTimer);
  $("#hint").hidden = true;
}

document.addEventListener("pointerover", (event) => {
  const target = event.target.closest("[data-tip]");
  if (!target) return;
  clearTimeout(hintTimer);
  hintTimer = setTimeout(() => { if (target.isConnected) showHint(target); }, 450);
});
document.addEventListener("pointerout", (event) => {
  if (event.target.closest("[data-tip]")) hideHint();
});
document.addEventListener("focusin", (event) => {
  const target = event.target.closest("[data-tip]");
  if (target && target.matches(":focus-visible")) showHint(target);
});
document.addEventListener("focusout", hideHint);
document.addEventListener("pointerdown", hideHint);

// --- Form messages ---------------------------------------------------------------------
//
// Forms use novalidate, so the browser never shows its own bubbles. Problems
// are written under each field instead, and cleared as soon as it changes.

function fieldMessage(field) {
  const v = field.validity;
  if (v.valueMissing) return t("This is needed.");
  if (v.badInput) return t("Enter a number.");
  if (v.rangeUnderflow) return field.type === "date" ? t("Not before {date}.", { date: shortDate(field.min) }) : t("At least {n}.", { n: field.min });
  if (v.rangeOverflow) return field.type === "date" ? t("Not after {date}.", { date: shortDate(field.max) }) : t("At most {n}.", { n: field.max });
  if (v.stepMismatch) return field.step === "1" || field.step === "" ? t("Use a whole number.") : t("Use steps of {step}, like 4.2.", { step: field.step });
  return t("Check this value.");
}

function validateForm(target) {
  target.querySelectorAll(".field-error").forEach((note) => note.remove());
  let first = null;
  for (const field of target.querySelectorAll("input, select, textarea")) {
    field.classList.remove("invalid");
    if (field.disabled || field.checkValidity()) continue;
    field.classList.add("invalid");
    const shown = field.dateButton ? field.dateButton.button : field.combo ? field.combo.button : field;
    shown.classList.add("invalid");
    shown.after(h("span", { class: "field-error", role: "alert", text: fieldMessage(field) }));
    first = first || shown;
  }
  if (first) first.focus();
  return !first;
}

document.addEventListener("input", (event) => {
  const field = event.target;
  if (!field.classList || !field.classList.contains("invalid")) return;
  field.classList.remove("invalid");
  const shown = field.dateButton ? field.dateButton.button : field.combo ? field.combo.button : field;
  shown.classList.remove("invalid");
  const note = shown.nextElementSibling;
  if (note && note.classList.contains("field-error")) note.remove();
});

// --- Settings ----------------------------------------------------------------

const settingsForm = $("#catalog-settings");

function savedTheme() {
  try {
    const theme = localStorage.getItem("theme");
    return theme === "light" || theme === "dark" ? theme : "auto";
  } catch (error) {
    return "auto";
  }
}

const systemDark = window.matchMedia("(prefers-color-scheme: dark)");

// The theme on screen now: the one chosen, or the computer's.
function shownTheme() {
  return document.documentElement.dataset.theme || (systemDark.matches ? "dark" : "light");
}

function updateThemeToggle() {
  const next = shownTheme() === "dark" ? "light" : "dark";
  const button = $("#theme-toggle");
  const label = t(next === "dark" ? "Switch to dark mode" : "Switch to light mode");
  button.setAttribute("aria-label", label);
  button.dataset.tip = label;
  button.replaceChildren(icon(next === "dark" ? "moon" : "sun"));
  const choice = $("#theme-choice").querySelector(`[value="${savedTheme()}"]`);
  if (choice) choice.checked = true;
}

function applyTheme(theme) {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  updateThemeToggle();
  try {
    if (theme === "auto") localStorage.removeItem("theme");
    else localStorage.setItem("theme", theme);
  } catch (error) {
    // Without storage the choice still applies until the page is closed.
  }
}

function showSettings(settings) {
  const select = $("#search-language");
  select.replaceChildren(
    h("option", { value: "", text: t("Any language") }),
    ...byLabel(settings.languages.map((value) => ({ value, label: tv(value) }))).map(({ value, label }) => h("option", { value, text: label })));
  select.value = settings.search_language;
  $("#spain-isbn").checked = settings.spain_isbn;
  const suggestions = $("#suggestions-on");
  suggestions.checked = settings.suggestions;
  // Without Claude Code it can't be turned on, but it can always be turned off.
  suggestions.disabled = !settings.claude_installed && !settings.suggestions;
  $("#claude-missing").hidden = settings.claude_installed === true;
  // The page is always the newest, but a server started before an update can't answer yet.
  $("#claude-missing").textContent = settings.claude_installed === undefined
    ? t("The app was updated while it was open. Close it, start it again and reload this page to use this.")
    : t("Claude Code isn't installed on this computer. Install it and sign in to use this.");
  $("#google-key").value = "";
  $("#google-key-status").textContent = settings.google_books_key_set
    ? t("Used in searches. Your key ending in …{end} is saved. Paste a new one to replace it.", { end: settings.google_books_key_end })
    : t("Optional. Needs your own free key. Good for covers and for editions Open Library misses.");
  $("#google-key-remove").hidden = !settings.google_books_key_set;
  $("#settings-error").hidden = true;
}

async function openSettings() {
  updateThemeToggle();
  try {
    showSettings(await api("/api/settings"));
    $("#settings-sheet").showModal();
  } catch (error) {
    toast(error.message);
  }
}

async function saveSettings(changes, message) {
  const error = $("#settings-error");
  error.hidden = true;
  try {
    showSettings(await api("/api/settings", "PUT", changes));
    toast(message);
  } catch (problem) {
    error.textContent = problem.message;
    error.hidden = false;
  }
}

function saveGoogleKey() {
  const key = $("#google-key").value.trim();
  if (!key) {
    $("#settings-error").textContent = t("Paste a key first.");
    $("#settings-error").hidden = false;
    return;
  }
  saveSettings({ google_books_key: key }, t("Google Books key saved. Searches will use it from now on."));
}

async function removeGoogleKey() {
  const confirmed = await askConfirm({
    title: t("Remove your Google Books key?"),
    message: t("Searches will stop using Google Books. You can paste a key again at any time."),
    confirmLabel: t("Remove key"),
    danger: true,
  });
  if (!confirmed) return;
  saveSettings({ google_books_key: "" }, t("Google Books key removed."));
}

// --- Wiring ----------------------------------------------------------------

function wire() {
  // A new page starts at the top. Refreshing the same page keeps its place.
  window.addEventListener("hashchange", () => { window.scrollTo(0, 0); showView(); });
  $("#add-book").addEventListener("click", () => openBookDialog(null));
  $("#sync-kobo").addEventListener("click", openKoboDialog);
  $("#kobo-close").addEventListener("click", () => $("#kobo-dialog").close());
  $("#kobo-all").addEventListener("click", () => selectAllKobo(true));
  $("#kobo-none").addEventListener("click", () => selectAllKobo(false));
  $("#kobo-apply").addEventListener("click", applyKobo);
  $("#dialog-close").addEventListener("click", leaveBookDialog);
  $("#book-dialog").addEventListener("cancel", (event) => {
    if (event.target !== event.currentTarget) return;
    event.preventDefault();
    leaveBookDialog();
  });
  // The browser closes a dialog on a second Escape without asking, so the key is handled here.
  $("#book-dialog").addEventListener("keydown", (event) => {
    if (event.key !== "Escape" || event.defaultPrevented) return;
    event.preventDefault();
    leaveBookDialog();
  });
  // Closing or reloading the tab: browsers only allow their own message here.
  window.addEventListener("beforeunload", (event) => { if (hasUnsavedChanges()) event.preventDefault(); });
  $("#lookup-form").addEventListener("submit", runLookup);
  form.addEventListener("submit", saveBook);
  form.elements.status.addEventListener("change", prefillDates);
  form.elements.pub_year.max = new Date().getFullYear();
  form.elements.category.addEventListener("change", () => fillGenreOptions(form.elements.genre.value));
  form.elements.genre.addEventListener("change", genreChanged);
  form.elements.origin.addEventListener("change", originChanged);
  $("#no-origin-detail").addEventListener("change", (event) => {
    setDetailNone(event.target.checked);
    // No one to name usually means no origin at all, unless Gift or Recommendation was already chosen.
    if (event.target.checked && !form.elements.origin.value) {
      setField("origin", NO_ORIGIN);
      originChanged();
    }
  });
  form.elements.author.addEventListener("change", authorChanged);
  form.elements.title.addEventListener("change", titleChanged);
  form.elements.author_nobel.addEventListener("change", (event) => { nobelState = event.target.checked; });
  $("#delete-book").addEventListener("click", deleteBook);
  $("#add-reading").addEventListener("click", () => { addReadingRow(); updateWarnings(); });
  $("#detect-saga").addEventListener("click", () => detectSaga(false));
  $("#get-synopsis").addEventListener("click", synopsisIntoForm);
  recForm.addEventListener("submit", askForSuggestions);
  $("#rec-genres").addEventListener("click", openGenreChecks);
  $("#rec-lengths").addEventListener("click", openLengthChecks);
  form.addEventListener("input", updateWarnings);
  form.addEventListener("change", updateWarnings);

  $("#select-all").addEventListener("change", (event) => selectAllVisible(event.target.checked));
  $("#batch-clear").addEventListener("click", clearSelection);
  $("#batch-delete").addEventListener("click", deleteSelected);
  $("#batch-status").addEventListener("click", openBatchDialog);
  $("#batch-close").addEventListener("click", () => $("#batch-dialog").close());
  $("#batch-today").addEventListener("click", () => { batchForm.elements.finished_on.value = today(); showBatchProblems([]); });
  $("#batch-skip").addEventListener("click", skipBatchProblems);
  batchForm.addEventListener("submit", applyBatchStatus);
  batchForm.addEventListener("change", (event) => {
    if (event.target.name === "status") batchStatusChanged();
    else showBatchProblems([]);
  });

  $("#theme-choice").addEventListener("change", (event) => applyTheme(event.target.value));
  $("#theme-toggle").addEventListener("click", () => applyTheme(shownTheme() === "dark" ? "light" : "dark"));
  // The whole page is redrawn in the new language.
  const switchLanguage = (language) => { if (language !== LANG) { saveLanguage(language); location.reload(); } };
  $("#language-code").textContent = LANG === "es" ? "ES" : "EN";
  const languageLabel = t(LANG === "es" ? "Switch to English" : "Switch to Spanish");
  $("#language-toggle").setAttribute("aria-label", languageLabel);
  $("#language-toggle").dataset.tip = languageLabel;
  $("#language-toggle").addEventListener("click", () => switchLanguage(LANG === "es" ? "en" : "es"));
  $("#language-choice").querySelector(`[value="${LANG}"]`).checked = true;
  $("#language-choice").addEventListener("change", (event) => switchLanguage(event.target.value));
  systemDark.addEventListener("change", updateThemeToggle);
  $("#open-settings").addEventListener("click", openSettings);
  $("#settings-close").addEventListener("click", () => $("#settings-sheet").close());
  // A click on the dimmed area beside the settings sheet closes it. Forms keep
  // their dialogs open, so a stray click doesn't lose what was typed.
  document.querySelectorAll("dialog").forEach((dialog) => dialog.addEventListener("close", () => closeCombo()));
  $("#settings-sheet").addEventListener("click", (event) => { if (event.target === event.currentTarget) event.currentTarget.close(); });
  $("#sagas-toggle-all").addEventListener("click", toggleAllSagas);
  $("#search-language").addEventListener("change", (event) => saveSettings({ search_language: event.target.value }, t("Search language saved.")));
  $("#suggestions-on").addEventListener("change", async (event) => {
    const on = event.target.checked;
    await saveSettings({ suggestions: on }, t(on ? "Suggestions turned on." : "Suggestions turned off."));
    await refresh();
  });
  $("#spain-isbn").addEventListener("change", (event) => saveSettings({ spain_isbn: event.target.checked }, t("Catalogs saved.")));
  $("#google-key-save").addEventListener("click", saveGoogleKey);
  $("#google-key").addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); saveGoogleKey(); } });
  $("#google-key-remove").addEventListener("click", removeGoogleKey);
  settingsForm.addEventListener("submit", (event) => event.preventDefault());

  $("#lib-query").addEventListener("input", (event) => { state.libQuery = event.target.value; renderLibrary(); });
  $("#lib-sort").addEventListener("change", (event) => {
    state.libSort = { field: event.target.value, down: SORT_DOWN_FIRST.includes(event.target.value) };
    renderLibrary();
  });
  $("#lib-direction").addEventListener("click", () => { state.libSort.down = !state.libSort.down; renderLibrary(); });
  for (const key of ["from", "to", "min", "max"]) {
    $(`#lib-${key}`).addEventListener("input", (event) => { state.libRange[key] = event.target.value; renderLibrary(); });
  }
  $("#lib-clear").addEventListener("click", clearLibraryFilters);
  $("#lib-open-filters").addEventListener("click", () => { drawFilterSheet(); $("#filter-sheet").showModal(); });
  for (const id of ["#filter-close", "#filter-done"]) $(id).addEventListener("click", () => $("#filter-sheet").close());
  $("#filter-sheet").addEventListener("click", (event) => { if (event.target === event.currentTarget) event.currentTarget.close(); });

  for (const key of ["year", "status", "category", "genre", "country"]) {
    $(`#f-${key}`).addEventListener("change", (event) => {
      state.filters[key] = event.target.value;
      loadDashboard();
    });
  }

  document.addEventListener("visibilitychange", refreshIfChanged);
  window.addEventListener("focus", refreshIfChanged);
  // A dialog held the update back, so look again once it closes.
  document.addEventListener("close", refreshIfChanged, true);

  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (currentView() === "dashboard" && state.summary) drawDashboard();
    }, 150);
  });
}

translatePage();
fillIcons();
enhanceSelects(document);
updateThemeToggle();
wire();
refresh().catch((error) => toast(error.message));
