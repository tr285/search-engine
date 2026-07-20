use crate::fetcher::Fetcher;
use crate::frontier::UrlFrontier;
use crate::parser::Parser;
use anyhow::Result;

pub struct CrawlerPipeline {
    frontier: UrlFrontier,
    fetcher: Fetcher,
}

impl CrawlerPipeline {
    pub fn new(user_agent: &str) -> Result<Self> {
        Ok(Self {
            frontier: UrlFrontier::new(),
            fetcher: Fetcher::new(user_agent)?,
        })
    }

    pub fn seed(&mut self, url: String) {
        self.frontier.enqueue(url);
    }

    /// Runs a simple sequential crawler loop for a maximum number of pages.
    pub async fn run_sequential(&mut self, max_pages: usize) -> Result<usize> {
        let mut pages_crawled = 0;

        while pages_crawled < max_pages {
            if let Some(url) = self.frontier.dequeue() {
                match self.fetcher.fetch(&url).await {
                    Ok(html) => {
                        let parsed = Parser::parse(&html, &url);
                        
                        // Enqueue discovered outlinks
                        for outlink in parsed.outlinks {
                            self.frontier.enqueue(outlink);
                        }

                        // In a full implementation, we'd send `parsed.text_content` to the Indexer here.
                        pages_crawled += 1;
                    }
                    Err(e) => {
                        log::warn!("Failed to fetch {}: {}", url, e);
                    }
                }
            } else {
                // Frontier is empty
                break;
            }
        }

        Ok(pages_crawled)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_pipeline_initialization() {
        let pipeline = CrawlerPipeline::new("TestBot");
        assert!(pipeline.is_ok());
    }
}
