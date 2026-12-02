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
  libSort: "added",
  // Ids of the checked books. Always a subset of the books in view.
  selected: new Set(),
  visibleIds: [],
  tableOpen: new Set(),
  editOpen: new Set(),
  editingBook: null,
};

const TOP_BARS = 10;
const FULL_WIDTH_FROM = 30;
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

async function api(path, method = "GET", body) {
  const options = { method };
  if (body !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) {
    const error = new Error(data.error || "Request failed");
    // Batch actions list the books that broke a rule.
    error.problems = data.problems || [];
    throw error;
  }
  return data;
}

let toastTimer;
function toast(message) {
  const box = $("#toast");
  box.textContent = message;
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
const num = (value) => Number(value).toLocaleString("en-US");

function formatValue(value, metric) {
  if (value === null || value === undefined) return "–";
  if (metric === "avg_rating") return Number(value).toFixed(1);
  return num(value);
}

function metricUnit(value, metric) {
  if (metric === "books") return value === 1 ? "book" : "books";
  if (metric === "reads") return value === 1 ? "time" : "times";
  if (metric === "pages" || metric === "avg_pages") return value === 1 ? "page" : "pages";
  return "★";
}

// --- Navigation ------------------------------------------------------------

const VIEWS = ["library", "dashboard", "sagas", "settings"];

function currentView() {
  const view = location.hash.slice(1);
  return VIEWS.includes(view) ? view : "library";
}

function showView() {
  const view = currentView();
  for (const name of VIEWS) $("#" + name).hidden = name !== view;
  document.querySelectorAll("nav a").forEach((link) => {
    link.classList.toggle("active", link.dataset.view === view);
  });
  if (view === "dashboard") loadDashboard();
  else if (view === "sagas") renderSagas();
  else if (view === "settings") loadSettings();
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
    h("option", { value: "", text: "Not set" }),
    ...alphabetical(state.meta.languages).map((value) => h("option", { value, text: value })));
  $("#saga-options").replaceChildren(...state.meta.sagas.map((value) => h("option", { value })));
  $("#country-options").replaceChildren(...state.meta.countries.map((value) => h("option", { value })));
  $("#place-options").replaceChildren(...state.meta.places.map((value) => h("option", { value })));
  $("#origin-options").replaceChildren(...state.meta.origin_details.map((value) => h("option", { value })));
}

// --- Library ---------------------------------------------------------------

const SORTERS = {
  added: () => 0,
  finished: (a, b) => (b.finished_on || "").localeCompare(a.finished_on || ""),
  title: (a, b) => a.title.localeCompare(b.title),
  author: (a, b) => (a.author || "").localeCompare(b.author || ""),
};

function renderLibrary() {
  renderStatusTabs();

  // Ignores capitals and accents, so "circulo" finds "Círculo".
  const query = nameKey(state.libQuery);
  const visible = state.books
    .filter(inCurrentTab)
    .filter((book) => !query || nameKey(`${book.title} ${book.author || ""} ${book.saga || ""}`).includes(query))
    .sort(SORTERS[state.libSort]);

  const pages = visible.reduce((sum, book) => sum + (book.pages || 0), 0);
  const noun = visible.length === 1 ? "book" : "books";
  $("#lib-summary").textContent = visible.length ? `${num(visible.length)} ${noun} · ${num(pages)} pages` : "";
  // Books that leave the view are unchecked, so an action never reaches a book you can't see.
  state.visibleIds = visible.map((book) => book.id);
  const inView = new Set(state.visibleIds);
  for (const id of state.selected) if (!inView.has(id)) state.selected.delete(id);
  $("#book-list").replaceChildren(...visible.map(bookRow));
  updateSelection();

  const empty = $("#lib-empty");
  empty.hidden = visible.length > 0;
  empty.textContent = state.books.length ? "No books match this view." : "Your library is empty. Add your first book to get started.";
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
  $("#selection-count").textContent = `${num(count)} selected`;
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

// "“A”, “B”, “C” and 9 more", so a confirmation shows what it is about.
function someTitles(books, shown = 3) {
  const names = books.slice(0, shown).map((book) => `“${book.title}”`).join(", ");
  return books.length > shown ? `${names} and ${num(books.length - shown)} more` : names;
}

async function deleteSelected() {
  const books = selectedBooks();
  if (!books.length) return;
  const question = books.length === 1
    ? `Delete “${books[0].title}”? This can't be undone.`
    : `Delete ${num(books.length)} books? This can't be undone.\n\n${someTitles(books)}.`;
  if (!confirm(question)) return;
  try {
    const { deleted } = await api("/api/books/batch/delete", "POST", { ids: books.map((book) => book.id) });
    state.selected.clear();
    toast(`Deleted ${num(deleted)} ${deleted === 1 ? "book" : "books"}.`);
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
  $("#batch-title").textContent = `Change status of ${num(count)} ${count === 1 ? "book" : "books"}`;
  showBatchProblems([]);
  batchStatusChanged();
  $("#batch-dialog").showModal();
}

function batchStatusChanged() {
  const status = batchForm.elements.status.value;
  $("#batch-date").hidden = status !== "read";
  const already = selectedBooks().filter((book) => book.status === status).length;
  const notes = [BATCH_HINTS[status]];
  if (already) notes.push(`${num(already)} already ${already === 1 ? "has" : "have"} this status and won't change.`);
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
  if (problems.length > shown) items.push(h("li", { text: `and ${num(problems.length - shown)} more` }));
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
  const body = { ids: [...state.selected], status };
  if (status === "read" && batchForm.elements.finished_on.value) body.finished_on = batchForm.elements.finished_on.value;
  try {
    const { updated, unchanged } = await api("/api/books/batch/status", "POST", body);
    $("#batch-dialog").close();
    state.selected.clear();
    const kept = unchanged ? `, ${num(unchanged)} already had it` : "";
    toast(`Marked ${num(updated)} as ${capitalize(status)}${kept}.`);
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
  $("#batch-title").textContent = `Change status of ${num(count)} ${count === 1 ? "book" : "books"}`;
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
    text: `${status === "review" ? "To review" : capitalize(status)} ${counts[status]}`,
    "aria-pressed": String(state.libStatus === status),
    onclick: () => { state.libStatus = status; renderLibrary(); },
  }));
  $("#status-tabs").replaceChildren(...tabs);
}

