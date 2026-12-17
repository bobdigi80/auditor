"""The `auditor` command-line interface."""

import json
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal, NoReturn, cast

import anyio
import typer
from pydantic import ValidationError

from auditor import __version__
from auditor.agent.options import DEFAULT_MODEL_ALIAS, Effort, ScanSettings, resolve_model
from auditor.agent.run import QueryFn, ScanRun, api_key_variables, run_scan, sdk_query_fn
from auditor.checker import check
from auditor.comment import (
    CommentListError,
    find_own_comment,
    folder_key,
    parse_comment_pages,
    render_comment,
    scanned_paths,
)
from auditor.evals.answer_key import sample_paths
from auditor.evals.compare import CompareError, compare_markdown, load_eval
from auditor.evals.recordings import RECORDINGS_DIR
from auditor.evals.runner import (
    SAMPLES_DIR,
    EvalError,
    EvalResult,
    RunDone,
    available_samples,
    run_eval,
)
from auditor.findings import CheckResult, ScanResult, ScanStatus
from auditor.reporting import (
    ensure_output_folder,
    eval_summary_lines,
    finding_lines,
    run_folder,
    safe_text,
    start_line,
    summary_lines,
    tolerate_unencodable,
    write_eval,
    write_run,
)
from auditor.runs import (
    LATEST,
    RunError,
    find_run,
    list_runs,
    result_json,
    run_lines,
    run_records,
    runs_folder,
)
from auditor.sarif import sarif_json
from auditor.tools import RepoRoot, ToolError

scan_query: QueryFn = sdk_query_fn
"""How `scan` and `eval --live` run the agent. Tests replace it with a fake; nothing else should."""

# Options shared by scan and eval.
ModelOption = Annotated[str, typer.Option(help="haiku, sonnet, or a full model ID.")]
EffortOption = Annotated[Effort, typer.Option(help="How hard the model thinks.")]
MaxTurnsOption = Annotated[int, typer.Option(min=1, help="Stop a run after this many turns.")]
MaxBudgetOption = Annotated[
    float,
    typer.Option(min=0.01, help="Stop a run when the SDK's cost estimate (USD) reaches this."),
]
EVAL_OUT_DEFAULT = Path("runs")
EvalOutOption = Annotated[Path, typer.Option("--out", help="Where run folders are written.")]
ScanOutOption = Annotated[
    Path | None,
    typer.Option(
        "--out",
        help="Where run folders are written. Default: .auditor/runs in the scanned repo.",
        show_default=False,
    ),
]
OpenOption = Annotated[bool, typer.Option("--open", help="Open report.html when the run finishes.")]
NoLinksOption = Annotated[
    bool,
    typer.Option(
        "--no-links",
        help="Leave the VS Code links, which hold the folder's full path, out of report.html.",
    ),
]
JsonOption = Annotated[bool, typer.Option("--json", help="Print the result as JSON.")]
RunsOutOption = Annotated[
    Path | None,
    typer.Option(
        "--out",
        help="Where the run folders are. Default: .auditor/runs in the repo.",
        show_default=False,
    ),
]
FeedbackOption = Annotated[
    bool,
    typer.Option(
        "--checker-feedback/--no-checker-feedback",
        help="Tell the agent which findings the checker would drop, once, so it can fix them.",
    ),
]
DEFAULTS = ScanSettings()
"""Every scan default lives in ScanSettings (specs 013, 011), so the CLI can't drift from it."""
AllowKeyOption = Annotated[
    bool,
    typer.Option(
        "--allow-api-key", help="Run even though an API key is set, and let it be billed."
    ),
]

app = typer.Typer(
    help="Audit a code repository with an AI agent and report findings checked against the code.",
    no_args_is_help=True,
)


def _show_version(value: bool) -> None:
    if value:
        typer.echo(f"auditor {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            callback=_show_version,
            is_eager=True,
            help="Show the version and exit.",
        ),
    ] = False,
) -> None:
    """Audit a code repository with an AI agent and report findings checked against the code."""
    for stream in (sys.stdout, sys.stderr):
        tolerate_unencodable(stream)


