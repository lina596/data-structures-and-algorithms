from __future__ import annotations

import argparse
import csv
import heapq
import json
import math
import random
import statistics
import time
from pathlib import Path

import numpy as np

Vector = list[float]
K = 10
M_BITS = (4, 8, 12, 16)
REPEATS = 5


def cosine_similarity(u: Vector, v: Vector) -> float:
    if len(u) != len(v):
        raise ValueError("Размерности векторов различаются")
    norm_u = math.sqrt(math.fsum(x * x for x in u))
    norm_v = math.sqrt(math.fsum(x * x for x in v))
    if not norm_u or not norm_v:
        raise ValueError("Косинусная близость нулевого вектора не определена")
    return math.fsum(x * y for x, y in zip(u, v)) / (norm_u * norm_v)


def exact_top_k(query: Vector, base: list[Vector], k: int) -> list[int]:
    return heapq.nsmallest(k, range(len(base)),
                           key=lambda i: (-cosine_similarity(query, base[i]), i))


def random_hyperplanes(m: int, dim: int, rng: random.Random) -> list[Vector]:
    return [[rng.gauss(0.0, 1.0) for _ in range(dim)] for _ in range(m)]


def lsh_signature(v: Vector, planes: list[Vector]) -> int:
    signature = 0
    for i, plane in enumerate(planes):
        if math.fsum(x * y for x, y in zip(v, plane)) >= 0:
            signature |= 1 << i
    return signature


class BucketHashTable:
    def __init__(self, n_slots: int = 1024) -> None:
        if n_slots < 1:
            raise ValueError("Число слотов должно быть положительным")
        self._slots: list[list[tuple[int, list[int]]]] = [[] for _ in range(n_slots)]

    def _slot_index(self, signature: int) -> int:
        return signature % len(self._slots)

    def add(self, signature: int, index: int) -> None:
        slot = self._slots[self._slot_index(signature)]
        for key, indices in slot:
            if key == signature:
                indices.append(index)
                return
        slot.append((signature, [index]))

    def get(self, signature: int) -> list[int]:
        for key, indices in self._slots[self._slot_index(signature)]:
            if key == signature:
                return indices
        return []


def lsh_top_k(query: Vector, base: list[Vector], k: int,
              planes: list[Vector], table: BucketHashTable) -> list[int]:
    candidates = table.get(lsh_signature(query, planes))
    return heapq.nsmallest(k, candidates, key=lambda i: (-cosine_similarity(query, base[i]), i))


def recall_at_k(exact_ids: list[int], approx_ids: list[int]) -> float:
    exact = set(exact_ids)
    return len(exact.intersection(approx_ids)) / len(exact) if exact else 0.0


def load_vectors(path: Path) -> tuple[list[str], list[Vector]]:
    ids, vectors = [], []
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        if header[0] != "id" or len(header) < 2:
            raise ValueError(f"Некорректный заголовок: {path}")
        for row in reader:
            if len(row) != len(header):
                raise ValueError(f"Некорректная размерность: {path}, строка {reader.line_num}")
            ids.append(row[0])
            vectors.append([float(value) for value in row[1:]])
    if len(set(ids)) != len(ids):
        raise ValueError(f"Повтор идентификатора: {path}")
    return ids, vectors


class CosineIndex:
    def __init__(self, base: list[Vector]) -> None:
        if not base:
            raise ValueError("База должна содержать хотя бы один вектор")
        matrix = np.asarray(base, dtype=float)
        norms = np.linalg.norm(matrix, axis=1)
        if np.any(norms == 0) or not np.isfinite(matrix).all():
            raise ValueError("База должна содержать конечные ненулевые векторы")
        self.normalized = matrix / norms[:, None]

    def top_k(self, query: Vector, k: int, candidates: list[int] | None = None) -> list[int]:
        if k <= 0 or candidates == []:
            return []
        vector = np.asarray(query, dtype=float)
        norm = np.linalg.norm(vector)
        if not norm or not np.isfinite(vector).all():
            raise ValueError("Запрос должен быть конечным ненулевым вектором")
        vector = vector / norm
        if candidates is None:
            matrix = self.normalized
            indices = range(len(matrix))
        else:
            matrix = self.normalized[candidates]
            indices = candidates
        scores = np.einsum("ij,j->i", matrix, vector)
        pairs = heapq.nsmallest(k, zip(-scores, indices))
        return [index for _, index in pairs]


def build_lsh(base: list[Vector], planes: list[Vector]) -> BucketHashTable:
    table = BucketHashTable(max(1, len(base) * 2))
    for i, vector in enumerate(base):
        table.add(lsh_signature(vector, planes), i)
    return table


