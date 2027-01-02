# gt-9947: records with a schema and a view, and the one viewer

git-docs 0.16.0. **No browser has drawn the viewer**: there is none in the session's container. See "The script" below.

## From a real build

`git-docs/git-docs build-state` in this repository, at the time of this change. Every record passed its schema:

| Kind | Files | Records |
|---|---|---|
| issues | `issues.jsonl` and 27 of the archive | 270 |
| sessions | `sessions.jsonl` | 259 |

Written for them, beside `records.js` at the top of the site:

| File under `tracker/` | What |
|---|---|
| `issues.records.html`, `sessions.records.html` | the page of the kind: the list, and a record at `#<id>` |
| `issues.schema.html`, `sessions.schema.html` | the schema as a reference |
| `issues.records/*.jsonl` (28), `sessions.records/sessions.jsonl` | the data, byte for byte |
| `issues.texts.json` | the Markdown of the issues as HTML, 1.2 MB, read when a first issue is opened |

What the page of the issues says without the script:

```html
<div class="pkg-head">
<p class="crumb"><a href="../index.html">git-tools</a> / <a href="index.html">tracker</a> / issues</p>
<h1>issues</h1>
<p class="sum">270 records</p>
</div>
<section class="file" id="records">
<noscript><p>The list needs a script. Its data is below.</p></noscript>
</section>
<section class="file">
<header><h2>Data</h2></header>
<ul class="links">
<li><a href="issues.schema.html">Schema</a><span>What each field is.</span></li>
<li><a href="issues.records/gcd-0297.jsonl">gcd-0297.jsonl</a></li>
... 26 more, one for each archived file ...
<li><a href="issues.records/issues.jsonl">issues.jsonl</a></li>
</ul>
</section>
```

## Choices the brief left open

- **A record that does not fit refuses the build, and nothing is written.** The brief leaned to what a wrong config does:
  write the site and show what is wrong. A wrong config is one page that can mark a wrong setting. A wrong record would
  need a second state of the list, and the errors name the file, the line and the finding already. `publish-state`
  publishes nothing in either case.
- **A view names top-level fields only.** It cannot name what is inside an object or a list: an issue's `deps`, the
  `session` of its `evaluation`, or a session's tokens. So these are shown, and not linked, filtered or summed.
- **Markdown is marked in the schema**, with `contentMediaType: text/markdown`, as the brief leaned.
- **The build renders the Markdown, not the script.** git-docs has one renderer, the Python package it needs anyway; a
  second in JavaScript would be larger than the rest of the viewer and would read some texts otherwise. It costs the
  file of texts. HTML in a record's text is shown as text, and a link in it becomes its text, as on every other page.
- **`contentMediaType`, and a `title` on a field, are allowed only at the top level of a record's schema.** That is where
  the viewer uses them; elsewhere they are refused, as a word that would be shown nowhere. They are in git-docs and not in
  `shared/common.py`, since a config's schema has no use for them. So the other three tools need no release.
- **The keys inside `sort` are `field` and `direction`** (`ascending`, the default, or `descending`). The brief gives the
  two things but not their keys; `field` is the word `links` has.
- **Only `id` is required in a view.** The title is the id without one, and the title is the first column when `columns`
  does not have it.
- **A total of a field that is no number by the schema is refused.** It would show 0.
- **An id is text or a whole number**, and the link compares it as text.
- **A link to a record that is not there** leads to the kind's page, which says so. The build does not look for it: a
  session may name an issue of another repository.
- **A record's address is a fragment**, `issues.records.html#gt-9947`: going from record to record loads nothing again.
- **No kind is named `config`**: `config.schema` is the settings'.
- **The names of the site's files** follow those a tool writes, with a dot, so that no document has the same page.
- **The page's content policy** allows files of the site only, and no inline script. The other pages have no script and
  keep their bytes.
- **The two stand-in schemas say so in their description**, and `ci/state.sh` in its comment. The views cannot: a view
  has the eight keys and no description.

## A total of the sessions' cost

`cost` is an object, for each model the count of five sorts of token. `totals` sums a top-level number. The cost is shown
on the record, as a table in a table. A total needs one number for each session, such as its price in dollars, which
madreperla would write as a field of its own: git-docs cannot make one, since the sorts of token have different prices.

## The script

`git-docs/templates/records.js`, 214 lines, is tested with `node`, without a dependency: `git-docs/tests/viewer_page.js`
runs it over a site that was built, with a stand-in of the document.

| Tested that way | Not tested |
|---|---|
| filters, the sort and a click on a head, groups, totals | how it looks: the stylesheet, a small screen, dark mode |
| a record in full: its Markdown, nested values, a field the schema does not have | that a browser's own document behaves as the stand-in |
| links within a kind and across tools, and one to a kind that is not there | that the content policy lets the page load what it needs |
| an address of no record, and data that cannot be read | the focus and the keyboard |

The installed workflows run on `ubuntu-latest`. That this image has `node` is recalled and was not looked up; the first run of
`test-git-docs` proves it or fails: the tests do not skip without `node`.

## What the code that came is for

`git-docs/git-docs` grew by about 240 lines: a third kind of state, with what it refuses.

| New | What breaks without it |
|---|---|
| `Records` | the three files are not read or checked, and nothing says what is wrong in which line |
| `_no_constant` | `NaN` passes the build, and the browser cannot read the file |
| `record_pages`, `records_page` | a kind has no page; the name of the page would be written in three places |
| `read_shipped` | the reader of the fonts, made to read any file git-docs ships; the schema and the script need it too |
| `STATE_RE`, `STATE_MORE`, `RECORD_FILES` | which files a command may write, for the check, the message and `--help` |
| `FIELD_WORDS`, and `record` of `check_schema` and `read_schema` | a schema cannot mark Markdown or name a field |
| `head` of `DocsSite.page` | a page cannot load the script or state its policy |
| `VIEWER`, `VIEWER_POLICY` | the script's name, used three times; what the page may load |
| the type of `.js` in `CONTENT_TYPES` | an older Python gives a bucket another type for the script |

`templates/view.schema` and `templates/records.js` are new files of an install.

## The jobs of this repository

`test-ci` reads the issues and the sessions now, so its `paths` name them, by the rule in `AGENTS.md`. `git-cicd validate`
refuses a file that is in a job's `paths` and in `needs_nothing`, so `needs_nothing` names what is left of `.pearls/` and
`.madreperla/`. **A change to the tracker's data alone now runs `test-ci`**, where it ran nothing. Without that, a record
that no longer fits the stand-in schema would fail the next change of somebody else.

`publish-state` is not taken. All five suites of `ci/test.sh` pass.
