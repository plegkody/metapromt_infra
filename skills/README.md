# skills/

Company-wide skills that span **several servers of the MetaPromt direction** live
here (one folder per skill, each with `SKILL.md`).

- Single-server skills belong in `servers/<alias>/skills/`.
- Generic, organization-neutral skills (e.g. monitoring) are kept **global**
  (`~/.agents/skills/`) and stay parameterized — they must not hardcode a server.

These directories are loaded by OpenCode via `skills.paths` in
`~/.config/opencode/opencode.jsonc`.
