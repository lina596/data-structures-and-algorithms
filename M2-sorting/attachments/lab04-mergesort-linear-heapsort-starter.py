"""ЛР 4. MergeSort, CountingSort, RadixSort LSD и HeapSort.

Запуск: python3 lab04-mergesort-linear-heapsort-starter.py --variant N
"""
from __future__ import annotations

import argparse
import random
import statistics
import time






def merge(left: list, right: list, key) -> list:
    result = []
    i = j = 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            result.append(left[i])
            i += 1
        else:
            result.append(right[j])
            j += 1
    result.extend(left[i:])
    result.extend(right[j:])
    return result


def merge_sort(a: list, key=lambda x: x) -> list:
    if len(a) < 2:
        return a.copy()
    middle = len(a) // 2
    left = merge_sort(a[:middle], key)
    right = merge_sort(a[middle:], key)
    return merge(left, right, key)


def counting_sort(a: list[int], key_max: int) -> list[int]:
    if key_max < 0:
        raise ValueError("key_max должен быть неотрицательным")
    if not a:
        return []
    counts = [0] * (key_max + 1)
    for value in a:
        if not 0 <= value <= key_max:
            raise ValueError("Ключ вне диапазона [0, key_max]")
        counts[value] += 1
    for i in range(1, len(counts)):
        counts[i] += counts[i - 1]
    result = [0] * len(a)
    for value in reversed(a):
        counts[value] -= 1
        result[counts[value]] = value
    return result


