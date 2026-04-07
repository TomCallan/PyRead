# PyRead - Quick Start Guide

Get started with PyRead in 5 minutes.

## Installation

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Test installation
python pyread.py --help
```

## Your First Conversion

```bash
# Create a test file
echo "Hello, PyRead!" > test.txt

# Convert it
python pyread.py test.txt

# Check the output
cat test.txt  # or: type test.txt (Windows)
```

## Common Commands

```bash
# Single file
python pyread.py document.pdf

# Entire directory
python pyread.py ./documents/ --output-dir ./text/ -r

# With OCR for scanned PDFs
python pyread.py scanned.pdf --ocr

# Fast parallel processing
python pyread.py ./large_batch/ -w 8 -r
```

## What It Does

PyRead converts documents to **clean, standardized plain text**:

- ✅ Removes extra whitespace
- ✅ Normalizes Unicode
- ✅ Fixes encoding issues
- ✅ Preserves paragraph structure
- ✅ Handles multiple formats (PDF, EPUB, HTML, TXT)

## Next Steps

- Read the full [README](README.md) for all features
- Check [EXAMPLES](EXAMPLES.md) for real-world use cases
- See [INSTALL](INSTALL.md) for troubleshooting

---

**That's it! You're ready to convert documents.**