@app.command()
def verify(
    repo: Annotated[Path, typer.Argument(help="The repository the findings are about.")],
    findings: Annotated[Path, typer.Argument(help="A JSON file holding a list of findings.")],
    as_json: Annotated[bool, typer.Option("--json", help="Print the full result as JSON.")] = False,
) -> None:
    """Check findings against the code: keep those whose quote is really there."""
    try:
        root = RepoRoot(repo)
    except ToolError as err:
        _fail(f"{err} ({repo})")
    try:
        raw: object = json.loads(findings.read_text(encoding="utf-8"))
    except OSError:
        _fail(f"Couldn't read {findings}.")
    except json.JSONDecodeError as err:
        _fail(f"{findings} isn't valid JSON: {err}")
    if not isinstance(raw, list):
        _fail(f"{findings} must hold a JSON list of findings.")

    result = check(root, cast(list[object], raw))
    if as_json:
        typer.echo(result.model_dump_json(indent=2))
    else:
        for line in _describe(result):
            typer.echo(line)


@app.command()
def scan(
    path: Annotated[
        Path, typer.Argument(help="The repository to audit. Default: the current folder.")
    ] = Path("."),
    model: ModelOption = DEFAULT_MODEL_ALIAS,
    effort: EffortOption = DEFAULTS.effort,
    max_turns: MaxTurnsOption = DEFAULTS.max_turns,
    max_budget: MaxBudgetOption = DEFAULTS.max_budget_usd,
    checker_feedback: FeedbackOption = DEFAULTS.checker_feedback,
    out: ScanOutOption = None,
    open_report: OpenOption = False,
    no_links: NoLinksOption = False,
    as_json: JsonOption = False,
    allow_api_key: AllowKeyOption = False,
) -> None:
    """Audit a repository with the agent, check its findings, and write a report."""
    try:
        root = RepoRoot(path)
    except ToolError as err:
        _fail(f"{err} ({path})")
    _refuse_api_key(allow_api_key)
    settings = _settings(model, effort, max_turns, max_budget, checker_feedback)
    if out is None:
        try:
            out = ensure_output_folder(root.path)
        except OSError as err:
            _fail(str(err))

    def show_tool(name: str, args: dict[str, Any]) -> None:
        detail = args.get("path") or args.get("text") or ""
        if name == "report_findings":
            findings: object = args.get("findings")
            detail = (
                f"{len(cast(list[object], findings))} findings"
                if isinstance(findings, list)
                else ""
            )
        typer.echo(safe_text(f"  {name} {detail}".rstrip()), err=True)

    started = datetime.now(UTC)
    typer.echo(start_line(root.path.name, settings), err=True)

    async def go() -> ScanRun:
        return await run_scan(root, settings, query=scan_query, on_tool=show_tool)

    run = anyio.run(go)
    folder = run_folder(out, root.path.name, started)
    write_run(folder, run.result, run.messages, root, links=not no_links)

    result = run.result
    if as_json:
        typer.echo(result.model_dump_json(indent=2))
    else:
        print_result(result, folder)
    if open_report:
        typer.launch(str(report_file(folder)))
    if result.status is ScanStatus.ERROR:
        if "model" in result.status_detail.lower():
            typer.echo("If your plan can't use that model, try --model haiku or sonnet.", err=True)
        raise typer.Exit(1)
    if result.status is not ScanStatus.COMPLETED:
        raise typer.Exit(2)


def print_result(result: ScanResult, folder: Path) -> None:
    """The end of a scan's output, shared by `scan` and `show` (spec 025) so they can't drift:
    the summary, one line per kept finding, the dropped count and the report's path."""
    for line in summary_lines(result):
        typer.echo(line)
    listed = finding_lines(result, terminal_width())
    if listed:
        typer.echo("")
        for line in listed:
            typer.echo(line)
    if result.check.dropped:
        typer.echo(f"{len(result.check.dropped)} dropped by the checker (see the report)")
    typer.echo(f"report: {report_file(folder).as_posix()}")


