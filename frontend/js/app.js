// RentHub demo client: hash router + screens. No framework, no build step.
import { api, ApiError, SESSION_EVENT, session } from "./api.js";

// ---------- constants (mirror backend choices) ----------

const PROPERTY_TYPES = { APARTMENT: "Квартира", STUDIO: "Студия", HOUSE: "Дом", ROOM: "Комната" };
const FEDERAL_STATES = {
  BW: "Baden-Württemberg", BY: "Bayern", BE: "Berlin", BB: "Brandenburg", HB: "Bremen",
  HH: "Hamburg", HE: "Hessen", MV: "Mecklenburg-Vorpommern", NI: "Niedersachsen",
  NW: "Nordrhein-Westfalen", RP: "Rheinland-Pfalz", SL: "Saarland", SN: "Sachsen",
  ST: "Sachsen-Anhalt", SH: "Schleswig-Holstein", TH: "Thüringen",
};
const ORDERINGS = {
  "-created_at": "Сначала новые",
  price: "Сначала дешёвые",
  "-price": "Сначала дорогие",
  "-views_count": "Популярные (просмотры)",
  "-reviews_count": "Больше отзывов",
};
const STATUS_LABELS = {
  PENDING: "Ожидает", CONFIRMED: "Подтверждена", REJECTED: "Отклонена",
  CANCELED: "Отменена", CHECKED_IN: "Заселение", EXPIRED: "Истекла",
};
// Who canceled (Reservation.canceled_by).
const CANCELED_BY_LABELS = { RENTER: "гостем", LESSOR: "арендодателем" };
const MAX_PHOTOS = 10;
const DEMO_PASSWORD = "Demo-Pass-2026";
const DEMO_ACCOUNTS = [
  { email: "tom@demo.example.com", name: "Tom", hint: "арендатор: отзыв, отмена" },
  { email: "lena@demo.example.com", name: "Lena", hint: "арендатор: бронирование" },
  { email: "anna@demo.example.com", name: "Anna", hint: "арендодатель: подтвердить бронь" },
  { email: "julia@demo.example.com", name: "Julia", hint: "обе роли: заселить гостя" },
  { email: "lukas@demo.example.com", name: "Lukas", hint: "арендодатель: много объявлений" },
];

// User-friendly texts for backend error codes.
const ERROR_MESSAGES = {
  NETWORK_ERROR: "Нет соединения с сервером.",
  INVALID_CREDENTIALS: "Неверный логин или пароль.",
  EMAIL_ALREADY_EXISTS: "Пользователь с таким email уже существует.",
  USERNAME_ALREADY_EXISTS: "Это имя пользователя уже занято.",
  THROTTLED: "Слишком много попыток. Подождите минуту.",
  DATE_IN_PAST: "Даты не могут быть в прошлом.",
  START_DATE_GREATER_END_DATE: "Дата выезда должна быть позже даты заезда.",
  STAY_TOO_LONG: "Забронировать можно не больше чем на 90 ночей.",
  DATE_IS_OCCUPIED: "Эти даты уже заняты.",
  CANNOT_BOOK_OWN_LISTING: "Нельзя бронировать своё объявление.",
  BOOKING_TOO_FAR_AHEAD: "Бронировать можно не больше чем на год вперёд.",
  CANT_BE_CANCELED: "Подтверждённую бронь можно отменить не позже чем за 2 дня до заезда.",
  LESSOR_CANT_CANCEL: "Арендодатель может отменить бронь только до дня заезда.",
  RESERVATION_EXPIRED: "Заявка истекла: арендодатель не ответил вовремя.",
  CHECK_IN_TOO_EARLY: "Заселение возможно с дня заезда.",
  CHECK_IN_TOO_LATE: "Отметить заселение можно только до дня выезда.",
  INVALID_STATUS_TRANSITION: "Из текущего статуса так нельзя.",
  STATUS_NOT_ALLOWED_FOR_ROLE: "Ваша роль не может поставить такой статус.",
  STAY_NOT_ACCEPTED: "Отзыв можно оставить только о подтверждённой поездке.",
  STAY_NOT_FINISHED: "Отзыв можно оставить с дня выезда.",
  REVIEW_ALREADY_EXISTS: "Вы уже оставили отзыв об этой поездке.",
  LISTING_HAS_RESERVATIONS: "У объявления есть брони — его можно только скрыть.",
  INVALID_PHOTO: "Файл не похож на фото: подходят JPEG, PNG и WebP.",
  PHOTO_TOO_LARGE: "Фото слишком большое: не больше 5 МБ.",
  TOO_MANY_PHOTOS: "У объявления может быть не больше 10 фото.",
  PHOTO_NOT_FOUND: "Фото не найдено.",
  LISTING_FIELDS_LOCKED: "У объявления есть брони или отзывы: адрес, тип и комнаты менять нельзя.",
  LISTING_NOT_FOUND: "Объявление не найдено.",
  PERMISSION_DENIED: "Недостаточно прав.",
  NOT_AUTHENTICATED: "Войдите в аккаунт.",
};

// ---------- helpers ----------

const app = document.getElementById("app");

const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);

const money = (value) => `${Number(value).toLocaleString("de-DE", { minimumFractionDigits: 2 })} €`;

function isoDate(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}
const todayIso = () => isoDate(new Date());
const addDays = (iso, days) => {
  const date = new Date(`${iso}T00:00:00`);
  date.setDate(date.getDate() + days);
  return isoDate(date);
};
const daysBetween = (fromIso, toIso) =>
  Math.round((new Date(`${toIso}T00:00:00`) - new Date(`${fromIso}T00:00:00`)) / 86_400_000);
const formatDate = (iso) => new Date(`${iso}T00:00:00`).toLocaleDateString("ru-RU", { day: "numeric", month: "short", year: "numeric" });
const stars = (rating) => (rating == null ? "нет оценок" : `★ ${rating.toFixed(1)}`);

