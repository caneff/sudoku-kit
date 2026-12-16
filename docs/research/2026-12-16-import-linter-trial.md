# Trial: import-linter for private-module boundaries (#179)

import-linter 2.17, a dev dependency, run by `bash tests/all.sh` as
`lint-imports --no-cache`.

## Entry points

The tree had no underscore-named module, so the trial had to pick. Entry points
are every module README.md documents, plus `guide_grids`, which three test files
import. The one private module is `_guide_state` (was `guide_state`): only
`guide_file`, `guide_grids` and `guide_html` import it, README.md does not
document it, and neither consumer (grid-hunts,
sudokumaker-custom-constraints) imports it.

## Results

All three hold, with one built-in contract and no custom one:

- (a) the current tree passes;
- (b) a private module imported from outside its package fails;
- (c) a test importing a private module fails.

```toml
[tool.importlinter]
root_packages = ["sudoku_kit", "tests"]

[[tool.importlinter.contracts]]
name = "Private modules are imported only from within their package"
type = "private_modules"
```

`tests/test_import_boundaries.py` plants each breaking import in a copy of the
tree, so the results are re-proved on every run.

`src/sudoku_kit` is flat, so for (b) the only real code outside the package is
`tests`. (b) is therefore proved with a throwaway subpackage holding a private
module, imported from a sibling module.

## What a setup skill would need to know

- (c) needs `tests` listed in `root_packages`. It is found without an
  `__init__.py`, subdirectories included.
- The contract reads names, so a module is made private by renaming it. There is
  no list of modules to keep up to date.
- With no underscore-named module the contract passes and checks nothing.
- The `protected` contract (a list of modules and their allowed importers) is
  the alternative where renaming is not wanted. It was not needed here.

## Not caught

- `importlib.import_module("sudoku_kit._guide_state")`: the import is a string.
- An underscore *name* taken from a public module
  (`from sudoku_kit.guide_html import _name`): the contract works on modules.
