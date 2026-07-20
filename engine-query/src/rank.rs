use crate::score::{CollectionStats, DocumentStats, Scorer};

/// TF-IDF (Term Frequency-Inverse Document Frequency) Scorer.
pub struct TfIdf;

impl Scorer for TfIdf {
    fn score(
        &self,
        term_freq: u32,
        doc_freq: u64,
        _doc_stats: &DocumentStats,
        coll_stats: &CollectionStats,
    ) -> f64 {
        if term_freq == 0 || doc_freq == 0 {
            return 0.0;
        }
        
        let tf = 1.0 + (term_freq as f64).log10();
        let idf = ((coll_stats.total_docs as f64) / (doc_freq as f64)).log10();
        
        tf * idf
    }
}

/// BM25 Scorer.
pub struct Bm25 {
    /// Term frequency saturation parameter (usually 1.2 to 2.0)
    pub k1: f64,
    /// Length normalization parameter (usually 0.75)
    pub b: f64,
}

impl Default for Bm25 {
    fn default() -> Self {
        Self { k1: 1.2, b: 0.75 }
    }
}

impl Scorer for Bm25 {
    fn score(
        &self,
        term_freq: u32,
        doc_freq: u64,
        doc_stats: &DocumentStats,
        coll_stats: &CollectionStats,
    ) -> f64 {
        if term_freq == 0 || doc_freq == 0 {
            return 0.0;
        }

        let tf = term_freq as f64;
        let idf = (((coll_stats.total_docs - doc_freq) as f64 + 0.5) / (doc_freq as f64 + 0.5) + 1.0).ln();
        
        let len_norm = if coll_stats.avg_doc_length > 0.0 {
            doc_stats.doc_length as f64 / coll_stats.avg_doc_length
        } else {
            1.0
        };
        
        let numerator = tf * (self.k1 + 1.0);
        let denominator = tf + self.k1 * (1.0 - self.b + self.b * len_norm);
        
        idf * (numerator / denominator)
    }
}

/// Reciprocal Rank Fusion (RRF).
/// Useful for combining scores from different retrieval methods (e.g., BM25 + Vector Search).
pub fn reciprocal_rank_fusion(ranks: &[u32], k: u32) -> f64 {
    ranks.iter().map(|&rank| 1.0 / (k as f64 + rank as f64)).sum()
}
