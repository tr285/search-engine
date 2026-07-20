/// Represents multimedia content like Images or Videos.
#[derive(Debug, Clone)]
pub struct MediaAsset {
    pub url: String,
    pub media_type: MediaType,
    pub alt_text: Option<String>,
    pub dominant_colors: Vec<String>,
}

#[derive(Debug, Clone, PartialEq)]
pub enum MediaType {
    Image,
    Video,
    Audio,
}

/// A specialized index trait for searching multimedia.
pub trait MultimediaSearch {
    fn search_by_color(&self, color_hex: &str) -> Vec<MediaAsset>;
    fn search_by_alt_text(&self, query: &str) -> Vec<MediaAsset>;
}