def report_file(folder: Path) -> Path:
    """`report.html`, or `report.md` for a run from before spec 022."""
    page = folder / "report.html"
    return page if page.is_file() or not (folder / "report.md").is_file() else folder / "report.md"


@app.command()
def runs(
    path: Annotated[
        Path, typer.Argument(help="The repository whose runs to list. Default: the current folder.")
    ] = Path("."),
    out: RunsOutOption = None,
    as_json: Annotated[bool, typer.Option("--json", help="Print the runs as JSON.")] = False,
) -> None:
    """List a repository's past scans, newest first (spec 025)."""
    try:
        folder = runs_folder(path, out)
    except OSError as err:
        _fail(str(err))
    found, skipped = list_runs(folder)
    if as_json:
        typer.echo(run_records(found))
        return
    if not found and not skipped:
        typer.echo(f"No runs in {folder.as_posix()}.")
        return
    if found:
        for line in run_lines(found):
            typer.echo(line)
        typer.echo("")
    count = f"{len(found)} run{'' if len(found) == 1 else 's'}"
    if skipped:
        folders = "folder" if skipped == 1 else "folders"
        count += f" ({skipped} {folders} skipped: no valid result.json)"
    typer.echo(count)


@app.command()
def show(
    run: Annotated[
        str,
        typer.Argument(help="A run id from `auditor runs`, `latest`, or a run folder's path."),
    ] = LATEST,
    path: Annotated[
        Path,
        typer.Option("--path", help="The repository whose runs to look in.", show_default=False),
    ] = Path("."),
    out: RunsOutOption = None,
    open_report: Annotated[
        bool, typer.Option("--open", help="Open report.html (or report.md).")
    ] = False,
    as_json: Annotated[bool, typer.Option("--json", help="Print the result as JSON.")] = False,
) -> None:
    """Print a past scan's summary and findings again; the latest by default (spec 025)."""
    try:
        folder = runs_folder(path, out)
        found = find_run(folder, run)
    except (OSError, RunError) as err:
        _fail(str(err))
    if as_json:
        typer.echo(result_json(found.result))
    else:
        print_result(found.result, found.folder)
    if open_report:
        typer.launch(str(report_file(found.folder)))


@app.command("eval")
def eval_(
    samples: Annotated[
        list[str] | None,
        typer.Argument(help="Sample names under samples/, e.g. loans. Default: all of them."),
    ] = None,
    live: Annotated[
        bool, typer.Option("--live", help="Run the agent (uses your Claude usage).")
    ] = False,
    runs: Annotated[int, typer.Option(min=1, help="Live runs per sample.")] = 3,
    record: Annotated[
        bool, typer.Option("--record", help="Save each live run as a recording.")
    ] = False,
    model: ModelOption = DEFAULT_MODEL_ALIAS,
    effort: EffortOption = DEFAULTS.effort,
    max_turns: MaxTurnsOption = DEFAULTS.max_turns,
    max_budget: MaxBudgetOption = DEFAULTS.max_budget_usd,
    checker_feedback: FeedbackOption = DEFAULTS.checker_feedback,
    out: EvalOutOption = EVAL_OUT_DEFAULT,
    as_json: JsonOption = False,
    allow_api_key: AllowKeyOption = False,
    samples_dir: Annotated[Path, typer.Option(help="Where the samples are.")] = SAMPLES_DIR,
    recordings_dir: Annotated[
        Path, typer.Option(help="Where recordings are read from and saved to.")
    ] = RECORDINGS_DIR,
) -> None:
    """Score the agent against the samples' answer keys, from recordings (free) or live."""
    if record and not live:
        raise typer.BadParameter("only works with --live", param_hint="--record")
    if live:
        _refuse_api_key(allow_api_key)
    settings = _settings(model, effort, max_turns, max_budget, checker_feedback)
    names = samples or available_samples(samples_dir)
    if not names:
        _fail(f"No samples with an answer key in {samples_dir.as_posix()}.")

    started = datetime.now(UTC)
    folder = run_folder(out, "eval", started)
    mode: Literal["live", "replay"] = "live" if live else "replay"
    typer.echo(f"Eval ({mode}) of {', '.join(names)} with {settings.model}...", err=True)

    def show_run(done: RunDone) -> None:
        result, score = done.run.result, done.run.score
        precision = "n/a" if score.precision is None else f"{score.precision:.2f}"
        typer.echo(
            f"  {done.sample} run {done.number}/{done.total} ... {result.status}, "
            f"recall {score.recall:.2f}, precision {precision}",
            err=True,
        )
        if live:
            write_run(
                folder / f"{done.sample}-{done.number}",
                result,
                done.scan.messages,
                RepoRoot(sample_paths(samples_dir / done.sample).repo),
            )

    async def go() -> EvalResult:
        return await run_eval(
            names,
            settings,
            mode=mode,
            runs=runs,
            record=record,
            samples_dir=samples_dir,
            recordings_dir=recordings_dir,
            query=scan_query,
            on_run=show_run,
        )

    try:
        result = anyio.run(go)
    except EvalError as err:
        _fail(str(err))
    write_eval(folder, result)

    if as_json:
        typer.echo(result.model_dump_json(indent=2))
    else:
        for line in eval_summary_lines(result):
            typer.echo(line)
        typer.echo(f"report: {(folder / 'eval.md').as_posix()}")
    failed = any(sample.problem for sample in result.samples) or any(
        run.result.status is ScanStatus.ERROR for sample in result.samples for run in sample.runs
    )
    if failed:
        raise typer.Exit(1)


