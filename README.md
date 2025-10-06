# aiofiles-rs - ARCHIVED

⚠️ **This project is archived as a learning exercise.**

## TL;DR

We built io_uring-based async file I/O for Python and it was **26-62% slower**
than the simple thread pool approach used by `aiofiles`.

**Bottom line**: Use [aiofiles](https://github.com/Tinche/aiofiles). It's faster.

## Visual Results

![Benchmark Results](benchmark_results.png)

*Performance comparison across workloads - aiofiles-rs is consistently slower*

![Overhead Breakdown](overhead_breakdown.png)

*Why it failed: PyO3 overhead is 2000x larger than io_uring savings*

## Detailed Results

| Workload | aiofiles | aiofiles-rs | Result |
|----------|----------|-------------|--------|
| 500 small files (72 MB) | 5,105 files/s | 3,792 files/s | **26% slower** ❌ |
| 1.22 GB file (single read) | 1,335 MB/s | 510 MB/s | **62% slower** ❌ |
| Chunked streaming (64KB) | 1,075 MB/s | HANGS | **Deadlock** ❌ |

## Why It Failed

**PyO3 FFI overhead + channel overhead >> benefit of io_uring for file I/O patterns.**

Breakdown:
- PyO3 boundary crossing: ~2ms per operation
- io_uring syscall savings: ~1µs per operation
- **Net result**: 2000x more overhead than savings

See [LESSONS_LEARNED.md](LESSONS_LEARNED.md) for full analysis and technical details.

## Use This If

✅ You want to learn PyO3 + io_uring integration
✅ You need a reference implementation of worker thread pools
✅ You want to understand when io_uring helps (and when it doesn't)
✅ You're researching Python/Rust FFI performance characteristics

## Don't Use This If

❌ You need fast async file I/O (use `aiofiles` instead)
❌ You want production-ready code
❌ You care about performance

## What We Proved

**Negative proof**: io_uring + PyO3 cannot beat Python's thread pools for file I/O.

This is valuable knowledge that saves others from repeating this experiment.

### Key Insights

1. **Thread pools solve the right problem** (GIL contention)
2. **io_uring solves the wrong problem** (syscall overhead)
3. **FFI overhead dominates** for I/O-bound workloads
4. **Simple beats complex** when the complex solution adds more overhead than it saves

## Quick Start (Education Only)

```bash
# Clone and build
git clone https://github.com/yourusername/aiofiles-rs
cd aiofiles-rs
maturin develop --release

# Run benchmarks (requires sudo for cache flushing)
sudo -v
python benches/many_small_files_uncached.py
python benches/large_file_benchmark.py

# Regenerate charts (optional)
python generate_chart.py
```

## Documentation

- [LESSONS_LEARNED.md](LESSONS_LEARNED.md) - Comprehensive analysis of what we built and why it failed
- [benches/RESULTS.md](benches/RESULTS.md) - Historical benchmark results
- [benches/URING_RESULTS.md](benches/URING_RESULTS.md) - io_uring worker architecture deep dive

## Architecture Highlights

Built successfully:
- ✅ Multi-worker io_uring pool (16 workers, one per CPU core)
- ✅ Round-robin request distribution
- ✅ Proper completion queue handling (no race conditions)
- ✅ PyO3 async bridge with pyo3-asyncio
- ✅ Comprehensive benchmarking with true uncached I/O

Failed to achieve:
- ❌ Performance improvement over thread pools
- ❌ Working chunked streaming (deadlocks with Arc<Mutex<>>)
- ❌ Any scenario where it's faster than aiofiles

## When Rust Extensions Make Sense

**Good use cases:**
- CPU-bound operations (parsing, compression, cryptography)
- Tight loops that benefit from SIMD
- Algorithms with no good Python library
- Overhead < 1% of total runtime

**Bad use cases (like this project):**
- I/O-bound operations (thread pools work fine)
- Small operations where FFI overhead dominates
- When simple Python solutions already exist

## Citation

If you're researching Python + io_uring or writing about when Rust extensions don't help, feel free to reference this experiment:

```
Attempted to build faster aiofiles using io_uring + PyO3.
Failed: 26-62% slower across all workloads.
PyO3 overhead (2ms/op) >> syscall savings (1µs/op).
Conclusion: Use thread pools for Python I/O.
- aiofiles-rs experiment, 2025
```

## License

MIT License - Use at your own risk (but seriously, use aiofiles instead)

## Acknowledgments

- **aiofiles** by Tin Tvrtković - The right solution that actually works
- **io_uring** - Amazing technology for its intended use case (kernel-level async I/O, not Python)
- **PyO3** - Great for CPU-bound tasks, adds too much overhead for I/O
- **Kaggle** - For the 1.31 GB flight delay dataset used in benchmarks
