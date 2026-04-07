# PyRead Installation Guide

## Quick Install

```bash
# Install dependencies
pip install -r requirements.txt

# Test the installation
python pyread.py --help
```

## Detailed Installation

### 1. Python Version

Ensure you have Python 3.10 or higher:

```bash
python --version
# Should output: Python 3.10.x or higher
```

### 2. Install Core Dependencies

```bash
pip install -r requirements.txt
```

### 3. Install Optional Dependencies

#### For OCR Support (Scanned PDFs)

**Install Python packages:**
```bash
pip install pytesseract Pillow
```

**Install Tesseract OCR Engine:**

- **Windows**: Download installer from [UB-Mannheim/tesseract](https://github.com/UB-Mannheim/tesseract/wiki)
- **macOS**: `brew install tesseract`
- **Linux**: `sudo apt-get install tesseract-ocr`

Verify installation:
```bash
tesseract --version
```

### 4. Platform-Specific Notes

#### Windows

The `python-magic` library requires additional binaries:

```bash
pip install python-magic-bin
```

This is already included in requirements.txt with the platform marker.

#### Linux

You may need to install `libmagic`:

```bash
# Debian/Ubuntu
sudo apt-get install libmagic1

# Fedora
sudo dnf install file-libs

# Arch
sudo pacman -S file
```

#### macOS

Install libmagic via Homebrew:

```bash
brew install libmagic
```

## Installation as a Package

To install PyRead as a command-line tool:

```bash
# From the project directory
pip install -e .

# Now you can use 'pyread' from anywhere
pyread --help
```

## Verify Installation

Run the test suite:

```bash
python test_pyread.py
```

Test with a sample file:

```bash
# Create a test file
echo "Hello, World!" > test.txt

# Convert it
python pyread.py test.txt

# Check output
cat test.txt
```

## Troubleshooting

### ImportError: No module named 'pypdfium2'

```bash
pip install pypdfium2
```

### python-magic errors on Windows

```bash
pip install python-magic-bin
```

### Tesseract not found (for OCR)

Make sure Tesseract is installed and in your PATH:
- Windows: Add Tesseract installation directory to PATH
- macOS/Linux: Should work after installing via package manager

### Permission errors

On Linux/macOS, you may need to use `--user` flag:

```bash
pip install --user -r requirements.txt
```

## Minimal Installation (No OCR)

If you don't need OCR support:

```bash
# Install only core dependencies
pip install pypdfium2 pymupdf python-magic ftfy chardet typer rich beautifulsoup4 lxml ebooklib

# Skip pytesseract and Pillow
```

## Development Installation

For contributing or development:

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Install pre-commit hooks (optional)
pip install pre-commit
pre-commit install
```

## Upgrading

To upgrade PyRead and its dependencies:

```bash
pip install --upgrade -r requirements.txt
```

## Uninstallation

```bash
# If installed as package
pip uninstall pyread

# Remove dependencies (optional)
pip uninstall -r requirements.txt
```

---

**Need help?** Check the [README](README.md) or open an issue.
