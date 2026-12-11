#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ЛР 8. Хеш-таблица с отдельными цепочками и перехешированием.

Запуск: python3 lab08-hash-table-starter.py --variant 6
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import random
import statistics
import string
import time

P = 31


def poly_hash(key: str, mod: int) -> int:
    if mod <= 0:
        raise ValueError("Модуль должен быть положительным")
    value = 0
    for char in key:
        value = (value * P + ord(char)) % mod
    return value


def bad_hash(key: str, mod: int) -> int:
    return (ord(key[0]) if key else 0) % mod


class HashTable:
    INITIAL_CAPACITY = 8

    def __init__(self, capacity: int = INITIAL_CAPACITY, hash_fn=poly_hash,
                 max_load_factor: float = 0.75) -> None:
        if not isinstance(capacity, int) or capacity < 1:
            raise ValueError("Число бакетов должно быть положительным целым")
        if not max_load_factor > 0:
            raise ValueError("Порог загрузки должен быть положительным")
        self._buckets: list[list[tuple[str, object]]] = [[] for _ in range(capacity)]
        self._size = 0
        self._hash_fn = hash_fn
        self._max_load_factor = max_load_factor

    def _bucket_index(self, key: str) -> int:
        if not isinstance(key, str):
            raise TypeError("Ключ должен быть строкой")
        return self._hash_fn(key, len(self._buckets))

    @property
    def load_factor(self) -> float:
        return self._size / len(self._buckets)

    def put(self, key: str, value: object) -> None:
        """Вставить или обновить ключ. При превышении порога удвоить ёмкость.
        При хорошей хеш-функции и ограниченных длине ключа и загрузке
        ожидаемая амортизированная сложность O(1); одна вставка с rehash — O(n)."""
        bucket = self._buckets[self._bucket_index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                bucket[i] = (key, value)
                return
        bucket.append((key, value))
        self._size += 1
        while self.load_factor > self._max_load_factor:
            self._rehash()

    def get(self, key: str, default: object = None) -> object:
        bucket = self._buckets[self._bucket_index(key)]
        for stored_key, value in bucket:
            if stored_key == key:
                return value
        return default

    def delete(self, key: str) -> None:
        bucket = self._buckets[self._bucket_index(key)]
        for i, (stored_key, _) in enumerate(bucket):
            if stored_key == key:
                del bucket[i]
                self._size -= 1
                return
        raise KeyError(key)

    def __len__(self) -> int:
        return self._size

    def _rehash(self) -> None:
        old_buckets = self._buckets
        self._buckets = [[] for _ in range(2 * len(old_buckets))]
        for bucket in old_buckets:
            for key, value in bucket:
                self._buckets[self._bucket_index(key)].append((key, value))

    def chain_lengths(self) -> list[int]:
        return [len(bucket) for bucket in self._buckets]


def check_invariants(table: HashTable) -> None:
    seen = set()
    for i, bucket in enumerate(table._buckets):
        for key, _ in bucket:
            assert table._hash_fn(key, len(table._buckets)) == i
            assert key not in seen
            seen.add(key)
    assert sum(table.chain_lengths()) == len(table) == len(seen)


def random_keys(rng: random.Random, n: int, length: int = 8) -> list[str]:
    if n < 0 or length < 0 or n > len(string.ascii_lowercase) ** length:
        raise ValueError("Невозможно сгенерировать столько различных ключей")
    seen = set()
    keys = []
    while len(keys) < n:
        key = "".join(rng.choice(string.ascii_lowercase) for _ in range(length))
        if key not in seen:
            seen.add(key)
            keys.append(key)
    return keys


def self_check() -> None:
    rng = random.Random(36)
    assert poly_hash("", 17) == 0
    assert poly_hash("abc", 1009) == sum(
        ord(char) * P ** (2 - i) for i, char in enumerate("abc")
    ) % 1009
    for key in ("", "a", "абра", "🙂", "a" * 100):
        assert 0 <= poly_hash(key, 17) < 17
    for hash_fn in (poly_hash, bad_hash, lambda key, mod: 0):
        table = HashTable(capacity=1, hash_fn=hash_fn)
        default = object()
        assert len(table) == 0 and table.get("missing", default) is default
        for key in ("", "a", "ab", "abc", "абв", "🙂"):
            table.put(key, None)
            assert table.get(key, default) is None
            table.put(key, 12)
            assert table.get(key) == 12
        assert len(table) == 6
        for key in ("ab", "", "🙂", "abc", "a", "абв"):
            table.delete(key)
            check_invariants(table)
        assert len(table) == 0
        try:
            table.delete("missing")
        except KeyError:
            pass
        else:
            raise AssertionError("Ожидался KeyError")
        keys = random_keys(rng, 80) + ["", "русский", "🙂"]
        table = HashTable(capacity=2, hash_fn=hash_fn)
        expected = {}
        for _ in range(2000):
            key = rng.choice(keys)
            operation = rng.randrange(3)
            if operation == 0:
                value = rng.choice([None, 0, False, rng.randrange(1000), "value"])
                table.put(key, value)
                expected[key] = value
            elif operation == 1:
                assert table.get(key, default) == expected.get(key, default)
            else:
                if key in expected:
                    table.delete(key)
                    del expected[key]
                else:
                    try:
                        table.delete(key)
                    except KeyError:
                        pass
                    else:
                        raise AssertionError("Ожидался KeyError")
            check_invariants(table)
            assert table.load_factor <= 0.75
            assert len(table) == len(expected)
            assert {k: v for bucket in table._buckets for k, v in bucket} == expected
    table = HashTable()
    for i in range(6):
        table.put(str(i), i)
    assert len(table._buckets) == 8 and table.load_factor == 0.75
    table.put("0", 99)
    assert len(table._buckets) == 8 and len(table) == 6
    table.put("6", 6)
    assert len(table._buckets) == 16
    assert table.get("0") == 99
    for i in range(7, 1000):
        table.put(str(i), i)
    check_invariants(table)
    assert all(table.get(str(i)) == (99 if i == 0 else i) for i in range(1000))
    fixed = HashTable(capacity=2, max_load_factor=float("inf"))
    for i in range(100):
        fixed.put(str(i), i)
    assert len(fixed._buckets) == 2 and fixed.load_factor == 50
    check_invariants(fixed)
    for kwargs in ({"capacity": 0}, {"capacity": -1},
                   {"max_load_factor": 0}, {"max_load_factor": float("nan")}):
        try:
            HashTable(**kwargs)
        except ValueError:
            pass
        else:
            raise AssertionError("Ожидался ValueError")
    print("self_check: OK; 6000 случайных команд с инвариантами после каждой, "
          "сверка с dict, Unicode, коллизии, обновление, delete и rehash")


def chain_length_experiment(seed: int, n_keys: int = 2000, capacity: int = 512) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rng = random.Random(seed)
    keys = random_keys(rng, n_keys)
    rows = []
    summaries = []
    distributions = []
    for name, hash_fn in (("poly_hash", poly_hash), ("bad_hash", bad_hash)):
        table = HashTable(capacity, hash_fn, float("inf"))
        for key in keys:
            table.put(key, 0)
        check_invariants(table)
        lengths = table.chain_lengths()
        distributions.append((name, lengths))
        summary = {"hash": name, "n": n_keys, "capacity": capacity,
                   "alpha": table.load_factor, "maximum": max(lengths),
                   "empty": lengths.count(0), "mean": statistics.mean(lengths)}
        summaries.append(summary)
        rows.extend({"hash": name, "bucket": i, "length": length}
                    for i, length in enumerate(lengths))
        print(f"{name}: max={max(lengths)} пустых={lengths.count(0)}/{capacity} "
              f"alpha={table.load_factor:.6f}", flush=True)
    output = Path(__file__).resolve().parent / "lab08-results"
    output.mkdir(exist_ok=True)
    with (output / "chains.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / "chain_summary.json").write_text(json.dumps(
        {"seed": seed, "key_sha256": hashlib.sha256("\n".join(keys).encode()).hexdigest(),
         "summaries": summaries}, ensure_ascii=False, indent=2), encoding="utf-8")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharex=True, sharey=True)
    maximum = max(max(lengths) for _, lengths in distributions)
    for ax, (name, lengths) in zip(axes, distributions):
        frequencies = {length: lengths.count(length) for length in set(lengths)}
        ax.bar(list(frequencies), list(frequencies.values()), width=0.85)
        ax.set_title(name)
        ax.set_xlabel("Длина цепочки")
        ax.set_ylabel("Количество бакетов")
        ax.set_xlim(-1, maximum + 2)
        ax.grid(axis="y", alpha=0.25)
        ax.text(0.98, 0.96, f"max = {max(lengths)}\nпустых = {lengths.count(0)}",
                transform=ax.transAxes, ha="right", va="top")
    fig.tight_layout()
    fig.savefig(output / "chains.png", dpi=180)
    plt.close(fig)


