/// Represents document statistics required for scoring.
#[derive(Debug, Clone, Default)]
pub struct DocumentStats {
    /// Number of tokens in the document for the field.
    pub doc_length: u32,
}

/// Represents corpus-level statistics required for scoring.
#[derive(Debug, Clone, Default)]
pub struct CollectionStats {
    /// Total number of documents in the collection.
    pub total_docs: u64,
    /// Average document length for the field.
    pub avg_doc_length: f64,
}

/// Trait for ranking algorithms.
pub trait Scorer {
    /// Score a document based on term frequency and statistics.
    ///
    /// # Arguments
    /// * `term_freq` - Frequency of the term in the document.
    /// * `doc_freq` - Number of documents containing the term.
    /// * `doc_stats` - Statistics for the specific document.
    /// * `coll_stats` - Statistics for the entire collection.
    fn score(
        &self,
        term_freq: u32,
        doc_freq: u64,
        doc_stats: &DocumentStats,
        coll_stats: &CollectionStats,
    ) -> f64;
}
