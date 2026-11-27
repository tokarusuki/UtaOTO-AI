# UtaOTO AI Architecture

## Project layout

| Path | Responsibility |
| --- | --- |
| `src/utaoto/audio/` | Load WAV recordings and measure peak and RMS amplitude. Waveform and spectrogram tooling is planned. |
| `src/utaoto/phonemes/` | Interpret Japanese moras, vowels, consonants, and phoneme combinations. |
| `src/utaoto/alignment/` | Align recordings with transcriptions and locate phoneme boundaries. |
| `src/utaoto/estimator/` | Estimate `offset`, `consonant`, `cutoff`, `preutterance`, and `overlap` for each alias. |
| `src/utaoto/formats/` | Read, validate, and export voicebank formats, starting with `oto.ini`. |
| `src/utaoto/inference/` | Run trained models in local and hosted environments. |
| `src/utaoto/interface/` | Connect the graphical interface to analysis, manual review, and export. |
| `models/japanese/` | Organize models and resources specific to Japanese. |
| `models/checkpoints/` | Store local model weights and training state. |
| `datasets/annotations/` | Store phoneme labels, aliases, and annotated time boundaries. |
| `datasets/metadata/` | Record dataset provenance, permissions, and train, validation, and test splits. |
| `docs/` | Describe the architecture, algorithms, design decisions, and contributor workflows. |
| `examples/` | Provide example inputs, usage demonstrations, and sample outputs. |
| `tests/` | Verify audio handling, analysis results, and future format compatibility. |

`src/utaoto/__init__.py` declares the package version. `src/utaoto/__main__.py`
provides the local command-line entry point. `pyproject.toml` defines the
build, package metadata, and development tools.

## Planned processing pipeline

1. Load the WAV recording, recording list (reclist), and target alias.
2. Extract waveform, spectrogram, amplitude, and low-energy regions.
3. Interpret the expected sequence of Japanese moras and phonemes.
4. Align that sequence with the recording and locate phoneme boundaries.
5. Estimate the OTO parameters for the target alias.
6. Present the estimates for manual review and export `oto.ini` for UTAU
   and OpenUtau.

## Acoustic analysis in v0.1

The current implementation accepts one PCM WAV recording per command. It
divides the recording into consecutive windows and includes a shorter final
window when the recording ends between window boundaries. It computes peak
amplitude and RMS across all channel samples without mixing channels together.

The energy threshold is expressed in dBFS. A window with RMS at or below the
threshold is marked `below_threshold`. This is a basic amplitude measurement.
Quiet consonants and background noise will require additional analysis when
estimating phoneme boundaries.

## Runtime and technologies

The v0.1 analyzer runs locally using the Python standard library. NumPy and
SciPy are planned for numerical and signal processing. SoundFile and Librosa
are candidates for expanded audio I/O and feature extraction. PyTorch is
planned for training and inference using authorized, annotated recordings.

The planned Gradio interface will support local use and possible hosting on
Hugging Face Spaces. Ruff and Pytest are configured as optional development
tools. The current test suite also runs with Python's built-in `unittest`.

The Japanese phoneme engine will live in its own module so additional
languages can reuse audio loading, alignment, and export.
