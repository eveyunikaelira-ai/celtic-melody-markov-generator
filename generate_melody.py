"""Procedurally generate Celtic-style flute melodies with Markov chains and export to MIDI.

This script assembles short, folk-inspired motifs into a first-order Markov model
and stitches together new melodies with simple rhythmic cells. The result is a
playable MIDI file tailored for a wooden flute range (D4–A6).
"""
from __future__ import annotations

import argparse
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple

import mido

# Woodwind-friendly training phrases in D major / mixolydian colours.
TRAINING_PHRASES: List[List[str]] = [
    ["D5", "E5", "F#5", "A5", "G5", "F#5", "E5", "D5"],
    ["A4", "B4", "D5", "E5", "F#5", "E5", "D5", "B4"],
    ["G4", "A4", "B4", "D5", "B4", "A4", "G4", "A4"],
    ["D5", "F#5", "E5", "D5", "A4", "B4", "D5", "E5"],
    ["E5", "F#5", "G5", "A5", "G5", "F#5", "E5", "D5"],
    ["A4", "D5", "E5", "F#5", "E5", "D5", "B4", "A4"],
    ["B4", "D5", "E5", "F#5", "G5", "F#5", "E5", "D5"],
    ["D5", "E5", "G5", "A5", "G5", "E5", "D5", "A4"],
]

# Rhythmic building blocks expressed in beats (quarter-note = 1.0)
RHYTHM_CELLS: List[List[float]] = [
    [0.5, 0.5, 1.0, 1.0],  # two lilting pickups and two quarters
    [1.0, 1.0, 1.0, 1.0],  # straight reels
    [1.5, 0.5, 1.0, 1.0],  # dotted gesture
    [0.75, 0.75, 0.5, 1.0],
]

FLUTE_RANGE = (62, 93)  # D4 to A6, inclusive


# --- Utility functions ----------------------------------------------------

def note_name_to_midi(note: str) -> int:
    """Convert a note name like ``F#5`` to a MIDI number."""
    if len(note) < 2:
        raise ValueError(f"Invalid note: {note}")

    name = note[:-1]
    octave = int(note[-1])
    semitones = {
        "C": 0,
        "C#": 1,
        "Db": 1,
        "D": 2,
        "D#": 3,
        "Eb": 3,
        "E": 4,
        "F": 5,
        "F#": 6,
        "Gb": 6,
        "G": 7,
        "G#": 8,
        "Ab": 8,
        "A": 9,
        "A#": 10,
        "Bb": 10,
        "B": 11,
    }
    if name not in semitones:
        raise ValueError(f"Unsupported note name: {note}")

    return 12 * (octave + 1) + semitones[name]


def midi_to_note_name(number: int) -> str:
    names = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    octave, tone = divmod(number, 12)
    return f"{names[tone]}{octave - 1}"


def clamp_to_flute_range(number: int) -> int:
    low, high = FLUTE_RANGE
    return max(low, min(high, number))


# --- Markov model ---------------------------------------------------------

@dataclass
class MarkovChain:
    transitions: Dict[str, Dict[str, float]]

    @classmethod
    def from_sequences(cls, sequences: Iterable[Sequence[str]], smoothing: float = 1e-3) -> "MarkovChain":
        counts: Dict[str, Counter] = defaultdict(Counter)
        for seq in sequences:
            for current, nxt in zip(seq, seq[1:]):
                counts[current][nxt] += 1

        transitions: Dict[str, Dict[str, float]] = {}
        for state, counter in counts.items():
            total = sum(counter.values()) + smoothing * len(counter)
            transitions[state] = {
                nxt: (count + smoothing) / total for nxt, count in counter.items()
            }
        return cls(transitions)

    def sample_next(self, state: str, rng: random.Random) -> str:
        if state not in self.transitions:
            # Fallback to a random state if we hit an unseen note
            state = rng.choice(list(self.transitions.keys()))
        choices, weights = zip(*self.transitions[state].items())
        return rng.choices(list(choices), weights=weights, k=1)[0]


# --- Melody generation ----------------------------------------------------

@dataclass
class CelticMelodyGenerator:
    chain: MarkovChain
    rng: random.Random

    @classmethod
    def trained_default(cls, seed: int | None = None) -> "CelticMelodyGenerator":
        rng = random.Random(seed)
        chain = MarkovChain.from_sequences(TRAINING_PHRASES)
        return cls(chain=chain, rng=rng)

    def generate_notes(self, count: int) -> List[str]:
        start_note = self.rng.choice(TRAINING_PHRASES)[0]
        notes = [start_note]
        while len(notes) < count:
            notes.append(self.chain.sample_next(notes[-1], self.rng))
        return notes

    def generate_rhythm(self, bars: int, beats_per_bar: int = 4) -> List[float]:
        total_beats = bars * beats_per_bar
        durations: List[float] = []
        while round(sum(durations), 3) < total_beats:
            cell = self.rng.choice(RHYTHM_CELLS)
            for value in cell:
                current_total = round(sum(durations), 3)
                if current_total >= total_beats:
                    break
                if current_total + value > total_beats:
                    value = total_beats - current_total
                durations.append(value)
        return durations

    def build_melody(self, bars: int, beats_per_bar: int = 4) -> List[Tuple[int, float]]:
        durations = self.generate_rhythm(bars, beats_per_bar)
        notes = self.generate_notes(len(durations))
        midi_notes = [clamp_to_flute_range(note_name_to_midi(n)) for n in notes]
        return list(zip(midi_notes, durations))


# --- MIDI rendering -------------------------------------------------------

def melody_to_midi(
    melody: Sequence[Tuple[int, float]],
    output_path: Path,
    tempo_bpm: int = 112,
    ticks_per_beat: int = 480,
) -> None:
    mid = mido.MidiFile(type=1, ticks_per_beat=ticks_per_beat)
    track = mido.MidiTrack()
    mid.tracks.append(track)

    track.append(mido.MetaMessage("track_name", name="Celtic Flute", time=0))
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(tempo_bpm), time=0))

    for note, duration in melody:
        ticks = int(math.ceil(duration * ticks_per_beat))
        track.append(mido.Message("note_on", note=note, velocity=74, time=0))
        track.append(mido.Message("note_off", note=note, velocity=64, time=ticks))

    mid.save(output_path)


# --- CLI -----------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional random seed for reproducible melodies.",
    )
    parser.add_argument(
        "--bars",
        type=int,
        default=8,
        help="Number of 4/4 measures to generate.",
    )
    parser.add_argument(
        "--tempo",
        type=int,
        default=112,
        help="Tempo in BPM for the resulting MIDI file.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("celtic_melody.mid"),
        help="Destination path for the MIDI file.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    generator = CelticMelodyGenerator.trained_default(seed=args.seed)
    melody = generator.build_melody(bars=args.bars)
    melody_to_midi(melody, args.output, tempo_bpm=args.tempo)

    print(f"Saved melody with {len(melody)} notes to {args.output.resolve()}")
    print(f"First few notes: {[midi_to_note_name(n) for n, _ in melody[:8]]}")


if __name__ == "__main__":
    main()
