#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ЛР 7. Поиск всех вхождений подстроки, включая перекрывающиеся.

Запуск: python3 lab07-substring-search-starter.py --variant 6
Пустой шаблон: ([], 0). Счётчик включает сравнения символов при подготовке.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
from pathlib import Path
import random
import statistics
import time


def naive_search(text: str, pattern: str) -> tuple[list[int], int]:
    """Наивный поиск всех вхождений: худшее время O(nm)."""
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return [], 0
    occurrences = []
    comparisons = 0
    for start in range(n - m + 1):
        for j in range(m):
            comparisons += 1
            if text[start + j] != pattern[j]:
                break
        else:
            occurrences.append(start)
    return occurrences, comparisons


def _prefix_with_count(pattern: str) -> tuple[list[int], int]:
    pi = [0] * len(pattern)
    comparisons = 0
    for i in range(1, len(pattern)):
        j = pi[i - 1]
        while True:
            comparisons += 1
            if pattern[i] == pattern[j]:
                j += 1
                break
            if j == 0:
                break
            j = pi[j - 1]
        pi[i] = j
    return pi, comparisons


def prefix_function(pattern: str) -> list[int]:
    """Длины собственных префиксов, совпадающих с суффиксами. Время O(m)."""
    return _prefix_with_count(pattern)[0]


def kmp_search(text: str, pattern: str) -> tuple[list[int], int]:
    """Поиск Кнута–Морриса–Пратта с перекрытиями. Время O(n + m)."""
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return [], 0
    pi, comparisons = _prefix_with_count(pattern)
    occurrences = []
    j = 0
    for i, char in enumerate(text):
        while True:
            comparisons += 1
            if char == pattern[j]:
                j += 1
                break
            if j == 0:
                break
            j = pi[j - 1]
        if j == m:
            occurrences.append(i - m + 1)
            j = pi[j - 1]
    return occurrences, comparisons


def rabin_karp_search(text: str, pattern: str,
                      base: int = 256, mod: int = 1_000_000_007) -> tuple[list[int], int]:
    """Скользящий хеш с проверкой совпадений. Ожидаемо O(n + m + sm),
    где s — число вхождений; худшее время O(nm) при коллизиях или повторах."""
    if base < 1 or mod < 1:
        raise ValueError("base и mod должны быть положительными")
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return [], 0
    highest = pow(base, m - 1, mod)
    pattern_hash = window_hash = 0
    for i in range(m):
        pattern_hash = (pattern_hash * base + ord(pattern[i])) % mod
        window_hash = (window_hash * base + ord(text[i])) % mod
    occurrences = []
    comparisons = 0
    for start in range(n - m + 1):
        if pattern_hash == window_hash:
            for j in range(m):
                comparisons += 1
                if text[start + j] != pattern[j]:
                    break
            else:
                occurrences.append(start)
        if start < n - m:
            window_hash = (
                (window_hash - ord(text[start]) * highest) * base
                + ord(text[start + m])
            ) % mod
    return occurrences, comparisons


def bad_char_table(pattern: str) -> dict[str, int]:
    """Индекс последнего вхождения каждого символа. Время O(m)."""
    return {char: i for i, char in enumerate(pattern)}


def _good_suffix_table(pattern: str) -> tuple[list[int], int]:
    m = len(pattern)
    shifts = [0] * (m + 1)
    borders = [0] * (m + 1)
    comparisons = 0
    i, j = m, m + 1
    borders[i] = j
    while i > 0:
        while j <= m:
            comparisons += 1
            if pattern[i - 1] == pattern[j - 1]:
                break
            if shifts[j] == 0:
                shifts[j] = j - i
            j = borders[j]
        i -= 1
        j -= 1
        borders[i] = j
    j = borders[0]
    for i in range(m + 1):
        if shifts[i] == 0:
            shifts[i] = j
        if i == j:
            j = borders[j]
    return shifts, comparisons


def boyer_moore_search(text: str, pattern: str) -> tuple[list[int], int]:
    """Поиск справа налево со сдвигами плохого символа и хорошего суффикса.
    Обычно пропускает позиции; без правила Галиля худшее время O(nm)."""
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return [], 0
    last = bad_char_table(pattern)
    good_suffix, comparisons = _good_suffix_table(pattern)
    occurrences = []
    start = 0
    while start <= n - m:
        j = m - 1
        while j >= 0:
            comparisons += 1
            if pattern[j] != text[start + j]:
                break
            j -= 1
        if j < 0:
            occurrences.append(start)
            start += good_suffix[0]
        else:
            bad_shift = j - last.get(text[start + j], -1)
            start += max(1, bad_shift, good_suffix[j + 1])
    return occurrences, comparisons