function errorText(error) {
  if (!(error instanceof ApiError)) return "Что-то пошло не так.";
  if (ERROR_MESSAGES[error.code]) return ERROR_MESSAGES[error.code];
  if (error.code === "VALIDATION_ERROR" && error.detail && typeof error.detail === "object") {
    return Object.entries(error.detail)
      .map(([field, messages]) => `${field}: ${[].concat(messages).map((m) => (typeof m === "object" ? JSON.stringify(m) : m)).join(" ")}`)
      .join("; ");
  }
  return typeof error.detail === "string" ? error.detail : error.code;
}

let toastTimer;
function toast(message, kind = "info") {
  const element = document.getElementById("toast");
  element.textContent = message;
  element.className = `toast toast--${kind} toast--visible`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove("toast--visible"), 3500);
}

// Run an API action from a button: disable it while running, report the result.
async function act(button, action, successMessage) {
  button.disabled = true;
  try {
    await action();
    if (successMessage) toast(successMessage, "success");
    return true;
  } catch (error) {
    toast(errorText(error), "error");
    return false;
  } finally {
    button.disabled = false;
  }
}

const loading = () => `<div class="loading" aria-busy="true">Загрузка…</div>`;
const empty = (text) => `<p class="empty">${escapeHtml(text)}</p>`;
const statusBadge = (status) => `<span class="badge badge--${status.toLowerCase()}">${STATUS_LABELS[status] ?? status}</span>`;

// ---------- navigation ----------

function renderNav() {
  const user = session.user;
  const links = [`<a href="#/">Поиск</a>`];
  if (session.hasRole("RENTER")) links.push(`<a href="#/bookings">Мои брони</a>`);
  if (session.hasRole("LESSOR")) {
    links.push(`<a href="#/incoming">Входящие</a>`, `<a href="#/my-listings">Мои объявления</a>`);
  }
  document.getElementById("nav").innerHTML = links.join("");
  document.getElementById("account").innerHTML = user
    ? `<span class="account__name" title="${escapeHtml(user.email)}">${escapeHtml(user.username)}
         <small>${user.roles.map((r) => (r === "LESSOR" ? "арендодатель" : "арендатор")).join(" · ")}</small></span>
       <button class="button button--ghost" data-action="logout">Выйти</button>`
    : `<a class="button" href="#/login">Войти</a>`;
  highlightActiveLink();
}

function highlightActiveLink() {
  const current = window.location.hash.split("?")[0] || "#/";
  document.querySelectorAll("#nav a").forEach((link) => {
    link.classList.toggle("active", link.getAttribute("href") === current);
  });
}

document.getElementById("account").addEventListener("click", async (event) => {
  if (event.target.closest("[data-action=logout]")) {
    try {
      await api.logout();  // revokes the refresh token; the session is cleared in any case
    } catch {
      // offline or server error: locally we are logged out anyway
    }
    toast("Вы вышли из аккаунта");
    window.location.hash = "#/";
  }
});

// ---------- screen: search ----------

const searchState = { filters: { ordering: "-created_at" }, page: 1 };

async function searchScreen() {
  const f = searchState.filters;
  app.innerHTML = `
    <section class="hero">
      <h1>Жильё по всей Германии</h1>
      <form id="search-form" class="search">
        <input name="search" type="search" placeholder="Что ищете: balcony, Berlin, Kreuzberg, Bayern…" value="${escapeHtml(f.search)}">
        <button class="button" type="submit">Найти</button>
      </form>
      <div id="popular" class="chips"></div>
    </section>
    <div class="layout">
      <details class="filters card" ${window.matchMedia("(min-width: 801px)").matches ? "open" : ""}>
        <summary>Фильтры</summary>
        <form id="filter-form">
          <label>Цена за ночь, €
            <span class="range"><input name="price_min" type="number" min="0" placeholder="от" value="${escapeHtml(f.price_min)}">
            <input name="price_max" type="number" min="0" placeholder="до" value="${escapeHtml(f.price_max)}"></span></label>
          <label>Комнат
            <span class="range"><input name="rooms_min" type="number" min="1" max="50" placeholder="от" value="${escapeHtml(f.rooms_min)}">
            <input name="rooms_max" type="number" min="1" max="50" placeholder="до" value="${escapeHtml(f.rooms_max)}"></span></label>
          <label>Федеральная земля
            <select name="federal_state">
              <option value="">Любая</option>
              ${Object.entries(FEDERAL_STATES).map(([value, label]) => `<option value="${value}" ${f.federal_state?.includes(value) ? "selected" : ""}>${label}</option>`).join("")}
            </select></label>
          <fieldset><legend>Тип жилья</legend>
            ${Object.entries(PROPERTY_TYPES).map(([value, label]) => `
              <label class="check"><input type="checkbox" name="property_type" value="${value}" ${f.property_type?.includes(value) ? "checked" : ""}> ${label}</label>`).join("")}
          </fieldset>
          <label>Сортировка
            <select name="ordering">${Object.entries(ORDERINGS).map(([value, label]) => `<option value="${value}" ${f.ordering === value ? "selected" : ""}>${label}</option>`).join("")}</select></label>
          <button class="button button--ghost" type="button" data-action="reset">Сбросить</button>
        </form>
      </details>
      <section>
        <p id="results-count" class="muted"></p>
        <div id="results" class="grid">${loading()}</div>
        <div class="more"><button id="more" class="button button--ghost" hidden>Показать ещё</button></div>
      </section>
    </div>`;

  const searchForm = document.getElementById("search-form");
  const filterForm = document.getElementById("filter-form");
  const readFilters = () => {
    const data = new FormData(filterForm);
    return {
      search: searchForm.search.value.trim(),
      federal_state: data.get("federal_state") ? [data.get("federal_state")] : [],
      price_min: data.get("price_min"), price_max: data.get("price_max"),
      rooms_min: data.get("rooms_min"), rooms_max: data.get("rooms_max"),
      property_type: data.getAll("property_type"),
      ordering: data.get("ordering"),
    };
  };
  // Only a search the user starts (the button or a chip) goes to the search history;
  // repeating it with other filters or coming back to this screen does not.
  const apply = (saveSearch) => {
    searchState.filters = readFilters();
    loadResults(true, saveSearch);
  };
  searchForm.addEventListener("submit", (event) => { event.preventDefault(); apply(true); });
  filterForm.addEventListener("change", () => apply(false));
  document.getElementById("popular").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-query]");
    if (!chip) return;
    searchForm.search.value = chip.dataset.query;
    searchForm.requestSubmit();
  });
  filterForm.querySelector("[data-action=reset]").addEventListener("click", () => {
    searchState.filters = { ordering: "-created_at" };
    searchScreen();
  });
  document.getElementById("more").addEventListener("click", () => loadResults(false));

  loadPopularSearches();
  loadResults(true);
}

