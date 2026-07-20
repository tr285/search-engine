use scraper::{Html, Selector};
use url::Url;

/// The HTML Parser powered by `scraper`.
pub struct Parser;

/// The result of parsing a webpage.
#[derive(Debug, PartialEq, Clone)]
pub struct ParsedPage {
    /// Extracted plain text from the HTML, ready for indexing.
    pub text_content: String,
    /// Extracted absolute hyper-links (URLs) to feed back into the URL Frontier.
    pub outlinks: Vec<String>,
}

impl Parser {
    /// Parses raw HTML into indexable text and extracts absolute outlinks.
    pub fn parse(html: &str, base_url: &str) -> ParsedPage {
        let document = Html::parse_document(html);
        
        // 1. Extract Text Content (naive extraction of text nodes)
        // In a real system, we would exclude <script> and <style> tags here.
        let text_content = document.root_element().text().collect::<Vec<_>>().join(" ");
        let clean_text = text_content.split_whitespace().collect::<Vec<_>>().join(" ");

        // 2. Extract Outlinks
        let mut outlinks = Vec::new();
        if let Ok(selector) = Selector::parse("a[href]") {
            let base = Url::parse(base_url).ok();

            for element in document.select(&selector) {
                if let Some(href) = element.value().attr("href") {
                    // Try to resolve relative URLs against the base URL
                    if let Some(ref base_uri) = base {
                        if let Ok(resolved_url) = base_uri.join(href) {
                            // Only keep HTTP/HTTPS links
                            if resolved_url.scheme() == "http" || resolved_url.scheme() == "https" {
                                outlinks.push(resolved_url.to_string());
                            }
                        }
                    } else if href.starts_with("http") {
                        outlinks.push(href.to_string());
                    }
                }
            }
        }

        ParsedPage {
            text_content: clean_text,
            outlinks,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_scraper_parser() {
        let html = r#"
            <html>
                <body>
                    <h1>Welcome</h1>
                    <p>This is a test.</p>
                    <a href="https://example.com/about">About</a>
                    <a href="/contact">Contact</a>
                </body>
            </html>
        "#;
        
        let parsed = Parser::parse(html, "https://example.com");
        
        assert!(parsed.text_content.contains("Welcome"));
        assert!(parsed.text_content.contains("This is a test."));
        
        assert_eq!(parsed.outlinks.len(), 2);
        assert_eq!(parsed.outlinks[0], "https://example.com/about");
        assert_eq!(parsed.outlinks[1], "https://example.com/contact"); // Relative link resolved
    }
}
