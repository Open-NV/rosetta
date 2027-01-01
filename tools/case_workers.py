"""Run independent fixture checks in inventory order."""

import os


def ordered_results(fn, cases, jobs=None):
    # Process startup takes longer than a small feature check. Larger runs
    # share chunks across cores while preserving the inventory output order.
    workers = jobs if jobs is not None else min(8, os.cpu_count() or 1, max(1, len(cases) // 300))
    if workers == 1 or "PYTEST_XDIST_WORKER" in os.environ:
        yield from map(fn, cases)
        return
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    with ProcessPoolExecutor(max_workers=workers, mp_context=get_context("spawn")) as pool:
        yield from pool.map(fn, cases, chunksize=min(16, max(1, len(cases) // (workers * 8))))