async function loadPopularSearches() {
  try {
    const data = await api.popularSearches();
    const box = document.getElementById("popular");
    if (!box || !data.results.length) return;
    box.innerHTML = `<span class="muted">Часто ищут:</span>` + data.results
      .map((item) => `<button class="chip" data-query="${escapeHtml(item.query)}">${escapeHtml(item.query)} <small>${item.count}</small></button>`)
      .join("");
  } catch {
    /* popular searches are optional */
  }
}

let resultsRequest = 0;  // only the latest search may update the list

async function loadResults(reset, saveSearch = false) {
  const results = document.getElementById("results");
  const more = document.getElementById("more");
  const request = ++resultsRequest;
  searchState.page = reset ? 1 : searchState.page + 1;
  if (reset) results.innerHTML = loading();
  more.disabled = true;  // a second click would skip a page
  try {
    const data = await api.listings({
      ...searchState.filters,
      page: searchState.page,
      save_search: saveSearch ? undefined : "false",
    });
    // A newer search has started, or the user has left the search screen.
    if (request !== resultsRequest || !results.isConnected) return;
    const cards = data.results.map(listingCard).join("");
    results.innerHTML = reset ? cards || empty("Ничего не найдено. Попробуйте изменить фильтры.") : results.innerHTML + cards;
    document.getElementById("results-count").textContent = `Найдено объявлений: ${data.count}`;
    more.hidden = !data.next;
    if (saveSearch && searchState.filters.search) loadPopularSearches();  // show the new count
  } catch (error) {
    if (request !== resultsRequest || !results.isConnected) return;
    if (reset) {
      results.innerHTML = empty(errorText(error));
      more.hidden = true;
    } else {
      // Loading the next page failed: keep what is already shown.
      searchState.page -= 1;
      toast(errorText(error), "error");
    }
  } finally {
    if (request === resultsRequest) more.disabled = false;
  }
}

function listingCard(listing) {
  return `
    <a class="card listing" href="#/listing/${listing.id}">
      ${listing.cover_url
        ? `<img class="listing__cover" src="${escapeHtml(listing.cover_url)}" alt="" loading="lazy">`
        : `<div class="listing__cover listing__cover--empty">нет фото</div>`}
      <div class="listing__type">${PROPERTY_TYPES[listing.property_type] ?? listing.property_type}${listing.is_active ? "" : ' · <span class="badge badge--rejected">скрыто</span>'}</div>
      <h3>${escapeHtml(listing.title)}</h3>
      <p class="muted">${escapeHtml(listing.address.city)}${listing.address.district ? `, ${escapeHtml(listing.address.district)}` : ""} · ${escapeHtml(listing.address.federal_state_name)}</p>
      <div class="listing__meta">
        <span>${listing.rooms} комн.</span>
        <span>${stars(listing.avg_rating)} (${listing.reviews_count})</span>
        <span>👁 ${listing.views_count}</span>
      </div>
      <div class="listing__price">${money(listing.price)} <small>/ ночь</small></div>
    </a>`;
}

// ---------- screen: listing details ----------

async function listingScreen(id) {
  const token = routeToken;
  app.innerHTML = loading();
  let listing;
  try {
    listing = await api.listing(id);
  } catch (error) {
    if (isCurrent(token)) app.innerHTML = empty(errorText(error));
    return;
  }
  if (!isCurrent(token)) return;  // the user has gone to another screen meanwhile
  const user = session.user;
  const isOwner = user && user.id === listing.owner.id;
  const canBook = session.hasRole("RENTER") && !isOwner && listing.is_active;

  app.innerHTML = `
    <a href="#/" class="back">← К поиску</a>
    <div class="layout layout--detail">
      <article class="card">
        ${gallery(listing.photos)}
        <div class="listing__type">${PROPERTY_TYPES[listing.property_type]} · ${listing.rooms} комн.</div>
        <h1>${escapeHtml(listing.title)}</h1>
        <p class="muted">${escapeHtml(listing.address.street)}, ${escapeHtml(listing.address.postal_code)} ${escapeHtml(listing.address.city)} · ${escapeHtml(listing.address.federal_state_name)}</p>
        <p>${escapeHtml(listing.description)}</p>
        <div class="listing__meta">
          <span>${stars(listing.avg_rating)} · отзывов: ${listing.reviews_count}</span>
          <span>👁 просмотров: ${listing.views_count}</span>
          <span>Хозяин: ${escapeHtml(listing.owner.username)}</span>
        </div>
        <h2>Отзывы</h2>
        <div id="reviews">${loading()}</div>
      </article>
      <aside class="card booking">
        <div class="listing__price">${money(listing.price)} <small>/ ночь</small></div>
        <h3>${canBook ? "Выберите даты" : "Свободные даты"}</h3>
        <div id="calendar" class="calendar">${loading()}</div>
        ${isOwner ? ownerPanel(listing) : canBook ? bookingForm() : `<p class="muted">${user ? "Бронировать могут арендаторы." : '<a href="#/login">Войдите</a>, чтобы забронировать.'}</p>`}
      </aside>
    </div>`;

  loadReviews(listing.id);
  bindGallery();
  const calendar = loadCalendar(listing.id, canBook);
  if (canBook) bindBookingForm(listing, calendar);
  if (isOwner) bindOwnerPanel(listing);
}

