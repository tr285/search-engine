use anyhow::{Context, Result};
use std::time::Duration;

/// An asynchronous web fetcher powered by `reqwest`.
pub struct Fetcher {
    client: reqwest::Client,
}

impl Fetcher {
    /// Creates a new fetcher with a configured user agent and timeout.
    pub fn new(user_agent: &str) -> Result<Self> {
        let client = reqwest::Client::builder()
            .user_agent(user_agent)
            .timeout(Duration::from_secs(10))
            .build()
            .context("Failed to build reqwest client")?;

        Ok(Self { client })
    }

    /// Fetches a URL and returns its raw HTML content.
    pub async fn fetch(&self, url: &str) -> Result<String> {
        log::info!("Fetching: {}", url);
        
        let response = self.client
            .get(url)
            .send()
            .await
            .with_context(|| format!("Failed to send GET request to {}", url))?;
            
        let status = response.status();
        if !status.is_success() {
            anyhow::bail!("Server returned error status: {}", status);
        }

        let html = response
            .text()
            .await
            .context("Failed to read response body as text")?;

        Ok(html)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn test_real_network_fetch() {
        let fetcher = Fetcher::new("RustSearchEngine/0.1").unwrap();
        let result = fetcher.fetch("https://example.com").await;
        
        assert!(result.is_ok());
        let html = result.unwrap();
        assert!(html.contains("<title>Example Domain</title>"));
    }
}
