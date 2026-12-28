# A per-rule registry, and a draft import mode

sudoku-kit keeps each rule's parts where they are used. The CP-SAT poster is in
`clue_rules.RULES`, the guide's words in `guide_words.CLUE_WORDS`, the drawing
in `guide_html._clue`, and the SudokuPad reading in `sudokupad_import`. These
are not merged into one `RuleSpec` registry.

The importer also keeps refusing a puzzle it cannot fully read (exit 2). It
has no `--draft` mode that writes a partial `rules.json` with a TODO list.

## Why the registry is out of scope

A registry trades one edit across four modules, when a rule is added, for a
new abstraction every rule must fit. Rules have been added twice in the
repo's history (`9358ec3`, the first solve guide, and `bfdaff0`, tessellation,
consecutive-set and lockout). The one failure a scattered rule can cause is a
rule with no guide words. A test already catches that:
`test_every_rule_types_constraint_is_named_by_its_cells_and_never_its_id`
runs over every key in `clue_rules.RULES`.

## Why the draft import is out of scope

A rules file missing a rule the puzzle's text states still gives steps that
prove. But the guide built from them leaves out a constraint the solver uses,
so it explains a different puzzle. Refusing is the right result, unattended
or not. The refusals seen in session transcripts up to 2026-12-23 were three
unread line colours (white, grey, `#2ecbffff`) and 000PT1's rules (#115). In
each case the message already named what was unread and why, and the fix was
to add the rule.

Revisit the registry if rule additions become frequent enough that the
four-module edit is a measured cost.

## Prior requests

- #187 — "Evaluate unifying per-rule definitions into RuleSpec registry + --draft import mode"
