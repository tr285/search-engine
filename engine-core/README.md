# Engine Core (`engine-core`)

The `engine-core` module is the bedrock of our enterprise search engine. It implements a highly optimized, strictly typed storage engine capable of handling billions of documents. 

## System Design

The storage engine follows an immutable segment architecture similar to Lucene. An index is composed of multiple segments, each containing:
1. **Schema Definitions:** Strongly typed field definitions (Text, I64, F64, Bytes, Vector).
2. **Forward Index (Document Store):** Row-oriented, compressed (LZ4) storage for retrieving actual document contents quickly during the fetch phase. Uses memory mapping (`mmap`) to avoid copying data into user space.
3. **Inverted Index:** 
   - **Term Dictionary:** Trie/FST for fast term lookups.
   - **Postings Lists:** Uses `RoaringBitmap` for extremely fast unions, intersections, and differences on document IDs.

## Data Structures

- `Document`: A dynamic representation of a row, containing a collection of fields and values.
- `Schema`: Defines what fields exist in the index and how they are indexed (e.g., stored vs. indexed vs. vectorized).
- `Segment`: An immutable standalone index chunk.
- `SegmentReader` & `SegmentWriter`: API to read from and write to segments.

## Performance Optimizations
- **Zero-Copy Deserialization:** Where possible, structs refer directly to memory-mapped buffers.
- **Roaring Bitmaps:** Highly optimized SIMD-accelerated bitsets for integer sets.
- **LZ4 Compression:** Balances compression ratio with very high decompression speed for forward index storage.

## Folder Structure
```
src/
├── lib.rs
├── schema.rs      # Schema definition and Document representation
├── index.rs       # Inverted index components (Dictionary, Postings)
├── storage.rs     # Mmap-backed storage layers (SegmentWriter, SegmentReader)
├── vector.rs      # HNSW traits and structures
└── analysis.rs    # Tokenization and stemming pipelines
```
