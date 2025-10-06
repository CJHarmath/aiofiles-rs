#!/usr/bin/env python3
"""
Benchmark: Large File Reading

Tests with the 1.31GB flight_data_2024.csv file to see if io_uring
benefits show up when streaming large files.

This is where aiofiles-rs SHOULD win due to:
- Overhead amortizing across many bytes
- Streaming benefits of true async I/O
- io_uring batching for chunk reads
"""

import asyncio
import time
import subprocess
import sys
from pathlib import Path

try:
    import aiofiles
    import aiofiles_rs
except ImportError as e:
    print(f"Error: {e}")
    sys.exit(1)

LARGE_FILE = Path(__file__).parent / "data" / "flight_data_2024.csv"

# Read chunk size (64KB typical for streaming)
CHUNK_SIZE = 64 * 1024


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
        time.sleep(0.5)
    except subprocess.CalledProcessError as e:
        print(f"    ✗ Failed to drop cache: {e}")
        sys.exit(1)


def read_sync_full(file_path: Path) -> bytes:
    """Synchronous full file read"""
    with open(file_path, 'rb') as f:
        return f.read()


def read_sync_chunked(file_path: Path) -> int:
    """Synchronous chunked read (streaming)"""
    total_bytes = 0
    with open(file_path, 'rb') as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            total_bytes += len(chunk)
    return total_bytes


async def read_aiofiles_full(file_path: Path) -> bytes:
    """aiofiles full file read"""
    async with aiofiles.open(file_path, 'rb') as f:
        return await f.read()


async def read_aiofiles_chunked(file_path: Path) -> int:
    """aiofiles chunked read (streaming)"""
    total_bytes = 0
    async with aiofiles.open(file_path, 'rb') as f:
        while True:
            chunk = await f.read(CHUNK_SIZE)
            if not chunk:
                break
            total_bytes += len(chunk)
    return total_bytes


async def read_aiofiles_rs_full(file_path: Path) -> bytes:
    """aiofiles-rs full file read"""
    async_file = await aiofiles_rs.open(str(file_path), 'r')
    async with async_file:
        return await async_file.read()


async def read_aiofiles_rs_chunked(file_path: Path) -> int:
    """aiofiles-rs chunked read (streaming)"""
    total_bytes = 0
    async_file = await aiofiles_rs.open(str(file_path), 'r')
    async with async_file:
        while True:
            chunk = await async_file.read(CHUNK_SIZE)
            if not chunk:
                break
            total_bytes += len(chunk)
    return total_bytes


def benchmark_sync_full(file_path: Path, runs: int = 3):
    """Benchmark synchronous full read"""
    times = []

    for i in range(runs):
        print(f"    Run {i+1}/{runs}...", end=" ", flush=True)
        start = time.perf_counter()
        data = read_sync_full(file_path)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        print(f"{elapsed:.3f}s ({len(data) / (1024**3):.2f} GB)")

    return times


def benchmark_sync_chunked(file_path: Path, runs: int = 3):
    """Benchmark synchronous chunked read"""
    times = []

    for i in range(runs):
        print(f"    Run {i+1}/{runs}...", end=" ", flush=True)
        start = time.perf_counter()
        total_bytes = read_sync_chunked(file_path)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        print(f"{elapsed:.3f}s ({total_bytes / (1024**3):.2f} GB)")

    return times


async def benchmark_aiofiles_full(file_path: Path, runs: int = 3):
    """Benchmark aiofiles full read"""
    times = []

    for i in range(runs):
        print(f"    Run {i+1}/{runs}...", end=" ", flush=True)
        start = time.perf_counter()
        data = await read_aiofiles_full(file_path)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        print(f"{elapsed:.3f}s ({len(data) / (1024**3):.2f} GB)")

    return times


async def benchmark_aiofiles_chunked(file_path: Path, runs: int = 3):
    """Benchmark aiofiles chunked read"""
    times = []

    for i in range(runs):
        print(f"    Run {i+1}/{runs}...", end=" ", flush=True)
        start = time.perf_counter()
        total_bytes = await read_aiofiles_chunked(file_path)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        print(f"{elapsed:.3f}s ({total_bytes / (1024**3):.2f} GB)")

    return times


async def benchmark_aiofiles_rs_full(file_path: Path, runs: int = 3):
    """Benchmark aiofiles-rs full read"""
    times = []

    for i in range(runs):
        print(f"    Run {i+1}/{runs}...", end=" ", flush=True)
        start = time.perf_counter()
        data = await read_aiofiles_rs_full(file_path)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        print(f"{elapsed:.3f}s ({len(data) / (1024**3):.2f} GB)")

    return times


async def benchmark_aiofiles_rs_chunked(file_path: Path, runs: int = 3):
    """Benchmark aiofiles-rs chunked read"""
    times = []

    for i in range(runs):
        print(f"    Run {i+1}/{runs}...", end=" ", flush=True)
        start = time.perf_counter()
        total_bytes = await read_aiofiles_rs_chunked(file_path)
        elapsed = time.perf_counter() - start
        times.append(elapsed)
        print(f"{elapsed:.3f}s ({total_bytes / (1024**3):.2f} GB)")

    return times


def print_stats(name: str, times: list, file_size_gb: float):
    """Print benchmark statistics"""
    avg = sum(times) / len(times)
    throughput_mbs = (file_size_gb * 1024) / avg

    print(f"\n{'='*60}")
    print(f"{name}")
    print(f"{'='*60}")
    print(f"Best time:    {min(times):.3f}s")
    print(f"Worst time:   {max(times):.3f}s")
    print(f"Average:      {avg:.3f}s")
    print(f"Throughput:   {throughput_mbs:.1f} MB/s")
    print(f"File size:    {file_size_gb:.2f} GB")


