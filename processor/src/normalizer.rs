use crate::tokenizer::Token;
use std::collections::HashSet;

/// Trait for normalizing tokens (e.g., lowercasing, stemming, stopword removal).
pub trait Normalizer {
    fn normalize(&self, tokens: Vec<Token>) -> Vec<Token>;
}

/// Normalizer that converts all tokens to lowercase.
pub struct LowercaseNormalizer;

impl Normalizer for LowercaseNormalizer {
    fn normalize(&self, tokens: Vec<Token>) -> Vec<Token> {
        tokens.into_iter().map(|mut t| {
            t.text = t.text.to_lowercase();
            t
        }).collect()
    }
}

/// Normalizer that removes common stop words.
pub struct StopWordNormalizer {
    stop_words: HashSet<String>,
}

impl StopWordNormalizer {
    pub fn new(words: &[&str]) -> Self {
        let stop_words: HashSet<String> = words.iter().map(|s| s.to_string()).collect();
        Self { stop_words }
    }
}

impl Normalizer for StopWordNormalizer {
    fn normalize(&self, tokens: Vec<Token>) -> Vec<Token> {
        tokens.into_iter()
              .filter(|t| !self.stop_words.contains(&t.text))
              .collect()
    }
}

/// A pipeline of normalizers.
pub struct NormalizerPipeline {
    normalizers: Vec<Box<dyn Normalizer>>,
}

impl NormalizerPipeline {
    pub fn new() -> Self {
        Self { normalizers: Vec::new() }
    }
    
    pub fn add(&mut self, normalizer: Box<dyn Normalizer>) {
        self.normalizers.push(normalizer);
    }
}

impl Normalizer for NormalizerPipeline {
    fn normalize(&self, mut tokens: Vec<Token>) -> Vec<Token> {
        for normalizer in &self.normalizers {
            tokens = normalizer.normalize(tokens);
        }
        tokens
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_normalizer_pipeline() {
        let mut pipeline = NormalizerPipeline::new();
        pipeline.add(Box::new(LowercaseNormalizer));
        pipeline.add(Box::new(StopWordNormalizer::new(&["is", "a", "the"])));
        
        let tokens = vec![
            Token { text: "The".to_string(), position: 0 },
            Token { text: "Quick".to_string(), position: 1 },
            Token { text: "Is".to_string(), position: 2 },
        ];
        
        let normalized = pipeline.normalize(tokens);
        assert_eq!(normalized.len(), 1);
        assert_eq!(normalized[0].text, "quick");
    }
}