ALPHAS = [0.1, 0.25, 0.5, 0.75, 1.0, 2.0]
CAPACITY = 4096
N_PROBES = 1000
N_INSERTS = 64
REPEATS = 5


def bench(fn) -> float:
    fn()
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        fn()
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def _bench_prepared(factory, operation) -> float:
    operation(factory())
    times = []
    for _ in range(REPEATS):
        table = factory()
        start = time.perf_counter()
        operation(table)
        times.append(time.perf_counter() - start)
    return statistics.median(times)


def run_benchmarks(seed: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rng = random.Random(seed)
    output = Path(__file__).resolve().parent / "lab08-results"
    output.mkdir(exist_ok=True)
    rows = []
    manifests = []
    for alpha in ALPHAS:
        n = int(CAPACITY * alpha)
        all_keys = random_keys(rng, n + N_PROBES + N_INSERTS)
        keys = all_keys[:n]
        missing = all_keys[n:n + N_PROBES]
        new_keys = all_keys[n + N_PROBES:]
        found = [rng.choice(keys) for _ in range(N_PROBES)]
        manifests.append({"target_alpha": alpha, "n": n,
                          "keys_sha256": hashlib.sha256("\n".join(all_keys).encode()).hexdigest()})
        for name, hash_fn in (("poly_hash", poly_hash), ("bad_hash", bad_hash), ("dict", None)):
            def factory():
                if hash_fn is None:
                    return {key: 0 for key in keys}
                table = HashTable(CAPACITY, hash_fn, float("inf"))
                for key in keys:
                    table.put(key, 0)
                return table

            table = factory()
            if name != "dict":
                check_invariants(table)

            def get_found():
                for key in found:
                    table.get(key)

            def get_missing():
                for key in missing:
                    table.get(key)

            def update():
                if hash_fn is None:
                    for key in found:
                        table[key] = 1
                else:
                    for key in found:
                        table.put(key, 1)

            def insert_new(target):
                if hash_fn is None:
                    for key in new_keys:
                        target[key] = 2
                else:
                    for key in new_keys:
                        target.put(key, 2)

            for operation, fn in (("get_found", get_found), ("get_missing", get_missing),
                                  ("put_update", update), ("put_new", insert_new)):
                operations = N_INSERTS if operation == "put_new" else N_PROBES
                elapsed = (_bench_prepared(factory, fn) if operation == "put_new" else bench(fn))
                rows.append({"target_alpha": alpha, "start_alpha": n / CAPACITY,
                             "end_alpha": (n + N_INSERTS if operation == "put_new" else n) / CAPACITY,
                             "n": n, "capacity": CAPACITY, "implementation": name,
                             "operation": operation, "operations": operations,
                             "seconds": elapsed, "microseconds_per_op": elapsed / operations * 1e6})
                print(f"alpha={n / CAPACITY:.6f} {name} {operation}: "
                      f"{elapsed / operations * 1e6:.4f} мкс/операция", flush=True)
            assert len(table) == n
    with (output / "results.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (output / "datasets.json").write_text(json.dumps(
        {"seed": seed, "variant": seed - 30, "repeats": REPEATS,
         "capacity": CAPACITY, "get_batch": N_PROBES, "new_put_batch": N_INSERTS,
         "rehash_in_benchmark": False, "cases": manifests},
        ensure_ascii=False, indent=2), encoding="utf-8")
    titles = {"get_found": "get: ключ есть", "get_missing": "get: ключа нет",
              "put_update": "put: обновление", "put_new": "put: новый ключ"}
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))
    for ax, (operation, title) in zip(axes.flat, titles.items()):
        for index, name in enumerate(("poly_hash", "bad_hash", "dict")):
            points = [r for r in rows if r["operation"] == operation and r["implementation"] == name]
            ax.plot([r["start_alpha"] for r in points],
                    [r["microseconds_per_op"] for r in points],
                    marker="o", color=f"C{index}", label=name)
        ax.set_title(title)
        ax.set_xlabel("Коэффициент загрузки alpha в начале серии")
        ax.set_ylabel("Медиана, мкс/операция")
        ax.set_yscale("log")
        ax.grid(True, which="both", alpha=0.25)
        ax.legend()
    fig.tight_layout()
    fig.savefig(output / "operations.png", dpi=180)
    plt.close(fig)
    table = HashTable()
    trace = []
    for i, key in enumerate(random_keys(random.Random(seed), 2000), 1):
        before = len(table._buckets)
        table.put(key, i)
        trace.append({"n": i, "capacity": len(table._buckets),
                      "alpha": table.load_factor,
                      "rehash": len(table._buckets) != before})
    with (output / "rehash.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(trace[0]))
        writer.writeheader()
        writer.writerows(trace)
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot([r["n"] for r in trace], [r["alpha"] for r in trace], label="alpha после put")
    ax.axhline(0.75, color="C1", linestyle="--", label="Порог 0.75")
    ax.set_xlabel("Число ключей")
    ax.set_ylabel("Коэффициент загрузки")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output / "rehash.png", dpi=180)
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
    output = Path(__file__).resolve().parent / "lab08-results"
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
    chain_length_experiment(seed)
    run_benchmarks(seed)


if __name__ == "__main__":
    main()