function coverImage(url) {
  if (!url) return h("div", { class: "cover" });
  const image = h("img", { class: "cover", src: url, alt: "", loading: "lazy" });
  image.addEventListener("error", () => image.replaceWith(h("div", { class: "cover" })));
  return image;
}

function bookRow(book) {
  const details = [
    book.author, book.author_nobel ? "Nobel Prize" : null, book.pub_year, book.pages ? `${num(book.pages)} pages` : null,
    book.category, book.genre, sagaText(book), book.language, book.country, originText(book),
  ].filter(Boolean).join(" · ");
  const history = readingSummary(book);

  const statusSelect = h("select", {
    "aria-label": `Status of ${book.title}`,
    onchange: (event) => changeStatus(book, event.target.value),
  }, ...alphabetical(state.meta.statuses).map((status) => h("option", { value: status, text: capitalize(status), selected: status === book.status })));

  const check = h("input", {
    type: "checkbox",
    class: "book-check",
    checked: state.selected.has(book.id),
    "aria-label": `Select ${book.title}`,
    onchange: (event) => toggleBook(book.id, event.target.checked),
  });

  return h("li", { class: "book", "data-id": String(book.id) },
    check,
    coverImage(book.cover_url),
    h("div", {},
      h("button", { class: "book-title", text: book.title, onclick: () => openBookDialog(book) }),
      book.needs_review ? h("span", { class: "review-badge", text: "To review" }) : null,
      h("div", { class: "book-meta", text: details }),
      history ? h("div", { class: "book-meta", text: history }) : null,
      book.quote ? h("div", { class: "book-quote", text: `“${book.quote}”` }) : null),
    h("span", { class: "rating", text: book.rating ? `${book.rating} ★` : "" }),
    statusSelect);
}

function originText(book) {
  const kind = book.origin && book.origin !== NO_ORIGIN ? capitalize(book.origin) : "";
  const detail = book.origin_detail === NO_ORIGIN ? null : book.origin_detail;
  if (!detail) return kind || null;
  return kind ? `${kind} from ${detail}` : `From ${detail}`;
}

function readingSummary(book) {
  const finished = book.readings.filter((reading) => reading.finished_on);
  if (!finished.length) return null;
  const last = finished[finished.length - 1];
  const count = finished.length > 1 ? `Read ${finished.length} times, last on ${last.finished_on}` : `Finished ${last.finished_on}`;
  return [count, last.place, last.format].filter(Boolean).join(" · ");
}

async function changeStatus(book, status) {
  const readings = book.readings.map((reading) => ({ ...reading }));
  const open = readings.find((reading) => !reading.finished_on);
  if (status === "read") {
    if (open) open.finished_on = today();
    else if (!readings.length) readings.push({ finished_on: today() });
  }
  // Going back to "reading" on a finished book starts a re-read.
  if (status === "reading" && !open) readings.push({ started_on: today() });
  const updated = { ...book, status, readings };
  try {
    await api(`/api/books/${book.id}`, "PUT", updated);
  } catch (error) {
    toast(error.message);
  }
  await refresh();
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
  const option = (value) => h("option", { value, text: value });
  const choices = category
    ? alphabetical(groups[category]).map(option)
    : Object.entries(groups).map(([label, genres]) => h("optgroup", { label }, ...alphabetical(genres).map(option)));
  form.elements.genre.replaceChildren(h("option", { value: "", text: "Not set" }), ...choices);
  setField("genre", selected);
}

