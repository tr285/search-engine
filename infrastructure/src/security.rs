/// Security stub for managing Authentication and TLS across the distributed system.
pub struct SecurityContext {
    pub tls_enabled: bool,
    auth_tokens: Vec<String>,
}

impl SecurityContext {
    pub fn new(tls_enabled: bool) -> Self {
        Self {
            tls_enabled,
            auth_tokens: Vec::new(),
        }
    }

    pub fn register_token(&mut self, token: &str) {
        self.auth_tokens.push(token.to_string());
    }

    pub fn authenticate(&self, token: &str) -> bool {
        self.auth_tokens.contains(&token.to_string())
    }
}
