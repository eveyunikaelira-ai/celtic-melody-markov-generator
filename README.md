# celtic-melody-markov-generator

This project procedurally generates Celtic-style flute melodies using Markov chains and exports them to MIDI for quick auditioning in a DAW.

## Requirements

Install dependencies with:

```bash
pip install -r requirements.txt
```

## Usage

Run the generator from the repository root:

```bash
python generate_melody.py --bars 8 --tempo 112 --output tune.mid --seed 1234
```

* `--bars` controls the number of 4/4 measures to generate (defaults to 8).
* `--tempo` sets the BPM for the exported MIDI file.
* `--output` is the path to save the MIDI data.
* `--seed` makes the melody deterministic for repeatable results.

The script trains a simple first-order Markov chain from folk-inspired motifs, stitches together a rhythm built from lilting cells, clamps the melody into a wooden flute range (D4–A6), and writes the result to a single-track MIDI file.
