#!/usr/bin/env python3
"""
Benchmark: Many Small Files - Concurrent Reading

This is the sweet spot for async I/O - reading many small files concurrently.
Compares three approaches:
1. Synchronous I/O (baseline)
2. aiofiles (asyncio + ThreadPoolExecutor)
3. aiofiles-rs (io_uring with dedicated worker thread)
"""

import asyncio
import time
import statistics
from pathlib import Path
from typing import List, Tuple
import sys

# Ensure we can import aiofiles
try:
    import aiofiles
    import aiofiles_rs
except ImportError as e:
    print(f"Error: {e}")
    print("Please install: uv add --dev aiofiles")
    sys.exit(1)

BENCHMARK_DIR = Path(__file__).parent / "data" / "synthetic"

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
    total_bytes = 0

    start = time.perf_counter()
    for file_path in files:
        file_start = time.perf_counter()
        data = read_sync(file_path)
        file_end = time.perf_counter()

        total_bytes += len(data)
        times.append(file_end - file_start)

    elapsed = time.perf_counter() - start
    return elapsed, times

async def benchmark_aiofiles(files: List[Path]) -> Tuple[float, List[float]]:
    """Benchmark aiofiles (thread pool)"""
    times = []
    total_bytes = 0

    async def read_and_time(path):
        start = time.perf_counter()
        data = await read_aiofiles(path)
        elapsed = time.perf_counter() - start
        return data, elapsed

    start = time.perf_counter()
    results = await asyncio.gather(*[read_and_time(f) for f in files])
    elapsed = time.perf_counter() - start

    for data, t in results:
        total_bytes += len(data)
        times.append(t)

    return elapsed, times

async def benchmark_aiofiles_rs(files: List[Path]) -> Tuple[float, List[float]]:
    """Benchmark aiofiles-rs (io_uring)"""
    times = []
    total_bytes = 0

    async def read_and_time(path):
        start = time.perf_counter()
        data = await read_aiofiles_rs(path)
        elapsed = time.perf_counter() - start
        return data, elapsed

    start = time.perf_counter()
    results = await asyncio.gather(*[read_and_time(f) for f in files])
    elapsed = time.perf_counter() - start

    for data, t in results:
        total_bytes += len(data)
        times.append(t)

    return elapsed, times

def print_stats(name: str, elapsed: float, times: List[float], file_count: int):
    """Print benchmark statistics"""
    avg_time = statistics.mean(times) if times else 0
    p50 = statistics.median(times) if times else 0
    p95 = statistics.quantiles(times, n=20)[18] if len(times) > 1 else 0
    p99 = statistics.quantiles(times, n=100)[98] if len(times) > 1 else 0

    throughput = file_count / elapsed if elapsed > 0 else 0

    print(f"\n{'='*60}")
    print(f"{name}")
    print(f"{'='*60}")
    print(f"Total time:       {elapsed:.3f}s")
    print(f"Throughput:       {throughput:.1f} files/sec")
    print(f"Avg latency:      {avg_time*1000:.2f}ms")
    print(f"p50 latency:      {p50*1000:.2f}ms")
    print(f"p95 latency:      {p95*1000:.2f}ms")
    print(f"p99 latency:      {p99*1000:.2f}ms")

async def main():
    # Check if benchmark data exists
    if not BENCHMARK_DIR.exists():
        print(f"❌ Benchmark data not found at {BENCHMARK_DIR}")
        print("   Run: python benches/generate_test_data.py")
        sys.exit(1)

    # Get list of files
    files = sorted(BENCHMARK_DIR.glob("*.csv"))

    if not files:
        print(f"❌ No CSV files found in {BENCHMARK_DIR}")
        sys.exit(1)

    # Test different file counts
    test_sizes = [10, 50, 100, 500]

    for size in test_sizes:
        if size > len(files):
            print(f"\n⚠️  Only {len(files)} files available, skipping {size} file test")
            continue

        test_files = files[:size]
        total_size = sum(f.stat().st_size for f in test_files) / (1024 * 1024)

        print(f"\n" + "="*80)
        print(f"📊 BENCHMARK: {size} files ({total_size:.1f} MB total)")
        print("="*80)

        # Warmup
        print("\n🔥 Warming up...")
        read_sync(test_files[0])
        await read_aiofiles(test_files[0])
        await read_aiofiles_rs(test_files[0])

        # Run benchmarks
        print("\n🏃 Running benchmarks...")

        # 1. Sync
        print("\n[1/3] Running sync I/O...")
        sync_elapsed, sync_times = benchmark_sync(test_files)
        print_stats("📁 Synchronous I/O (baseline)", sync_elapsed, sync_times, size)

        # 2. aiofiles
        print("\n[2/3] Running aiofiles...")
        aio_elapsed, aio_times = await benchmark_aiofiles(test_files)
        print_stats("🔄 aiofiles (thread pool)", aio_elapsed, aio_times, size)

        # 3. aiofiles-rs
        print("\n[3/3] Running aiofiles-rs...")
        rs_elapsed, rs_times = await benchmark_aiofiles_rs(test_files)
        print_stats("⚡ aiofiles-rs (io_uring)", rs_elapsed, rs_times, size)

        # Comparison
        print(f"\n{'='*60}")
        print(f"📈 COMPARISON vs Synchronous")
        print(f"{'='*60}")

        aio_speedup = sync_elapsed / aio_elapsed if aio_elapsed > 0 else 0
        rs_speedup = sync_elapsed / rs_elapsed if rs_elapsed > 0 else 0

        print(f"aiofiles:         {aio_speedup:.2f}x {'faster' if aio_speedup > 1 else 'slower'}")
        print(f"aiofiles-rs:      {rs_speedup:.2f}x {'faster' if rs_speedup > 1 else 'slower'}")

        if rs_elapsed > 0 and aio_elapsed > 0:
            rs_vs_aio = aio_elapsed / rs_elapsed
            print(f"\naiofiles-rs vs aiofiles: {rs_vs_aio:.2f}x {'faster' if rs_vs_aio > 1 else 'slower'}")

if __name__ == "__main__":
    asyncio.run(main())
