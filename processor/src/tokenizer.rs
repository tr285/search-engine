/// Represents a single token extracted from a document.
#[derive(Debug, PartialEq, Clone)]
pub struct Token {
    pub text: String,
    pub position: usize,
}

/// Tokenizer trait defining how text is split into tokens.
pub trait Tokenizer {
    fn tokenize(&self, text: &str) -> Vec<Token>;
}

/// A basic whitespace tokenizer.
pub struct WhitespaceTokenizer;

impl Tokenizer for WhitespaceTokenizer {
    fn tokenize(&self, text: &str) -> Vec<Token> {
        text.split_whitespace()
            .enumerate()
            .map(|(position, word)| Token {
                // Strip basic punctuation from edges
                text: word.trim_matches(|c: char| !c.is_alphanumeric()).to_string(),
                position,
            })
            .filter(|t| !t.text.is_empty())
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_whitespace_tokenizer() {
        let tokenizer = WhitespaceTokenizer;
        let tokens = tokenizer.tokenize("Hello, world! This is a test.");
        
        assert_eq!(tokens.len(), 6);
        assert_eq!(tokens[0].text, "Hello");
        assert_eq!(tokens[1].text, "world");
        assert_eq!(tokens[5].text, "test");
    }
}