function bookingForm() {
  return `
    <form id="booking-form" class="stack">
      <p id="booking-dates" class="muted">Выберите в календаре день заезда, потом день выезда.</p>
      <p id="booking-total" class="total"></p>
      <button class="button" type="submit" disabled>Забронировать</button>
    </form>`;
}

function bindBookingForm(listing, calendar) {
  const form = document.getElementById("booking-form");
  const dates = document.getElementById("booking-dates");
  const total = document.getElementById("booking-total");
  const button = form.querySelector("button");
  let selection = { start: null, end: null };
  calendar.onChange = (start, end) => {
    selection = { start, end };
    if (start && end) {
      const nights = daysBetween(start, end);
      dates.textContent = `${formatDate(start)} → ${formatDate(end)}`;
      total.textContent = `${nights} ноч. × ${money(listing.price)} = ${money(nights * Number(listing.price))}`;
    } else {
      dates.textContent = start ? `Заезд ${formatDate(start)} — теперь выберите день выезда.` : "Выберите в календаре день заезда, потом день выезда.";
      total.textContent = "";
    }
    button.disabled = !(start && end);
  };
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const ok = await act(
      button,
      () => api.book({ listing_id: listing.id, start_date: selection.start, end_date: selection.end }),
      "Бронь создана и ждёт подтверждения хозяина",
    );
    if (ok) window.location.hash = "#/bookings";
    else calendar.reload();  // someone may have taken these dates meanwhile
  });
}

// ---------- booking calendar ----------

const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
const monthStart = (iso) => `${iso.slice(0, 7)}-01`;
const addMonths = (firstOfMonth, months) => {
  const date = new Date(`${firstOfMonth}T00:00:00`);
  date.setMonth(date.getMonth() + months);
  return isoDate(date);
};

const CALENDAR_MONTHS = 2;  // shown one under another in the booking column

// Months of occupied and free nights. With `selectable`, a click picks
// the check-in, the next one the check-out; a stay can't cover an occupied
// night (leaving on someone's check-in day is fine, as on the server).
function loadCalendar(listingId, selectable) {
  const box = document.getElementById("calendar");
  const calendar = { onChange: () => {}, reload: () => fetchAndRender() };
  let info = null;
  let nights = new Set();
  let month = null;  // first shown month, set from the server's from_date
  let start = null;
  let end = null;

  const isFree = (from, to) => {
    for (let day = from; day < to; day = addDays(day, 1)) if (nights.has(day)) return false;
    return true;
  };
  const canCheckIn = (day) => day >= info.from_date && day <= info.last_check_in && !nights.has(day);
  const canCheckOut = (day) => start && day > start && daysBetween(start, day) <= info.max_nights && isFree(start, day);

  const dayCell = (day) => {
    const classes = ["calendar__day"];
    const outside = day < info.from_date || day > info.to_date;
    if (outside) classes.push("calendar__day--past");
    else if (nights.has(day)) classes.push("calendar__day--booked");
    if (day === start || day === end) classes.push("calendar__day--selected");
    else if (start && end && day > start && day < end) classes.push("calendar__day--range");
    const clickable = selectable && !outside && (canCheckIn(day) || canCheckOut(day));
    return `<button type="button" class="${classes.join(" ")}" data-day="${day}" ${clickable ? "" : "disabled"}>${Number(day.slice(8))}</button>`;
  };

  const arrow = (step, label, disabled) =>
    `<button type="button" class="calendar__arrow" data-month="${step}" aria-label="${label}" ${disabled ? "disabled" : ""}>${step < 0 ? "‹" : "›"}</button>`;

  // The first month carries the "back" arrow, the last one the "forward" arrow.
  const monthBlock = (first, index) => {
    const name = new Date(`${first}T00:00:00`).toLocaleDateString("ru-RU", { month: "long", year: "numeric" });
    const blanks = (new Date(`${first}T00:00:00`).getDay() + 6) % 7;  // Monday first
    const days = [];
    for (let day = first; day < addMonths(first, 1); day = addDays(day, 1)) days.push(dayCell(day));
    const lastShown = addMonths(month, CALENDAR_MONTHS - 1);
    return `
      <div class="calendar__month">
        <div class="calendar__head">
          ${index === 0 ? arrow(-1, "Предыдущий месяц", month <= monthStart(info.from_date)) : "<span></span>"}
          <span class="calendar__title">${name[0].toUpperCase() + name.slice(1)}</span>
          ${index === CALENDAR_MONTHS - 1 ? arrow(1, "Следующий месяц", lastShown >= monthStart(info.to_date)) : "<span></span>"}
        </div>
        <div class="calendar__grid">
          ${WEEKDAYS.map((weekday) => `<span class="calendar__weekday">${weekday}</span>`).join("")}
          ${"<span></span>".repeat(blanks)}${days.join("")}
        </div>
      </div>`;
  };

  const render = () => {
    const months = Array.from({ length: CALENDAR_MONTHS }, (_, i) => addMonths(month, i));
    box.innerHTML = `
      ${months.map(monthBlock).join("")}
      <div class="calendar__legend">
        <span><i class="calendar__swatch"></i> свободно</span>
        <span><i class="calendar__swatch calendar__swatch--booked"></i> занято</span>
        ${selectable ? '<span><i class="calendar__swatch calendar__swatch--selected"></i> ваш выбор</span>' : ""}
      </div>`;
  };

  box.addEventListener("click", (event) => {
    const nav = event.target.closest("[data-month]");
    if (nav) {
      month = addMonths(month, Number(nav.dataset.month));
      render();
      return;
    }
    const cell = event.target.closest("[data-day]");
    if (!cell || cell.disabled) return;
    const day = cell.dataset.day;
    if (start && !end && canCheckOut(day)) end = day;
    else if (canCheckIn(day)) [start, end] = [day, null];
    calendar.onChange(start, end);
    render();
  });

  async function fetchAndRender() {
    try {
      info = await api.bookedDates(listingId);
    } catch (error) {
      box.innerHTML = empty(errorText(error));
      return;
    }
    month ??= monthStart(info.from_date);  // "today" in the project's time zone
    nights = new Set();
    for (const period of info.periods) {
      for (let day = period.start_date; day < period.end_date; day = addDays(day, 1)) nights.add(day);
    }
    // A reload may have made the current choice impossible.
    if (start && (!canCheckIn(start) || (end && !isFree(start, end)))) [start, end] = [null, null];
    calendar.onChange(start, end);
    render();
  }

  fetchAndRender();
  return calendar;
}

