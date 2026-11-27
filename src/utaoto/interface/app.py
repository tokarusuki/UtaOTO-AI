"""Run the UtaOTO AI interface for previewing CV and VCV OTO settings."""

import csv
import wave
from dataclasses import asdict
from pathlib import Path
from ..formats.validate_oto import read_wav_duration, validate_oto_timing

import gradio as gr

from ..alignment.alias_target import locate_alias_target
from ..alignment.annotations import load_reviewed_annotations
from ..estimator.vcv import estimate_vcv
import math
import tempfile
from decimal import Decimal

from ..formats.oto import format_oto_line

def preview_oto(
    wav_path: str | None,
    annotation_path: str | None,
    transcription: str,
    alias: str,
    mora_index: int | None,
    vowel_start_ms: float | None,
) -> dict[str, object]:
    """Validate the reviewed inputs and return one OTO preview."""
    if wav_path is None or annotation_path is None:
        raise gr.Error("Upload a WAV recording and its reviewed annotation CSV.")
    if not transcription.strip() or not alias.strip():
        raise gr.Error("Enter the full kana transcription and the target alias.")
    if mora_index is None or mora_index < 1:
        raise gr.Error("Enter a mora index starting at 1.")
    if vowel_start_ms is None:
        raise gr.Error("Enter the target vowel onset in milliseconds.")

    try:
        timings = load_reviewed_annotations(
            annotation_path, wav_path, transcription.strip()
        )
        target = locate_alias_target(timings, alias.strip(), mora_index)
        parameters = estimate_vcv(target, vowel_start_ms)
        duration_ms = read_wav_duration(Path(wav_path))
    except (OSError, EOFError, ValueError, csv.Error, wave.Error) as error:
        raise gr.Error(str(error) or "Could not read the WAV or CSV.") from error

    return {
        "wav": Path(wav_path).name,
        "alias": target.alias.alias,
        **asdict(parameters),
        "duration_ms": duration_ms
    }


_OTO_FIELDS = ("offset", "consonant", "cutoff", "preutterance", "overlap")

def populate_preview(*inputs):
    """Populate the editable timings and keep the WAV duration for export."""
    preview = preview_oto(*inputs)
    entry = {
        "wav": preview["wav"],
        "alias": preview["alias"],
        "duration_ms": preview["duration_ms"],
    }
    return entry, entry, *(preview[field] for field in _OTO_FIELDS), None


def build_oto_line(entry, values) -> str:
    """Validate edited timings and format one OTO entry."""
    if entry is None:
        raise gr.Error("Preview an OTO entry first.")
    if any(value is None or not math.isfinite(value) for value in values):
        raise gr.Error("Enter a finite number in all five timing fields.")

    errors = validate_oto_timing(entry["duration_ms"], *values)
    if errors:
        raise gr.Error(" ".join(errors))

    settings = {
        field: Decimal(str(value))
        for field, value in zip(_OTO_FIELDS, values, strict=True)
    }
    try:
        return format_oto_line({**entry, **settings})
    except ValueError as error:
        raise gr.Error(f"Could not format the OTO entry: {error}") from error


def write_oto_download(lines, encoding) -> str:
    """Write OTO lines to a downloadable file."""
    try:
        content = ("\r\n".join(lines) + "\r\n").encode(encoding)
        path = Path(tempfile.mkdtemp(prefix="utaoto-")) / "oto.ini"
        path.write_bytes(content)
    except UnicodeEncodeError as error:
        raise gr.Error(
            "This filename or alias cannot be encoded in CP932. "
            "Choose UTF-8 if your voicebank uses it."
        ) from error
    except OSError as error:
        raise gr.Error(f"Could not save oto.ini: {error}") from error

    return str(path)


def export_oto(entry, encoding, *values) -> str:
    """Download the current entry."""
    return write_oto_download([build_oto_line(entry, values)], encoding)


def save_batch_entry(entry, batch, *values):
    """Add or update an entry in the current session."""
    line = build_oto_line(entry, values)
    key = (entry["wav"], entry["alias"])
    updated = {**batch, key: ([*key, *values], line)}
    rows = [row for row, _ in updated.values()]
    return updated, rows, None


def export_batch(batch, encoding) -> str:
    """Download all queued entries as one OTO file."""
    if not batch:
        raise gr.Error("Add at least one entry to the batch.")
    return write_oto_download([line for _, line in batch.values()], encoding)


def build_app() -> gr.Blocks:
    """Build the CV and VCV preview and export screen."""
    with gr.Blocks(title="UtaOTO AI") as app:
        gr.Markdown("# UtaOTO AI")
        entry = gr.State()
        batch = gr.State({})

        with gr.Row():
            wav = gr.File(label="PCM WAV", file_types=[".wav"], type="filepath")
            annotations = gr.File(
                label="Reviewed annotation CSV",
                file_types=[".csv"],
                type="filepath",
            )

        with gr.Row():
            transcription = gr.Textbox(
                label="Full kana transcription", placeholder="かか"
            )
            alias = gr.Textbox(label="OTO alias", placeholder="a か")

        with gr.Row():
            mora_index = gr.Number(label="Mora index", value=1, precision=0)
            vowel_start = gr.Number(label="Vowel onset from WAV start (ms)")

        preview = gr.Button("Preview OTO", variant="primary")
        entry_display = gr.JSON(label="Entry to export")

        with gr.Row():
            fields = [gr.Number(label=f"{field} (ms)") for field in _OTO_FIELDS]

        encoding = gr.Dropdown(
            choices=["cp932", "utf-8"], value="cp932", label="OTO encoding"
        )
        prepare = gr.Button("Prepare oto.ini")
        download = gr.File(label="Download oto.ini", interactive=False)

        gr.Markdown("## OTO batch")
        batch_table = gr.Dataframe(
            headers=["WAV", "Alias", *_OTO_FIELDS],
            datatype=["str", "str", *["number"] * len(_OTO_FIELDS)],
            value=[],
            interactive=False,
            label="Entries to export",
        )

        with gr.Row():
            add_entry = gr.Button("Add or update entry")
            clear_batch = gr.Button("Clear batch")
            prepare_batch = gr.Button("Prepare batch oto.ini", variant="primary")

        batch_download = gr.File(label="Download batch oto.ini", interactive=False)

        preview.click(
            fn=populate_preview,
            inputs=[wav, annotations, transcription, alias, mora_index, vowel_start],
            outputs=[entry, entry_display, *fields, download],
        )
        prepare.click(
            fn=export_oto,
            inputs=[entry, encoding, *fields],
            outputs=download,
        )
        add_entry.click(
            fn=save_batch_entry,
            inputs=[entry, batch, *fields],
            outputs=[batch, batch_table, batch_download],
        )
        clear_batch.click(
            fn=lambda: ({}, [], None),
            outputs=[batch, batch_table, batch_download],
        )
        prepare_batch.click(
            fn=export_batch,
            inputs=[batch, encoding],
            outputs=batch_download,
        )

    return app


if __name__ == "__main__":
    build_app().launch()