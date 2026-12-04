import json
import re
import unittest
from fractions import Fraction
from pathlib import Path

from practice_timeline import build_loop_melody, build_timeline, parse_event


class PracticeTimelineTests(unittest.TestCase):
    def test_timeline_preserves_event_identity_and_exact_durations(self) -> None:
        measures = (
            (
                parse_event({
                    "pitch": "C#5", "tab": "+4", "duration": "dotted-quarter",
                    "bendSemitones": 1,
                }),
                parse_event({"rest": True, "duration": "eighth"}),
                parse_event({
                    "pitch": "G5", "duration": "eighth",
                    "tuplet": {"actual": 3, "normal": 2, "boundary": "start"},
                }),
                parse_event({
                    "pitch": "A5", "duration": "eighth",
                    "tuplet": {"actual": 3, "normal": 2, "boundary": "continue"},
                }),
                parse_event({
                    "pitch": "B5", "duration": "eighth",
                    "tuplet": {"actual": 3, "normal": 2, "boundary": "stop"},
                }),
                parse_event({"pitch": "E5", "duration": "quarter", "tie": "start"}),
            ),
            (
                parse_event({"pitch": "E5", "duration": "quarter", "tie": "stop"}),
                parse_event({"rest": True, "duration": "dotted-half"}),
            ),
        )

        timeline = build_timeline(measures)

        self.assertEqual(
            [(item.measure_number, item.event_index, item.start_beats, item.duration_beats)
             for item in timeline],
            [
                (1, 0, Fraction(0), Fraction(3, 2)),
                (1, 1, Fraction(3, 2), Fraction(1, 2)),
                (1, 2, Fraction(2), Fraction(1, 3)),
                (1, 3, Fraction(7, 3), Fraction(1, 3)),
                (1, 4, Fraction(8, 3), Fraction(1, 3)),
                (1, 5, Fraction(3), Fraction(1)),
                (2, 0, Fraction(4), Fraction(1)),
                (2, 1, Fraction(5), Fraction(3)),
            ],
        )
        self.assertEqual(timeline[0].event.pitch, "C#5")
        self.assertEqual(timeline[0].event.bend, 1)
        self.assertIsNone(timeline[1].event.pitch)
        self.assertEqual(timeline[2].event.tuplet, (3, 2, "start"))
        self.assertEqual(timeline[5].event.tie, "start")
        self.assertEqual(timeline[6].event.tie, "stop")

        loop_notes = build_loop_melody(measures, 1, 2)
        self.assertEqual(
            [(note.measure_number, note.event_index, note.start_beats,
              note.duration_beats, note.pitch) for note in loop_notes],
            [
                (1, 0, Fraction(0), Fraction(3, 2), "C#5"),
                (1, 2, Fraction(2), Fraction(1, 3), "G5"),
                (1, 3, Fraction(7, 3), Fraction(1, 3), "A5"),
                (1, 4, Fraction(8, 3), Fraction(1, 3), "B5"),
                (1, 5, Fraction(3), Fraction(2), "E5"),
            ],
        )
        self.assertEqual(
            build_loop_melody(measures, 2, 2),
            ((2, 0, Fraction(0), Fraction(1), "E5"),),
        )
        self.assertEqual(
            build_loop_melody(measures, 1, 1)[-1],
            (1, 5, Fraction(3), Fraction(1), "E5"),
        )

    def test_imported_scores_have_playable_bars_and_consistent_c_harmonica_notes(self) -> None:
        score_directory = Path(__file__).resolve().parents[1] / "partituras" / "formateadas"
        files = (
            "la-marimorena.json",
            "fox-chase-base-ritmica-y-acordes.json",
            "jingle-bells.json",
            "25-de-diciembre-fum-fum-fum.json",
        )
        blows = ("C4", "E4", "G4", "C5", "E5", "G5", "C6", "E6", "G6", "C7")
        draws = ("D4", "G4", "B4", "D5", "F5", "A5", "B5", "D6", "F6", "A6")
        semitones = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

        def midi(pitch: str) -> int:
            match = re.fullmatch(r"([A-G])([#b]?)([0-9])", pitch)
            self.assertIsNotNone(match)
            assert match is not None
            note, accidental, octave = match.groups()
            return 12 * (int(octave) + 1) + semitones[note] + {"": 0, "#": 1, "b": -1}[accidental]

        for filename in files:
            with self.subTest(score=filename):
                score = json.loads((score_directory / filename).read_text(encoding="utf-8"))
                self.assertEqual(score["instrument"]["key"], "C")
                self.assertEqual(score["timeSignature"], "4/4")
                self.assertEqual(score["source"]["review"], "needs-review")
                for number, measure in enumerate(score["measures"], 1):
                    self.assertEqual(measure["number"], number)
                    events = [parse_event(raw) for raw in measure["events"]]
                    self.assertEqual(sum((event.beats for event in events), Fraction()), 4)
                    for event in events:
                        if event.pitch is None:
                            continue
                        self.assertIsNotNone(event.hole)
                        assert event.hole is not None
                        natural = (blows if event.blow else draws)[event.hole - 1]
                        self.assertEqual(
                            midi(event.pitch), midi(natural) - event.bend,
                            f"{filename}, compás {number}: {event.pitch} / {event.tab_value}",
                        )

    def test_fox_chase_matches_source_exercises_and_marks_omitted_chords(self) -> None:
        path = (Path(__file__).resolve().parents[1] / "partituras" / "formateadas"
                / "fox-chase-base-ritmica-y-acordes.json")
        measures = json.loads(path.read_text(encoding="utf-8"))["measures"]
        first = measures[0]["events"]
        self.assertEqual(
            [(event["pitch"], event["tab"], event["duration"]) for event in first],
            [("G4", "+3", "eighth"), ("G4", "2", "eighth"),
             ("E4", "+2", "eighth"), ("G4", "2", "eighth")] * 2,
        )
        self.assertEqual(
            [event.get("rest", False) for event in measures[1]["events"]],
            [False, True, False, True, False, True, False, True],
        )
        bend = measures[2]["events"][7]
        self.assertEqual(
            (bend["pitch"], bend["tab"], bend["bendSemitones"], bend["duration"]),
            ("A4", "3", 2, "16th"),
        )

    def test_jingle_bells_opening_g_uses_draw_two(self) -> None:
        path = (Path(__file__).resolve().parents[1] / "partituras" / "formateadas"
                / "jingle-bells.json")
        note = json.loads(path.read_text(encoding="utf-8"))["measures"][1]["events"][2]
        self.assertEqual((note["pitch"], note["tab"]), ("G4", "2"))


if __name__ == "__main__":
    unittest.main()