function gallery(photos) {
  if (!photos.length) return "";
  const [first] = photos;
  return `
    <div class="gallery">
      <img class="gallery__main" id="gallery-main" src="${escapeHtml(first.url)}" alt="">
      ${photos.length > 1 ? `<div class="gallery__thumbs">${photos.map((photo, i) => `
        <img src="${escapeHtml(photo.url)}" alt="" data-gallery="${escapeHtml(photo.url)}" class="${i === 0 ? "active" : ""}" loading="lazy">`).join("")}</div>` : ""}
    </div>`;
}

function bindGallery() {
  const main = document.getElementById("gallery-main");
  document.querySelectorAll("[data-gallery]").forEach((thumb) => thumb.addEventListener("click", () => {
    main.src = thumb.dataset.gallery;
    document.querySelectorAll("[data-gallery]").forEach((t) => t.classList.toggle("active", t === thumb));
  }));
}

function ownerPanel(listing) {
  return `
    <p>Это ваше объявление.</p>
    <p>Статус: ${listing.is_active ? "показывается в поиске" : '<span class="badge badge--rejected">скрыто</span>'}</p>
    <div class="actions">
      <a class="button" href="#/edit-listing/${listing.id}">Редактировать</a>
      <button class="button button--ghost" data-action="toggle">${listing.is_active ? "Скрыть" : "Показать"}</button>
    </div>
    <h3>Фото (${listing.photos.length} из ${MAX_PHOTOS})</h3>
    <div class="photo-admin">${listing.photos.map((photo, i) => `
      <div class="photo-admin__item">
        <img src="${escapeHtml(photo.url)}" alt="" loading="lazy">
        ${i === 0 ? `<span class="badge">обложка</span>` : `<button class="button button--ghost" data-cover="${photo.id}" title="Сделать обложкой">★</button>`}
        <button class="button button--danger" data-delete-photo="${photo.id}" title="Удалить">✕</button>
      </div>`).join("")}</div>
    ${listing.photos.length < MAX_PHOTOS ? `
      <label class="button button--ghost upload">Добавить фото
        <input type="file" accept="image/jpeg,image/png,image/webp" multiple hidden data-action="upload">
      </label>` : ""}`;
}

function bindOwnerPanel(listing) {
  const button = document.querySelector("[data-action=toggle]");
  button.addEventListener("click", async () => {
    if (await act(button, () => api.setAvailability(listing.id, !listing.is_active), listing.is_active ? "Объявление скрыто" : "Объявление снова в поиске")) {
      listingScreen(listing.id);
    }
  });
  const input = document.querySelector("[data-action=upload]");
  input?.addEventListener("change", async () => {
    await uploadPhotos(listing.id, input.files);
    listingScreen(listing.id);
  });
  document.querySelectorAll("[data-delete-photo]").forEach((del) => del.addEventListener("click", async () => {
    if (!confirm("Удалить фото?")) return;
    if (await act(del, () => api.deletePhoto(listing.id, Number(del.dataset.deletePhoto)), "Фото удалено")) listingScreen(listing.id);
  }));
  document.querySelectorAll("[data-cover]").forEach((star) => star.addEventListener("click", async () => {
    const coverId = Number(star.dataset.cover);
    const order = [coverId, ...listing.photos.map((p) => p.id).filter((id) => id !== coverId)];
    if (await act(star, () => api.setPhotoOrder(listing.id, order), "Обложка изменена")) listingScreen(listing.id);
  }));
}

// One request per file; a bad file doesn't stop the others.
async function uploadPhotos(listingId, files) {
  let uploaded = 0;
  for (const file of files) {
    try {
      await api.uploadPhoto(listingId, file);
      uploaded += 1;
    } catch (error) {
      toast(`${file.name}: ${errorText(error)}`, "error");
    }
  }
  if (uploaded) toast(`Загружено фото: ${uploaded}`, "success");
}

async function loadReviews(listingId) {
  const box = document.getElementById("reviews");
  try {
    const data = await api.reviews(listingId);
    box.innerHTML = data.results.length
      ? data.results.map((review) => `
          <div class="review">
            <div><strong>${escapeHtml(review.author.username)}</strong> <span class="stars">${"★".repeat(review.rating)}${"☆".repeat(5 - review.rating)}</span>
              <small class="muted">${new Date(review.created_at).toLocaleDateString("ru-RU")}</small></div>
            <p>${escapeHtml(review.comment)}</p>
          </div>`).join("")
      : empty("Пока нет отзывов.");
  } catch (error) {
    box.innerHTML = empty(errorText(error));
  }
}