def radix_sort_lsd(a: list[int]) -> list[int]:
    if not a:
        return []
    if min(a) < 0:
        raise ValueError("RadixSort ожидает неотрицательные целые числа")
    a = a.copy()
    maximum = max(a)
    exp = 1
    while maximum // exp > 0:
        counts = [0] * 10
        for value in a:
            counts[(value // exp) % 10] += 1
        for i in range(1, 10):
            counts[i] += counts[i - 1]
        result = [0] * len(a)
        for value in reversed(a):
            digit = (value // exp) % 10
            counts[digit] -= 1
            result[counts[digit]] = value
        a = result
        exp *= 10
    return a


def sift_down(a: list[int], i: int, n: int) -> None:
    while 2 * i + 1 < n:
        child = 2 * i + 1
        if child + 1 < n and a[child + 1] > a[child]:
            child += 1
        if a[i] >= a[child]:
            break
        a[i], a[child] = a[child], a[i]
        i = child


def heap_sort(a: list[int]) -> None:
    n = len(a)
    for i in range(n // 2 - 1, -1, -1):
        sift_down(a, i, n)
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        sift_down(a, 0, end)


def quick_sort(a: list[int]) -> list[int]:
    rng = random
    a = a.copy()
    stack = [(0, len(a))]
    while stack:
        lo, hi = stack.pop()
        if hi - lo < 2:
            continue
        pivot = a[rng.randrange(lo, hi)]
        left = current = lo
        right = hi
        while current < right:
            if a[current] < pivot:
                a[left], a[current] = a[current], a[left]
                left += 1
                current += 1
            elif a[current] > pivot:
                right -= 1
                a[current], a[right] = a[right], a[current]
            else:
                current += 1
        stack.append((lo, left))
        stack.append((right, hi))
    return a








def self_check() -> None:
    from collections import Counter
    from itertools import product

    rng = random.Random(36)
    cases = [[], [7], [0], [0] * 20, [5] * 20, [1, 2], [2, 1],
             list(range(40)), list(range(40, -1, -1)),
             [170, 45, 75, 90, 802, 24, 2, 66], [12, 11, 22, 21]]
    cases += [list(values) for n in range(6) for values in product(range(3), repeat=n)]
    cases += [[rng.randint(0, 999) for _ in range(rng.randint(0, 80))]
              for _ in range(200)]
    algorithms = [
        ("merge_sort", merge_sort),
        ("counting_sort", lambda a: counting_sort(a, max(a, default=0))),
        ("radix_sort_lsd", radix_sort_lsd),
        ("quick_sort", quick_sort),
        ("sorted", sorted),
    ]
    for data in cases:
        original = data.copy()
        expected = sorted(data)
        for name, fn in algorithms:
            result = fn(data)
            assert all(result[i] <= result[i + 1] for i in range(len(result) - 1)), name
            assert Counter(result) == Counter(original), name
            assert result == expected, name
            assert data == original, name
            assert result is not data, name
        buf = data.copy()
        assert heap_sort(buf) is None
        assert buf == expected
        assert Counter(buf) == Counter(original)

    for _ in range(200):
        data = [rng.randint(-999, 999) for _ in range(rng.randint(0, 80))]
        expected = sorted(data)
        assert merge_sort(data) == expected
        assert quick_sort(data) == expected
        buf = data.copy()
        heap_sort(buf)
        assert buf == expected

    class TaggedInt(int):
        def __new__(cls, value, tag):
            obj = super().__new__(cls, value)
            obj.tag = tag
            return obj

    for _ in range(100):
        pairs = [(rng.randint(0, 20), i) for i in range(80)]
        expected = sorted(pairs, key=lambda p: p[0])
        assert merge_sort(pairs, key=lambda p: p[0]) == expected
        values = [TaggedInt(value, tag) for value, tag in pairs]
        for fn in (lambda a: counting_sort(a, 20), radix_sort_lsd):
            result = fn(values)
            assert [(int(x), x.tag) for x in result] == expected

    for _ in range(20):
        data = [rng.randrange(1000) for _ in range(50)]
        for i in range(len(data) // 2 - 1, -1, -1):
            sift_down(data, i, len(data))
        assert all(data[(i - 1) // 2] >= data[i] for i in range(1, len(data)))

    for fn in (lambda: counting_sort([-1], 10),
               lambda: counting_sort([11], 10),
               lambda: counting_sort([], -1),
               lambda: radix_sort_lsd([-1, 2])):
        try:
            fn()
        except ValueError:
            pass
        else:
            raise AssertionError("Ожидался ValueError")
    data = [10**30 + 12, 0, 10**30 + 2, 10**30 + 12]
    assert radix_sort_lsd(data) == sorted(data)
    print(f"self_check: OK; {len(cases)} неотрицательных входов, "
          "200 знаковых, 100 тестов стабильности для каждого из 3 алгоритмов, "
          "20 проверок кучи, 4 проверки ограничений")






SIZES = [1_000, 3_000, 10_000, 30_000, 100_000]
REPEATS = 5
SMALL_KEY_MAX = 100
WIDE_KEY_MAX = 10**9


def make_datasets(rng: random.Random, n: int) -> dict[str, list[int]]:
    """Массивы разных распределений и диапазонов ключей для размера n."""
    almost = list(range(n))
    for _ in range(max(1, n // 100)):
        i, j = rng.randrange(n), rng.randrange(n)
        almost[i], almost[j] = almost[j], almost[i]
    return {
        "random_wide": [rng.randint(0, WIDE_KEY_MAX) for _ in range(n)],
        "random_small": [rng.randint(0, SMALL_KEY_MAX) for _ in range(n)],
        "sorted": list(range(n)),
        "reversed": list(range(n, 0, -1)),
        "almost_sorted": almost,
    }


def bench(fn, data: list[int]) -> float:
    """Медиана времени fn на копии data по REPEATS запускам, с прогревом.

    Каждый запуск получает свежую копию: сортировка на месте не должна
    превращать последующие запуски в сортировку уже отсортированного массива.
    """
    fn(list(data))
    times = []
    for _ in range(REPEATS):
        buf = list(data)
        t0 = time.perf_counter()
        fn(buf)
        times.append(time.perf_counter() - t0)
    return statistics.median(times)


def run_benchmarks(seed: int) -> None:
    import csv
    import json
    import platform
    import subprocess
    from pathlib import Path

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    output_dir = Path(__file__).resolve().parent
    rng = random.Random(seed)
    algorithms = [
        ("merge_sort", merge_sort),
        ("counting_sort", lambda a: counting_sort(a, key_max=max(a, default=0))),
        ("radix_sort_lsd", radix_sort_lsd),
        ("heap_sort", heap_sort),
        ("quick_sort (ЛР 3)", quick_sort),
        ("sorted() (эталон)", sorted),
    ]
    rows = []
    for n in SIZES:
        datasets = make_datasets(rng, n)
        print(f"\nn = {n}:", flush=True)
        for dist_name, data in datasets.items():
            print(f"  распределение {dist_name}:", flush=True)
            for algo_name, fn in algorithms:
                if algo_name == "counting_sort" and dist_name == "random_wide":
                    print(f"    {algo_name:>18}: пропуск (диапазон ключей)", flush=True)
                    rows.append({"n": n, "distribution": dist_name,
                                 "algorithm": algo_name, "seconds": "",
                                 "status": "skipped_range"})
                    continue
                elapsed = bench(fn, data)
                rows.append({"n": n, "distribution": dist_name,
                             "algorithm": algo_name, "seconds": elapsed, "status": "ok"})
                print(f"    {algo_name:>18}: t = {elapsed:.6f} c", flush=True)

    with (output_dir / "results.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    cpu = platform.processor() or platform.machine()
    power = "не определено"
    if platform.system() == "Darwin":
        cpu_info = subprocess.run(
            ["sysctl", "-n", "machdep.cpu.brand_string"],
            capture_output=True, text=True, check=False,
        )
        if cpu_info.returncode == 0:
            cpu = cpu_info.stdout.strip()
        else:
            hardware_info = subprocess.run(
                ["system_profiler", "SPHardwareDataType", "-json"],
                capture_output=True, text=True, check=False,
            )
            if hardware_info.returncode == 0:
                hardware = json.loads(hardware_info.stdout).get("SPHardwareDataType", [])
                if hardware:
                    cpu = hardware[0].get("chip_type", cpu)
        power_info = subprocess.run(
            ["pmset", "-g", "batt"], capture_output=True, text=True, check=False,
        )
        if power_info.returncode == 0:
            power = power_info.stdout.strip()
    metadata = {
        "variant": seed - 30, "seed": seed, "sizes": SIZES, "repeats": REPEATS,
        "python": platform.python_version(), "platform": platform.platform(),
        "cpu": cpu, "power": power,
        "timer": "time.perf_counter", "statistic": "median", "warmup_runs": 1,
        "input_copy": "before timer", "algorithm_internal_copy": "included",
    }
    (output_dir / "environment.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    titles = {
        "random_wide": "Случайный: широкий диапазон",
        "random_small": "Случайный: узкий диапазон",
        "sorted": "Упорядоченный",
        "reversed": "Обратный",
        "almost_sorted": "Почти упорядоченный",
    }
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    for ax, (dist_name, title) in zip(axes.flat, titles.items()):
        for color_index, (algo_name, _) in enumerate(algorithms):
            points = [row for row in rows if row["distribution"] == dist_name
                      and row["algorithm"] == algo_name and row["status"] == "ok"]
            if points:
                ax.loglog([p["n"] for p in points], [p["seconds"] for p in points],
                          marker="o", label=algo_name, color=f"C{color_index}")
        ax.set_title(title)
        ax.set_xlabel("Количество элементов n")
        ax.set_ylabel("Медиана времени, с")
        ax.grid(True, which="both", alpha=0.3)
        ax.legend(fontsize=8)
    axes.flat[-1].axis("off")
    fig.suptitle(f"ЛР 4: вариант {seed - 30}, seed {seed}, медиана {REPEATS} запусков")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(output_dir / "timings.png", dpi=160)
    plt.close(fig)
    print(f"\nРезультаты сохранены в {output_dir}", flush=True)






def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--variant", type=int, required=True, help="номер варианта")
    args = ap.parse_args()
    seed = 30 + args.variant
    random.seed(seed)
    self_check()
    run_benchmarks(seed)


if __name__ == "__main__":
    main()