def reference_occurrences(text: str, pattern: str) -> list[int]:
    if not pattern:
        return []
    result = []
    pos = text.find(pattern)
    while pos != -1:
        result.append(pos)
        pos = text.find(pattern, pos + 1)
    return result


ALGORITHMS = [
    ("naive", naive_search),
    ("kmp", kmp_search),
    ("rabin_karp", rabin_karp_search),
    ("boyer_moore", boyer_moore_search),
]
TEXT_SIZE = 100_000
TEXT_SIZES = [1_000, 3_000, 10_000, 30_000, 100_000]
PATTERN_LENGTHS = [4, 8, 16, 32, 64]
REPEATS = 5
LEXICON = [
    "data", "search", "pattern", "index", "hash", "log", "event", "system",
    "error", "server", "signal", "buffer", "stream", "packet", "record",
]


def self_check() -> None:
    assert prefix_function("abcabcd") == [0, 0, 0, 1, 2, 3, 0]
    assert prefix_function("aabaaab") == [0, 1, 0, 1, 2, 2, 3]
    cases = [
        ("", ""), ("", "a"), ("abc", ""), ("abc", "abcd"),
        ("abc", "abc"), ("aaaa", "aa"), ("abababa", "ababa"),
        ("абракадабра", "абра"), ("🙂а🙂а🙂", "🙂а🙂"),
        ("aaaaab", "aaab"), ("abcdef", "z"), ("abc", "c"),
    ]
    texts = ["".join(p) for size in range(7)
             for p in itertools.product("ab", repeat=size)]
    patterns = ["".join(p) for size in range(5)
                for p in itertools.product("ab", repeat=size)]
    cases.extend((text, pattern) for text in texts for pattern in patterns)
    rng = random.Random(36)
    for _ in range(500):
        alphabet = rng.choice(["ab", "abcd", "абв🙂 "])
        text = "".join(rng.choice(alphabet) for _ in range(rng.randrange(100)))
        pattern = "".join(rng.choice(alphabet) for _ in range(rng.randrange(15)))
        cases.append((text, pattern))
    for text, pattern in cases:
        expected = reference_occurrences(text, pattern)
        for name, search in ALGORITHMS:
            occurrences, comparisons = search(text, pattern)
            assert occurrences == expected, (name, text, pattern, occurrences, expected)
            assert comparisons >= 0
            assert occurrences == sorted(set(occurrences))
            assert all(text[i:i + len(pattern)] == pattern for i in occurrences)
        for mod in (1, 2, 7):
            assert rabin_karp_search(text, pattern, mod=mod)[0] == expected
    assert rabin_karp_search("a", "b", mod=1) == ([], 1)
    assert naive_search("abc", "b")[1] == 3
    assert kmp_search("abc", "b")[1] == 3
    assert boyer_moore_search("abc", "b")[1] == 3
    assert rabin_karp_search("abc", "b")[1] == 1
    assert naive_search("aaaa", "aa")[1] == 6
    assert kmp_search("aaaa", "aa")[1] == 5
    assert boyer_moore_search("aaaa", "aa")[1] == 7
    for pattern in patterns:
        expected = []
        for i in range(len(pattern)):
            expected.append(max(
                [0] + [k for k in range(1, i + 1)
                       if pattern[:k] == pattern[i - k + 1:i + 1]]
            ))
        assert prefix_function(pattern) == expected
    print(f"self_check: OK; {len(cases)} пар текста и шаблона, "
          "4 алгоритма, 3 режима коллизий, счётчики и префикс-функция")


def make_small_alphabet_text(rng: random.Random, length: int) -> str:
    return "".join(rng.choice("ab") for _ in range(length))


def make_natural_text(rng: random.Random, length: int) -> str:
    words = []
    total = 0
    while total < length:
        word = rng.choice(LEXICON)
        words.append(word)
        total += len(word) + 1
    return " ".join(words)[:length]


