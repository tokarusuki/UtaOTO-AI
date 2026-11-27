# Training Annotations

Each annotation CSV describes one PCM WAV recording. Keep the WAV path and its
kana transcription with the annotation when preparing the dataset.

## Review workflow

1. Export mora timings with `python -m utaoto.alignment`.
2. Open the CSV in an editor that preserves UTF-8 and semicolon separators.
3. Listen to the WAV and correct `start_ms` and `end_ms` for each mora.
4. After reviewing each row, set `method` to `manual_review`.
5. Validate the reviewed CSV before using it to build training examples.

## CSV format

```csv
mora_index;kana;phones;start_ms;end_ms;method
1;か;k a;20,000;105,500;manual_review
2;な;n a;105,500;190,000;manual_review
```

This example represents `かな` in a recording at least 190 ms long.
The validator accepts a decimal comma or a decimal point. Mora indices start
at 1. Kana and pronunciation labels must match the supplied transcription.
Each interval must have positive duration, fit within the WAV, and follow the
previous interval without overlap. Gaps between moras are allowed.

The validation checks structure and timing bounds. Human review determines
whether the timestamps match the recorded pronunciation.