def terminal_width() -> int | None:
    """The width to fit finding lines to, or None when stdout isn't a terminal (a file or
    a pipe), where cutting would only lose text (spec 022)."""
    return shutil.get_terminal_size().columns if sys.stdout.isatty() else None


def _settings(
    model: str, effort: Effort, max_turns: int, max_budget: float, checker_feedback: bool
) -> ScanSettings:
    return ScanSettings(
        model=resolve_model(model),
        effort=effort,
        max_turns=max_turns,
        max_budget_usd=max_budget,
        checker_feedback=checker_feedback,
    )


def _refuse_api_key(allowed: bool) -> None:
    keys = api_key_variables()
    if keys and not allowed:
        _fail(
            f"{', '.join(keys)} is set, so this run would be billed to it rather than use "
            "your Claude Code login. Unset it, or pass --allow-api-key to run anyway."
        )


def _describe(result: CheckResult) -> list[str]:
    lines = [
        safe_text(f"KEPT     {k.file}:{k.matched_line}  {k.finding.category}  {k.finding.title}")
        for k in result.kept
    ]
    lines += [safe_text(f"DROPPED  #{d.index}  {d.reason}  {d.detail}") for d in result.dropped]
    lines.append(f"{len(result.kept)} kept, {len(result.dropped)} dropped.")
    return lines


@app.command()
def compare(
    evals: Annotated[
        list[Path],
        typer.Argument(help="eval.json files, or the run folders that hold them."),
    ],
    out: Annotated[
        Path | None,
        typer.Option(help="Where to write the table. Default: runs/<stamp>-compare.md."),
    ] = None,
) -> None:
    """Compare eval results across models and settings in one table. Calls no model."""
    try:
        text = compare_markdown([load_eval(path) for path in evals])
    except CompareError as err:
        _fail(str(err))
    target = out or Path("runs") / f"{datetime.now(UTC):%Y%m%d-%H%M}-compare.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    typer.echo(text, nl=False)