def plant_pattern(rng: random.Random, text: str, pattern: str, count: int) -> str:
    if not pattern or count < 0 or count * len(pattern) > len(text):
        raise ValueError("Нельзя разместить неперекрывающиеся копии шаблона")
    chars = list(text)
    m = len(pattern)
    for block in rng.sample(range(len(chars) // m), count):
        pos = block * m
        chars[pos:pos + m] = pattern
    return "".join(chars)


def bench(search, text: str, pattern: str) -> float:
    search(text, pattern)
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        search(text, pattern)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def run_benchmarks(seed: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    output = Path(__file__).resolve().parent / "lab07-results"
    output.mkdir(exist_ok=True)
    rng = random.Random(seed)
    texts = {
        "small_ab": make_small_alphabet_text(rng, TEXT_SIZE),
        "natural_like": make_natural_text(rng, TEXT_SIZE),
    }
    rows = []
    manifests = []
    cases = [("pattern_length", TEXT_SIZE, m) for m in PATTERN_LENGTHS]
    cases += [("text_length", n, 16) for n in TEXT_SIZES]
    for text_name, original in texts.items():
        for experiment, n, m in cases:
            text = original[:n]
            start = rng.randrange(n - m + 1)
            pattern = text[start:start + m]
            sample = plant_pattern(rng, text, pattern, 5)
            expected = reference_occurrences(sample, pattern)
            assert len(expected) >= 5
            manifests.append({
                "experiment": experiment, "text": text_name, "n": n, "m": m,
                "pattern": pattern,
                "text_sha256": hashlib.sha256(sample.encode()).hexdigest(),
                "occurrences": len(expected),
            })
            for name, search in ALGORITHMS:
                occurrences, comparisons = search(sample, pattern)
                assert occurrences == expected
                seconds = bench(search, sample, pattern)
                row = {"experiment": experiment, "text": text_name, "n": n,
                       "m": m, "algorithm": name, "occurrences": len(occurrences),
                       "comparisons": comparisons, "seconds": seconds}
                rows.append(row)
                print(f"{experiment} {text_name} n={n} m={m} {name}: "
                      f"вхождений={len(occurrences)} сравнений={comparisons} "
                      f"t={seconds:.6f} с", flush=True)
    with (output / "results.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / "datasets.json").write_text(json.dumps(
        {"seed": seed, "variant": seed - 30, "repeats": REPEATS,
         "comparison_count": "character comparisons including preprocessing",
         "cases": manifests}, ensure_ascii=False, indent=2), encoding="utf-8")
    for experiment in ("pattern_length", "text_length"):
        fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))
        for row_idx, text_name in enumerate(texts):
            for column, metric in enumerate(("comparisons", "seconds")):
                ax = axes[row_idx, column]
                for index, (name, _) in enumerate(ALGORITHMS):
                    points = [r for r in rows if r["experiment"] == experiment
                              and r["text"] == text_name and r["algorithm"] == name]
                    x_key = "m" if experiment == "pattern_length" else "n"
                    ax.loglog([r[x_key] for r in points], [r[metric] for r in points],
                              marker="o", color=f"C{index}", label=name)
                ax.set_title("Малый алфавит ab" if text_name == "small_ab"
                             else "Естественно-подобный текст")
                ax.set_xlabel("Длина шаблона m" if experiment == "pattern_length"
                              else "Длина текста n")
                ax.set_ylabel("Сравнения символов" if metric == "comparisons"
                              else "Медиана времени, с")
                ax.grid(True, which="both", alpha=0.25)
                ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(output / f"{experiment}.png", dpi=180)
        plt.close(fig)


def _write_environment(seed: int) -> None:
    import platform
    import subprocess
    import sys

    cpu = platform.machine()
    memory = "unknown"
    power = "unknown"
    if platform.system() == "Darwin":
        hardware = subprocess.run(
            ["system_profiler", "SPHardwareDataType", "-json"],
            capture_output=True, text=True, check=False,
        )
        if hardware.returncode == 0:
            data = json.loads(hardware.stdout).get("SPHardwareDataType", [])
            if data:
                cpu = data[0].get("chip_type", cpu)
                memory = data[0].get("physical_memory", memory)
        battery = subprocess.run(
            ["pmset", "-g", "batt"], capture_output=True, text=True, check=False,
        )
        if battery.returncode == 0:
            power = battery.stdout.strip()
    metadata = {
        "variant": seed - 30, "seed": seed, "python": sys.version,
        "platform": platform.platform(), "cpu": cpu, "memory": memory,
        "power": power, "repeats": REPEATS, "warmup": 1,
        "timer": "time.perf_counter", "source": "local execution during preparation",
    }
    output = Path(__file__).resolve().parent / "lab07-results"
    output.mkdir(exist_ok=True)
    (output / "environment.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", type=int, required=True)
    args = parser.parse_args()
    seed = 30 + args.variant
    random.seed(seed)
    self_check()
    _write_environment(seed)
    run_benchmarks(seed)


if __name__ == "__main__":
    main()
