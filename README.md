# pre-commit hooks

This repo contains [pre-commit](https://pre-commit.com/) hooks for Duolingo development:

## Code Formatting Hook (`duolingo`)

The main hook that runs several code formatters in parallel:

- [Prettier](https://github.com/prettier/prettier) v3.8.3 for CSS, HTML, JS, JSX, Markdown, Sass, TypeScript, XML, YAML
- [ESLint](https://eslint.org/) v10.2.0 for JS, TypeScript
- [Ruff](https://docs.astral.sh/ruff/) v0.15.10 for Python
- [autoflake](https://github.com/myint/autoflake) v1.7.8 for Python <!-- TODO: Remove in favor of Ruff rule F401 once our Python 3 repos that were converted from Python 2 no longer use type hint comments: https://github.com/PyCQA/autoflake/issues/222#issuecomment-1419089254 -->
- [Buildifier](https://github.com/bazelbuild/buildtools) v8.5.1 for Bazel
- [google-java-format](https://github.com/google/google-java-format) v1.35.0 for Java
- [ktfmt](https://github.com/Kotlin/ktfmt) v0.65.1 for Kotlin
- [gradle-dependencies-sorter](https://github.com/square/gradle-dependencies-sorter) v0.21.0 for Gradle Kotlin
- [gofmt](https://pkg.go.dev/cmd/gofmt) v1.26.2 for Go
- [scalafmt](https://scalameta.org/scalafmt/) v3.11.0 for Scala
- [shfmt](https://github.com/mvdan/sh) v3.13.1 for Shell
- [terraform fmt](https://github.com/hashicorp/terraform) v1.14.8 for Terraform
- [packer fmt](https://github.com/hashicorp/packer) v1.15.1 for Packer
- [ClangFormat](https://clang.llvm.org/docs/ClangFormat.html) v20.1.0 for C++, Protobuf
- [SVGO](https://github.com/svg/svgo) v4.0.1 for SVG
- [Taplo](https://taplo.tamasfe.dev/) v0.10.0 for TOML
- Custom regex transformations (basically [sed](https://en.wikipedia.org/wiki/Sed)), for example:
  - Trimming trailing whitespace and newlines
  - Removing unnecessary `coding` pragmas and `object` base classes in Python
  - Replacing empty Python collections like `list()` with literal equivalents
  - Replacing empty Kotlin collections like `arrayOf()` with `empty` equivalents

To minimize developer friction, we enable only rules whose violations can be fixed automatically and disable all rules whose violations require manual correction.

We run this hook on developer workstations and enforce it in CI for all production repos at Duolingo.

## Precache Docker Images Hook (`precache-docker`)

Pre-commit parallelizes runs across CPUs by default (similar to `make -j`), but its `language: docker_image` [doesn't deduplicate image pulls](https://github.com/pre-commit/pre-commit/pull/3573). This hook speeds up pre-commit and minimizes data usage by precaching each Docker image once instead of pulling it $CPU_COUNT times on a cold cache.

All `docker_image` entries found in `.pre-commit-config.yaml` will be included, as well as any additional images provided to this hook as `args`. You should declare this hook as early as possible in config, before any other hooks that are meant to benefit from this one.

## Sync AI Rules Hook (`sync-ai-rules`)

This hook synchronizes AI coding rules from `.cursor/rules/` and `.code_review/` directories to `AGENTS.md` and `.claude/rules/generated/`. It generates two sections:

- **Development Rules** - from `.cursor/rules/*.mdc` files with YAML frontmatter
- **Code Review Guidelines** - from `.code_review/*.md` files with HTML comment frontmatter

This ensures all AI coding assistants stay aware of the same rules and coding conventions.

## Rive Embedded Fonts Hook (`rive-embedded-fonts`)

This hook fails when a [Rive](https://rive.app/) `.riv` file embeds a font instead of referencing it, printing each offending file's path and the embedded font's family. Embedded fonts duplicate font data in every Rive file that uses them, while referenced fonts can be shared across files.

It reads each file's font asset records, and falls back to scanning for TrueType/OpenType font data when a file's records can't be read (e.g. a newer Rive format). It only reports problems and never modifies files. To fix a reported file, set each font's export option to Referenced in the Rive editor and re-export.

## Usage

Repo maintainers can declare these hooks in `.pre-commit-config.yaml`:

```yaml
- repo: https://github.com/duolingo/pre-commit-hooks.git
  rev: 1.16.5
  hooks:
    # Optimization hook for `language: docker_image`
    - id: precache-docker
      args: # Optional list of additional images to precache
        - ubuntu:22.04
    # Code formatting hook
    - id: duolingo
      args: # Optional
        - --scala-version=3 # Defaults to Scala 2.12
    # Sync AI rules hook (for repos with Cursor AI rules)
    - id: sync-ai-rules
    # Rive embedded fonts hook (for repos with .riv files)
    - id: rive-embedded-fonts
```

Directories named `build` and `node_modules` are excluded by default - no need to declare them in the hook's `exclude` key.

Contributors can copy or symlink this repo's `.editorconfig` file to their home directory in order to have their [text editors and IDEs](https://editorconfig.org/) automatically pick up the same linter/formatter settings that this hook uses.

_Duolingo is hiring! Apply at https://www.duolingo.com/careers_
