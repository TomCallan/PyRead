# Installing Tesseract OCR for PyRead

## What is Tesseract?

Tesseract is an open-source OCR (Optical Character Recognition) engine that can read text from images. PyRead uses it to extract text from scanned PDFs that have no embedded text layer.

## Do I Need It?

**You only need Tesseract if:**
- You want to process scanned PDFs (image-based PDFs with no text layer)
- You want to use the `--ocr` flag with PyRead

**You DON'T need it for:**
- Regular PDFs with text layers (most PDFs)
- EPUB, HTML, or TXT files
- Standard document processing

## Installation Instructions

### Windows

**Option 1: Official Installer (Recommended)**

1. Download the installer from:
   https://github.com/UB-Mannheim/tesseract/wiki

2. Run the installer (tesseract-ocr-w64-setup-*.exe)

3. **Important:** During installation, note the installation path
   (default: `C:\Program Files\Tesseract-OCR`)

4. Add Tesseract to your PATH:
   - Open System Properties → Advanced → Environment Variables
   - Under "System variables", find "Path"
   - Click "Edit" → "New"
   - Add: `C:\Program Files\Tesseract-OCR`
   - Click OK on all dialogs

5. Verify installation:
   ```powershell
   tesseract --version
   ```

**Option 2: Using Chocolatey**

```powershell
choco install tesseract
```

### macOS

**Using Homebrew (Recommended):**

```bash
brew install tesseract
```

**Verify installation:**

```bash
tesseract --version
```

### Linux

**Debian/Ubuntu:**

```bash
sudo apt-get update
sudo apt-get install tesseract-ocr
```

**Fedora:**

```bash
sudo dnf install tesseract
```

**Arch Linux:**

```bash
sudo pacman -S tesseract
```

**Verify installation:**

```bash
tesseract --version
```

## Testing After Installation

Once Tesseract is installed, test it with PyRead:

```bash
# Test with the scanned PDF sample
python pyread.py test_samples/quantum_cafe_scanned.pdf --ocr -v

# Expected output: Successful text extraction via OCR
```

## Troubleshooting

### "tesseract is not installed or it's not in your PATH"

**On Windows:**
1. Verify Tesseract is installed: Check if `C:\Program Files\Tesseract-OCR\tesseract.exe` exists
2. Add to PATH (see Windows installation instructions above)
3. Restart your terminal/command prompt
4. Test: `tesseract --version`

**On macOS/Linux:**
1. Reinstall Tesseract using package manager
2. Check PATH: `echo $PATH | grep tesseract`
3. Test: `which tesseract`

### OCR is slow

This is normal! OCR is computationally intensive:
- **Expected:** 2-3 seconds per page at 300 DPI
- **Tips:** 
  - Use fewer workers (`-w 2` instead of `-w 8`) for OCR jobs
  - Be patient with large scanned documents
  - Consider pre-processing images for better quality

### Poor OCR quality

**Factors affecting quality:**
1. **Image resolution:** 300 DPI is recommended
2. **Image quality:** Clear, high-contrast images work best
3. **Font:** Standard fonts work better than decorative ones
4. **Language:** May need language packs for non-English text

**Install language packs (optional):**

```bash
# Windows: Download from Tesseract GitHub releases
# macOS:
brew install tesseract-lang

# Linux:
sudo apt-get install tesseract-ocr-[language]
# Example: tesseract-ocr-fra (French), tesseract-ocr-deu (German)
```

## Using OCR with PyRead

### Basic Usage

```bash
# Single scanned PDF
python pyread.py scanned_document.pdf --ocr

# Batch processing with OCR
python pyread.py scanned_docs/ -o output/ -r --ocr

# OCR with verbose output (see progress)
python pyread.py scanned.pdf --ocr -v
```

### Performance Tips

```bash
# Use fewer workers for OCR (it's CPU/memory intensive)
python pyread.py scanned_docs/ --ocr -w 2

# Process one file at a time if you have limited resources
python pyread.py huge_scan.pdf --ocr -v
```

### Mixed Documents

If you have a mix of regular PDFs and scanned PDFs:

```bash
# PyRead will automatically:
# 1. Try fast extraction (pypdfium2, PyMuPDF)
# 2. Fall back to OCR only if needed (when --ocr is enabled)
python pyread.py mixed_docs/ -o output/ -r --ocr -v
```

## Alternative: Use Regular PDFs

If OCR is too slow or you can't install Tesseract:

1. **Convert scanned PDFs to text-layer PDFs** using:
   - Adobe Acrobat (commercial)
   - Online OCR services (OCR.space, etc.)
   - ABBYY FineReader (commercial)

2. Then use PyRead normally (no --ocr flag needed)

## Summary

- ✅ **Install once:** Tesseract is a system-level installation
- ✅ **Use when needed:** Only for scanned/image-based PDFs
- ✅ **Optional:** Most PDFs don't need OCR
- ✅ **Works everywhere:** Windows, macOS, Linux support

---

**Need help?** Check the [PyRead README](../README.md#troubleshooting) or the [Tesseract documentation](https://github.com/tesseract-ocr/tesseract).