// ---------- screen: login / register ----------

// Password field with a button that shows / hides what was typed.
function passwordInput(autocomplete, required = false) {
  return `
    <span class="password">
      <input name="password" type="password" autocomplete="${autocomplete}" ${required ? "required" : ""}>
      <button type="button" class="password__toggle" data-toggle-password
        aria-label="Показать пароль" title="Показать пароль" aria-pressed="false">👁</button>
    </span>`;
}

document.addEventListener("click", (event) => {
  const button = event.target.closest("[data-toggle-password]");
  if (!button) return;
  const input = button.parentElement.querySelector("input");
  const show = input.type === "password";
  input.type = show ? "text" : "password";
  const label = show ? "Скрыть пароль" : "Показать пароль";
  button.setAttribute("aria-label", label);
  button.title = label;
  button.setAttribute("aria-pressed", String(show));
  button.textContent = show ? "🙈" : "👁";
  input.focus();
});

function loginScreen() {
  app.innerHTML = `
    <div class="auth">
      <section class="card">
        <h2>Вход</h2>
        <form id="login-form" class="stack">
          <label>Email или имя пользователя <input name="login" required autocomplete="username"></label>
          <label>Пароль ${passwordInput("current-password", true)}</label>
          <button class="button" type="submit">Войти</button>
        </form>
        <h3>Демо-аккаунты</h3>
        <div class="demo">
          ${DEMO_ACCOUNTS.map((account) => `
            <button class="demo__account" data-email="${account.email}">
              <strong>${account.name}</strong><small>${account.hint}</small></button>`).join("")}
        </div>
        <p class="muted small">Демо-данные: <code>uv run python manage.py seed</code></p>
      </section>
      <section class="card">
        <h2>Регистрация</h2>
        <!-- novalidate: all checks are done by the server, errors look the same -->
        <form id="register-form" class="stack" novalidate>
          <label>Email <input name="email" type="email" required autocomplete="email"></label>
          <label>Имя пользователя <small class="muted">(подставится из email, можно изменить)</small>
            <input name="username" autocomplete="username"></label>
          <label>Пароль ${passwordInput("new-password")}</label>
          <p class="muted">Аккаунт сразу может и снимать, и сдавать жильё.</p>
          <button class="button" type="submit">Создать аккаунт</button>
        </form>
      </section>
    </div>`;

  const login = async (button, loginValue, password) => {
    if (await act(button, () => api.login(loginValue, password))) {
      renderNav();
      toast(`Добро пожаловать, ${session.user.username}!`, "success");
      window.location.hash = session.hasRole("LESSOR") && !session.hasRole("RENTER") ? "#/incoming" : "#/";
    }
  };
  const loginForm = document.getElementById("login-form");
  loginForm.addEventListener("submit", (event) => {
    event.preventDefault();
    login(loginForm.querySelector("button[type=submit]"), loginForm.login.value, loginForm.password.value);
  });
  document.querySelector(".demo").addEventListener("click", (event) => {
    const account = event.target.closest("[data-email]");
    if (account) login(account, account.dataset.email, DEMO_PASSWORD);
  });
  const registerForm = document.getElementById("register-form");
  const usernameInput = registerForm.username;
  let suggested = "";
  // Fill a free username from the email, unless the user typed their own.
  const suggestUsername = async () => {
    const email = registerForm.email.value.trim();
    if (!email.includes("@") || (usernameInput.value && usernameInput.value !== suggested)) return;
    try {
      ({ username: suggested } = await api.suggestUsername(email));
      usernameInput.value = suggested;
    } catch {
      // No suggestion (invalid email, rate limit): the server generates one on register.
    }
  };
  registerForm.email.addEventListener("change", suggestUsername);
  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(registerForm));
    if (!payload.username) delete payload.username;  // the server generates one
    const button = registerForm.querySelector("button[type=submit]");
    if (await act(button, () => api.register(payload), "Аккаунт создан")) {
      await login(button, payload.email, payload.password);
    } else if (usernameInput.value === suggested) {
      await suggestUsername();  // our suggestion may have been taken meanwhile
    }
  });
}

// ---------- screen: my bookings (renter) ----------

async function bookingsScreen(state = "active") {
  app.innerHTML = `
    <h1>Мои брони</h1>
    <div class="tabs">
      <a href="#/bookings?state=active" class="${state === "active" ? "active" : ""}">Активные</a>
      <a href="#/bookings?state=completed" class="${state === "completed" ? "active" : ""}">Завершённые</a>
    </div>
    <div id="bookings" class="list">${loading()}</div>`;
  const box = document.getElementById("bookings");
  try {
    const data = await api.myBookings({ state, page_size: 50 });
    box.innerHTML = data.results.length ? data.results.map(renterBookingCard).join("") : empty("Броней пока нет.");
  } catch (error) {
    box.innerHTML = empty(errorText(error));
    return;
  }
  box.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-action=cancel]");
    if (button && confirm("Отменить бронь?")) {
      await act(button, () => api.setBookingStatus(button.dataset.id, "CANCELED"), "Бронь отменена");
      bookingsScreen(state);  // also after an error: the booking may have changed meanwhile
    }
  });
  box.addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.target;
    const ok = await act(
      form.querySelector("button"),
      () => api.createReview({ reservation_id: Number(form.dataset.id), rating: Number(form.rating.value), comment: form.comment.value }),
      "Спасибо за отзыв!",
    );
    if (ok) form.outerHTML = `<p class="muted">Отзыв отправлен ✓</p>`;
  });
}

