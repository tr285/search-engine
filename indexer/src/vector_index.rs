pub use engine_core::vector::{HnswIndex, DistanceMetric, HnswNode};

// The trait isn't strictly necessary anymore if we use HnswIndex directly,
// but we keep it for architecture compatibility if we want to swap implementations.
pub trait VectorIndex {
    fn add_vector(&mut self, doc_id: u32, vector: Vec<f32>);
    fn search(&self, query: &[f32], k: usize) -> Vec<(u32, f32)>;
}

// Since HnswIndex is already a robust vector index, we can just use it directly,
// but we'll wrap it to satisfy the existing Segment architecture.
