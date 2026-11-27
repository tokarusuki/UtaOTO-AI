# Dataset Manifest

`datasets/metadata/manifest.csv` indexes WAV recordings and their manually
reviewed mora annotations. Save it as UTF-8 with semicolon separators.

| Column | Meaning |
| --- | --- |
| `wav_path` | Path to a PCM WAV recording, relative to the manifest directory. |
| `annotation_path` | Path to the reviewed annotation CSV, relative to the manifest directory. |
| `kana` | Kana transcription of the recording. |
| `speaker_id` | Stable identifier for the person who recorded the sample. |
| `split` | Dataset partition: `train`, `validation`, or `test`. |

Keep all recordings from the same speaker in one partition. Use identifiers
such as `spk001` consistently across recording sessions. Each WAV path should
appear once. Store recordings you have permission to use for training and
follow the terms of that permission when sharing dataset files.

See [Training Annotations](training-annotations.md) for the review workflow
and annotation CSV format.

## Validation

Run from the repository root after adding your recordings:

```powershell
python -m utaoto.alignment.manifest datasets/metadata/manifest.csv
```

The command checks the linked WAV and annotation files, verifies the reviewed
mora intervals, and prints recording and speaker counts for each partition.
A partition may be empty while the dataset is being assembled.