function renterBookingCard(booking) {
  // What is allowed comes from the server (available_actions, can_review).
  const canCancel = booking.available_actions.includes("CANCELED");
  const canReview = booking.can_review;
  return `
    <div class="card booking-card">
      ${bookingSummary(booking)}
      <div class="actions">
        ${canCancel ? `<button class="button button--danger" data-action="cancel" data-id="${booking.id}">Отменить</button>` : ""}
      </div>
      ${booking.has_review ? `<p class="muted">Отзыв оставлен ✓</p>` : ""}
      ${canReview ? `
        <form class="review-form" data-id="${booking.id}">
          <label>Оценка <select name="rating">${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${"★".repeat(n)}</option>`).join("")}</select></label>
          <input name="comment" placeholder="Как вам поездка?" required maxlength="2000">
          <button class="button" type="submit">Оставить отзыв</button>
        </form>` : ""}
    </div>`;
}

function bookingSummary(booking, { showGuest = false } = {}) {
  return `
    <div class="booking-card__head">
      <a href="#/listing/${booking.listing.id}"><strong>${escapeHtml(booking.listing.title)}</strong></a>
      ${statusBadge(booking.status)}
    </div>
    ${booking.canceled_by ? `<p class="muted">Отменена ${CANCELED_BY_LABELS[booking.canceled_by] ?? ""}</p>` : ""}
    <p class="muted">${formatDate(booking.start_date)} → ${formatDate(booking.end_date)} · ${booking.nights} ноч. × ${money(booking.price_per_night)} = ${money(booking.total_price)}
      ${showGuest ? ` · гость: <strong>${escapeHtml(booking.guest.username)}</strong>` : ""}</p>`;
}

// ---------- screen: incoming bookings (lessor) ----------

async function incomingScreen(status = "") {
  app.innerHTML = `
    <h1>Входящие брони</h1>
    <div class="tabs">
      ${[["", "Все"], ["PENDING", "Ожидают"], ["CONFIRMED", "Подтверждённые"], ["CHECKED_IN", "Заселение"]]
        .map(([value, label]) => `<a href="#/incoming${value ? `?status=${value}` : ""}" class="${status === value ? "active" : ""}">${label}</a>`).join("")}
    </div>
    <div id="incoming" class="list">${loading()}</div>`;
  const box = document.getElementById("incoming");
  try {
    const data = await api.incoming({ status, page_size: 50 });
    box.innerHTML = data.results.length ? data.results.map(lessorBookingCard).join("") : empty("Броней нет.");
  } catch (error) {
    box.innerHTML = empty(errorText(error));
    return;
  }
  box.addEventListener("click", async (event) => {
    const button = event.target.closest("[data-status]");
    if (!button) return;
    const messages = { CONFIRMED: "Бронь подтверждена", REJECTED: "Бронь отклонена", CHECKED_IN: "Гость заселён", CANCELED: "Бронь отменена" };
    if (button.dataset.status === "CANCELED" && !confirm("Отменить подтверждённую бронь? Гость получит отказ.")) return;
    await act(button, () => api.setBookingStatus(button.dataset.id, button.dataset.status), messages[button.dataset.status]);
    incomingScreen(status);  // also after an error (e.g. the request has just expired)
  });
}

// Buttons for the lessor's actions; which ones apply is decided by the server.
const LESSOR_ACTIONS = {
  CONFIRMED: { label: "Подтвердить", style: "button" },
  CHECKED_IN: { label: "Заселить", style: "button" },
  REJECTED: { label: "Отклонить", style: "button button--danger" },
  CANCELED: { label: "Отменить", style: "button button--danger" },
};

function lessorBookingCard(booking) {
  const actions = booking.available_actions
    .filter((action) => LESSOR_ACTIONS[action])
    .map((action) => `<button class="${LESSOR_ACTIONS[action].style}" data-id="${booking.id}" data-status="${action}">${LESSOR_ACTIONS[action].label}</button>`);
  return `<div class="card booking-card">${bookingSummary(booking, { showGuest: true })}<div class="actions">${actions.join("")}</div></div>`;
}

// ---------- screen: my listings + create (lessor) ----------

async function myListingsScreen() {
  app.innerHTML = `
    <div class="title-row"><h1>Мои объявления</h1><a class="button" href="#/new-listing">+ Новое объявление</a></div>
    <div id="mine" class="grid">${loading()}</div>`;
  const box = document.getElementById("mine");
  try {
    const data = await api.myListings({ page_size: 48 });
    box.innerHTML = data.results.length ? data.results.map(listingCard).join("") : empty("У вас пока нет объявлений.");
  } catch (error) {
    box.innerHTML = empty(errorText(error));
  }
}

// Fields of the listing form, shared by "new" and "edit". `locked`: field names
// the server won't change any more (locked_fields from the API).
function listingFormFields(values = {}, locked = []) {
  const address = values.address ?? {};
  const isLocked = (name) => locked.includes(name);
  const lockedAttr = (name) => (isLocked(name) ? "disabled" : "");
  const option = (value, label, current) => `<option value="${value}" ${value === current ? "selected" : ""}>${label}</option>`;
  return `
    <label>Заголовок <input name="title" required maxlength="200" value="${escapeHtml(values.title ?? "")}"></label>
    <label>Описание <textarea name="description" rows="4" required maxlength="5000">${escapeHtml(values.description ?? "")}</textarea></label>
    <div class="row">
      <label>Цена за ночь, € <input name="price" type="number" min="0.01" step="0.01" required value="${escapeHtml(values.price ?? "")}"></label>
      <label>Комнат <input name="rooms" type="number" min="1" max="50" required value="${values.rooms ?? 1}" ${lockedAttr("rooms")}></label>
      <label>Тип <select name="property_type" ${lockedAttr("property_type")}>${Object.entries(PROPERTY_TYPES).map(([v, l]) => option(v, l, values.property_type)).join("")}</select></label>
    </div>
    <fieldset class="stack" ${lockedAttr("address")}>
      <div class="row">
        <label>Земля <select name="federal_state">${Object.entries(FEDERAL_STATES).map(([v, l]) => option(v, l, address.federal_state ?? "BE")).join("")}</select></label>
        <label>Город <input name="city" required value="${escapeHtml(address.city ?? "")}"></label>
        <label>Район <input name="district" value="${escapeHtml(address.district ?? "")}"></label>
      </div>
      <div class="row">
        <label>Улица и дом <input name="street" required value="${escapeHtml(address.street ?? "")}"></label>
        <label>Индекс <input name="postal_code" required pattern="\\d{5}" title="5 цифр" value="${escapeHtml(address.postal_code ?? "")}"></label>
      </div>
    </fieldset>
    ${locked.length ? `<p class="muted">У объявления есть брони или отзывы, поэтому адрес, тип жилья и число комнат менять нельзя — так отзывы остаются о том же жилье. Заголовок, описание и цену можно менять.</p>` : ""}`;
}

// Only the fields the form sends: disabled (locked) inputs are not in FormData.
function readListingForm(form) {
  const d = Object.fromEntries(new FormData(form));
  const payload = {};
  for (const name of ["title", "description", "price", "property_type"]) if (name in d) payload[name] = d[name];
  if ("rooms" in d) payload.rooms = Number(d.rooms);
  if ("city" in d) {
    payload.address = { federal_state: d.federal_state, city: d.city, district: d.district, street: d.street, postal_code: d.postal_code };
  }
  return payload;
}

function newListingScreen() {
  app.innerHTML = `
    <a href="#/my-listings" class="back">← Мои объявления</a>
    <form id="listing-form" class="card stack narrow">
      <h1>Новое объявление</h1>
      ${listingFormFields()}
      <label>Фото (JPEG, PNG или WebP, до 5 МБ, до ${MAX_PHOTOS} шт.)
        <input name="photos" type="file" accept="image/jpeg,image/png,image/webp" multiple></label>
      <button class="button" type="submit">Опубликовать</button>
    </form>`;
  const form = document.getElementById("listing-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    let created;
    const ok = await act(form.querySelector("button[type=submit]"), async () => {
      created = await api.createListing(readListingForm(form));
    }, "Объявление опубликовано");
    if (!ok) return;
    await uploadPhotos(created.id, [...form.photos.files].slice(0, MAX_PHOTOS));
    window.location.hash = `#/listing/${created.id}`;
  });
}

