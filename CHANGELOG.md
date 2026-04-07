# PyRead Changelog

All notable changes to PyRead will be documented in this file.

## [1.1.0] - 2024-04-07

### Added
- **Automatic File Versioning**: PyRead now creates versioned output files (e.g., `document_v2.txt`, `document_v3.txt`) instead of skipping when output already exists
  - New `OutputManager.get_versioned_path()` method to find next available version number
  - Supports up to 1000 versions (safety limit)
  - Works seamlessly in both single-file and batch processing modes
  
- **Enhanced OutputManager API**: `write_text()` now returns 3-tuple instead of 2-tuple
  - Old: `success, error = write_text(path, text, overwrite)`
  - New: `success, error, actual_path = write_text(path, text, overwrite, auto_version)`
  - `actual_path` shows the final path used (may be versioned)
  
- **New Documentation**:
  - `VERSIONING.md` - Complete guide to automatic versioning feature
  - Updated `README.md` with versioning behavior
  - Updated `EXAMPLES.md` with versioning scenarios
  
- **Enhanced Testing**:
  - 4 new unit tests for versioning logic
  - Tests for `get_versioned_path()`, auto-versioning, and overwrite mode
  - UTF-8 console output fix for Windows tests

### Changed
- **Default Behavior**: Files are now versioned by default instead of being skipped
  - Before: Existing files were skipped (required `--overwrite` to replace)
  - After: Versioned files created automatically (use `--overwrite` to replace)
  - This prevents accidental data loss and makes iterative testing easier

- **CLI Help Text**: Updated to reflect new versioning behavior
  - `--overwrite` description now mentions "instead of versioning"
  - Main docstring explains default versioning behavior

### Migration Notes
- **For Users**: No action needed! New behavior is more convenient
  - Just run PyRead again to create versioned outputs
  - Use `--overwrite` if you want the old "replace" behavior
  
- **For Developers**: `OutputManager.write_text()` now returns 3-tuple
  - Update code to handle new return value: `success, error, actual_path`
  - To disable versioning: `write_text(path, text, overwrite=False, auto_version=False)`

## [1.0.0] - 2024-04-07

### Initial Release
- Fast PDF extraction using pypdfium2 with intelligent fallback to PyMuPDF
- Optional OCR support for scanned PDFs via pytesseract
- Multi-format support: PDF, EPUB, TXT, HTML
- Clean UTF-8 output with NFKC normalization and ftfy encoding repair
- Parallel batch processing with progress bars
- Directory structure preservation in batch mode
- Robust error handling - never crashes on corrupt files
- Beautiful CLI with Typer and Rich
- Comprehensive documentation and test suite

### Core Features
- **Text Cleaning Pipeline**:
  - ftfy mojibake repair
  - NFKC Unicode normalization
  - BOM and control character removal
  - Whitespace normalization
  - Optional ASCII forcing
  
- **PDF Processing**:
  - Primary: pypdfium2 (fastest)
  - Fallback: PyMuPDF (better layout handling)
  - OCR: pytesseract (for scanned documents)
  - Page-by-page processing for low memory usage
  
- **Format Support**:
  - PDF: pypdfium2 / PyMuPDF / OCR
  - EPUB: PyMuPDF / ebooklib
  - HTML: BeautifulSoup4 with lxml
  - TXT: Encoding detection (UTF-8 → chardet → Latin-1)
  
- **CLI Options**:
  - `--output-dir` - Custom output directory
  - `--recursive` - Process directories recursively
  - `--workers` - Parallel processing (1-32 workers)
  - `--ocr` - Enable OCR for scanned PDFs
  - `--overwrite` - Replace existing files
  - `--force-ascii` - Strip non-ASCII characters
  - `--verbose` - Enable debug logging
  - `--log-file` - Save logs to file

### Documentation
- README.md - Main documentation with examples
- INSTALL.md - Installation guide
- QUICKSTART.md - 5-minute getting started
- EXAMPLES.md - Real-world usage examples
- PROJECT_SUMMARY.md - Architecture and design decisions
- Comprehensive test suite with realistic test files

### Testing
- "The Quantum Café" test file suite with 5 challenging files
- Multi-language Unicode testing (10+ languages)
- Scanned PDF with OCR requirements
- Complex PDF with varied layouts
- HTML with nested structure
- EPUB with multi-chapter content
- TXT with encoding challenges

---

## Version Format

PyRead uses semantic versioning: `MAJOR.MINOR.PATCH`

- **MAJOR**: Breaking changes to API or CLI
- **MINOR**: New features, backward compatible
- **PATCH**: Bug fixes, backward compatible

## Links

- Repository: (Add your repository URL here)
- Issues: (Add your issues URL here)
- Documentation: See README.md