async def main():
    if not LARGE_FILE.exists():
        print(f"Error: File not found: {LARGE_FILE}")
        sys.exit(1)

    file_size = LARGE_FILE.stat().st_size
    file_size_gb = file_size / (1024**3)

    print("="*80)
    print(f"LARGE FILE BENCHMARK: {LARGE_FILE.name}")
    print("="*80)
    print(f"File size: {file_size_gb:.2f} GB ({file_size:,} bytes)")
    print(f"Chunk size: {CHUNK_SIZE // 1024} KB")
    print(f"Workers: 16 (io_uring)")
    print()

    runs = 3

    # Test 1: Full file read (single operation)
    print("\n" + "="*80)
    print("TEST 1: FULL FILE READ (single read operation)")
    print("="*80)

    results_full = {}

    # Sync full read
    print("\n[1/3] Dropping cache for sync full read...")
    drop_cache()
    print("[1/3] Sync I/O (full read):")
    sync_full_times = benchmark_sync_full(LARGE_FILE, runs)
    print_stats("📁 Synchronous Full Read", sync_full_times, file_size_gb)
    results_full['sync'] = sync_full_times

    # aiofiles full read
    print("\n[2/3] Dropping cache for aiofiles full read...")
    drop_cache()
    print("[2/3] aiofiles (full read):")
    aio_full_times = await benchmark_aiofiles_full(LARGE_FILE, runs)
    print_stats("🔄 aiofiles Full Read", aio_full_times, file_size_gb)
    results_full['aiofiles'] = aio_full_times

    # aiofiles-rs full read
    print("\n[3/3] Dropping cache for aiofiles-rs full read...")
    drop_cache()
    print("[3/3] aiofiles-rs (full read):")
    rs_full_times = await benchmark_aiofiles_rs_full(LARGE_FILE, runs)
    print_stats("⚡ aiofiles-rs Full Read", rs_full_times, file_size_gb)
    results_full['aiofiles-rs'] = rs_full_times

    # Test 2: Chunked read (streaming)
    print("\n\n" + "="*80)
    print("TEST 2: CHUNKED READ (streaming with 64KB chunks)")
    print("="*80)

    results_chunked = {}

    # Sync chunked read
    print("\n[1/3] Dropping cache for sync chunked read...")
    drop_cache()
    print("[1/3] Sync I/O (chunked):")
    sync_chunk_times = benchmark_sync_chunked(LARGE_FILE, runs)
    print_stats("📁 Synchronous Chunked Read", sync_chunk_times, file_size_gb)
    results_chunked['sync'] = sync_chunk_times

    # aiofiles chunked read
    print("\n[2/3] Dropping cache for aiofiles chunked read...")
    drop_cache()
    print("[2/3] aiofiles (chunked):")
    aio_chunk_times = await benchmark_aiofiles_chunked(LARGE_FILE, runs)
    print_stats("🔄 aiofiles Chunked Read", aio_chunk_times, file_size_gb)
    results_chunked['aiofiles'] = aio_chunk_times

    # aiofiles-rs chunked read
    print("\n[3/3] Dropping cache for aiofiles-rs chunked read...")
    drop_cache()
    print("[3/3] aiofiles-rs (chunked):")
    rs_chunk_times = await benchmark_aiofiles_rs_chunked(LARGE_FILE, runs)
    print_stats("⚡ aiofiles-rs Chunked Read", rs_chunk_times, file_size_gb)
    results_chunked['aiofiles-rs'] = rs_chunk_times

    # Final comparison
    print("\n\n" + "="*80)
    print("SUMMARY")
    print("="*80)

    print("\n📊 Full Read Performance:")
    sync_avg = sum(results_full['sync']) / len(results_full['sync'])
    aio_avg = sum(results_full['aiofiles']) / len(results_full['aiofiles'])
    rs_avg = sum(results_full['aiofiles-rs']) / len(results_full['aiofiles-rs'])

    print(f"  Sync I/O:      {sync_avg:.3f}s (baseline)")
    print(f"  aiofiles:      {aio_avg:.3f}s ({aio_avg/sync_avg:.2f}x)")
    print(f"  aiofiles-rs:   {rs_avg:.3f}s ({rs_avg/sync_avg:.2f}x)")
    print(f"  Winner:        {'aiofiles-rs' if rs_avg < aio_avg else 'aiofiles'} ({min(rs_avg, aio_avg):.3f}s)")

    print("\n📊 Chunked Read Performance:")
    sync_avg = sum(results_chunked['sync']) / len(results_chunked['sync'])
    aio_avg = sum(results_chunked['aiofiles']) / len(results_chunked['aiofiles'])
    rs_avg = sum(results_chunked['aiofiles-rs']) / len(results_chunked['aiofiles-rs'])

    print(f"  Sync I/O:      {sync_avg:.3f}s (baseline)")
    print(f"  aiofiles:      {aio_avg:.3f}s ({aio_avg/sync_avg:.2f}x)")
    print(f"  aiofiles-rs:   {rs_avg:.3f}s ({rs_avg/sync_avg:.2f}x)")
    print(f"  Winner:        {'aiofiles-rs' if rs_avg < aio_avg else 'aiofiles'} ({min(rs_avg, aio_avg):.3f}s)")

    print()


if __name__ == "__main__":
    print("Large File Benchmark - Requires sudo for cache dropping")
    print()
    asyncio.run(main())
