# Inputs

A job may declare the inputs a manual run of it takes:

```json
"release": {
  "on": ["merge"], "branches": ["main"], "steps": ["ci/release.sh"],
  "inputs": {
    "channel": {"description": "Where to publish", "choices": ["beta", "stable"], "default": "beta"},
    "note": {"description": "A line for the release page"},
    "ticket": {"required": true}
  }
}
```

An input's name is lowercase letters, digits and `_`, starting with a letter. Its fields, all optional:

| Field | Type | Meaning |
|---|---|---|
| `description` | one line of text | what the input is for |
| `required` | boolean | a manual run must give a value; not together with `default` |
| `default` | string | the value when none is given |
| `choices` | distinct strings | the allowed values; `default` must be one of them |

## What the script sees

Every declared input reaches the setup and every step as `CICD_INPUT_<NAME>`, the name in capitals (`channel` is
`CICD_INPUT_CHANNEL`). It is always set: to the run's value, else the default, else the empty string. On `open`,
`merge`, `cron` and in a local `check` it is the default, or empty. No other `CICD_INPUT_` variable is set.

Every value is a string; a yes or no is a choice of `"true"` and `"false"`. A value reaches the script exactly as
typed, quotes, `$` and newlines included, and never becomes part of a command line.

## Giving values

The job's own workflow has a form with one field per input ([Starting a job](start.md)). For a local
`decide --trigger manual` or `run-job --trigger manual`, the variable `CICD_MANUAL_FORM` holds the values, a JSON
object of strings; it is the variable the form's values arrive in, too.

The run is refused, with the reason in the report, when a required input is missing or empty, or a value is not one of
the `choices`. A field the job does not declare is ignored, and the report names it when it has a value.

## Limits of the form

These hold for a job that allows manual runs, and `validate` checks them:

- At most 25 inputs, which is what GitHub allows in a form.
- No `${{` in the job's name or in an input's description, default or choices: GitHub would evaluate it.
