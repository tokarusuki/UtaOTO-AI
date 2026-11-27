# UtaOTO AI

**TOKARUSUKIP · Open Source · MIT**

UtaOTO AI is an open-source project for assisting with `oto.ini` configuration
for UTAU voicebanks. Development starts with standard Tokyo Japanese.

The project aims to analyze recordings, identify consonant and vowel boundaries,
and suggest `offset`, `consonant`, `cutoff`, `preutterance`, and `overlap` values
for each alias. Users will be able to review and edit those suggestions before
exporting an `oto.ini` for UTAU or OpenUtau.

## Current status

Version 0.1 provides a local command-line tool for basic acoustic analysis.
It reads mono and multichannel integer PCM WAV files at 8, 16, 24, or 32 bits.
The JSON report includes recording duration, peak amplitude, RMS amplitude,
and windows at or below a configurable energy threshold.

Japanese phoneme parsing, acoustic alignment, OTO estimation, and the web
interface are planned for later releases.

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
