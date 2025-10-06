//! Multi-threaded io_uring worker pool
//!
//! Creates one worker thread per CPU core, each with its own io_uring instance.
//! Requests are distributed round-robin across workers for parallel processing.

use io_uring::{opcode, types, IoUring};
use std::collections::HashMap;
use std::os::unix::io::RawFd;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, OnceLock};
use std::thread;
use std::{io, time::Duration};
use tokio::sync::{mpsc, oneshot};

/// Queue depth for each io_uring instance
const QUEUE_DEPTH: u32 = 256;

/// Global worker pool
static GLOBAL_WORKER_POOL: OnceLock<WorkerPool> = OnceLock::new();

/// Request types that can be submitted to workers
#[derive(Debug)]
pub enum UringRequest {
    Read {
        fd: RawFd,
        buf_size: usize,
        offset: u64,
        response: oneshot::Sender<io::Result<Vec<u8>>>,
    },
    Write {
        fd: RawFd,
        data: Vec<u8>,
        offset: u64,
        response: oneshot::Sender<io::Result<usize>>,
    },
}

/// Pool of worker threads for parallel I/O processing
pub struct WorkerPool {
    workers: Vec<mpsc::UnboundedSender<UringRequest>>,
    next_worker: AtomicUsize,
}

impl WorkerPool {
    /// Create a new worker pool with one worker per CPU core
    pub fn new() -> io::Result<Self> {
        let num_workers = std::thread::available_parallelism()
            .map(|n| n.get())
            .unwrap_or(4); // Fallback to 4 workers if detection fails

        eprintln!("[io_uring] Creating {} worker threads", num_workers);

        let mut workers = Vec::with_capacity(num_workers);

        for worker_id in 0..num_workers {
            let (tx, rx) = mpsc::unbounded_channel();

            thread::Builder::new()
                .name(format!("io_uring_worker_{}", worker_id))
                .spawn(move || {
                    if let Err(e) = worker_main(worker_id, rx) {
                        eprintln!("[io_uring] Worker {} error: {}", worker_id, e);
                    }
                })?;

            workers.push(tx);
        }

        Ok(Self {
            workers,
            next_worker: AtomicUsize::new(0),
        })
    }

    /// Submit a read operation (round-robin across workers)
    pub async fn read(&self, fd: RawFd, buf_size: usize, offset: u64) -> io::Result<Vec<u8>> {
        let (tx, rx) = oneshot::channel();

        let worker_idx = self.next_worker.fetch_add(1, Ordering::Relaxed) % self.workers.len();

        self.workers[worker_idx]
            .send(UringRequest::Read {
                fd,
                buf_size,
                offset,
                response: tx,
            })
            .map_err(|_| io::Error::new(io::ErrorKind::Other, "Worker thread died"))?;

        rx.await
            .map_err(|_| io::Error::new(io::ErrorKind::Other, "Worker dropped response"))?
    }

    /// Submit a write operation (round-robin across workers)
    pub async fn write(&self, fd: RawFd, data: Vec<u8>, offset: u64) -> io::Result<usize> {
        let (tx, rx) = oneshot::channel();

        let worker_idx = self.next_worker.fetch_add(1, Ordering::Relaxed) % self.workers.len();

        self.workers[worker_idx]
            .send(UringRequest::Write {
                fd,
                data,
                offset,
                response: tx,
            })
            .map_err(|_| io::Error::new(io::ErrorKind::Other, "Worker thread died"))?;

        rx.await
            .map_err(|_| io::Error::new(io::ErrorKind::Other, "Worker dropped response"))?
    }
}

/// Compatibility wrapper (same interface as single worker)
#[derive(Clone)]
pub struct WorkerHandle {
    pool: &'static WorkerPool,
}

impl WorkerHandle {
    pub async fn read(&self, fd: RawFd, buf_size: usize, offset: u64) -> io::Result<Vec<u8>> {
        self.pool.read(fd, buf_size, offset).await
    }

    pub async fn write(&self, fd: RawFd, data: Vec<u8>, offset: u64) -> io::Result<usize> {
        self.pool.write(fd, data, offset).await
    }
}

/// Pending operation tracking
enum PendingOp {
    Read {
        buf: Vec<u8>,
        response: oneshot::Sender<io::Result<Vec<u8>>>,
    },
    Write {
        response: oneshot::Sender<io::Result<usize>>,
    },
}

