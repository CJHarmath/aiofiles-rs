#!/usr/bin/env python3
"""
Benchmark: Many Small Files - TRUE Uncached I/O

This benchmark drops the page cache before EACH implementation test
to ensure fair comparison of uncached I/O performance.

Requires: sudo privileges to drop cache
"""

import asyncio
import time
import statistics
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

try:
    import aiofiles
    import aiofiles_rs
except ImportError as e:
    print(f"Error: {e}")
    print("Please install: uv add --dev aiofiles")
    sys.exit(1)

BENCHMARK_DIR = Path(__file__).parent / "data" / "synthetic"

def drop_cache():
    """Drop page cache (requires sudo)"""
    try:
        print("    [*] Flushing buffers...")
        subprocess.run(["sync"], check=True)
        print("    [*] Dropping page cache...")
        subprocess.run(
            ["sudo", "tee", "/proc/sys/vm/drop_caches"],
            input=b"3",
            check=True,
            stdout=subprocess.DEVNULL
        )
        print("    ✓ Cache dropped\n")
        time.sleep(0.5)  # Let system settle
    except subprocess.CalledProcessError as e:
        print(f"    ✗ Failed to drop cache: {e}")
        print("    Make sure you have sudo privileges!")
        sys.exit(1)

def read_sync(file_path: Path) -> bytes:
    """Synchronous file read"""
    with open(file_path, 'rb') as f:
        return f.read()

async def read_aiofiles(file_path: Path) -> bytes:
    """aiofiles (thread pool) read"""
    async with aiofiles.open(file_path, 'rb') as f:
        return await f.read()

async def read_aiofiles_rs(file_path: Path) -> bytes:
    """aiofiles-rs (io_uring) read"""
    async_file = await aiofiles_rs.open(str(file_path), 'r')
    async with async_file:
        return await async_file.read()

def benchmark_sync(files: List[Path]) -> Tuple[float, List[float]]:
    """Benchmark synchronous reads"""
    times = []

    start = time.perf_counter()
    for file_path in files:
        file_start = time.perf_counter()
        data = read_sync(file_path)
        file_end = time.perf_counter()
        times.append(file_end - file_start)

    elapsed = time.perf_counter() - start
    return elapsed, times

async def benchmark_aiofiles(files: List[Path]) -> Tuple[float, List[float]]:
    """Benchmark aiofiles (thread pool)"""
    times = []

    async def read_and_time(path):
        start = time.perf_counter()
        data = await read_aiofiles(path)
        elapsed = time.perf_counter() - start
        return data, elapsed

    start = time.perf_counter()
    results = await asyncio.gather(*[read_and_time(f) for f in files])
    elapsed = time.perf_counter() - start

    for data, t in results:
        times.append(t)

    return elapsed, times

async def benchmark_aiofiles_rs(files: List[Path]) -> Tuple[float, List[float]]:
    """Benchmark aiofiles-rs (io_uring)"""
    times = []

    async def read_and_time(path):
        start = time.perf_counter()
        data = await read_aiofiles_rs(path)
        elapsed = time.perf_counter() - start
        return data, elapsed

    start = time.perf_counter()
    results = await asyncio.gather(*[read_and_time(f) for f in files])
    elapsed = time.perf_counter() - start

    for data, t in results:
        times.append(t)

    return elapsed, times

def print_stats(name: str, elapsed: float, times: List[float], total_size_mb: float):
    """Print benchmark statistics"""
    throughput = len(times) / elapsed
    avg_latency = statistics.mean(times) * 1000
    p50 = statistics.median(times) * 1000
    sorted_times = sorted(times)
    p95 = sorted_times[int(len(sorted_times) * 0.95)] * 1000
    p99 = sorted_times[int(len(sorted_times) * 0.99)] * 1000

    print(f"\n{'='*60}")
    print(f"{name}")
    print(f"{'='*60}")
    print(f"Total time:       {elapsed:.3f}s")
    print(f"Throughput:       {throughput:.1f} files/sec")
    print(f"Avg latency:      {avg_latency:.2f}ms")
    print(f"p50 latency:      {p50:.2f}ms")
    print(f"p95 latency:      {p95:.2f}ms")
    print(f"p99 latency:      {p99:.2f}ms")

async def main():
    # Get test files
    files = sorted(BENCHMARK_DIR.glob("*.csv"))
    if not files:
        print(f"Error: No CSV files found in {BENCHMARK_DIR}")
        sys.exit(1)

    # Test different file counts
    file_counts = [10, 50, 100, 500]

    for count in file_counts:
        if count > len(files):
            continue

        test_files = files[:count]
        size = sum(f.stat().st_size for f in test_files) / (1024 * 1024)

        print(f"\n{'='*80}")
        print(f"📊 BENCHMARK: {count} files ({size:.1f} MB total) - TRUE UNCACHED")
        print(f"{'='*80}")

        results = {}

        # Test 1: Sync I/O (with cache drop)
        print(f"\n[1/3] Dropping cache for sync I/O...")
        drop_cache()
        print(f"[1/3] Running sync I/O...")
        sync_elapsed, sync_times = benchmark_sync(test_files)
        print_stats("📁 Synchronous I/O (cold cache)", sync_elapsed, sync_times, size)
        results['sync'] = (sync_elapsed, sync_times)

        # Test 2: aiofiles (with cache drop)
        print(f"\n[2/3] Dropping cache for aiofiles...")
        drop_cache()
        print(f"[2/3] Running aiofiles...")
        aio_elapsed, aio_times = await benchmark_aiofiles(test_files)
        print_stats("🔄 aiofiles (cold cache)", aio_elapsed, aio_times, size)
        results['aiofiles'] = (aio_elapsed, aio_times)

        # Test 3: aiofiles-rs (with cache drop)
        print(f"\n[3/3] Dropping cache for aiofiles-rs...")
        drop_cache()
        print(f"[3/3] Running aiofiles-rs...")
        rs_elapsed, rs_times = await benchmark_aiofiles_rs(test_files)
        print_stats("⚡ aiofiles-rs (cold cache)", rs_elapsed, rs_times, size)
        results['aiofiles-rs'] = (rs_elapsed, rs_times)

        # Comparison
        print(f"\n{'='*60}")
        print(f"📈 COMPARISON (all with cold cache)")
        print(f"{'='*60}")

        sync_throughput = len(sync_times) / sync_elapsed
        aio_throughput = len(aio_times) / aio_elapsed
        rs_throughput = len(rs_times) / rs_elapsed

        aio_vs_sync = aio_throughput / sync_throughput
        rs_vs_sync = rs_throughput / sync_throughput
        rs_vs_aio = rs_throughput / aio_throughput

        print(f"aiofiles:         {aio_vs_sync:.2f}x {'faster' if aio_vs_sync > 1 else 'slower'}")
        print(f"aiofiles-rs:      {rs_vs_sync:.2f}x {'faster' if rs_vs_sync > 1 else 'slower'}")
        print(f"\naiofiles-rs vs aiofiles: {rs_vs_aio:.2f}x {'faster' if rs_vs_aio > 1 else 'slower'}")
        print()

if __name__ == "__main__":
    print("="*80)
    print("TRUE UNCACHED BENCHMARK - Cache dropped before EACH test")
    print("="*80)
    print("\nThis benchmark requires sudo to drop page cache.")
    print("Make sure sudo is configured (run 'sudo -v' first if needed).\n")

    asyncio.run(main())
