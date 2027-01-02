# gt-1cb2: git-docs build-state, a site of how a repository is set up

git-docs 0.12.0.

## Choices the brief left open

- **A config that does not fit its schema fails the build (exit 1), and the site is written all the same.** The brief
  asks for both: the page shows what is wrong, and the build says so. Every other refusal writes nothing.
- **A Markdown page has the form a package's command writes**: `<slug>.md` with `name` and `description` on top. The
  reader of it exists, the navigation needs a title, and a tool's `docs` command can be used as it is. Two forms of one
  thing would be a defect. So `A.md`, or a page without the two lines, is refused.
- **A key the schema does not describe is wrong where the schema refuses it**, as for `check-config`. Where the schema
  allows other keys, it is shown with "The schema does not describe it." and is no error.
- **"set here" means written in the config.** A value written that equals the default is "set here, as the default". A
  setting with neither is "not set"; a required one is "missing".
- **An object the config leaves out is "not set", and the settings in it are not listed.** Whether their defaults hold
  without the object is the tool's to know: git-docs's own `state` is such an object.
- **A table for each object the config holds**, named by its path (`jobs.test.steps[0]`). The schema page has one for
  each kind of object, but here each has its own values. A value of several forms is shown by the form it fits.
- **The settings page is `<tool>/config.json.html`.** A slug has no dot, so no document can take its place.
- **The bar on top has the config's `title`**, so that the site says which repository it is of; the front page's heading
  is "Repository state". The line of a tool on it is its command, as the entry has no other text.
- **The license page is not on this site**: `license` is of the other one.
- **The commit is `HEAD`.** A repository without one is refused, as no page could say it.
- **`name` is now a definition of the schema**, used by packages and tools. The refusal of a package's name therefore
  ends in "(A name)", no longer in the first sentence of its description.

Nothing was added to `.gitignore`: this repository does not set `state`. `state.md` tells a consumer to add `_state`.
The new document is named in `.vendored/configs/git-docs.json`.

## What each new part is for

- `state` with `tools`, `out` and the command `build-state` with `--out`: the brief's public names; there are no others.
- `_check_out`: `out` and `state.out` have the same rules; without it they would be written twice.
- `_check_state`: two sections of one name, or the two sites in one directory, would replace each other.
- `SchemaReference.stated`: what a schema or its definition says with one word; it replaces two copies of that.
- `Settings`: the config against the schema. It takes the checked schema from `read_schema` and every verdict from
  `schema_findings`, and has no reader of its own. Without it there is no settings page. Its `_check` is the one call of
  `schema_findings`, `_node` finds the definition and form of a value, `_held` shows a value, `_section` an object.
- `_below`, `_place_id`: the path of a key, and its id; a link and its target must agree on both.
- `_package_crumb`: the link to a section, now needed by two pages.
- `command_output`: taken out of `generate_documents`, so that both sites run a command the same way.
- `read_state`: the config pair beside the documents. The refusal of other files stays in `read_generated` alone.
- `settings_page`, `build_state`, `cmd_build_state`: the page, the site and the command.
- `write_site`, `_write_build`: taken out of `build_docs` and `cmd_build`, so that both sites are written the same way.
- `DocsSite`'s `kind` and `built`, `package_page`'s `heading`: the words that differ between the two sites.

`git-docs build` of this repository was run with the tool before and after the change: `diff -r` of the two sites is
empty.

## A real run

The example of `git-docs/docs/state.md` in a scratch repository: `wrote the site to /tmp/rec/_state`, exit 0.

`_state/index.html`:

```html
<a class="mark" href="index.html">my<span class="dash">-</span>repo</a>
<nav aria-label="Tools">
<a href="my-tool/index.html">my-tool</a>
</nav>
...
<h1>Repository state</h1>
</div>
<h2 class="label">Tools</h2>
<ul class="pkgs">
<li><a href="my-tool/index.html">
<h3>my-tool</h3>
<p>Written by my-tool/state.sh</p>
<span class="counts">2 pages</span>
</a></li>
</ul>
</main>
<footer><span>Built by git-docs build-state from commit 71f3e84 on 2027-01-02 01:34 UTC</span><span>my-repo</span></footer>
```