/// Main worker thread function (one per CPU core)
fn worker_main(worker_id: usize, mut rx: mpsc::UnboundedReceiver<UringRequest>) -> io::Result<()> {
    // Each worker has its own io_uring instance
    let mut ring = IoUring::new(QUEUE_DEPTH)?;

    // Track pending operations by user_data
    let mut pending_ops: HashMap<u64, PendingOp> = HashMap::new();
    let mut next_user_data: u64 = (worker_id as u64) << 32; // Unique per worker

    // Process loop
    loop {
        // Try to receive new requests (non-blocking)
        while let Ok(req) = rx.try_recv() {
            match req {
                UringRequest::Read {
                    fd,
                    buf_size,
                    offset,
                    response,
                } => {
                    let user_data = next_user_data;
                    next_user_data += 1;

                    // Allocate buffer
                    let mut buf = vec![0u8; buf_size];

                    // Submit read operation
                    let read_op = opcode::Read::new(
                        types::Fd(fd),
                        buf.as_mut_ptr(),
                        buf.len() as u32,
                    )
                    .offset(offset)
                    .build()
                    .user_data(user_data);

                    // If SQ is full, submit what we have and retry
                    unsafe {
                        loop {
                            if ring.submission().push(&read_op).is_ok() {
                                break;
                            }
                            // SQ full, submit and retry
                            drop(ring.submission());
                            let _ = ring.submit();
                        }
                    }

                    // Track pending operation
                    pending_ops.insert(user_data, PendingOp::Read { buf, response });
                }

                UringRequest::Write {
                    fd,
                    data,
                    offset,
                    response,
                } => {
                    let user_data = next_user_data;
                    next_user_data += 1;

                    // Submit write operation
                    let write_op = opcode::Write::new(
                        types::Fd(fd),
                        data.as_ptr(),
                        data.len() as u32,
                    )
                    .offset(offset)
                    .build()
                    .user_data(user_data);

                    // If SQ is full, submit what we have and retry
                    unsafe {
                        loop {
                            if ring.submission().push(&write_op).is_ok() {
                                break;
                            }
                            // SQ full, submit and retry
                            drop(ring.submission());
                            let _ = ring.submit();
                        }
                    }

                    // Track pending operation
                    pending_ops.insert(user_data, PendingOp::Write { response });
                }
            }
        }

        // Submit all pending operations
        if let Err(e) = ring.submit() {
            eprintln!("[io_uring] Worker {} submit error: {}", worker_id, e);
        }

        // Harvest completions
        if !pending_ops.is_empty() {
            if let Err(e) = ring.submit_and_wait(1) {
                eprintln!("[io_uring] Worker {} submit_and_wait error: {}", worker_id, e);
                thread::sleep(Duration::from_millis(1));
                continue;
            }
        } else {
            // No pending ops, block waiting for new requests
            if let Some(req) = rx.blocking_recv() {
                // Process this request in next iteration
                match req {
                    UringRequest::Read {
                        fd,
                        buf_size,
                        offset,
                        response,
                    } => {
                        let user_data = next_user_data;
                        next_user_data += 1;

                        let mut buf = vec![0u8; buf_size];
                        let read_op = opcode::Read::new(
                            types::Fd(fd),
                            buf.as_mut_ptr(),
                            buf.len() as u32,
                        )
                        .offset(offset)
                        .build()
                        .user_data(user_data);

                        unsafe {
                            loop {
                                if ring.submission().push(&read_op).is_ok() {
                                    break;
                                }
                                drop(ring.submission());
                                let _ = ring.submit();
                            }
                        }

                        pending_ops.insert(user_data, PendingOp::Read { buf, response });
                    }
                    UringRequest::Write {
                        fd,
                        data,
                        offset,
                        response,
                    } => {
                        let user_data = next_user_data;
                        next_user_data += 1;

                        let write_op = opcode::Write::new(
                            types::Fd(fd),
                            data.as_ptr(),
                            data.len() as u32,
                        )
                        .offset(offset)
                        .build()
                        .user_data(user_data);

                        unsafe {
                            loop {
                                if ring.submission().push(&write_op).is_ok() {
                                    break;
                                }
                                drop(ring.submission());
                                let _ = ring.submit();
                            }
                        }

                        pending_ops.insert(user_data, PendingOp::Write { response });
                    }
                }
            } else {
                // Channel closed, shutdown
                return Ok(());
            }
        }

        // Process all available completions
        for cqe in ring.completion() {
            let user_data = cqe.user_data();
            let result = cqe.result();

            if let Some(pending) = pending_ops.remove(&user_data) {
                match pending {
                    PendingOp::Read { mut buf, response } => {
                        if result < 0 {
                            let _ = response.send(Err(io::Error::from_raw_os_error(-result)));
                        } else {
                            buf.truncate(result as usize);
                            let _ = response.send(Ok(buf));
                        }
                    }
                    PendingOp::Write { response } => {
                        if result < 0 {
                            let _ = response.send(Err(io::Error::from_raw_os_error(-result)));
                        } else {
                            let _ = response.send(Ok(result as usize));
                        }
                    }
                }
            }
        }
    }
}

/// Get the global worker pool
pub fn global_worker() -> WorkerHandle {
    let pool = GLOBAL_WORKER_POOL.get_or_init(|| {
        WorkerPool::new().expect("Failed to create io_uring worker pool")
    });

    WorkerHandle { pool }
}
