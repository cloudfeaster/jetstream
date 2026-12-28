<!-- Written by `jetstream sync` from cloudfeaster/jetstream's docs; don't edit. -->

# Markdown

The `mado` hook lints every Markdown file with [mado](https://github.com/akiomik/mado), which implements markdownlint's rules. The rules it checks are listed in `mado.toml`, which jetstream owns. In VS Code, the markdownlint extension checks the same rules, and no others (`.vscode/settings.json`).

Two rules are deliberately left out:

- **line length (MD013)**: write each paragraph on one line, or break lines where it reads well; long lines are fine in prose and tables;
- **inline HTML (MD033)**: badge rows, centered images and the like need it.

Conventions the rules enforce, among others:

- one `#` heading, on the file's first line, except in a page whose front matter has a `title`, such as a site's;
- headings increase one level at a time;
- a blank line around headings, lists and fenced code blocks;
- every fenced code block names its language (`bash`, `text`, ...);
- the file ends with exactly one newline.

To lint by hand:

```bash
run-mado.sh
```

## The last section

A document written for people to read, such as a README or a guide, ends with a "What's next" section: at least one link to where the reader would go next, saying what's there. mado doesn't check this, so check it in review.

It doesn't apply to files that are generated, such as `CHANGELOG.md`, that are instructions for an agent, such as `CLAUDE.md` and `SKILL.md`, or that are a site's pages.

## What's next

- [dev-environment.md](dev-environment.md#the-checks): the other checks that run with `mado`
- [diagrams.md](diagrams.md): how to add a diagram to a document
