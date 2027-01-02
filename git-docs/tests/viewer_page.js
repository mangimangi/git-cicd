// node viewer_page.js <site> <page> <step>... - open a page of a built site as
// a browser would, with the little of a document that the viewer uses, and
// print what the viewer shows after the steps, as HTML. A step is JSON:
//   {"hash": "#a"}              the address ends in this from here on
//   {"filter": 0, "choice": 2}  the third choice of the first filter
//   {"sort": 1}                 a click on the head of the second column
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const [site, page, ...steps] = process.argv.slice(2);
const source = fs.readFileSync(path.join(site, page), "utf8");
const escape = (text) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;");

class Element {
  constructor(tag) { this.tag = tag; this.held = []; this.selectedIndex = 0; }
  append(...held) { this.held.push(...held); }
  replaceChildren(...held) { this.held = held; }
  set textContent(text) { this.held = [text]; }
  find(tag) {
    return this.held.filter((held) => held instanceof Element).flatMap(
      (held) => [...(held.tag === tag ? [held] : []), ...held.find(tag)]);
  }
  html() {
    const href = this.href === undefined ? "" : ` href="${this.href}"`;
    const held = this.innerHTML || this.held.map((each) => (
      each instanceof Element ? each.html() : escape(String(each)))).join("");
    return `<${this.tag}${href}>${held}</${this.tag}>`;
  }
}

const records = new Element("section");
const view = { textContent: source.match(
  /<script type="application\/json" id="view">(.*?)<\/script>/s)[1] };
const listeners = [];
const location = { hash: "" };
const context = vm.createContext({
  document: {
    getElementById: (id) => ({ records, view })[id],
    createElement: (tag) => new Element(tag),
  },
  window: { location, addEventListener: (_, run) => listeners.push(run) },
  fetch: async (file) => {
    const there = path.join(site, path.dirname(page), file);
    return fs.existsSync(there)
      ? { ok: true, text: async () => fs.readFileSync(there, "utf8") }
      : { ok: false, status: 404 };
  },
});

const settled = () => new Promise((done) => { setTimeout(done, 20); });

async function main() {
  const script = source.match(/<script src="(.*?)" defer>/)[1];
  vm.runInContext(fs.readFileSync(
    path.join(site, path.dirname(page), script), "utf8"), context);
  await settled();
  for (const step of steps.map((text) => JSON.parse(text))) {
    if ("hash" in step) {
      location.hash = step.hash;
      listeners.forEach((run) => run());
    } else if ("filter" in step) {
      const select = records.find("select")[step.filter];
      select.selectedIndex = step.choice;
      select.onchange();
    } else records.find("button")[step.sort].onclick();
    await settled();
  }
  console.log(records.held.map((held) => held.html()).join("\n"));
}

main();