async function editListingScreen(id) {
  const token = routeToken;
  app.innerHTML = loading();
  let listing;
  try {
    listing = await api.listing(id);
  } catch (error) {
    if (isCurrent(token)) app.innerHTML = empty(errorText(error));
    return;
  }
  if (!isCurrent(token)) return;  // the user has gone to another screen meanwhile
  if (listing.owner.id !== session.user.id) {
    app.innerHTML = empty("Редактировать можно только свои объявления.");
    return;
  }
  app.innerHTML = `
    <a href="#/listing/${listing.id}" class="back">← К объявлению</a>
    <form id="listing-form" class="card stack narrow">
      <h1>Редактирование</h1>
      ${listingFormFields(listing, listing.locked_fields)}
      <p class="muted">Фото меняются на странице объявления.</p>
      <button class="button" type="submit">Сохранить</button>
    </form>`;
  const form = document.getElementById("listing-form");
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const ok = await act(form.querySelector("button[type=submit]"), () => api.updateListing(listing.id, readListingForm(form)), "Изменения сохранены");
    if (ok) window.location.hash = `#/listing/${listing.id}`;
  });
}

// ---------- router ----------

const routes = [
  [/^#\/?$/, () => searchScreen()],
  [/^#\/listing\/(\d+)$/, (id) => listingScreen(id)],
  [/^#\/login$/, () => loginScreen()],
  [/^#\/bookings$/, (_, params) => requireRole("RENTER", () => bookingsScreen(params.get("state") || "active"))],
  [/^#\/incoming$/, (_, params) => requireRole("LESSOR", () => incomingScreen(params.get("status") || ""))],
  [/^#\/my-listings$/, () => requireRole("LESSOR", myListingsScreen)],
  [/^#\/new-listing$/, () => requireRole("LESSOR", newListingScreen)],
  [/^#\/edit-listing\/(\d+)$/, (id) => requireRole("LESSOR", () => editListingScreen(id))],
];

function requireRole(role, screen) {
  if (!session.user) {
    toast("Войдите в аккаунт");
    window.location.hash = "#/login";
    return;
  }
  if (!session.hasRole(role)) {
    app.innerHTML = empty("Этот раздел недоступен для вашей роли.");
    return;
  }
  screen();
}

// Screens load data asynchronously; a response that arrives after the user has
// moved on must not replace the newer screen.
let routeToken = 0;
const isCurrent = (token) => token === routeToken;

function route() {
  routeToken += 1;
  const [path, queryString] = (window.location.hash || "#/").split("?");
  const params = new URLSearchParams(queryString);
  highlightActiveLink();
  window.scrollTo(0, 0);
  for (const [pattern, handler] of routes) {
    const match = path.match(pattern);
    if (match) return handler(match[1], params);
  }
  app.innerHTML = empty("Страница не найдена.");
}

window.addEventListener("hashchange", route);
window.addEventListener(SESSION_EVENT, renderNav);  // login, logout, expired session
renderNav();
route();

// ---------- PWA: offline shell ----------

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/app/sw.js", { scope: "/" }).catch(() => {});
}
window.addEventListener("offline", () => toast("Нет сети — показана сохранённая версия", "error"));
window.addEventListener("online", () => toast("Соединение восстановлено", "success"));