def self_check() -> None:
    assert math.isclose(cosine_similarity([1., 0.], [2., 0.]), 1.)
    assert math.isclose(cosine_similarity([1., 0.], [0., 2.]), 0.)
    assert math.isclose(cosine_similarity([1., 2.], [-1., -2.]), -1.)
    assert exact_top_k([1., 0.], [[1., 0.]], 4) == [0]
    assert exact_top_k([1., 0.], [[1., 0.], [1., 0.]], 2) == [0, 1]
    assert exact_top_k([1., 0.], [], 5) == []
    assert CosineIndex([[1., 0.], [1., 0.]]).top_k([1., 0.], 2, [1, 0]) == [0, 1]
    rng = random.Random(0)
    planes = random_hyperplanes(6, 5, rng)
    table = BucketHashTable(8)
    reference = {}
    for i in range(300):
        signature = rng.randrange(64)
        table.add(signature, i)
        reference.setdefault(signature, []).append(i)
    assert all(table.get(i) == reference.get(i, []) for i in range(65))
    assert sum(len(indices) for slot in table._slots for _, indices in slot) == 300
    for _ in range(200):
        base = [[rng.gauss(0, 1) for _ in range(5)] for _ in range(rng.randrange(1, 40))]
        query = [rng.gauss(0, 1) for _ in range(5)]
        k = rng.randrange(1, len(base) + 3)
        index = CosineIndex(base)
        ids = sorted(range(len(base)), key=lambda i: (-cosine_similarity(query, base[i]), i))
        assert exact_top_k(query, base, k) == index.top_k(query, k) == ids[:k]
        signature = lsh_signature(query, planes)
        assert 0 <= signature < 64 and signature == lsh_signature([x * 2 for x in query], planes)
        table = build_lsh(base, planes)
        expected = [i for i in ids if lsh_signature(base[i], planes) == signature][:k]
        assert lsh_top_k(query, base, k, planes, table) == expected
        assert index.top_k(query, k, table.get(signature)) == expected
    assert recall_at_k([1, 2, 3, 4], [1, 2, 9, 9]) == 0.5
    assert recall_at_k([], [1]) == 0.0
    print("self_check: OK")


def bench_per_query(fn, queries: list[Vector]) -> float:
    for query in queries:
        fn(query)
    times = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        for query in queries:
            fn(query)
        times.append((time.perf_counter() - start) / len(queries))
    return statistics.median(times)


def run_experiment(seed: int, data: Path) -> dict:
    resume_ids, resumes = load_vectors(data / "embeddings_resumes.csv")
    vacancy_ids, vacancies = load_vectors(data / "embeddings_vacancies.csv")
    ground_truth = json.loads((data / "embeddings_ground_truth.json").read_text(encoding="utf-8"))
    if not resumes or not vacancies or len(resumes[0]) != len(vacancies[0]):
        raise ValueError("Наборы резюме и вакансий должны быть непустыми и одной размерности")
    dim = len(vacancies[0])
    start = time.perf_counter()
    index = CosineIndex(vacancies)
    exact_build = time.perf_counter() - start
    exact_query = lambda q: index.top_k(q, K)
    exact_answers = [exact_query(query) for query in resumes]
    baseline = bench_per_query(exact_query, resumes)
    relevant = {key: set(ids) for key, ids in ground_truth["matches"].items()}
    if not set(resume_ids).issubset(relevant):
        raise ValueError("В эталоне отсутствуют идентификаторы резюме")
    precision = statistics.fmean(
        sum(vacancy_ids[i] in relevant[key] for i in ids) / len(ids)
        for key, ids in zip(resume_ids, exact_answers))
    planes_all = random_hyperplanes(max(M_BITS), dim, random.Random(seed))
    results = []
    for m in M_BITS:
        planes = planes_all[:m]
        start = time.perf_counter()
        table = build_lsh(vacancies, planes)
        build_time = time.perf_counter() - start

        def candidate_query(query):
            return index.top_k(query, K, table.get(lsh_signature(query, planes)))

        results.append({
            "m": m,
            "index_seconds": build_time,
            "query_seconds": bench_per_query(candidate_query, resumes),
            "recall": statistics.fmean(
                recall_at_k(expected, candidate_query(query))
                for expected, query in zip(exact_answers, resumes)),
            "mean_candidates": statistics.fmean(
                len(table.get(lsh_signature(query, planes))) for query in resumes),
        })
    return {
        "seed": seed, "k": K, "dimension": dim, "resumes": len(resumes),
        "vacancies": len(vacancies), "exact_query_seconds": baseline,
        "normalization_seconds": exact_build, "exact_cluster_precision": precision,
        "lsh": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Сравнение точного поиска и LSH")
    parser.add_argument("--variant", type=int, required=True)
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[2] / "data" / "generated")
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    self_check()
    manifest_path = args.data / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["variant"] != args.variant:
            parser.error("Номер варианта не совпадает с паспортом данных")
    result = run_experiment(30 + args.variant, args.data)
    summary = json.dumps(result, ensure_ascii=False, indent=2)
    print(summary)
    if args.result is not None:
        args.result.write_text(summary + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
