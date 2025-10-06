mod buffer;
mod error;
mod file;
mod worker;

use pyo3::prelude::*;
use pyo3::types::PyBytes;
use pyo3_asyncio::tokio::future_into_py;
use std::path::PathBuf;
use std::sync::Arc;
use tokio::sync::Mutex;

use crate::error::Error;
use crate::file::{AsyncFile as RustAsyncFile, Mode};

/// Python wrapper for AsyncFile
#[pyclass]
struct AsyncFile {
    file: Arc<Mutex<Option<RustAsyncFile>>>,
}

#[pymethods]
impl AsyncFile {
    /// Read file contents
    fn read<'p>(&self, py: Python<'p>, size: Option<usize>) -> PyResult<&'p PyAny> {
        let file = self.file.clone();

        future_into_py(py, async move {
            let mut file_guard = file.lock().await;
            let file_ref = file_guard.as_mut().ok_or(Error::FileClosed)?;
            let data = file_ref.read(size).await.map_err(|e| PyErr::from(e))?;
            drop(file_guard);

            Python::with_gil(|py| {
                let bytes = PyBytes::new(py, &data);
                Ok(bytes.to_object(py))
            })
        })
    }

    /// Write data to file
    fn write<'p>(&self, py: Python<'p>, data: Vec<u8>) -> PyResult<&'p PyAny> {
        let file = self.file.clone();

        future_into_py(py, async move {
            let mut file_guard = file.lock().await;
            let file_ref = file_guard.as_mut().ok_or(Error::FileClosed)?;
            let n = file_ref.write(&data).await.map_err(|e| PyErr::from(e))?;
            drop(file_guard);
            Ok(n)
        })
    }

    /// Flush file to disk
    fn flush<'p>(&self, py: Python<'p>) -> PyResult<&'p PyAny> {
        let file = self.file.clone();

        future_into_py(py, async move {
            let mut file_guard = file.lock().await;
            let file_ref = file_guard.as_mut().ok_or(Error::FileClosed)?;
            file_ref.flush().await.map_err(|e| PyErr::from(e))?;
            drop(file_guard);
            Ok::<_, PyErr>(())
        })
    }

    /// Close the file
    fn close<'p>(&self, py: Python<'p>) -> PyResult<&'p PyAny> {
        let file = self.file.clone();

        future_into_py(py, async move {
            let mut file_guard = file.lock().await;
            if let Some(mut f) = file_guard.take() {
                f.close().await.map_err(|e| PyErr::from(e))?;
            }
            Ok::<_, PyErr>(())
        })
    }

    /// Check if file is closed
    fn is_closed<'p>(&self, py: Python<'p>) -> PyResult<&'p PyAny> {
        let file = self.file.clone();

        future_into_py(py, async move {
            let file_guard = file.lock().await;
            Ok(file_guard.as_ref().map_or(true, |f| f.is_closed()))
        })
    }

    /// Async context manager entry
    fn __aenter__<'p>(slf: PyRef<'p, Self>, py: Python<'p>) -> PyResult<&'p PyAny> {
        let obj = slf.into_py(py);
        future_into_py(py, async move { Ok::<_, PyErr>(obj) })
    }

    /// Async context manager exit
    fn __aexit__<'p>(
        &self,
        py: Python<'p>,
        _exc_type: &PyAny,
        _exc_val: &PyAny,
        _exc_tb: &PyAny,
    ) -> PyResult<&'p PyAny> {
        let file = self.file.clone();

        future_into_py(py, async move {
            let mut file_guard = file.lock().await;
            if let Some(mut f) = file_guard.take() {
                f.close().await.map_err(|e| PyErr::from(e))?;
            }
            Ok::<_, PyErr>(())
        })
    }
}

/// Open a file asynchronously
#[pyfunction]
fn open<'p>(py: Python<'p>, path: String, mode: Option<String>) -> PyResult<&'p PyAny> {
    let path_buf = PathBuf::from(path);
    let mode_str = mode.unwrap_or_else(|| "r".to_string());
    let mode_parsed = Mode::from_str(&mode_str)?;

    future_into_py(py, async move {
        let file = RustAsyncFile::open_path(path_buf, mode_parsed)
            .await
            .map_err(|e| PyErr::from(e))?;

        Python::with_gil(|py| {
            Ok(AsyncFile {
                file: Arc::new(Mutex::new(Some(file))),
            }
            .into_py(py))
        })
    })
}

#[pymodule]
fn _core(_py: Python, m: &PyModule) -> PyResult<()> {
    m.add_class::<AsyncFile>()?;
    m.add_function(wrap_pyfunction!(open, m)?)?;
    Ok(())
}