`_state/my-tool/config.json.html`:

```html
<p class="crumb"><a href="../index.html">my-repo</a> / <a href="index.html">my-tool</a> / Settings</p>
<h1>Settings</h1>
...
<thead><tr><td>Setting</td><td>Value</td><td>From</td><td>Meaning</td></tr></thead>
<tbody>
<tr><td><code class="name">level</code></td><td><code>high</code></td><td>set here</td><td>How much it prints.</td></tr>
<tr><td><code class="name">color</code></td><td><code>true</code></td><td>default</td><td>Whether it prints in color.</td></tr>
<tr><td><code class="name">jobs</code></td><td><ul class="values">
<li><code>test</code>: <a href="#jobs.test">jobs.test</a></li>
</ul>
</td><td>set here</td><td>What it runs, by name.</td></tr>
</tbody>
</table>
<h3 id="jobs.test">jobs.test</h3>
...
<tr><td><code class="name">steps</code></td><td><code>[&quot;make test&quot;]</code></td><td>set here</td><td>The commands of the job.</td></tr>
...
<footer><span>Built by git-docs build-state from commit 71f3e84 on 2027-01-02 01:34 UTC</span><span>my-tool</span></footer>
```

The same page with the config `{"level": 3, "extra": 1}`:

```html
<p><strong>Wrong</strong>, by the schema:</p>
<ul class="values">
<li>config.json: level: expected &quot;low&quot; or &quot;high&quot;, got 3</li>
<li>config.json: unknown field extra (allowed: level, color, jobs)</li>
</ul>
...
<tr><td><code class="name">level</code></td><td><code>3</code></td><td>set here, <strong>wrong</strong></td><td>How much it prints.</td></tr>
```

A second run, in a clone of this repository, had the real configs and schemas of git-semver, git-cicd and git-docs handed
over by one script: three sections, exit 0.

## What it says for each refusal

Each line but the last three starts with `git-docs build-state: tool my-tool (my-tool/state.sh)`, left out here as `...`.
The exit code is 1 but for the last two.

| The command | What is said |
|---|---|
| writes `page.html` | `...: page.html: a command writes only Markdown files named <slug>.md (a-z, 0-9, -), config.json, config.schema` |
| makes the directory `img` | `...: img: a command writes only Markdown files named <slug>.md (a-z, 0-9, -), config.json, config.schema` |
| writes `a.md` without the two lines | `...: a.md: no front matter (--- / name: ... / description: ... / ---)` |
| writes `config.json` alone | `...: config.json: a command writes both config.json and config.schema, or neither` |
| writes `config.schema` alone | `...: config.schema: a command writes both config.json and config.schema, or neither` |
| writes `{` as `config.json` | `...: config.json: not valid JSON: Expecting property name enclosed in double quotes: line 2 column 1 (char 2)` |
| writes `{}` as `config.schema` | `...: config.schema: not a JSON Schema (it has no "$schema")` |
| writes nothing | `...: it wrote no document` |
| prints `no such luck` and exits 3 | `no such luck`, then `... failed (exit 3)` |
| hands over the wrong config above | `...: config.json: level: expected "low" or "high", got 3`, `...: config.json: unknown field extra (allowed: level, color, jobs)`, then `git-docs build-state: wrote the site to /tmp/rec/_state, which shows these settings as wrong` |
| writes `index.md` | `config: tool my-tool: index.md, which a command writes would be the page my-tool/index.html, as the tool's own page is` |
| (no `state`, or no tool in it) | `git-docs: build-state: the config names no tool in state.tools, so there is nothing to build`, exit 2 |
| (no commit) | `git-docs: build-state: the repository has no commit, which every page names`, exit 2 |
