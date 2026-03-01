"""Click CLI for KnowledgeDrawer: fetch / summarize / visualize / publish / run."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Prompt
from rich.table import Table

from knowledgedrawer.models import RawContent, KnowledgeSummary, TechConcept

console = Console()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_raw(path: str) -> RawContent:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return RawContent(**data)


def _load_summary(path: str) -> KnowledgeSummary:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return KnowledgeSummary(**data)


def _save_json(obj, path: str) -> None:
    Path(path).write_text(
        obj.model_dump_json(indent=2), encoding="utf-8"
    )
    console.print(f"[green]✓[/green] Saved → {path}")


def _interactive_concept_selection(concepts: list[TechConcept]) -> list[TechConcept]:
    """Present concept list to the user and return their selection."""
    table = Table(title="技术概念列表", show_header=True, header_style="bold cyan")
    table.add_column("序号", style="cyan", width=6)
    table.add_column("概念", style="white")
    table.add_column("一句话说明", style="dim")

    for c in concepts:
        table.add_row(str(c.id), c.name, c.one_line)

    console.print(table)
    console.print(
        "\n[yellow]请输入需要详细解释的概念序号（空格分隔，如 1 3 5），或直接回车跳过：[/yellow]"
    )

    raw = Prompt.ask("序号", default="")
    if not raw.strip():
        return []

    id_set: set[int] = set()
    for token in raw.replace(",", " ").split():
        try:
            id_set.add(int(token))
        except ValueError:
            pass

    selected = [c for c in concepts if c.id in id_set]
    if selected:
        console.print(
            f"[green]已选择 {len(selected)} 个概念：[/green]"
            + ", ".join(c.name for c in selected)
        )
    return selected


# ---------------------------------------------------------------------------
# CLI root
# ---------------------------------------------------------------------------


@click.group()
def cli() -> None:
    """KnowledgeDrawer — Knowledge materialization tool."""


# ---------------------------------------------------------------------------
# fetch
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--url", default=None, help="Web URL to fetch")
@click.option("--pdf", default=None, help="Path to PDF file", type=click.Path())
@click.option("--docx", default=None, help="Path to DOCX file", type=click.Path())
@click.option("--txt", default=None, help="Path to TXT file", type=click.Path())
@click.option("--output", "-o", required=True, help="Output JSON path")
def fetch(url, pdf, docx, txt, output) -> None:
    """Fetch content from a URL or file and save as RawContent JSON."""
    from knowledgedrawer.fetcher import get_fetcher

    source = url or pdf or docx or txt
    if not source:
        console.print("[red]Error:[/red] Provide one of --url / --pdf / --docx / --txt")
        sys.exit(1)

    fetcher = get_fetcher(source)

    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task(f"Fetching {source[:60]}…", total=None)
        raw = fetcher.fetch(source)
        p.remove_task(task)

    console.print(
        Panel(
            f"[cyan]Title:[/cyan] {raw.title}\n"
            f"[cyan]Type:[/cyan]  {raw.source_type}\n"
            f"[cyan]Length:[/cyan] {len(raw.text):,} chars",
            title="Fetch complete",
            border_style="green",
        )
    )
    _save_json(raw, output)


# ---------------------------------------------------------------------------
# summarize
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--input", "-i", "input_path", required=True, help="RawContent JSON path")
@click.option("--topic", default=None, help="Topic name (overrides document title)")
@click.option(
    "--concepts",
    default="interactive",
    show_default=True,
    help=(
        "Concept selection mode: 'all' | 'none' | 'interactive' | '1,3,5' (comma-separated IDs)"
    ),
)
@click.option("--output", "-o", required=True, help="Output KnowledgeSummary JSON path")
def summarize(input_path, topic, concepts, output) -> None:
    """Summarize a RawContent JSON into a KnowledgeSummary via Claude API."""
    from knowledgedrawer.summarizer import Summarizer

    raw = _load_raw(input_path)
    effective_topic = topic or raw.title
    summarizer = Summarizer()

    # Phase 1 — concept scanning
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task("Phase 1 — scanning concepts…", total=None)
        concept_list = summarizer.extract_concepts(raw)
        p.remove_task(task)

    console.print(f"[green]✓[/green] Found {len(concept_list)} concepts.")

    # Resolve selected concepts
    if concepts == "interactive":
        selected = _interactive_concept_selection(concept_list)
    elif concepts == "all":
        selected = concept_list
    elif concepts == "none":
        selected = []
    else:
        # parse comma/space separated indices
        id_set: set[int] = set()
        for token in concepts.replace(",", " ").split():
            try:
                id_set.add(int(token))
            except ValueError:
                pass
        selected = [c for c in concept_list if c.id in id_set]

    # Phase 2 — full summary
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task("Phase 2 — generating summary…", total=None)
        summary = summarizer.generate_summary(raw, effective_topic, selected)
        p.remove_task(task)

    console.print(
        Panel(
            f"[cyan]Topic:[/cyan]       {summary.topic}\n"
            f"[cyan]Principles:[/cyan]  {len(summary.core_principles)}\n"
            f"[cyan]Applications:[/cyan]{len(summary.industry_applications)}\n"
            f"[cyan]Concepts:[/cyan]    {len(summary.concept_explanations)}",
            title="Summary complete",
            border_style="green",
        )
    )
    _save_json(summary, output)


# ---------------------------------------------------------------------------
# visualize
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--input", "-i", "input_path", required=True, help="KnowledgeSummary JSON path")
@click.option("--output", "-o", required=True, help="Output directory for HTML files", type=click.Path())
def visualize(input_path, output) -> None:
    """Generate dark-themed HTML pages from a KnowledgeSummary JSON."""
    from knowledgedrawer.visualizer import Visualizer

    summary = _load_summary(input_path)
    output_dir = Path(output)
    output_dir.mkdir(parents=True, exist_ok=True)
    viz = Visualizer()

    pages = ["index", "principles", "comparison", "applications", "tips", "references"]
    if summary.concept_explanations:
        pages.append("concepts")

    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task(f"Generating {len(pages)} HTML pages…", total=None)
        dest = viz.generate(summary, output_dir)
        p.remove_task(task)

    console.print(
        Panel(
            f"[cyan]Pages:[/cyan]  {len(list(dest.glob('*.html')))}\n"
            f"[cyan]Output:[/cyan] {dest}",
            title="Visualization complete",
            border_style="green",
        )
    )


# ---------------------------------------------------------------------------
# publish
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--input", "-i", "input_path", required=True, help="HTML output directory", type=click.Path())
@click.option("--vault", required=True, help="Obsidian vault path", type=click.Path())
@click.option("--overwrite", is_flag=True, default=False, help="Overwrite existing content")
def publish(input_path, vault, overwrite) -> None:
    """Copy HTML output to an Obsidian vault and create a linking .md note."""
    from knowledgedrawer.publisher import Publisher

    pub = Publisher(vault)

    # input_path might be the parent dir or the topic dir itself
    html_dir = Path(input_path)
    if not (html_dir / "index.html").exists():
        # try first subdirectory
        subdirs = [d for d in html_dir.iterdir() if d.is_dir()]
        if len(subdirs) == 1:
            html_dir = subdirs[0]
        else:
            console.print(
                "[red]Error:[/red] Cannot find index.html. "
                "Pass the topic folder directly (e.g. ./html_output/transformer)."
            )
            sys.exit(1)

    note = pub.publish(html_dir, overwrite=overwrite)
    console.print(
        Panel(
            f"[cyan]Vault:[/cyan]  {vault}\n"
            f"[cyan]Note:[/cyan]   {note}",
            title="Published to Obsidian",
            border_style="green",
        )
    )


# ---------------------------------------------------------------------------
# run — full pipeline
# ---------------------------------------------------------------------------


@cli.command()
@click.option("--url", default=None, help="Web URL to process")
@click.option("--pdf", default=None, help="PDF file path", type=click.Path())
@click.option("--docx", default=None, help="DOCX file path", type=click.Path())
@click.option("--txt", default=None, help="TXT file path", type=click.Path())
@click.option("--topic", default=None, help="Topic name")
@click.option(
    "--concepts",
    default="interactive",
    show_default=True,
    help="Concept mode: all | none | interactive | '1,3,5'",
)
@click.option("--vault", default=None, help="Obsidian vault path (skip publish if omitted)")
@click.option("--work-dir", default="/tmp/knowledgedrawer", show_default=True, help="Scratch directory")
@click.option("--overwrite", is_flag=True, default=False)
def run(url, pdf, docx, txt, topic, concepts, vault, work_dir, overwrite) -> None:
    """Run the full pipeline: fetch → summarize → visualize → [publish]."""
    from knowledgedrawer.fetcher import get_fetcher
    from knowledgedrawer.summarizer import Summarizer
    from knowledgedrawer.visualizer import Visualizer

    source = url or pdf or docx or txt
    if not source:
        console.print("[red]Error:[/red] Provide one of --url / --pdf / --docx / --txt")
        sys.exit(1)

    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    raw_path = work / "raw.json"
    summary_path = work / "summary.json"
    html_dir = work / "html"

    console.rule("[bold cyan]KnowledgeDrawer Pipeline[/bold cyan]")

    # Step 1: Fetch
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task("[1/4] Fetching content…", total=None)
        fetcher = get_fetcher(source)
        raw = fetcher.fetch(source)
        _save_json(raw, str(raw_path))
        p.remove_task(task)
    console.print(f"[green]✓ Fetched[/green] {raw.title!r} ({len(raw.text):,} chars)")

    effective_topic = topic or raw.title
    summarizer = Summarizer()

    # Step 2a: Extract concepts
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task("[2/4] Scanning concepts…", total=None)
        concept_list = summarizer.extract_concepts(raw)
        p.remove_task(task)
    console.print(f"[green]✓ Found[/green] {len(concept_list)} concepts")

    # Interactive selection (if needed)
    if concepts == "interactive":
        selected = _interactive_concept_selection(concept_list)
    elif concepts == "all":
        selected = concept_list
    elif concepts == "none":
        selected = []
    else:
        id_set: set[int] = set()
        for token in concepts.replace(",", " ").split():
            try:
                id_set.add(int(token))
            except ValueError:
                pass
        selected = [c for c in concept_list if c.id in id_set]

    # Step 2b: Generate summary
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task("[2/4] Generating summary…", total=None)
        summary = summarizer.generate_summary(raw, effective_topic, selected)
        _save_json(summary, str(summary_path))
        p.remove_task(task)
    console.print(f"[green]✓ Summary[/green] {len(summary.core_principles)} principles, {len(summary.concept_explanations)} concepts")

    # Step 3: Visualize
    html_dir.mkdir(parents=True, exist_ok=True)
    viz = Visualizer()
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
        task = p.add_task("[3/4] Generating HTML pages…", total=None)
        dest = viz.generate(summary, html_dir)
        p.remove_task(task)
    console.print(f"[green]✓ HTML[/green] → {dest}")

    # Step 4: Publish (optional)
    if vault:
        from knowledgedrawer.publisher import Publisher
        with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console) as p:
            task = p.add_task("[4/4] Publishing to Obsidian…", total=None)
            pub = Publisher(vault)
            note = pub.publish(dest, overwrite=overwrite)
            p.remove_task(task)
        console.print(f"[green]✓ Published[/green] → {note}")
    else:
        console.print("[dim]Step 4 skipped (no --vault provided)[/dim]")

    console.rule("[bold green]Done![/bold green]")
    console.print(f"\n[bold]Open in browser:[/bold] open {dest / 'index.html'}")


if __name__ == "__main__":
    cli()
