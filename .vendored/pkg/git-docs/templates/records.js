"use strict";
// The viewer of git-docs: a kind of record as a list, or one record in full
// when the address ends in #<id>. The page's element `view` says what to show,
// with the defaults filled in; `git-docs build-state` writes it.

const NONE = "(none)";

// ── What is shown ──

// A value on one line; one that is not there is empty.
function text(value) {
  if (value === undefined || value === null) return "";
  if (Array.isArray(value)) return value.map(text).join(", ");
  return typeof value === "object" ? JSON.stringify(value) : String(value);
}

function compare(a, b) {
  if (typeof a === "number" && typeof b === "number") return a - b;
  return text(a) < text(b) ? -1 : Number(text(a) > text(b));
}

// The records whose fields have the filters' values, in order. One without
// the field it is ordered by comes last either way.
function listed(records, filters, sort) {
  const kept = records.filter((record) => Object.entries(filters).every(
    ([field, value]) => text(record[field]) === value));
  if (!sort) return kept;
  const sign = sort.direction === "descending" ? -1 : 1;
  const empty = (record) => Number(text(record[sort.field]) === "");
  return kept.sort((a, b) => empty(a) - empty(b)
    || sign * compare(a[sort.field], b[sort.field]));
}

// [[value, its records]], in the order of the records.
function grouped(records, field) {
  const groups = new Map();
  for (const record of records) {
    const value = text(record[field]);
    if (!groups.has(value)) groups.set(value, []);
    groups.get(value).push(record);
  }
  return [...groups];
}

function total(records, field) {
  return records.reduce((sum, record) => sum + (record[field] || 0), 0);
}

// ── How it is drawn ──

function element(tag, properties, ...held) {
  const made = Object.assign(document.createElement(tag), properties);
  made.append(...held);
  return made;
}

function table(head, rows) {
  const row = (cells) => element("tr", {},
    ...cells.map((cell) => element("td", {}, cell)));
  return element("table", {},
    ...(head ? [element("thead", {}, row(head))] : []),
    element("tbody", {}, ...rows.map(row)));
}

// An object, or a list of objects, as a small table; anything else as text.
function nested(value) {
  const isObject = (held) => held !== null && typeof held === "object"
    && !Array.isArray(held);
  if (isObject(value)) {
    return table(null, Object.entries(value).map(
      ([key, held]) => [key, nested(held)]));
  }
  if (Array.isArray(value) && value.length && value.every(isObject)) {
    const keys = [...new Set(value.flatMap(Object.keys))];
    return table(keys, value.map(
      (held) => keys.map((key) => nested(held[key]))));
  }
  return text(value);
}

// A field's value, as a link where it is the id of a record.
function linked(page, field, value) {
  const target = page.view.links[field];
  return target && text(value)
    ? element("a", { href: `${target}#${encodeURIComponent(value)}` },
      text(value))
    : nested(value);
}

function drawList(page, records, state) {
  const { columns, title, id, filters, group, totals } = page.view;
  const labels = new Map(page.fields);
  const sums = element("p", {});
  const body = element("tbody", {});

  const heads = columns.map((field) => element("button", {
    type: "button",
    onclick() {
      const again = state.sort && state.sort.field === field
        && state.sort.direction !== "descending";
      state.sort = { field, direction: again ? "descending" : "ascending" };
      draw();
    },
  }));

  function row(record) {
    return element("tr", {}, ...columns.map((field) => element("td", {},
      field === title
        ? element("a", { href: `#${encodeURIComponent(record[id])}` },
          text(record[field]) || text(record[id]))
        : linked(page, field, record[field]))));
  }

  function draw() {
    heads.forEach((head, i) => {
      const sorted = state.sort && state.sort.field === columns[i];
      head.textContent = labels.get(columns[i]) + (!sorted ? ""
        : state.sort.direction === "descending" ? " ↓" : " ↑");
    });
    const shown = listed(records, state.filters, state.sort);
    sums.textContent = [`${shown.length} of ${records.length}`, ...totals.map(
      (field) => `${labels.get(field)}: ${
        total(shown, field).toLocaleString("en")}`)].join(" · ");
    body.replaceChildren(...!group ? shown.map(row)
      : grouped(shown, group).flatMap(([value, held]) => [
        element("tr", { className: "group" }, element("td",
          { colSpan: columns.length }, `${labels.get(group)}: `,
          value ? linked(page, group, value) : NONE, ` (${held.length})`)),
        ...held.map(row)]));
  }

  const selects = filters.map((field) => {
    const values = grouped(records, field).map(([value]) => value).sort();
    const select = element("select", {
      onchange() {
        // the first choice is every record
        if (select.selectedIndex === 0) delete state.filters[field];
        else state.filters[field] = values[select.selectedIndex - 1];
        draw();
      },
    }, element("option", {}, "all"),
    ...values.map((value) => element("option", {}, value || NONE)));
    select.selectedIndex = values.indexOf(state.filters[field]) + 1;
    return element("label", {}, labels.get(field), select);
  });

  draw();
  return [element("div", { className: "filters" }, ...selects), sums,
    element("table", {}, element("thead", {}, element("tr", {},
      ...heads.map((head) => element("td", {}, head)))), body)];
}

// Every field the schema describes, then what else the record has. `texts`
// has the HTML of its Markdown, which the build made.
function drawRecord(page, record, texts) {
  const labels = new Map(page.fields);
  const fields = new Set([...labels.keys(), ...Object.keys(record)]);
  const { id, title } = page.view;
  return [element("p", {}, element("a", { href: "#" }, "The list")),
    element("h2", {}, text(record[title]) || text(record[id])),
    table(null, [...fields].map((field) => [labels.get(field) || field,
      field in texts
        ? element("div", { className: "doc", innerHTML: texts[field] })
        : linked(page, field, record[field])]))];
}

// ── The page ──

async function read(file) {
  const answer = await fetch(file);
  if (!answer.ok) throw new Error(`${file}: ${answer.status}`);
  return answer.text();
}

async function start() {
  const page = JSON.parse(document.getElementById("view").textContent);
  const place = document.getElementById("records");
  const state = { filters: {}, sort: page.view.sort };
  const files = await Promise.all(page.files.map(read));
  const records = files.flatMap((file) => file.split("\n"))
    .filter((line) => line).map((line) => JSON.parse(line));
  let texts;

  async function show() {
    const hash = window.location.hash.slice(1);
    if (!hash) {
      place.replaceChildren(...drawList(page, records, state));
      return;
    }
    const record = records.find(
      (each) => encodeURIComponent(each[page.view.id]) === hash);
    if (!record) {
      place.replaceChildren(element("p", {}, `No record has the id ${hash}. `,
        element("a", { href: "#" }, "The list")));
      return;
    }
    if (page.texts && !texts) texts = JSON.parse(await read(page.texts));
    // another record may have been asked for meanwhile
    if (hash !== window.location.hash.slice(1)) return;
    place.replaceChildren(...drawRecord(page, record,
      texts ? texts[record[page.view.id]] : {}));
  }

  window.addEventListener("hashchange", () => show().catch(failed));
  await show();
}

function failed(error) {
  document.getElementById("records").replaceChildren(element("p", {},
    `The data could not be read (${error.message}). A page opened from disk `
    + "cannot read it: serve the directory of the site."));
}

start().catch(failed);