@app.command()
def comment(
    result_json: Annotated[Path, typer.Argument(help="A scan's result.json.")],
    changed: Annotated[
        Path | None,
        typer.Option(
            help="The PR's changed files, one repo-relative path per line "
            "(as `gh pr diff --name-only` writes them)."
        ),
    ] = None,
    path_prefix: Annotated[
        str, typer.Option(help="The scanned folder, relative to the repository root.")
    ] = "",
    run_url: Annotated[
        str | None, typer.Option(help="A link to the workflow run (GitHub run URLs only).")
    ] = None,
    out: Annotated[
        Path | None, typer.Option(help="Write the comment here instead of printing it.")
    ] = None,
    json_out: Annotated[
        Path | None,
        typer.Option(help='Also write it as an API request body, {"body": ...} (spec 019).'),
    ] = None,
) -> None:
    """Turn a scan's result.json into a pull-request comment. Calls no model and no network."""
    result = _read_result(result_json)
    in_pr = None
    if changed is not None:
        try:
            lines = changed.read_text(encoding="utf-8").splitlines()
        except OSError as err:
            _fail(f"Can't read {changed}: {err.strerror}")
        in_pr = scanned_paths(lines, path_prefix)
    text = render_comment(result, changed=in_pr, run_url=run_url, folder=path_prefix)
    if out is None:
        typer.echo(text, nl=False)
    else:
        out.write_text(text, encoding="utf-8", newline="\n")
    if json_out is not None:
        # Sent with `gh api --input`, byte for byte: `-F body=@file` would apply gh's
        # placeholder and type magic to the text.
        json_out.write_text(json.dumps({"body": text}, ensure_ascii=False), encoding="utf-8")


def _read_result(result_json: Path) -> ScanResult:
    """A scan's saved result.json, validated, or a clean failure (`comment`, `sarif`)."""
    try:
        return ScanResult.model_validate_json(result_json.read_text(encoding="utf-8"))
    except OSError as err:
        _fail(f"Can't read {result_json}: {err.strerror}")
    except ValidationError:
        _fail(f"{result_json} isn't a scan result.")


@app.command("sarif")
def sarif_command(
    result_json: Annotated[Path, typer.Argument(help="A scan's result.json.")],
    out: Annotated[Path, typer.Option(help="Where to write the SARIF file.")],
    path_prefix: Annotated[
        str, typer.Option(help="The scanned folder, relative to the repository root.")
    ] = "",
    root: Annotated[
        Path | None,
        typer.Option(help="The scanned folder on disk, for the code around each finding."),
    ] = None,
) -> None:
    """Write a scan's findings as SARIF with paths from the repository root, for GitHub code
    scanning (spec 027). Calls no model and no network."""
    result = _read_result(result_json)
    repo: RepoRoot | None = None
    if root is not None:
        try:
            repo = RepoRoot(root)
        except ToolError as err:
            _fail(f"{err} ({root})")
    try:
        text = sarif_json(result, repo, path_prefix=path_prefix)
    except ValueError as err:
        _fail(str(err))
    out.write_text(text, encoding="utf-8", newline="\n")


@app.command("find-comment")
def find_comment(
    comments_json: Annotated[
        Path, typer.Argument(help="What `gh api --paginate .../issues/<n>/comments` printed.")
    ],
    author: Annotated[str, typer.Option(help="The login the Action comments as.")],
    path_prefix: Annotated[
        str,
        typer.Option(help="The scanned folder, relative to the repository root (spec 020)."),
    ] = "",
) -> None:
    """Print the id of Auditor's own comment on a pull request, or nothing (spec 019)."""
    try:
        comments = parse_comment_pages(comments_json.read_text(encoding="utf-8"))
    except OSError as err:
        typer.echo(f"Can't read {comments_json}: {err.strerror}", err=True)
        raise typer.Exit(2) from None
    except CommentListError as err:
        typer.echo(f"{comments_json} isn't the comment list from gh api: {err}", err=True)
        raise typer.Exit(2) from None
    found = find_own_comment(comments, author, folder=path_prefix)
    if found is not None:
        typer.echo(str(found))


@app.command("folder-key")
def folder_key_(
    path_prefix: Annotated[
        str, typer.Argument(help="The scanned folder, relative to the repository root.")
    ],
) -> None:
    """Print a short, safe name for a scanned folder, or `repo` for the whole repo (spec 020).
    The Action names its scratch folder and its artefact with it."""
    typer.echo(folder_key(path_prefix) or "repo")


def _fail(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(1)
