use std::sync::atomic::{AtomicU64, Ordering};

/// Stub for a Metrics registry (like Prometheus).
#[derive(Debug, Default)]
pub struct MetricsRegistry {
    pub requests_total: AtomicU64,
    pub errors_total: AtomicU64,
}

impl MetricsRegistry {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn inc_requests(&self) {
        self.requests_total.fetch_add(1, Ordering::Relaxed);
    }

    pub fn inc_errors(&self) {
        self.errors_total.fetch_add(1, Ordering::Relaxed);
    }
    
    pub fn export_metrics(&self) -> String {
        format!(
            "search_requests_total {}\nsearch_errors_total {}",
            self.requests_total.load(Ordering::Relaxed),
            self.errors_total.load(Ordering::Relaxed)
        )
    }
}
