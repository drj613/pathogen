# Pathogen

Mutation testing for [Blood](https://blood-lang.org/).

Pathogen puts small bugs into your code, one at a time, and runs your tests against each. A test should fail. If none does, you've found a bug your tests would let through.

The idea and most of the names come from [Stryker](https://stryker-mutator.io/).

> Early days: Pathogen 0.3.2 was built for and tested with Blood 0.0.21 on Linux. Blood itself still changes often.

## Install

You need [Blood](https://github.com/anomalyco/blood#readme) and Clang 16 or later.

```sh
git clone --branch v0.3.2 https://github.com/drj613/pathogen
cd pathogen
blood build pathogen_cli.main --release -o pathogen
```

Put the `pathogen` file somewhere on your `PATH`.

## Use

Run it in your project:

```sh
pathogen                         # everything in the current folder
pathogen src/price.blood         # one file
pathogen src/price.blood:10-40   # some of its lines
pathogen 'src/**/*.blood' '!src/gen'   # patterns, and ! to leave something out
pathogen --since main            # only lines changed since this branch left main
pathogen --list                  # show the mutants without testing them
pathogen --dry-run               # only run the tests without changes, and count the mutants
pathogen -i                      # only test what changed since the last `pathogen -i`
pathogen --max-mutants 50        # only a sample
pathogen -r text -r html         # also write pathogen-report/mutation.html
```

The [example](example) has three passing tests. Here is part of what Pathogen says about it:

```
Survived EqualityOperator shop.blood:6:14
-     if cents >= 10_000 { cents - cents / 10 } else { cents }
+     if cents > 10_000 { cents - cents / 10 } else { cents }
Reached by example.a total adds everything up, example.big orders get a discount

File         Score  Covered   Killed  Timeout Survived   No cov   Errors  Ignored
All files    67.64    82.14       23        0        5        6        0        0
shop.blood   67.64    82.14       23        0        5        6        0        0
```

So no test buys for exactly 10,000 cents. Adding `assert discounted(10_000) == 9_000` kills that mutant.

![The HTML report for the example](docs/report.png)

### What the results mean

| Result | Meaning | Score |
| --- | --- | --- |
| Killed | A test failed | counts for you |
| Timeout | A test ran too long, as with an endless loop | counts for you |
| Survived | Tests run this code, but all passed | counts against you |
| No coverage | No test reaches this code | counts against you |
| Error | The change doesn't compile, or the test runner gave no clear answer | not counted |
| Ignored | Accepted, or left out by a comment or by `ignoreCalls` | not counted |

The score is the share of counted mutants that were killed or timed out. "Covered" is the same without the "No coverage" ones: it says how good your tests are where you have any. You don't need 100: some mutants behave just like the original, and no test can tell them apart.

### Only test what changed

`pathogen -i` keeps its results in `pathogen-report/incremental.json`. The next `pathogen -i` reuses every result that still holds:

- A killed mutant stays killed while its code and one of the tests that failed are the same.
- For a mutant that survived or wasn't covered, only new and changed tests run.
- Everything else is tested again.

"The same" is exact: Blood gives each test a hash of all the code it can reach. Results from an interrupted run are kept too, so you can stop with Ctrl-C and go on later. Two runs at once don't harm each other, but only the results of the one that ends last are kept.

Pathogen can't see changes outside the code, such as a file a test reads. Use `--force` with `-i` to test everything again and keep the new results.

It also keeps a copy of Blood's own cache in `.blood/pathogen`, which makes the next start quicker. In CI, keep both between runs:

```yaml
- uses: actions/cache@v4
  with:
    path: |
      pathogen-report/incremental.json
      .blood/pathogen
    key: pathogen-${{ github.run_id }}
    restore-keys: pathogen-
```

### Test only some mutants

On a large project you can set limits, for a quick look or in CI:

```sh
pathogen --max-per-line 1 --max-per-file 20 --max-mutants 200
```

The choice looks random but is the same each time, and with `--max-mutants` every file gets its turn. With `-i`, results that still hold don't count towards the limits, so each run tests some more until nothing is left.

### Find tests that never notice anything

`pathogen --audit-tests` lists tests that reach mutants but pass with every one of them, although other tests notice. Such a test may lack an assertion, or repeat what others check already. Running out of time counts as noticing.

Every mutant has to run against every test that reaches it, so this is slower. Run it on the whole project: with only some files, a test may look useless because the code it checks was left out. With `since` or a limit there is no audit.

### In CI

`pathogen --break 75` exits with 1 if the score is below 75, and `--break-covered 90` does the same for the "Covered" score. Pathogen exits with 2 if it couldn't run, for example because a test already fails. A new version of Pathogen can have new mutators and so give another score. Check your limits when you update.

The whole project can take a while. For a pull request, test only the lines it changes. This shows what no test noticed as warnings on those lines, and the full result on the job's page:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0   # --since needs the history
- run: pathogen --since origin/${{ github.base_ref }} -r text -r markdown -r github
- run: cat pathogen-report/mutation.md >> "$GITHUB_STEP_SUMMARY"
```

If no code changed, that passes without running anything. Where lines were only removed, the lines around the gap count as changed. `--since` looks at changed code, not at changed tests. `-i` handles both.

GitHub shows only the first ten warnings of a step, so Pathogen makes one for each line, with all its changes.

The JSON report is in the format of the [Stryker dashboard](https://stryker-mutator.io/docs/General/dashboard/), which keeps reports of GitHub projects and makes a badge for your README. You need an API key from there, and the report contains your source code:

```yaml
- run: pathogen -r text -r json
- run: |
    curl --fail -X PUT "https://dashboard.stryker-mutator.io/api/reports/github.com/${{ github.repository }}/${{ github.ref_name }}" \
      -H "Content-Type: application/json" -H "X-Api-Key: ${{ secrets.STRYKER_DASHBOARD_API_KEY }}" \
      -d @pathogen-report/mutation.json
```

## Mutators

| Name | Changes |
| --- | --- |
| `ArithmeticOperator` | `+` ↔ `-`, `*` ↔ `/`, `%` → `*` |
| `AssignmentOperator` | `+=` ↔ `-=`, `*=` ↔ `/=`, `&=` ↔ <code>&#124;=</code>, and so on |
| `ArrayLiteral` | `[a, b]` → `[]` |
| `BitwiseOperator` | `&` ↔ <code>&#124;</code>, `<<` ↔ `>>`, `^` → `&` |
| `BlockStatement` | the body of a `for` → nothing |
| `BooleanLiteral` | `true` ↔ `false`, `!x` → `x` |
| `CallStatement` | a call whose value nothing uses, such as `log.add(x)` on its own line → nothing |
| `ConditionalExpression` | an `if` condition → `true` and `false`, a `while` condition → `false` |
| `EarlyReturn` | a `return` before the end of a function → nothing |
| `EqualityOperator` | `==` ↔ `!=`; `<` → `<=` and `>=`, and likewise for the others |
| `FallbackOperator` | `a ?? b` → `b` |
| `FunctionBody` | the whole body → a plain value such as `0`, `""`, `[]` or `.None` |
| `IntegerLiteral` | `41` → `42` |
| `LogicalOperand` | `a && b` → `a` and `b`, and the same for <code>&#124;&#124;</code> |
| `LogicalOperator` | `&&` ↔ <code>&#124;&#124;</code> |
| `MatchArm` | an arm of a `match` → nothing, if the last arm takes everything |
| `MethodCall` | `min` ↔ `max`, `any` ↔ `all`, `find` ↔ `rfind`, `starts_with` ↔ `ends_with`, and similar pairs |
| `RangeBound` | `a..b` ↔ `a..=b` in a `for` |
| `StringLiteral` | `"text"` → `""`, `""` → some text |
| `UnaryOperator` | `-x` → `x`, `~x` → `x` |

`--level` picks how many of these to use:

- `basic`: `ArithmeticOperator`, `BitwiseOperator`, `BlockStatement`, `FallbackOperator`, `FunctionBody` and `LogicalOperator`. A fifth to two fifths of the mutants, for a quick look.
- `standard`: everything but `ArrayLiteral`, `IntegerLiteral`, `MethodCall` and `StringLiteral`.
- `complete`: everything. This is the default.

Tests, `requires` and `ensures` are never changed: they're what catches the mutants.

## Leave code alone

```blood
// pathogen disable next-line: only for speed
if n < 16 { return insertion_sort(n) }

// pathogen disable StringLiteral, FunctionBody: debug output
fn describe(..) { .. }
// pathogen restore
```

Without `next-line`, a comment holds until `restore` or the end of the file. The mutator names and the reason may be left out. The comment needs a line of its own above the code.

A comment covers a whole line, with every mutant that may turn up there later. To accept exactly the ones that survived, give a reason:

```sh
pathogen src/price.blood:12 --accept "rounding: both give the same cent"
```

This tests line 12 and adds its survivors to `pathogen-accepted.json`, next to `pathogen.json` or in the project's root. Commit that file. From then on they count as ignored, until something in their function changes. Then they're tested again, and the next `--accept` clears out the old entries. If a file has the very same function twice, Pathogen can't tell their mutants apart, so use a comment there.

Some calls aren't worth a test anywhere, such as logging. `ignoreCalls` leaves them alone, with everything in their parentheses:

```sh
pathogen --ignore-call eprintln --ignore-call 'log.*'
```

`eprintln` means every function with that name, `log.info` only that one, and `*` stands for anything.

## Settings

Everything in `pathogen.json` is optional. `pathogen --init` writes one with the defaults into the current folder.

Pathogen uses the nearest `pathogen.json` from the current folder up to the project's root. Paths in it start from its own folder, those on the command line from the current one. With `--config FILE`, all paths start from the current folder.

These are the defaults:

```json
{
    "mutate": [],
    "exclude": [],
    "since": "",
    "mutators": [],
    "excludeMutators": [],
    "level": "complete",
    "maxPerLine": 0,
    "maxPerFile": 0,
    "maxMutants": 0,
    "ignoreCalls": [],
    "ignorePatterns": [],
    "tests": [],
    "allowEmpty": false,
    "workers": 0,
    "timeoutFactor": 1.5,
    "timeout": 5,
    "thresholds": { "high": 80, "low": 60, "break": 0, "breakCovered": 0 },
    "disableBail": false,
    "auditTests": false,
    "dryRun": false,
    "reporters": ["text"],
    "textReporter": { "mutants": true, "table": true, "skipFull": false, "maxTests": 3 },
    "output": "pathogen-report",
    "incremental": false,
    "incrementalFile": "",
    "force": false,
    "blood": "blood"
}
```

- `mutate` and `exclude` take files, folders and patterns: `*` and `?` within a name, `**` for any folders, `{a,b}` for either. In `mutate`, a `!` in front leaves something out. Empty means everything in the current folder.
- `since` is a Git commit, branch or tag. Lines count as changed if they differ from where your branch left it, committed or not.
- `level` only counts if `mutators` is empty.
- `maxPerLine`, `maxPerFile` and `maxMutants` limit how many mutants are tested. 0 means no limit.
- `ignorePatterns` are files, folders and patterns the tests don't need, such as large data. They stay out of the copies, which saves time and disk space.
- `tests` takes what `blood test` takes. Empty means every test.
- `allowEmpty` makes a project without tests pass.
- `workers` is how many mutants to test at once. 0 means one for each core, up to 8.
- A test may take `timeoutFactor` times as long as it does without changes, plus `timeout` seconds. Raise `timeout` if tests run out of time on a busy machine.
- `high` and `low` only choose colours. The run fails if the score is below `break` or the "Covered" score is below `breakCovered`.
- `disableBail` goes on after a test fails, so the report lists every test that notices a mutant. It's slower.
- `auditTests` looks for tests that never notice a change. It does what `disableBail` does as well.
- `reporters` can be `text`, `json`, `html`, `markdown` and `github`. `github` prints warnings for GitHub Actions. The JSON is Stryker's [report format](https://github.com/stryker-mutator/mutation-testing-elements), so tools made for that can read it.
- `textReporter` is for `text`: whether to show the `mutants` your tests missed and the `table`, whether `skipFull` leaves files with a score of 100 out of the table, and how many tests to name for each mutant.
- `incrementalFile` is where `incremental` keeps its results. Empty means `incremental.json` in `output`.

`pathogen --help` lists the same settings as options. An option replaces the setting, except that `--exclude`, `--exclude-mutator`, `--ignore-call` and `--ignore-pattern` add to it. `textReporter`, `high` and `low` have no option. `--accept` has no setting.

## Use it from Blood

```sh
blood pkg add github:drj613/pathogen@v0.3.2 --caps=Fs --caps=Process --caps=Env --caps=Clock --caps=Stdio --caps=Scheduler
```

```blood
namespace app

pub fn main() -> u8 {
    provide { std.sys.Host, std.tasks.PoolTasks } {
        try {
            let report = pathogen.run("/path/to/project", pathogen.Config { mutate: ["src/price.blood"] }, false)?
            for o in report.outcomes {
                if o.verdict.status is .Survived { std.sys.Stdio.eprintln("${o.mutant.file}:${o.mutant.from.line}") }
            }
            0
        } catch {
            pathogen.Problem { message } => {
                std.sys.Stdio.eprintln(message)
                2
            }
            std.sys.IoError { path, kind } => {
                std.sys.Stdio.eprintln("$path: $kind")
                2
            }
        }
    }
}
```

Pathogen runs its workers on `std.tasks.PoolTasks`, so your program has to provide that.

`pathogen.plan` finds the mutants without testing them. `Report` has `text`, `json`, `html`, `markdown`, `github`, `tally` and `passes`. Its `idle` lists the tests that `audit_tests` found, and `left_out` says how many mutants the limits left out.

## How it works

1. Pathogen copies your project to a temporary folder, one copy for each worker. Set `TMPDIR` to choose where. Once the tests are running, you can go on editing. Your own files are only read; Pathogen writes only its reports, with `-i` also `.blood/pathogen` and `.blood/pathogen.lock`, and with `--accept` also `pathogen-accepted.json`.
2. It runs all tests once without changes. They have to pass. How long each one takes sets its time limit for the mutants.
3. For each mutant it changes one file in a copy, runs `blood test`, and puts the file back. Blood only compiles and runs again what the change affects.
4. `blood test --json` gives each test a hash of all the code it can reach. If a mutant changes no test's hash, no test covers it. A failure in a test whose hash didn't change isn't held against the mutant. All mutants in one function are reached by the same tests, so after the first one, only those tests run for the rest.

Stryker builds all mutants into one program and switches between them. Blood tracks effects in types, so a switch like that wouldn't compile inside a pure function.

### Speed

The example's 34 mutants take about 3 seconds on 4 cores. Larger projects take longer for each mutant. Tests that use files, processes or the network slow every mutant down, because Blood runs them again each time. Use `--test` to leave them out.

### Limits

- Pathogen reads code with its own small parser, which doesn't know types. Some mutants won't compile. They're reported as errors and don't count.
- Code inside `${..}` in a string isn't changed.

## Doesn't Blood's verification make this unnecessary?

No. They answer different questions.

- `requires` and `ensures` are mostly checked while the code runs, so they catch a bug only if a test gets there.
- Blood's `pkg/verify` proves things about a model you write by hand. The code can still differ from the model.
- Types and effects won't notice `>=` where you meant `>`.

They do work well together: a good `ensures` kills mutants without another assertion.

## Work on Pathogen

```sh
blood check && blood test
```

The tests in `src/crip_*` use [crip](https://github.com/drj613/crip): they run Pathogen in memory again and again, and each time another call fails, lies, or is cut off by a crash or a power cut. Packages that use Pathogen don't get crip.

`src/` is the library and `cli/` the program. `src/elements.blood` is generated: see [third_party/NOTICE.md](third_party/NOTICE.md).

## License

[MIT](LICENSE). The script in the HTML report is [mutation-testing-elements](https://github.com/stryker-mutator/mutation-testing-elements), under the [Apache License 2.0](third_party/mutation-testing-elements-LICENSE).
