# terraform-module-pinning

Offline check of Terraform module sources, for learning supply-chain basics.

You point it at a directory of `.tf` files. It finds every `module` block and reports the ones whose source is not pinned: registry modules with no version constraint, git sources with no ref, plain http sources, and blocks with no source at all.

## What it is

- An offline educational checker. It reads files and prints findings as JSON.
- A quick way to see how much of an infrastructure codebase is following whatever upstream published this morning.

## What it is NOT

- Not a Terraform parser. It scans module blocks textually; dynamic sources or unusual formatting can confuse it.
- Not a supply-chain guarantee. Pinning is one control; you still need to review what you pin, and provider versions matter too.
- It never runs `terraform` and never downloads anything.

## Usage

```
python terraform_module_pinning.py sample
```

`sample/main.tf` is fictional and deliberately mixed: one pinned module, one unpinned registry module, one git source without a ref, one local path. Exit code is 1 when any high-severity finding exists, 0 otherwise.

## Why pinning matters

A registry module without a version is whatever the maintainer published last. A git source without a ref is whatever the default branch holds today. Both mean the code that produced yesterday's plan is not necessarily the code producing today's, and a review that happened once does not cover the change.

Pinning to an exact version or a commit makes upgrades a decision instead of an event.

## Tests

```
python -m unittest -v
```

[VERIFY: run the tests yourself before citing the count in an interview.]

## Provenance

Initial code was AI-assisted. [TO FILL: Dahab's own review notes.]
