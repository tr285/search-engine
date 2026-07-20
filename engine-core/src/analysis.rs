use rust_stemmers::{Algorithm, Stemmer};
use regex::Regex;

pub struct Tokenizer {
    regex: Regex,
    stemmer: Stemmer,
    stop_words: Vec<String>,
}

impl Tokenizer {
    pub fn new() -> Self {
        // Regex matches alphabetic sequences
        let regex = Regex::new(r"[a-zA-Z]+").unwrap();
        // English stemmer
        let stemmer = Stemmer::create(Algorithm::English);
        // Simple stop words list
        let stop_words = vec![
            "a", "an", "and", "are", "as", "at", "be", "by", "for", 
            "from", "has", "he", "in", "is", "it", "its", "of", 
            "on", "that", "the", "to", "was", "were", "will", "with"
        ].into_iter().map(String::from).collect();

        Self {
            regex,
            stemmer,
            stop_words,
        }
    }

    /// Tokenizes the input text, converting to lowercase, removing punctuation, 
    /// removing stop words, and applying snowball stemming.
    pub fn tokenize(&self, text: &str) -> Vec<String> {
        self.regex.find_iter(text)
            .map(|m| m.as_str().to_lowercase())
            .filter(|token| !self.stop_words.contains(token))
            .map(|token| self.stemmer.stem(&token).to_string())
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_tokenizer() {
        let tokenizer = Tokenizer::new();
        let text = "The quick brown foxes are jumping over the lazy dogs!";
        let tokens = tokenizer.tokenize(text);
        
        // "the" and "are" are stop words
        // "foxes" stems to "fox", "jumping" stems to "jump", "dogs" stems to "dog"
        assert_eq!(
            tokens,
            vec!["quick", "brown", "fox", "jump", "over", "lazi", "dog"]
        );
    }
}
