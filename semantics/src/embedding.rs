/// The vector type representing dense embeddings.
pub type DenseVector = Vec<f32>;

/// Trait for converting text into a semantic dense vector representation.
pub trait Embedder {
    fn embed(&self, text: &str) -> DenseVector;
}

/// A mock embedder for development.
/// In production, this would wrap an ONNX model (e.g. MiniLM) or an API call to an Embedding Service.
pub struct MockEmbedder {
    dimension: usize,
}

impl MockEmbedder {
    pub fn new(dimension: usize) -> Self {
        Self { dimension }
    }
}

impl Embedder for MockEmbedder {
    fn embed(&self, _text: &str) -> DenseVector {
        // Return a zeroed vector of the correct dimension as a mock.
        vec![0.0; self.dimension]
    }
}
