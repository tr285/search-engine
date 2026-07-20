use std::time::{SystemTime, UNIX_EPOCH};

/// Represents a time-sensitive document (e.g., a news article or tweet).
#[derive(Debug, Clone)]
pub struct NewsArticle {
    pub url: String,
    pub headline: String,
    pub published_at: u64, // Unix timestamp in seconds
}

/// Specialized trait for News search.
pub trait NewsSearch {
    /// Retrieves articles published within the last `seconds`.
    fn get_recent_articles(&self, seconds: u64) -> Vec<NewsArticle>;
}

/// Computes a time-decay freshness multiplier (0.0 to 1.0).
pub fn compute_freshness_score(published_at: u64, half_life_seconds: f64) -> f64 {
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_secs();
        
    if published_at > now {
        return 1.0; // Future? Bound to 1.0
    }
    
    let age_seconds = (now - published_at) as f64;
    // Exponential decay: score = 0.5 ^ (age / half_life)
    (0.5_f64).powf(age_seconds / half_life_seconds)
}