function setDetailNone(isNone) {
  const input = form.elements.origin_detail;
  $("#no-origin-detail").checked = isNone;
  input.disabled = isNone;
  input.placeholder = isNone ? "None" : " ";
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

function openBookDialog(book) {
  state.editingBook = book;
  lookupToken++;
  form.reset();
  $("#form-error").hidden = true;
  $("#lookup-results").replaceChildren();
  $("#lookup-status").textContent = "";
  $("#lookup-q").value = "";
  $("#dialog-title").textContent = book ? "Edit book" : "Add book";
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
  $("#detect-saga").disabled = false;
  $("#saga-status").textContent = "";
  updateWarnings();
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
  const place = h("input", { type: "text", value: reading.place || "", placeholder: " ", "data-field": "place" });
  place.setAttribute("list", "place-options");
  const format = h("select", { "data-field": "format" },
    h("option", { value: "", text: "Not set" }),
    ...alphabetical(state.meta.formats).map((value) => h("option", { value, text: value, selected: value === reading.format })));
  const row = h("div", { class: "reading-row" },
    h("label", {}, "Started", dateInput("started_on")),
    h("label", {}, "Finished", dateInput("finished_on")),
    h("label", {}, "Place", place),
    h("label", {}, "Format", format),
    h("button", { type: "button", class: "ghost", text: "✕", "aria-label": "Remove this reading", onclick: () => { row.remove(); updateWarnings(); } }));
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
  status.textContent = "Searching…";
  $("#lookup-results").replaceChildren();
  try {
    const { results, notes } = await api(`/api/lookup/search?q=${encodeURIComponent(query)}`);
    if (token !== lookupToken) return;
    const prompt = state.editingBook ? "Click the matching book to fill in its details." : "";
    // A catalog that failed is mentioned, but the others' results still show.
    status.textContent = [results.length ? prompt : "Nothing found. You can fill in the details below.", ...notes].filter(Boolean).join(" ");
    $("#lookup-results").replaceChildren(...results.map(resultRow));
  } catch (error) {
    if (token !== lookupToken) return;
    status.textContent = `${error.message}. You can fill in the details below.`;
  }
}

function resultRow(result) {
  // The publisher and year tell one edition from another.
  const details = [result.author, result.pub_year, result.publisher, result.pages ? `${num(result.pages)} pages` : null, result.source]
    .filter(Boolean).join(" · ");
  return h("li", {},
    h("button", { type: "button", class: "result", onclick: () => pickResult(result) },
      coverImage(result.cover_url),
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
  status.textContent = "Getting the edition's details…";
  try {
    const { pages, language } = await api(`/api/lookup/spain?id=${encodeURIComponent(result.spain_id)}`);
    if (picked !== result) return;
    if (pages && !form.elements.pages.value) setField("pages", pages);
    if (language && !form.elements.language.value) setField("language", language);
    status.textContent = "";
  } catch (error) {
    if (picked === result) status.textContent = "Couldn't get the number of pages for this edition. You can add it yourself.";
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
    if (twin) notes.push(`“${twin.title}” is already in your library (${capitalize(twin.status)}). Saving adds it a second time.`);
  }
  if (form.elements.status.value === "read" && !readingsFromForm().some((reading) => reading.finished_on)) {
    notes.push("Marked as Read without a finish date, so it won't appear in charts by month or year.");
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
    status.textContent = "Add a title first.";
    return;
  }
  const token = ++sagaToken;
  const button = $("#detect-saga");
  button.disabled = true;
  status.textContent = "Looking for a saga…";
  try {
    const { saga, number } = await api(`/api/lookup/saga?title=${encodeURIComponent(title)}`);
    if (token !== sagaToken) return;
    // When it runs by itself, it never replaces a saga the user already typed.
    if (!saga || (automatic && form.elements.saga.value)) {
      status.textContent = automatic ? "" : "No saga found for this title. You can type it in.";
      return;
    }
    setField("saga", saga);
    if (number !== null) setField("saga_number", number);
    status.textContent = number !== null
      ? `Found: ${saga}, book ${formatSagaNumber(number)}. Check it before saving.`
      : `Found the saga ${saga}. Its number wasn't found, so add it yourself.`;
  } catch (error) {
    if (token === sagaToken) status.textContent = automatic ? "" : `${error.message}. You can type the saga in.`;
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
    ? `${num(groups.length)} ${groups.length === 1 ? "saga" : "sagas"} · ${num(finished)} finished`
    : "";
  $("#saga-list").replaceChildren(...groups.map(sagaCard));
  $("#sagas-empty").hidden = groups.length > 0;
}

function sagaSource(group) {
  const { info } = group;
  const refresh = h("button", { type: "button", class: "ghost saga-refresh", text: "Refresh", onclick: () => fetchSagaCatalog(group.name, true) });
  if (!info || info.loading) return h("p", { class: "saga-source", text: "Looking up this saga's other books…" });
  if (info.error) return h("p", { class: "saga-source" }, `Couldn't reach Wikidata: ${info.error}. `, refresh);
  if (!info.found || !info.books.length) {
    return h("p", { class: "saga-source" }, "Wikidata doesn't list this saga's books yet, so only yours are shown. ", refresh);
  }
  return h("p", { class: "saga-source" }, `Missing books from Wikidata, checked ${info.fetched_at}. `, refresh);
}

async function addSagaBook(group, member) {
  const authors = group.books.map((book) => book.author).filter(Boolean);
  try {
    await api("/api/books", "POST", {
      title: member.title, status: "pending", saga: group.name, saga_number: member.number,
      author: authors[0] || null, pub_year: member.year,
    });
    await refresh();
    toast(`Added “${member.title}” as Pending.`);
  } catch (error) {
    toast(error.message);
  }
}

function sagaRow(group, row) {
  const number = h("span", { class: "saga-number", text: row.number === null ? "–" : `#${formatSagaNumber(row.number)}` });
  const isNext = row === group.next;
  if (row.book) {
    const label = capitalize(row.book.status);
    return h("li", { class: `saga-book status-${row.book.status}` }, number,
      h("button", { class: "book-title", text: row.book.title, onclick: () => openBookDialog(row.book) }),
      h("span", { class: "saga-state", text: isNext ? `${label} · next` : label }));
  }
  const year = row.member.year ? ` (${row.member.year})` : "";
  return h("li", { class: "saga-book missing" }, number,
    h("span", { class: "saga-missing-title", text: `${row.title}${year}`, title: "Not in your library" }),
    h("span", { class: "saga-state" }, isNext ? "Not yet yours · next " : "Not yet yours ",
      h("button", { type: "button", class: "ghost saga-add", text: "Add", "aria-label": `Add ${row.title} as pending`, onclick: () => addSagaBook(group, row.member) })));
}

function sagaCard(group) {
  const authors = [...new Set(group.books.map((book) => book.author).filter(Boolean))].join(", ");
  const total = group.rows.length;
  const nextTitle = group.next ? group.next.title + (group.next.book ? "" : " (not yet yours)") : "";
  const count = `${num(group.read)} of ${num(total)} read` + (nextTitle ? ` · Next: ${nextTitle}` : "");
  return h("article", { class: "card saga" },
    h("div", { class: "saga-head" },
      h("h3", { text: group.name }),
      authors ? h("span", { class: "muted", text: authors }) : null),
    h("div", { class: "saga-progress", role: "img", "aria-label": `${group.read} of ${total} read` },
      h("div", { class: "saga-progress-bar", style: `width:${(group.read / total) * 100}%` })),
    h("p", { class: "saga-count", text: count }),
    h("ol", { class: "saga-books" }, ...group.rows.map((row) => sagaRow(group, row))),
    sagaSource(group));
}

async function lookUpAuthor(name) {
  const status = $("#lookup-status");
  const token = ++lookupToken;
  status.textContent = `Looking up ${name}…`;
  let message = `Couldn't find details for ${name}. You can add them yourself.`;
  try {
    const { country, nobel } = await api(`/api/lookup/author?author=${encodeURIComponent(name)}`);
    if (token !== lookupToken) return;
    if (country && !form.elements.country.value) setField("country", country);
    // A tick the user changed while this was loading stays as they left it.
    if (nobelState === null && nobel !== null) setNobel(nobel);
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
  try {
    const book = { ...bookFromForm(), reviewed: true };
    if (state.editingBook) await api(`/api/books/${state.editingBook.id}`, "PUT", book);
    else await api("/api/books", "POST", book);
    $("#book-dialog").close();
    await refresh();
  } catch (problem) {
    error.textContent = problem.message;
    error.hidden = false;
  }
}

async function deleteBook() {
  const book = state.editingBook;
  if (!book || !confirm(`Delete "${book.title}"? This can't be undone.`)) return;
  try {
    await api(`/api/books/${book.id}`, "DELETE");
    $("#book-dialog").close();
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
  if (status === "read") {
    if (open) {
      finishedInput(open).value = today();
      markDate(finishedInput(open));
    } else if (!rows.length) addReadingRow({ finished_on: today() });
  }
  if (status === "reading" && !open) addReadingRow({ started_on: today() });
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
  const added = additions.map((item) => koboRow(item, capitalize(item.status), "addition"));
  const changed = changes.map((item) => koboRow(item, `${capitalize(item.from)} → ${capitalize(item.to)}`, "change"));
  $("#kobo-sections").replaceChildren(
    ...koboSection("New books", added),
    ...koboSection("Status changes", changed));
  const nothing = !additions.length && !changes.length;
  $("#kobo-summary").textContent = nothing
    ? "Your library already matches your Kobo."
    : `${num(unchanged)} already up to date. Nothing is saved until you press Apply selected.`;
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
    toast(`Added ${num(added)} and updated ${num(updated)}.`);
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
  const statuses = byLabel(state.meta.statuses.map((value) => ({ value, label: capitalize(value) })));
  fillSelect("#f-year", "year", asOptions(yearChoices()), "Any year");
  fillSelect("#f-status", "status", statuses, "All statuses");
  fillSelect("#f-category", "category", asOptions(alphabetical(state.meta.categories)), "All types");
  fillSelect("#f-genre", "genre", asOptions(alphabetical(state.meta.genres)), "All genres");
  fillSelect("#f-country", "country", asOptions(alphabetical(state.meta.countries)), "All countries");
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
  $("#kpis").replaceChildren(
    kpi("Books", formatValue(summary.books, "books")),
    kpi("Times read", formatValue(summary.reads, "reads")),
    kpi("Pages", formatValue(summary.pages, "pages")),
    kpi("Average length", summary.avg_pages === null ? "–" : `${num(summary.avg_pages)} pages`),
    kpi("Average rating", summary.avg_rating === null ? "–" : `${summary.avg_rating.toFixed(1)} ★`));

  const grid = $("#widgets");
  if (!state.widgets.length) {
    grid.replaceChildren(h("div", { class: "empty card full", text: "No charts yet. Use “Add chart” to build your dashboard." }));
    return;
  }
  grid.replaceChildren(...state.widgets.map(widgetCard));
  // Column charts need the card's real width, known only once it is in the page.
  state.widgets.forEach((widget) => drawWidgetBody(widget));
}

function kpi(label, value) {
  return h("div", { class: "kpi" },
    h("div", { class: "kpi-label", text: label }),
    h("div", { class: "kpi-value", text: value }));
}

const labelOf = (list, id) => list.find((item) => item.id === id).label;

const CHART_KINDS = [
  { id: "chart", label: "Breakdown" },
  { id: "years", label: "Compare two years" },
  { id: "values", label: "Compare two values" },
  { id: "calendar", label: "Reading calendar" },
];
const COMPARABLE_KINDS = ["category", "map"];
const isComparison = (widget) => widget.kind === "years" || widget.kind === "values";

function yearChoices() {
  const current = String(new Date().getFullYear());
  return [...new Set([current, ...state.meta.years])].sort().reverse();
}

// Each reading calendar shows one year, the current one unless another is picked on the card.
const calendarYears = new Map();
const calendarYear = (widget) => calendarYears.get(widget.id) || String(new Date().getFullYear());

function widgetRequest(widget, filters) {
  if (widget.kind === "calendar") {
    const params = new URLSearchParams(filters);
    params.delete("year");
    params.delete("status");
    params.set("year", calendarYear(widget));
    return api(`/api/calendar?${params}`);
  }
  const params = new URLSearchParams(filters);
  params.set("dimension", widget.dimension);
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
  if (widget.kind === "calendar") return "Reading calendar";
  if (widget.kind === "values") {
    const [a, b] = data ? data.series : widget.options.values;
    return `${a} vs ${b}`;
  }
  const metric = labelOf(state.meta.metrics, widget.metric);
  const dimension = labelOf(state.meta.dimensions, widget.dimension);
  const title = `${metric} by ${dimension.charAt(0).toLowerCase()}${dimension.slice(1)}`;
  return widget.kind === "years" ? `${title}, ${widget.options.years.join(" vs ")}` : title;
}

function widgetCard(widget) {
  const data = state.stats.get(widget.id);
  const index = state.widgets.indexOf(widget);
  const isFull = data.kind === "map" || data.kind === "calendar"
    || (data.kind === "ordered" && data.rows.length > FULL_WIDTH_FROM)
    || (data.kind === "years" && data.rows.length > TOP_BARS);
  const showingTable = state.tableOpen.has(widget.id);
  const title = widgetTitle(widget, data);

  const toggle = (set) => {
    if (set.has(widget.id)) set.delete(widget.id);
    else set.add(widget.id);
    drawDashboard();
  };

  return h("article", { class: `card${isFull ? " full" : ""}`, id: `widget-${widget.id}` },
    h("div", { class: "card-head" },
      h("h3", { text: title }),
      h("button", { class: "ghost", text: showingTable ? "Chart" : "Table", onclick: () => toggle(state.tableOpen) }),
      h("button", { class: "ghost", text: "Edit", onclick: () => toggle(state.editOpen) }),
      h("button", { class: "ghost", text: "←", disabled: index === 0, "aria-label": `Move ${title} earlier`, onclick: () => moveWidget(index, -1) }),
      h("button", { class: "ghost", text: "→", disabled: index === state.widgets.length - 1, "aria-label": `Move ${title} later`, onclick: () => moveWidget(index, 1) }),
      h("button", { class: "ghost", text: "✕", "aria-label": `Remove ${title}`, onclick: () => removeWidget(widget) })),
    state.editOpen.has(widget.id) ? widgetEditor(widget) : null,
    h("div", { class: "card-body" }),
    cardNote(data));
}

function cardNote(data) {
  if (data.kind === "calendar") return null;
  if (data.kind === "values") {
    return h("p", { class: "card-note", text: "Each measure has its own scale, so compare the two bars within a row." });
  }
  if (data.kind === "years") {
    const shown = !data.ordered && data.rows.length > TOP_BARS ? `Top ${TOP_BARS} of ${data.rows.length}. The table shows all.` : "";
    return shown ? h("p", { class: "card-note", text: shown }) : null;
  }
  const notes = [];
  if (data.kind === "category" && data.rows.length > TOP_BARS) {
    notes.push(`Top ${TOP_BARS} of ${data.rows.length}. The table shows all.`);
  }
  if (data.excluded > 0) {
    const verb = data.excluded === 1 ? "book isn't" : "books aren't";
    notes.push(`${num(data.excluded)} ${verb} shown because of missing data.`);
  }
  return notes.length ? h("p", { class: "card-note", text: notes.join(" ") }) : null;
}

function choiceSelect(label, value, options, onchange) {
  return h("label", {}, label,
    h("select", { onchange: (event) => onchange(event.target.value) },
      ...options.map((option) => h("option", { value: option.id, text: option.label, selected: option.id === value }))));
}

function widgetEditor(widget) {
  const save = (changes) => saveWidget(widget, changes);
  const parts = [choiceSelect("Chart", widget.kind, byLabel(CHART_KINDS), (kind) => changeKind(widget, kind))];
  // The calendar draws readings by their dates, so it has nothing else to choose.
  if (widget.kind === "calendar") return h("div", { class: "card-edit" }, ...parts);
  if (widget.kind !== "values") {
    parts.push(choiceSelect("Measure", widget.metric, byLabel(state.meta.metrics), (metric) => save({ metric })));
  }
  const dimensions = widget.kind === "values"
    ? state.meta.dimensions.filter((dimension) => COMPARABLE_KINDS.includes(dimension.kind))
    : state.meta.dimensions;
  parts.push(choiceSelect("Group by", widget.dimension, byLabel(dimensions), (dimension) => (
    widget.kind === "values" ? changeValuesDimension(widget, dimension) : save({ dimension }))));

  if (widget.kind === "years") {
    const years = yearChoices().map((year) => ({ id: year, label: year }));
    const [a, b] = widget.options.years;
    parts.push(choiceSelect("First year", a, years, (year) => save({ options: { years: [year, b] } })));
    parts.push(choiceSelect("Second year", b, years, (year) => save({ options: { years: [a, year] } })));
  }
  if (widget.kind === "values") {
    const [a, b] = widget.options.values;
    const placeholder = [a, b].map((value) => ({ id: value, label: value }));
    const first = choiceSelect("First", a, placeholder, (value) => save({ options: { values: [value, b] } }));
    const second = choiceSelect("Second", b, placeholder, (value) => save({ options: { values: [a, value] } }));
    parts.push(first, second);
    valueChoices(widget.dimension).then((choices) => {
      for (const [label, current] of [[first, a], [second, b]]) {
        const select = label.querySelector("select");
        select.replaceChildren(...choices.map((option) => h("option", { value: option.id, text: option.label, selected: option.id === current })));
      }
    }).catch(() => {});
  }
  return h("div", { class: "card-edit" }, ...parts);
}

// The values a breakdown has across the whole library, so any of them can be picked.
async function valueChoices(dimension) {
  const params = new URLSearchParams({ dimension, metric: "books" });
  const { rows } = await api(`/api/stats?${params}`);
  return byLabel(rows.map((row) => ({ id: String(row.key), label: String(row.label) })));
}

async function changeKind(widget, kind) {
  if (kind === "years") {
    const current = new Date().getFullYear();
    saveWidget(widget, { kind, options: { years: [String(current - 1), String(current)] } });
  } else if (kind === "values") {
    const comparable = COMPARABLE_KINDS.includes(state.meta.dimensions.find((d) => d.id === widget.dimension).kind);
    changeValuesDimension(widget, comparable ? widget.dimension : "category", kind);
  } else {
    saveWidget(widget, { kind, options: {} });
  }
}

async function changeValuesDimension(widget, dimension, kind = "values") {
  try {
    const choices = await valueChoices(dimension);
    if (choices.length < 2) {
      toast("That breakdown needs at least two values with books before they can be compared.");
      drawDashboard();
      return;
    }
    saveWidget(widget, { kind, dimension, options: { values: [choices[0].id, choices[1].id] } });
  } catch (error) {
    toast(error.message);
  }
}

function drawWidgetBody(widget) {
  const data = state.stats.get(widget.id);
  const body = document.querySelector(`#widget-${widget.id} .card-body`);
  if (widget.kind === "calendar") {
    body.replaceChildren(calendarView(data, widget, body.clientWidth || 900));
  } else if (isComparison(widget)) {
    body.replaceChildren(state.tableOpen.has(widget.id) ? compareTable(data) : compareChart(data));
  } else if (!data.rows.length) {
    body.replaceChildren(h("div", { class: "chart-empty", text: "No data for this selection." }));
  } else if (state.tableOpen.has(widget.id)) {
    body.replaceChildren(dataTable(data, widget));
  } else if (data.kind === "category") {
    body.replaceChildren(rankedBars(data));
  } else if (data.kind === "map") {
    body.replaceChildren(h("div", { class: "chart-empty", text: "Loading the map…" }));
    loadWorld()
      .then((world) => body.replaceChildren(mapChart(data, widget, world)))
      .catch(() => body.replaceChildren(h("div", { class: "chart-empty", text: "The map couldn't load. The Table button shows the values." })));
  } else {
    body.replaceChildren(columnChart(data, body.clientWidth || 520));
  }
}

async function saveAndReload(action) {
  try {
    await action();
    await loadDashboard();
  } catch (error) {
    toast(error.message);
  }
}

function saveWidget(widget, changes) {
  saveAndReload(() => api(`/api/widgets/${widget.id}`, "PUT", {
    kind: widget.kind, dimension: widget.dimension, metric: widget.metric, options: widget.options, ...changes,
  }));
}

function updateWidget(widget, field, value) {
  saveWidget(widget, { [field]: value });
}

function removeWidget(widget) {
  saveAndReload(() => api(`/api/widgets/${widget.id}`, "DELETE"));
}

function moveWidget(index, offset) {
  const ids = state.widgets.map((widget) => widget.id);
  [ids[index], ids[index + offset]] = [ids[index + offset], ids[index]];
  saveAndReload(() => api("/api/widgets/order", "PUT", { ids }));
}

function addWidget() {
  saveAndReload(async () => {
    const created = await api("/api/widgets", "POST", { dimension: "genre", metric: "pages" });
    state.editOpen.add(created.id);
  });
}

// --- Charts ----------------------------------------------------------------

function showTip(x, y, row, metric) {
  const value = row.value === null ? "No data" : `${formatValue(row.value, metric)} ${metricUnit(row.value, metric)}`;
  const share = row.share === undefined ? null : h("span", { class: "tip-share", text: `${shareText(row.share)} of the total` });
  showTipContent(x, y, [h("strong", { text: value }), row.label, share].filter(Boolean));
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
  return share > 0 && share < 1 ? "Under 1%" : `${Math.round(share)}%`;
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
      "aria-label": `${row.label}: ${formatValue(row.value, data.metric)} ${metricUnit(row.value, data.metric)}`,
    },
      h("div", { class: "hbar-label", text: row.label, title: row.label }),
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
    "aria-label": "Column chart. Use the Table button for the values.",
  });

  for (const tick of ticks) {
    const y = yOf(tick);
    if (tick !== 0) chart.append(s("line", { class: "grid", x1: margin.left, x2: width - margin.right, y1: y, y2: y }));
    const label = s("text", { x: margin.left - 8, y: y + 4, "text-anchor": "end" });
    label.textContent = compactTick(tick, top);
    chart.append(label);
  }

  const longest = Math.max(...rows.map((row) => row.label.length));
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
      hit.setAttribute("aria-label", `${row.label}: ${formatValue(row.value, data.metric)}`);
    }
    attachTip(hit, row, data.metric);
    group.append(hit);
    chart.append(group);

    if (index % labelEvery === 0) {
      const label = s("text", { x: center, y: height - 6, "text-anchor": "middle" });
      label.textContent = row.label;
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
  const zoomOut = button("−", "Zoom out", () => zoomBy(1 / MAP_ZOOM_STEP));
  const zoomIn = button("+", "Zoom in", () => zoomBy(MAP_ZOOM_STEP));
  const reset = button("Reset", "Show the whole world", () => show(full));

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
  return h("div", { class: "map-zoom", role: "group", "aria-label": "Zoom" }, zoomOut, zoomIn, reset);
}

function areaLabel(row, metric) {
  const share = row.share === undefined ? "" : `, ${shareText(row.share)} of the total`;
  return `${row.label}: ${formatValue(row.value, metric)} ${metricUnit(row.value, metric)}${share}`;
}

function mapLevelSwitch(widget, level) {
  const option = (value, label) => h("button", {
    type: "button", class: "ghost", text: label, "aria-pressed": String(level === value),
    onclick: () => { if (level !== value) updateWidget(widget, "dimension", value); },
  });
  return h("div", { class: "map-controls", role: "group", "aria-label": "Show by" },
    option("country", "Country"), option("continent", "Continent"));
}

function mapLegend(low, high, metric) {
  // With a single value there is no range to show, only the one shade used.
  const steps = low === high ? [MAP_STEPS - 1] : Array.from({ length: MAP_STEPS }, (_, step) => step);
  const swatches = steps.map((step) => h("span", { class: `map-swatch step-${step}` }));
  return h("div", { class: "map-legend" },
    low === high ? null : h("span", { text: formatValue(low, metric) }), ...swatches,
    h("span", { text: `${formatValue(high, metric)} ${metricUnit(high, metric)}` }),
    h("span", { class: "map-swatch no-data map-legend-gap" }), h("span", { text: "No data" }));
}

function mapChart(data, widget, world) {
  const level = widget.dimension === "continent" ? "continent" : "country";
  const { byArea, offMap } = mapRows(data, level, world);
  const values = [...byArea.values()].map((row) => row.value).filter((value) => value !== null);
  const high = Math.max(...values);
  // Counts start from zero. Averages, like ratings, spread over the range they actually have.
  const low = AVERAGES.includes(data.metric) ? Math.min(...values) : 0;
  const stepOf = (value) => (high === low ? MAP_STEPS - 1
    : Math.min(MAP_STEPS - 1, Math.floor(((value - low) / (high - low)) * MAP_STEPS)));

  const svg = s("svg", {
    class: "map", viewBox: `0 0 ${world.width} ${world.height}`, role: "img",
    "aria-label": `World map of ${widgetTitle(widget).toLowerCase()}. Use the Table button for the values.`,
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
    offMap.length ? h("p", { class: "card-note", text: `Not on the map: ${missing}.` }) : null);
}

// --- Reading calendar ----------------------------------------------------------
//
// One column per month and one row per day: each reading is a bar from its
// start day to its finish day, continuing at the top of the next month.

const CALENDAR_ROW = 13;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAY_MS = 86400000;

const daysInMonth = (year, month) => new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
const parseDay = (text) => new Date(`${text}T00:00:00Z`);
const shortDate = (text) => parseDay(text).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

// Splits each reading into one piece per month it touches, within the year.
function calendarSegments(readings, year) {
  const first = parseDay(`${year}-01-01`);
  const last = parseDay(`${year}-12-31`);
  const months = Array.from({ length: 12 }, () => []);
  readings.forEach((reading, index) => {
    const start = new Date(Math.max(parseDay(reading.start), first));
    const end = new Date(Math.min(parseDay(reading.end), last));
    if (end < start) return;
    for (let month = start.getUTCMonth(); month <= end.getUTCMonth(); month++) {
      const from = month === start.getUTCMonth() ? start.getUTCDate() : 1;
      const to = month === end.getUTCMonth() ? end.getUTCDate() : daysInMonth(year, month);
      months[month].push({ index, from, to, continues: from === 1 && month > start.getUTCMonth() });
    }
  });
  return months;
}

// Overlapping readings sit side by side. A reading coming from the previous month
// keeps its place when it can, so it reads as one bar across the columns.
function placeLanes(months) {
  let previous = new Map();
  return months.map((segments) => {
    const ends = [];
    const lanes = new Map();
    const order = [...segments].sort((a, b) => (b.continues - a.continues) || (a.from - b.from) || (b.to - a.to));
    for (const segment of order) {
      const wanted = segment.continues ? previous.get(segment.index) : undefined;
      let lane = wanted !== undefined && !(ends[wanted] >= segment.from) ? wanted : ends.findIndex((end) => end === undefined || end < segment.from);
      if (lane === -1) lane = ends.length;
      ends[lane] = segment.to;
      segment.lane = lane;
      lanes.set(segment.index, lane);
    }
    previous = lanes;
    return { segments, lanes: Math.max(1, ends.length) };
  });
}

function calendarYearSelect(widget) {
  const current = calendarYear(widget);
  const years = [...new Set([current, ...yearChoices()])].sort().reverse();
  return h("label", { class: "cal-year" }, "Year",
    h("select", {
      onchange: (event) => { calendarYears.set(widget.id, event.target.value); loadDashboard(); },
    }, ...years.map((year) => h("option", { value: year, text: year, selected: year === current }))));
}

function calendarTip(x, y, reading) {
  const days = Math.round((parseDay(reading.end) - parseDay(reading.start)) / DAY_MS) + 1;
  const dates = reading.ongoing
    ? `Since ${shortDate(reading.start)}, still reading`
    : `${shortDate(reading.start)} – ${shortDate(reading.end)}`;
  showTipContent(x, y, [h("strong", { text: reading.title }), dates,
    h("span", { class: "tip-share", text: `${num(days)} ${days === 1 ? "day" : "days"}` })]);
}

function calendarChart(data, width) {
  const year = Number(data.year);
  const margin = { top: 6, right: 6, bottom: 22, left: 28 };
  const height = margin.top + 31 * CALENDAR_ROW + margin.bottom;
  const column = (width - margin.left - margin.right) / 12;
  const svg = s("svg", {
    class: "calendar", width, height, viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": `Reading calendar for ${data.year}. Use the Table button for the dates.`,
  });

  for (const day of [1, 5, 10, 15, 20, 25, 31]) {
    const label = s("text", { x: margin.left - 6, y: margin.top + (day - 0.5) * CALENDAR_ROW + 4, "text-anchor": "end" });
    label.textContent = day;
    svg.append(label);
  }
  MONTHS.forEach((name, month) => {
    const x = margin.left + month * column;
    svg.append(s("rect", { class: "cal-month", x: x + 1, y: margin.top, width: column - 2, height: daysInMonth(year, month) * CALENDAR_ROW, rx: 3 }));
    const label = s("text", { x: x + column / 2, y: height - 6, "text-anchor": "middle" });
    label.textContent = name;
    svg.append(label);
  });

  const focusable = data.readings.length <= KEYBOARD_MARK_LIMIT;
  const bars = new Map();
  placeLanes(calendarSegments(data.readings, year)).forEach(({ segments, lanes }, month) => {
    const lane = (column - 6) / lanes;
    for (const segment of segments) {
      const reading = data.readings[segment.index];
      const bar = s("rect", {
        class: `cal-bar${reading.ongoing ? " ongoing" : ""}`,
        x: margin.left + month * column + 3 + segment.lane * lane,
        y: margin.top + (segment.from - 1) * CALENDAR_ROW + 1,
        width: Math.max(2, lane - 2),
        height: Math.max(3, (segment.to - segment.from + 1) * CALENDAR_ROW - 2),
        rx: 2,
      });
      if (!bars.has(segment.index)) bars.set(segment.index, []);
      bars.get(segment.index).push(bar);
      svg.append(bar);
    }
  });

  // Hovering any piece of a reading lights up all of it, across months.
  bars.forEach((pieces, index) => {
    const reading = data.readings[index];
    const light = (on) => pieces.forEach((piece) => piece.classList.toggle("active", on));
    pieces.forEach((piece, position) => {
      piece.addEventListener("pointermove", (event) => { light(true); calendarTip(event.clientX, event.clientY, reading); });
      piece.addEventListener("pointerleave", () => { light(false); hideTip(); });
      if (focusable && position === 0) {
        piece.setAttribute("tabindex", "0");
        piece.setAttribute("aria-label", `${reading.title}: ${shortDate(reading.start)} to ${reading.ongoing ? "today" : shortDate(reading.end)}`);
        piece.addEventListener("focus", () => {
          const box = piece.getBoundingClientRect();
          light(true);
          calendarTip(box.left + box.width / 2, box.top, reading);
        });
        piece.addEventListener("blur", () => { light(false); hideTip(); });
      }
    });
  });
  return svg;
}

function calendarTable(data) {
  return h("div", { class: "table-wrap" },
    h("table", { class: "data-table" },
      h("thead", {}, h("tr", {}, ...["Book", "Started", "Finished", "Days"].map((text, index) => h("th", { class: index === 3 ? "num" : "", text })))),
      h("tbody", {}, ...data.readings.map((reading) => {
        const days = Math.round((parseDay(reading.end) - parseDay(reading.start)) / DAY_MS) + 1;
        return h("tr", {},
          h("td", { text: reading.title }),
          h("td", { text: shortDate(reading.start) }),
          h("td", { text: reading.ongoing ? "Still reading" : shortDate(reading.end) }),
          h("td", { class: "num", text: num(days) }));
      }))));
}

function calendarView(data, widget, width) {
  const notes = [];
  if (data.readings.some((reading) => reading.ongoing)) notes.push("Lighter bars are books you're still reading.");
  if (data.without_start) {
    const which = data.without_start === 1 ? "reading finished this year has" : "readings finished this year have";
    notes.push(`${num(data.without_start)} ${which} no start date, so ${data.without_start === 1 ? "it isn't" : "they aren't"} drawn.`);
  }
  let content;
  if (state.tableOpen.has(widget.id)) content = calendarTable(data);
  else if (!data.readings.length) content = h("div", { class: "chart-empty", text: `No readings with a start date in ${data.year}.` });
  else content = calendarChart(data, width);
  return h("div", { class: "calendar-view" },
    h("div", { class: "cal-toolbar" }, calendarYearSelect(widget)),
    content,
    notes.length ? h("p", { class: "card-note", text: notes.join(" ") }) : null);
}

// --- Comparisons -------------------------------------------------------------

function compareItems(data) {
  if (data.kind === "values") {
    return data.metrics.map((metric) => ({ label: metric.label, values: metric.values, metric: metric.id }));
  }
  return data.rows.map((row) => ({ label: row.label, values: row.values, metric: data.metric }));
}

function compareLegend(series) {
  return h("div", { class: "cmp-legend" }, ...series.map((name, index) => h("span", { class: `cmp-key cmp-${index}` },
    h("span", { class: `cmp-swatch cmp-${index}` }), name)));
}

// Outlined bars with the values written in each series' color, as the user chose.
function compareRows(items, series, ownScale) {
  const peakOf = (values) => Math.max(0, ...values.map((value) => value || 0)) || 1;
  const shared = peakOf(items.flatMap((item) => item.values));
  return h("div", { class: "cmp-rows" }, ...items.map((item) => {
    const peak = ownScale ? peakOf(item.values) : shared;
    return h("div", { class: "cmp-row" },
      h("div", { class: "cmp-label", text: item.label, title: item.label }),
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
    return h("div", { class: "chart-empty", text: "No data for this selection." });
  }
  return h("div", {}, compareLegend(data.series), compareRows(items, data.series, data.kind === "values"));
}

function compareTable(data) {
  const items = compareItems(data).filter((item) => item.values.some(Boolean));
  const first = data.kind === "values" ? "Measure" : labelOf(state.meta.dimensions, data.dimension);
  return h("div", { class: "table-wrap" },
    h("table", { class: "data-table" },
      h("thead", {}, h("tr", {}, h("th", { text: first }),
        ...data.series.map((name) => h("th", { class: "num", text: name })))),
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
        h("th", { text: labelOf(state.meta.dimensions, widget.dimension) }),
        h("th", { class: "num", text: labelOf(state.meta.metrics, widget.metric) }),
        shares ? h("th", { class: "num", text: "% of total" }) : null)),
      h("tbody", {}, ...rows.map((row) => h("tr", {},
        h("td", { text: row.label }),
        h("td", { class: "num", text: formatValue(row.value, data.metric) }),
        shares ? h("td", { class: "num", text: shareText(row.share) }) : null)))));
}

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

function applyTheme(theme) {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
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
    h("option", { value: "", text: "Any language" }),
    ...alphabetical(settings.languages).map((language) => h("option", { value: language, text: language })));
  select.value = settings.search_language;
  $("#spain-isbn").checked = settings.spain_isbn;
  $("#google-key").value = "";
  $("#google-key-status").textContent = settings.google_books_key_set
    ? `Used in searches. Your key ending in …${settings.google_books_key_end} is saved. Paste a new one to replace it.`
    : "Optional. Needs your own free key. Good for covers and for editions Open Library misses.";
  $("#google-key-remove").hidden = !settings.google_books_key_set;
  $("#settings-error").hidden = true;
}

async function loadSettings() {
  $("#theme-choice").querySelector(`[value="${savedTheme()}"]`).checked = true;
  try {
    showSettings(await api("/api/settings"));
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
    $("#settings-error").textContent = "Paste a key first.";
    $("#settings-error").hidden = false;
    return;
  }
  saveSettings({ google_books_key: key }, "Google Books key saved. Searches will use it from now on.");
}

function removeGoogleKey() {
  if (!confirm("Remove your Google Books key? Searches will stop using Google Books.")) return;
  saveSettings({ google_books_key: "" }, "Google Books key removed.");
}

// --- Wiring ----------------------------------------------------------------

function wire() {
  window.addEventListener("hashchange", showView);
  $("#add-book").addEventListener("click", () => openBookDialog(null));
  $("#sync-kobo").addEventListener("click", openKoboDialog);
  $("#kobo-close").addEventListener("click", () => $("#kobo-dialog").close());
  $("#kobo-all").addEventListener("click", () => selectAllKobo(true));
  $("#kobo-none").addEventListener("click", () => selectAllKobo(false));
  $("#kobo-apply").addEventListener("click", applyKobo);
  $("#dialog-close").addEventListener("click", () => $("#book-dialog").close());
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
  $("#add-widget").addEventListener("click", addWidget);
  $("#add-reading").addEventListener("click", () => { addReadingRow(); updateWarnings(); });
  $("#detect-saga").addEventListener("click", () => detectSaga(false));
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
  $("#search-language").addEventListener("change", (event) => saveSettings({ search_language: event.target.value }, "Search language saved."));
  $("#spain-isbn").addEventListener("change", (event) => saveSettings({ spain_isbn: event.target.checked }, "Catalogs saved."));
  $("#google-key-save").addEventListener("click", saveGoogleKey);
  $("#google-key").addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); saveGoogleKey(); } });
  $("#google-key-remove").addEventListener("click", removeGoogleKey);
  settingsForm.addEventListener("submit", (event) => event.preventDefault());

  $("#lib-query").addEventListener("input", (event) => { state.libQuery = event.target.value; renderLibrary(); });
  $("#lib-sort").addEventListener("change", (event) => { state.libSort = event.target.value; renderLibrary(); });

  for (const key of ["year", "status", "category", "genre", "country"]) {
    $(`#f-${key}`).addEventListener("change", (event) => {
      state.filters[key] = event.target.value;
      loadDashboard();
    });
  }

  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      if (currentView() === "dashboard" && state.summary) drawDashboard();
    }, 150);
  });
}

wire();
refresh().catch((error) => toast(error.message));
