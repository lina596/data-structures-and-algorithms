from __future__ import annotations

import argparse
import csv
import json
import random
import runpy
import statistics
import time
from collections import Counter
from datetime import datetime
from functools import lru_cache
from pathlib import Path

Record = tuple[float, str, str, str]
WINDOW = 10.0
REPEATS = 5


class HashTable:
    def __init__(self, capacity: int = 8) -> None:
        if capacity < 1:
            raise ValueError("capacity должна быть положительной")
        self.capacity = capacity
        self.size = 0
        self.buckets: list[list[tuple[object, object]]] = [[] for _ in range(capacity)]

    def _index(self, key: object) -> int:
        h = 0
        for char in repr(key):
            h = (h * 31 + ord(char)) % self.capacity
        return h

    def put(self, key: object, value: object) -> None:
        bucket = self.buckets[self._index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self.size += 1
        if 4 * self.size > 3 * self.capacity:
            old_buckets = self.buckets
            self.capacity *= 2
            self.buckets = [[] for _ in range(self.capacity)]
            for old_bucket in old_buckets:
                for stored_key, stored_value in old_bucket:
                    self.buckets[self._index(stored_key)].append((stored_key, stored_value))

    def get(self, key: object, default: object = None) -> object:
        for stored_key, value in self.buckets[self._index(key)]:
            if stored_key == key:
                return value
        return default

    def items(self) -> list[tuple[object, object]]:
        return [pair for bucket in self.buckets for pair in bucket]


def parse_log(path: str | Path) -> list[Record]:
    records: list[Record] = []
    origin = None
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for i, row in enumerate(csv.reader(stream, delimiter=";")):
            if i == 0 and row == ["timestamp", "process", "event_type", "details"]:
                continue
            raw, process, event_type, details = row
            try:
                timestamp = float(raw)
            except ValueError:
                parsed = datetime.fromisoformat(raw)
                if origin is None:
                    origin = parsed
                timestamp = (parsed - origin).total_seconds()
            if records and timestamp < records[-1][0]:
                raise ValueError("События журнала должны идти по времени")
            records.append((timestamp, process, event_type, details))
    return records


def event_frequencies(records: list[Record]) -> HashTable:
    counts = HashTable()
    for _, process, event_type, _ in records:
        key = (process, event_type)
        counts.put(key, counts.get(key, 0) + 1)
    return counts


def burst_windows(records: list[Record], event_type: str, window: float,
                  threshold: int) -> list[tuple[float, float, int]]:
    if window <= 0:
        raise ValueError("Ширина окна должна быть положительной")
    times = [t for t, _, event, _ in records if event == event_type]
    result = []
    left = right = 0
    for i, start in enumerate(times):
        if i and start != times[i - 1]:
            left = i
        end = start + window
        while right < len(times) and times[right] < end:
            right += 1
        count = right - left
        if count > threshold:
            result.append((start, end, count))
    return result


@lru_cache(maxsize=128)
def prefix_table(pattern: str) -> tuple[int, ...]:
    table = [0] * len(pattern)
    prefix = 0
    for i in range(1, len(pattern)):
        while prefix and pattern[i] != pattern[prefix]:
            prefix = table[prefix - 1]
        if pattern[i] == pattern[prefix]:
            prefix += 1
        table[i] = prefix
    return tuple(table)


def find_all(text: str, pattern: str) -> list[int]:
    if not pattern:
        return list(range(len(text) + 1))
    table = prefix_table(pattern)
    matches = []
    matched = 0
    for i, char in enumerate(text):
        while matched and char != pattern[matched]:
            matched = table[matched - 1]
        if char == pattern[matched]:
            matched += 1
        if matched == len(pattern):
            matches.append(i - matched + 1)
            matched = table[matched - 1]
    return matches


def find_signatures(records: list[Record], signatures: list[str]) -> list[tuple[int, str, int]]:
    return [(index, pattern, offset)
            for index, (_, _, _, details) in enumerate(records)
            for pattern in signatures for offset in find_all(details, pattern)]


def find_sequences(records, catalog):
    results = []
    for entry in catalog:
        steps = entry["steps"]
        pointers = find_signatures(records, [steps[0][1]])
        for i in sorted({line for line, _, _ in pointers}):
            if i + len(steps) > len(records):
                continue
            process = records[i][1]
            if all(records[i + j][1] == process
                   and records[i + j][2] == event
                   and find_all(records[i + j][3], pattern)
                   for j, (event, pattern) in enumerate(steps)):
                results.append((entry["name"], list(range(i, i + len(steps)))))
    return sorted(results, key=lambda match: match[1][0])


def collect_bursts(records, event_types, threshold):
    windows = []
    found = set()
    groups = []
    for event_type in event_types:
        indices = [i for i, record in enumerate(records) if record[2] == event_type]
        detected = burst_windows(records, event_type, WINDOW, threshold)
        windows.extend((event_type, start, end, count)
                       for start, end, count in dict.fromkeys(detected))
        intervals = []
        for start, end, _ in detected:
            if intervals and start <= intervals[-1][1]:
                intervals[-1][1] = end
            else:
                intervals.append([start, end])
        position = 0
        for start, end in intervals:
            while position < len(indices) and records[indices[position]][0] < start:
                position += 1
            group = []
            while position < len(indices) and records[indices[position]][0] < end:
                group.append(indices[position])
                position += 1
            found.update(group)
            groups.append((event_type, start, end, group[0], group[-1], len(group)))
    return windows, groups, found


def load_answer_positions(path: str | Path) -> set[int]:
    answer = json.loads(Path(path).read_text(encoding="utf-8"))
    positions = {i for entry in answer["bursts"]
                 for i in range(entry["start_index"], entry["end_index"] + 1)}
    positions.update(i for entry in answer["signatures"] for i in entry["indices"])
    return positions


def detector_metrics(found_lines: set[int], answer_lines: set[int]) -> tuple[float, float]:
    correct = len(found_lines & answer_lines)
    return (correct / len(found_lines) if found_lines else 0.0,
            correct / len(answer_lines) if answer_lines else 0.0)


def self_check() -> None:
    table = HashTable(1)
    assert table.get(("missing", "key")) is None
    rng = random.Random(0)
    reference = {}
    for value in range(500):
        key = (f"p{rng.randrange(10)}", f"e{rng.randrange(5)}")
        reference[key] = value
        table.put(key, value)
    assert sorted(table.items()) == sorted(reference.items())
    assert table.size == sum(map(len, table.buckets)) == len(reference)
    assert all(table._index(key) == i for i, bucket in enumerate(table.buckets)
               for key, _ in bucket)
    assert event_frequencies([]).items() == []
    for _ in range(200):
        records = [(float(t), rng.choice("pq"), rng.choice("ab"), "")
                   for t in sorted(rng.randrange(30) for _ in range(rng.randrange(50)))]
        assert sorted(event_frequencies(records).items()) == sorted(
            Counter((p, event) for _, p, event, _ in records).items())
        times = [t for t, _, event, _ in records if event == "a"]
        expected = [(t, t + WINDOW, count) for t in times
                    if (count := sum(t <= x < t + WINDOW for x in times)) > 3]
        assert burst_windows(records, "a", WINDOW, 3) == expected
        text = "".join(rng.choices("abc", k=40))
        pattern = "".join(rng.choices("abc", k=rng.randrange(8)))
        expected_positions = []
        offset = text.find(pattern)
        while offset != -1:
            expected_positions.append(offset)
            offset = text.find(pattern, offset + 1)
        assert find_all(text, pattern) == expected_positions
    assert find_all("ababa", "aba") == [0, 2]
    assert detector_metrics({1, 2, 3}, {2, 3, 4}) == (2 / 3, 2 / 3)
    assert detector_metrics(set(), {1}) == (0.0, 0.0)
    print("self_check: OK")


def bench(fn, *args) -> float:
    fn(*args)
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        fn(*args)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def run_benchmarks(records, event_types, threshold, catalog):
    rows = []
    for size in (1_000, 3_000, 10_000, 30_000, 100_000):
        if size > len(records):
            continue
        prefix = records[:size]
        rows.append((size, bench(event_frequencies, prefix),
                     bench(collect_bursts, prefix, event_types, threshold),
                     bench(find_sequences, prefix, catalog)))
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Анализ синтетического журнала ОС")
    parser.add_argument("--variant", type=int, required=True)
    parser.add_argument("--log", type=Path)
    parser.add_argument("--answers", type=Path)
    parser.add_argument("--event-type", action="append", dest="event_types")
    parser.add_argument("--threshold", type=int, default=12)
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    if args.threshold < 0:
        parser.error("--threshold должен быть неотрицательным")
    self_check()
    if args.log is None:
        return
    generator = Path(__file__).resolve().parents[2] / "scripts" / "generate_data.py"
    catalog = runpy.run_path(str(generator))["SIGNATURES"]
    event_types = args.event_types or ["login", "net_conn", "exec"]
    records = parse_log(args.log)
    counts = event_frequencies(records)
    windows, bursts, found = collect_bursts(records, event_types, args.threshold)
    sequences = find_sequences(records, catalog)
    found.update(i for _, lines in sequences for i in lines)
    result = {
        "variant": args.variant, "rows": len(records), "threshold": args.threshold,
        "event_types": event_types, "frequencies": sorted(counts.items()),
        "window_count": len(windows), "windows": windows, "bursts": bursts,
        "sequences": sequences, "found_count": len(found),
        "benchmarks": run_benchmarks(records, event_types, args.threshold, catalog),
    }
    if args.answers is not None:
        answers = load_answer_positions(args.answers)
        precision, recall = detector_metrics(found, answers)
        result.update(precision=precision, recall=recall, tp=len(found & answers),
                      false_positives=sorted(found - answers),
                      false_negatives=sorted(answers - found))
    print(json.dumps({key: value for key, value in result.items()
                      if key not in {"frequencies", "windows"}}, ensure_ascii=False, indent=2))
    if args.result is not None:
        args.result.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")


if __name__ == "__main__":
    main()
