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

function isObject(value) {
  return value !== null && typeof value === "object" && !Array.isArray(value);
}

// What a value holds at the steps of a path, as [last key, value] of each
// place. A step is a key, or null for every key there is; the build makes the
// steps of a view's paths.
function ends(value, [step, ...rest]) {
  if (!isObject(value)) return [];
  return Object.entries(value)
    .filter(([key]) => step === null || key === step)
    .flatMap(([key, held]) => (rest.length ? ends(held, rest)
      : [[key, held]]));
}

// The sum of the numbers among the values; without one, nothing.
function sum(values) {
  const numbers = values.filter((value) => typeof value === "number");
  return numbers.length ? numbers.reduce((a, b) => a + b) : undefined;
}

// A record's value at steps that end in a key: summed when they lead to many.
function valueAt(record, steps) {
  const values = ends(record, steps).map(([, value]) => value);
  return steps.includes(null) ? sum(values) : values[0];
}

// Steps that end in every key, as steps for each key a record has there, by
// name; any other as they are.
function expanded(records, steps) {
  if (steps[steps.length - 1] !== null) return [steps];
  const keys = records.flatMap((record) => ends(record, steps))
    .map(([key]) => key);
  return [...new Set(keys)].sort().map((key) => [...steps.slice(0, -1), key]);
}

// The records whose fields have the filters' values, in order. One without
// the field it is ordered by comes last either way.
function listed(records, filters, sort) {
  const kept = records.filter((record) => Object.entries(filters).every(
    ([field, value]) => text(record[field]) === value));
  if (!sort) return kept;
  const sign = sort.direction === "descending" ? -1 : 1;
  const empty = (record) => Number(text(valueAt(record, sort.steps)) === "");
  return kept.sort((a, b) => empty(a) - empty(b)
    || sign * compare(valueAt(a, sort.steps), valueAt(b, sort.steps)));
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
  const { title, id, filters, group } = page.view;
  const [columns, totals] = [page.view.columns, page.view.totals].map(
    (paths) => paths.flatMap((steps) => expanded(records, steps)));
  const labels = new Map(page.fields);
  const label = ([field, ...rest]) => [labels.get(field),
    ...rest.filter((step) => step !== null)].join(" ");
  const sortedBy = (steps) => state.sort
    && JSON.stringify(state.sort.steps) === JSON.stringify(steps);
  const sums = element("p", {});
  const body = element("tbody", {});

  const heads = columns.map((steps) => element("button", {
    type: "button",
    onclick() {
      const again = sortedBy(steps) && state.sort.direction !== "descending";
      state.sort = { steps, direction: again ? "descending" : "ascending" };
      draw();
    },
  }));

  function row(record) {
    return element("tr", {}, ...columns.map((steps) => {
      const [field, ...rest] = steps;
      return element("td", {}, rest.length ? nested(valueAt(record, steps))
        : field !== title ? linked(page, field, record[field])
          : element("a", { href: `#${encodeURIComponent(record[id])}` },
            text(record[field]) || text(record[id])));
    }));
  }

  function draw() {
    heads.forEach((head, i) => {
      head.textContent = label(columns[i]) + (!sortedBy(columns[i]) ? ""
        : state.sort.direction === "descending" ? " ↓" : " ↑");
    });
    const shown = listed(records, state.filters, state.sort);
    sums.textContent = [`${shown.length} of ${records.length}`, ...totals.map(
      (steps) => `${label(steps)}: ${(sum(shown.map(
        (record) => valueAt(record, steps))) || 0).toLocaleString("en")}`),
    ].join(" · ");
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

// The title, then every other field the schema describes, then what else the
// record has. `texts` has the HTML of its Markdown, which the build made.
function drawRecord(page, record, texts) {
  const labels = new Map(page.fields);
  const fields = new Set([...labels.keys(), ...Object.keys(record)]);
  const { id, title } = page.view;
  fields.delete(title);
  return [element("p", {}, element("a", { href: "#" }, "The list")),
    element("h2", {}, text(record[title])
      ? linked(page, title, record[title]) : text(record[id])),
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
  const { sort } = page.view;
  const state = { filters: {}, sort: sort && { ...sort, steps: [sort.field] } };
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
