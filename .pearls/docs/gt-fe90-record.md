# gt-fe90: a record's title once, and a path into a nested field

git-docs 0.18.0. No browser has drawn the viewer: as in [gt-9947](gt-9947-record.md), `node` ran it with a stand-in of the
document.

## From a real build

A scratch copy of this repository, with the one line `"totals": ["cost.*.*"]` added to `ci/state/sessions.view.json`, built by
`git-docs/git-docs build-state` of this change. `ci/state/` is not changed here. What the viewer shows:

| List of the sessions | Line above it |
|---|---|
| all | `268 of 268 · Cost cache_create_1h: 49,874,011 · Cost cache_create_5m: 8,731,761 · Cost cache_read: 1,406,591,145 · Cost input: 282,426 · Cost output: 9,472,064` |
| the first mode of the filter | `30 of 268 · Cost cache_create_1h: 120,437 · Cost cache_create_5m: 1,733,712 · Cost cache_read: 18,234,797 · Cost input: 1,068 · Cost output: 111,417` |

A sum over `.madreperla/sessions.jsonl` made apart from git-docs gives the same five totals for all 268.

The page of this issue, `issues.records.html#gt-fe90`, begins so, and has the title nowhere else:

```html
<p><a href="#">The list</a></p>
<h2>The record viewer: a record's title once, and a path into a nested field</h2>
<table><tbody><tr><td>Id</td><td>gt-fe90</td></tr><tr><td>Status</td><td>in_progress</td></tr>
... Type, Priority, Parent, Labels ...
<tr><td>Text</td><td><div><p>Two things a reader of this repository's state site met in git-docs's record viewer
```

Of the 279 issues, 9 still show a first heading. Each has other words than the title, so it stays.

## Choices the brief left open

- **The heading is left out at the build**, where the Markdown is rendered. The viewer gets HTML and would have to take it
  apart; the build has the text, the title and the renderer, and its tests need no document.
- **A heading is the title when it is written as the title is, or reads as it does.** Many issues have backticks in the
  heading and none in the title. Comparing the written text alone would leave those repeated.
- **The paths are added up in the viewer.** The totals follow the filters, so the sum is made there in any case. The viewer does have
  a test in the checks: `git-docs/tests/test_records.py` runs it with `node` over a built site, in `ci/test.sh`. It needs
  no new dependency.
- **The build takes a path apart**, and hands the viewer its keys. So the rule that a field's name comes before a path is in
  one place.
- **The keys found at a `*` at the end are in the order of their names.** The order they are first met in would change with the
  files. They are those of all records, so a filter does not take a column away.
- **A path's name on the page** is the field's title and the named keys: `Cost output`. `cost.*.*` and `estimate.*.*` stay
  apart that way.
- **A `*` cannot come first.** A path begins with a field. A field named `*`, or with a dot in its name, is that field.
- **A column with a `*` before its end must be a number by the schema**, as a total must: it is summed.
- **A total is refused where the schema allows a key it does not describe**, such as `bag.*` of an object without
  `additionalProperties`. Such a key could hold text.
- **A record without any number there** has an empty cell in a column, not 0, and comes last in the order.
- **A title that is a link** is that link above the record. Its row among the fields was the only place that had it.
- **Without a `title` in the view the id is the title**, so the id is not among the fields either.

## What the code that came is for

| New | What breaks without it |
|---|---|
| `DocsSite.render_text` | a text repeats the title as its heading |
| `Records.steps` | a path is not told from a field's name |
| `Records._schemas_at` | a path that leads nowhere, or not to a number, is not refused |
| `Records._is_number` | the check there was, with a name, since it is asked of each schema a path leads to |
| `ends`, `valueAt` in `records.js` | the viewer cannot read a path |
| `expanded` | a path that ends in `*` has no columns or totals |
| `sum`, in place of `total` | a record with no number counts as 0 in a column; a total and a column would add up in two ways |
| `path`, `paths` in `view.schema` | the schema would describe a path for the keys that take none |

`isObject` was inside `nested` and is now used twice. There is no new option, setting or environment variable. The one public
addition is the path form.
