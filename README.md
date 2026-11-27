# UtaOTO AI

**TOKARUSUKIP · Open Source · MIT**

UtaOTO AI is an open-source project for assisting with `oto.ini` configuration
for UTAU voicebanks. Development starts with standard Tokyo Japanese.

The project aims to analyze recordings, identify consonant and vowel boundaries,
and suggest `offset`, `consonant`, `cutoff`, `preutterance`, and `overlap` values
for each alias. Users will be able to review and edit those suggestions before
exporting an `oto.ini` for UTAU or OpenUtau.

## Current status

Version 0.4 adds reviewed training annotations, speaker-separated dataset
manifests, acoustic feature extraction, CPU training, WAV inference, and
event-level evaluation on the test split. The synthetic smoke test verifies
the pipeline. Accuracy on voicebank recordings remains to be measured.

## Installation and usage

Requires Python 3.12 or later. From the repository root:

```powershell
python -m pip install .
python -m utaoto "C:\Voicebanks\MyVoicebank\ka.wav" --window-ms 20 --threshold-dbfs -45
```

To save the report:

```powershell
python -m utaoto "C:\Voicebanks\MyVoicebank\ka.wav" > analysis.json
```

Window boundaries are reported in milliseconds. Peak and RMS amplitudes are
normalized to full scale. The default window is 20 ms and the default threshold
is −45 dBFS.

## Export mora timings

Pass the PCM WAV path, its kana transcription, and a new output filename.
Use `--refine` to let local RMS minima adjust internal mora boundaries.

```powershell
python -m utaoto.alignment "C:\Voicebanks\MyVoicebank\kana.wav" "かな" "kana_uniform.csv"
python -m utaoto.alignment "C:\Voicebanks\MyVoicebank\kana.wav" "かな" "kana_refined.csv" --refine
```

The CSV contains one row per mora, with its position, normalized kana,
pronunciation labels, estimated start and end times in milliseconds, and
alignment method. The export uses UTF-8 with a BOM, semicolon separators,
and decimal commas for Brazilian Excel settings. Existing output files
are protected. Use a new filename when repeating an export.

Both modes estimate the active region from short-window RMS. Uniform
alignment divides that region evenly across moras. Refined alignment
can move an internal boundary toward a nearby RMS minimum. Review the
estimated boundaries against the recording before using them as annotations.

## Development

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Roadmap

| Version | Milestone | Planned deliverable |
| --- | --- | --- |
| v0.1 | Foundation | Package structure, WAV loading, and basic acoustic analysis |
| v0.2 | Phoneme Engine | Japanese phoneme and mora interpretation |
| v0.3 | Alignment | Acoustic and phonetic alignment |
| v0.4 | Machine Learning | Model training and integration |
| v0.5 | OTO Intelligence | OTO parameter estimation for each alias |
| v0.6 | Format Support | Support for additional voicebank formats |
| v0.8 | Interface | Graphical interface and online execution |
| v1.0 | Stable Release | First stable public release |

See [Project architecture](docs/architecture.md) for the module layout, planned
processing pipeline, and technology choices.

License: [MIT](LICENSE).

*Making voicebank configuration smarter, one phoneme at a time.*
