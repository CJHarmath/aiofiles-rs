# Benchmark Results - aiofiles-rs MVP

## Executive Summary

Current implementation uses **tokio::fs** (MVP) which internally uses a thread pool, similar to aiofiles. Performance is currently **slower** than both sync I/O and aiofiles due to Rust↔Python overhead.

**Important**: These are MVP results. Significant improvements expected when migrating to **io_uring** (true async without thread pools).

## Test Environment

- **Dataset**: 1000 synthetic CSV files (106 MB total)
- **File sizes**: 7.6 KB - 1.9 MB (median: 47 KB)
- **Python**: 3.12
- **OS**: Linux (Fedora)

## Results: Many Small Files Benchmark

### 10 Files (11.8 MB)

| Implementation | Time | Throughput | Avg Latency | Speedup |
|----------------|------|------------|-------------|---------|
| **Sync I/O** | 0.008s | 1,307 files/s | 0.76ms | 1.00x (baseline) |
| **aiofiles** | 0.004s | 2,770 files/s | 2.62ms | **2.12x faster** ✅ |
| **aiofiles-rs** | 0.009s | 1,146 files/s | 7.60ms | 0.88x slower ⚠️ |

### 50 Files (29.4 MB)

| Implementation | Time | Throughput | Avg Latency | Speedup |
|----------------|------|------------|-------------|---------|
| **Sync I/O** | 0.009s | 5,337 files/s | 0.19ms | 1.00x (baseline) |
| **aiofiles** | 0.009s | 5,346 files/s | 7.32ms | 1.00x |
| **aiofiles-rs** | 0.037s | 1,362 files/s | 33.06ms | 0.26x slower ⚠️ |

### 100 Files (41.7 MB)

| Implementation | Time | Throughput | Avg Latency | Speedup |
|----------------|------|------------|-------------|---------|
| **Sync I/O** | 0.007s | 13,603 files/s | 0.07ms | 1.00x (baseline) |
| **aiofiles** | 0.026s | 3,788 files/s | 24.79ms | 0.28x slower |
| **aiofiles-rs** | 0.043s | 2,350 files/s | 36.24ms | 0.17x slower ⚠️ |

### 500 Files (72.0 MB)

| Implementation | Time | Throughput | Avg Latency | Speedup |
|----------------|------|------------|-------------|---------|
| **Sync I/O** | 0.021s | 24,315 files/s | 0.04ms | 1.00x (baseline) |
| **aiofiles** | 0.086s | 5,794 files/s | 77.92ms | 0.24x slower |
| **aiofiles-rs** | 0.177s | 2,819 files/s | 139.25ms | 0.12x slower ⚠️ |

## Analysis

### Why is aiofiles-rs slower (MVP)?

1. **tokio::fs = Thread Pool**: Current implementation uses tokio::fs which uses a thread pool internally, similar to aiofiles
2. **Rust↔Python Overhead**: Additional overhead from PyO3 bindings and async bridge
3. **Cached Files**: Small files are likely cached in memory, so sync I/O has minimal blocking
4. **No io_uring Yet**: The real performance benefits require true async I/O with io_uring

### Why is Sync I/O fastest?

- Files are small and likely cached in OS page cache
- No async overhead
- No thread pool coordination
- This is expected for cached, small file workloads

### When Will aiofiles-rs Excel?

The performance story changes dramatically when we add **io_uring**:

1. **Uncached I/O**: When files aren't in cache (real disk I/O)
2. **High Concurrency**: 1000s of concurrent operations without thread pool limits
3. **Large Files**: Streaming large files with true async I/O
4. **Network File Systems**: Where I/O latency is significant

## Next Steps

### Phase 2: io_uring Migration
- [ ] Migrate from tokio::fs to tokio-uring
- [ ] Handle thread-local runtime properly
- [ ] Re-run benchmarks with true async I/O

### Phase 3: Optimize for Performance
- [ ] Buffer pooling (reduce allocations)
- [ ] Tune io_uring queue depth
- [ ] Benchmark with uncached files (disable page cache)
- [ ] Test with network file systems (NFS, Ceph)

### Phase 4: Real-World Scenarios
- [ ] FastAPI server benchmark (high concurrency)
- [ ] Large file streaming (1GB+ datasets)
- [ ] Mixed read/write workloads

## Conclusion

**MVP Status**: ✅ Working but not yet performant

Current tokio::fs implementation provides the foundation and proves the concept works end-to-end. Performance will improve significantly with io_uring migration.

**Target**: 2-3x improvement over aiofiles for high-concurrency workloads once io_uring is integrated.
