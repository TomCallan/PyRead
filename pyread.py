#!/usr/bin/env python3
"""
PyRead: Production-Ready Document to Plain Text Converter

A fast, accurate, and maintainable CLI utility that converts documents
(PDF, EPUB, TXT, HTML) to standardized, clean plain text.

Features:
- Lightning-fast PDF extraction (pypdfium2 primary, PyMuPDF fallback)
- Clean UTF-8 output with NFKC normalization
- Batch processing with parallel workers
- Optional OCR for scanned PDFs
- Robust error handling

Usage:
    pyread document.pdf
    pyread input_dir/ --output-dir output/ --recursive
    pyread scanned.pdf --ocr
    pyread docs/ --workers 4 --verbose

Author: PyRead
Version: 1.0.0
Python: 3.10+
"""

import sys
import re
import unicodedata
from pathlib import Path
from typing import Protocol, Optional, List, Dict, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from enum import Enum
import logging

# Third-party imports
import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.logging import RichHandler
import ftfy
import chardet

# Optional imports with graceful fallbacks
try:
    import pypdfium2 as pdfium
    HAS_PYPDFIUM = True
except ImportError:
    HAS_PYPDFIUM = False

try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

try:
    import magic
    HAS_MAGIC = True
except ImportError:
    HAS_MAGIC = False

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False

try:
    import ebooklib
    from ebooklib import epub
    HAS_EBOOKLIB = True
except ImportError:
    HAS_EBOOKLIB = False

try:
    import pytesseract
    from PIL import Image
    HAS_OCR = True
except ImportError:
    HAS_OCR = False


# ============================================================================
# CONSTANTS AND CONFIGURATION
# ============================================================================

console = Console()
app = typer.Typer(help="Convert documents to clean plain text")

SUPPORTED_EXTENSIONS = {
    'pdf', 'epub', 'txt', 'text', 'html', 'htm'
}

# Control characters to remove (except newline, tab, carriage return)
CONTROL_CHARS = ''.join(
    chr(i) for i in range(32) if i not in (9, 10, 13)
) + ''.join(chr(i) for i in range(127, 160))
CONTROL_CHAR_RE = re.compile(f'[{re.escape(CONTROL_CHARS)}]')

# Zero-width and invisible characters
ZERO_WIDTH_CHARS = '\u200b\u200c\u200d\ufeff'
ZERO_WIDTH_RE = re.compile(f'[{re.escape(ZERO_WIDTH_CHARS)}]')

# Multiple whitespace patterns
MULTI_SPACE_RE = re.compile(r'[ \t]+')
MULTI_NEWLINE_RE = re.compile(r'\n{3,}')


# ============================================================================
# DATA STRUCTURES
# ============================================================================

class FileFormat(str, Enum):
    """Supported file formats"""
    PDF = "pdf"
    EPUB = "epub"
    TXT = "txt"
    HTML = "html"
    UNKNOWN = "unknown"


@dataclass
class ExtractionResult:
    """Result of text extraction from a document"""
    success: bool
    text: str = ""
    error: Optional[str] = None
    warnings: List[str] = None
    metadata: Dict[str, any] = None

    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class ProcessingStats:
    """Statistics for batch processing"""
    total: int = 0
    successful: int = 0
    failed: int = 0
    skipped: int = 0
    errors: List[Tuple[Path, str]] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


# ============================================================================
# TEXT CLEANING AND NORMALIZATION
# ============================================================================

class TextCleaner:
    """Clean and normalize extracted text"""

    @staticmethod
    def clean(text: str, force_ascii: bool = False) -> str:
        """
        Clean and normalize text to standardized UTF-8.

        Args:
            text: Raw extracted text
            force_ascii: If True, remove all non-ASCII characters

        Returns:
            Cleaned, normalized text
        """
        if not text:
            return ""

        # Step 1: Fix mojibake and encoding issues
        text = ftfy.fix_text(text)

        # Step 2: NFKC normalization (canonical decomposition + compatibility composition)
        text = unicodedata.normalize('NFKC', text)

        # Step 3: Remove BOM
        if text.startswith('\ufeff'):
            text = text[1:]

        # Step 4: Remove zero-width and invisible characters
        text = ZERO_WIDTH_RE.sub('', text)

        # Step 5: Remove control characters (except \n, \t, \r)
        text = CONTROL_CHAR_RE.sub('', text)

        # Step 6: Normalize line endings to \n
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        # Step 7: Collapse multiple spaces/tabs to single space
        text = MULTI_SPACE_RE.sub(' ', text)

        # Step 8: Collapse 3+ newlines to double newline (preserve paragraph breaks)
        text = MULTI_NEWLINE_RE.sub('\n\n', text)

        # Step 9: Remove spaces at line boundaries
        lines = text.split('\n')
        lines = [line.strip() for line in lines]
        text = '\n'.join(lines)

        # Step 10: Collapse multiple empty lines again after stripping
        text = MULTI_NEWLINE_RE.sub('\n\n', text)

        # Step 11: Final strip
        text = text.strip()

        # Step 12: Force ASCII if requested
        if force_ascii:
            text = text.encode('ascii', errors='ignore').decode('ascii')

        return text


# ============================================================================
# FORMAT DETECTION
# ============================================================================

class FormatDetector:
    """Detect document format using magic and extension fallback"""

    @staticmethod
    def detect(file_path: Path) -> FileFormat:
        """
        Detect file format using python-magic with extension fallback.

        Args:
            file_path: Path to file

        Returns:
            Detected FileFormat
        """
        # Try extension first (fast path)
        ext = file_path.suffix.lower().lstrip('.')
        
        if ext in ('txt', 'text'):
            return FileFormat.TXT
        elif ext == 'pdf':
            return FileFormat.PDF
        elif ext == 'epub':
            return FileFormat.EPUB
        elif ext in ('html', 'htm'):
            return FileFormat.HTML

        # Try python-magic if available
        if HAS_MAGIC:
            try:
                mime = magic.from_file(str(file_path), mime=True)
                if 'pdf' in mime:
                    return FileFormat.PDF
                elif 'epub' in mime or 'application/epub+zip' in mime:
                    return FileFormat.EPUB
                elif 'html' in mime:
                    return FileFormat.HTML
                elif 'text' in mime:
                    return FileFormat.TXT
            except Exception as e:
                logging.debug(f"Magic detection failed for {file_path}: {e}")

        # Content sniffing fallback
        try:
            with open(file_path, 'rb') as f:
                header = f.read(1024)
                
            if header.startswith(b'%PDF'):
                return FileFormat.PDF
            elif b'PK\x03\x04' in header[:4] and b'epub' in header.lower():
                return FileFormat.EPUB
            elif b'<html' in header.lower() or b'<!doctype html' in header.lower():
                return FileFormat.HTML
        except Exception as e:
            logging.debug(f"Content sniffing failed for {file_path}: {e}")

        # Default to TXT if unsure
        return FileFormat.TXT


# ============================================================================
# EXTRACTOR PROTOCOL AND BASE
# ============================================================================

class Extractor(Protocol):
    """Protocol for text extractors"""

    def extract(self, file_path: Path, **kwargs) -> ExtractionResult:
        """Extract text from a document"""
        ...


# ============================================================================
# TEXT EXTRACTOR
# ============================================================================

class TxtExtractor:
    """Extract text from plain text files with encoding detection"""

    @staticmethod
    def extract(file_path: Path, **kwargs) -> ExtractionResult:
        """
        Extract text from TXT file with encoding detection.

        Args:
            file_path: Path to text file

        Returns:
            ExtractionResult with extracted text
        """
        # Try UTF-8 first (most common)
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                text = f.read()
            return ExtractionResult(
                success=True,
                text=text,
                metadata={'encoding': 'utf-8'}
            )
        except UnicodeDecodeError:
            pass

        # Try chardet detection
        try:
            with open(file_path, 'rb') as f:
                raw_data = f.read()
            
            detected = chardet.detect(raw_data)
            encoding = detected.get('encoding', 'latin-1')
            confidence = detected.get('confidence', 0)

            text = raw_data.decode(encoding, errors='replace')
            
            warnings = []
            if confidence < 0.8:
                warnings.append(f"Low confidence encoding detection: {encoding} ({confidence:.2f})")

            return ExtractionResult(
                success=True,
                text=text,
                warnings=warnings,
                metadata={'encoding': encoding, 'confidence': confidence}
            )
        except Exception as e:
            # Final fallback to Latin-1 (never fails)
            try:
                with open(file_path, 'r', encoding='latin-1', errors='replace') as f:
                    text = f.read()
                return ExtractionResult(
                    success=True,
                    text=text,
                    warnings=[f"Used Latin-1 fallback encoding: {str(e)}"],
                    metadata={'encoding': 'latin-1'}
                )
            except Exception as e:
                return ExtractionResult(
                    success=False,
                    error=f"Failed to read text file: {str(e)}"
                )


# ============================================================================
# PDF EXTRACTORS
# ============================================================================

class PypdfiumExtractor:
    """Fast PDF extraction using pypdfium2"""

    @staticmethod
    def extract(file_path: Path, **kwargs) -> ExtractionResult:
        """
        Extract text from PDF using pypdfium2 (fastest method).

        Args:
            file_path: Path to PDF file

        Returns:
            ExtractionResult with extracted text
        """
        if not HAS_PYPDFIUM:
            return ExtractionResult(
                success=False,
                error="pypdfium2 not installed"
            )

        try:
            pdf = pdfium.PdfDocument(str(file_path))
            text_parts = []
            warnings = []
            total_pages = len(pdf)

            for page_num in range(total_pages):
                try:
                    page = pdf[page_num]
                    textpage = page.get_textpage()
                    page_text = textpage.get_text_range()
                    
                    if page_text.strip():
                        text_parts.append(page_text)
                    
                    textpage.close()
                    page.close()
                except Exception as e:
                    warnings.append(f"Failed to extract page {page_num + 1}: {str(e)}")

            pdf.close()

            text = '\n\n'.join(text_parts)
            
            # Quality heuristic: check if we got reasonable text
            if len(text.strip()) < 10 and total_pages > 0:
                warnings.append("Very little text extracted - may be scanned PDF")

            return ExtractionResult(
                success=True,
                text=text,
                warnings=warnings,
                metadata={'pages': total_pages, 'extractor': 'pypdfium2'}
            )

        except Exception as e:
            return ExtractionResult(
                success=False,
                error=f"pypdfium2 extraction failed: {str(e)}"
            )


class PymupdfExtractor:
    """PDF/EPUB extraction using PyMuPDF (better layout, slower)"""

    @staticmethod
    def extract(file_path: Path, **kwargs) -> ExtractionResult:
        """
        Extract text from PDF or EPUB using PyMuPDF.

        Args:
            file_path: Path to PDF/EPUB file

        Returns:
            ExtractionResult with extracted text
        """
        if not HAS_PYMUPDF:
            return ExtractionResult(
                success=False,
                error="PyMuPDF not installed"
            )

        try:
            doc = fitz.open(str(file_path))
            text_parts = []
            warnings = []
            total_pages = len(doc)

            for page_num in range(total_pages):
                try:
                    page = doc[page_num]
                    page_text = page.get_text()
                    
                    if page_text.strip():
                        text_parts.append(page_text)
                except Exception as e:
                    warnings.append(f"Failed to extract page {page_num + 1}: {str(e)}")

            doc.close()

            text = '\n\n'.join(text_parts)

            return ExtractionResult(
                success=True,
                text=text,
                warnings=warnings,
                metadata={'pages': total_pages, 'extractor': 'pymupdf'}
            )

        except Exception as e:
            return ExtractionResult(
                success=False,
                error=f"PyMuPDF extraction failed: {str(e)}"
            )


class OcrExtractor:
    """OCR extraction for scanned PDFs using pytesseract"""

    @staticmethod
    def extract(file_path: Path, **kwargs) -> ExtractionResult:
        """
        Extract text from scanned PDF using OCR.

        Args:
            file_path: Path to PDF file

        Returns:
            ExtractionResult with OCR'd text
        """
        if not HAS_OCR:
            return ExtractionResult(
                success=False,
                error="pytesseract or Pillow not installed"
            )

        if not HAS_PYMUPDF:
            return ExtractionResult(
                success=False,
                error="PyMuPDF required for OCR (to convert pages to images)"
            )

        try:
            # Check if tesseract is installed
            pytesseract.get_tesseract_version()
        except Exception:
            return ExtractionResult(
                success=False,
                error="Tesseract OCR engine not found. Install from: https://github.com/tesseract-ocr/tesseract"
            )

        try:
            doc = fitz.open(str(file_path))
            text_parts = []
            warnings = []
            total_pages = len(doc)

            for page_num in range(total_pages):
                try:
                    page = doc[page_num]
                    
                    # Convert page to image
                    pix = page.get_pixmap(dpi=300)
                    img_data = pix.tobytes("png")
                    
                    # OCR the image
                    image = Image.open(BytesIO(img_data))
                    page_text = pytesseract.image_to_string(image)
                    
                    if page_text.strip():
                        text_parts.append(page_text)
                    
                except Exception as e:
                    warnings.append(f"OCR failed for page {page_num + 1}: {str(e)}")

            doc.close()

            text = '\n\n'.join(text_parts)

            return ExtractionResult(
                success=True,
                text=text,
                warnings=warnings,
                metadata={'pages': total_pages, 'extractor': 'ocr'}
            )

        except Exception as e:
            return ExtractionResult(
                success=False,
                error=f"OCR extraction failed: {str(e)}"
            )


# ============================================================================
# HTML EXTRACTOR
# ============================================================================

class HtmlExtractor:
    """Extract text from HTML files"""

    @staticmethod
    def extract(file_path: Path, **kwargs) -> ExtractionResult:
        """
        Extract text from HTML file.

        Args:
            file_path: Path to HTML file

        Returns:
            ExtractionResult with extracted text
        """
        if not HAS_BS4:
            return ExtractionResult(
                success=False,
                error="BeautifulSoup4 not installed"
            )

        try:
            with open(file_path, 'rb') as f:
                content = f.read()

            # Detect encoding
            detected = chardet.detect(content)
            encoding = detected.get('encoding', 'utf-8')

            # Parse HTML
            soup = BeautifulSoup(content, 'lxml', from_encoding=encoding)

            # Remove script and style elements
            for script in soup(["script", "style", "meta", "link"]):
                script.decompose()

            # Get text
            text = soup.get_text(separator='\n')

            return ExtractionResult(
                success=True,
                text=text,
                metadata={'encoding': encoding, 'extractor': 'beautifulsoup'}
            )

        except Exception as e:
            return ExtractionResult(
                success=False,
                error=f"HTML extraction failed: {str(e)}"
            )


# ============================================================================
# EPUB EXTRACTOR
# ============================================================================

class EpubExtractor:
    """Extract text from EPUB files"""

    @staticmethod
    def extract(file_path: Path, **kwargs) -> ExtractionResult:
        """
        Extract text from EPUB file using PyMuPDF (primary) or ebooklib.

        Args:
            file_path: Path to EPUB file

        Returns:
            ExtractionResult with extracted text
        """
        # Try PyMuPDF first (faster and simpler)
        if HAS_PYMUPDF:
            result = PymupdfExtractor.extract(file_path)
            if result.success:
                return result

        # Fallback to ebooklib
        if not HAS_EBOOKLIB:
            return ExtractionResult(
                success=False,
                error="Neither PyMuPDF nor ebooklib available for EPUB extraction"
            )

        try:
            book = epub.read_epub(str(file_path))
            text_parts = []

            for item in book.get_items():
                if item.get_type() == ebooklib.ITEM_DOCUMENT:
                    content = item.get_content()
                    
                    # Parse HTML content
                    if HAS_BS4:
                        soup = BeautifulSoup(content, 'lxml')
                        for script in soup(["script", "style"]):
                            script.decompose()
                        text = soup.get_text(separator='\n')
                        text_parts.append(text)
                    else:
                        # Basic fallback without BS4
                        text = content.decode('utf-8', errors='ignore')
                        text_parts.append(text)

            text = '\n\n'.join(text_parts)

            return ExtractionResult(
                success=True,
                text=text,
                metadata={'extractor': 'ebooklib'}
            )

        except Exception as e:
            return ExtractionResult(
                success=False,
                error=f"EPUB extraction failed: {str(e)}"
            )


# ============================================================================
# EXTRACTOR FACTORY
# ============================================================================

class ExtractorFactory:
    """Factory for selecting appropriate extractor based on format"""

    @staticmethod
    def get_extractor(file_format: FileFormat, use_ocr: bool = False) -> Optional[Extractor]:
        """
        Get appropriate extractor for file format.

        Args:
            file_format: Detected file format
            use_ocr: Whether to use OCR for PDFs

        Returns:
            Extractor instance or None
        """
        if file_format == FileFormat.TXT:
            return TxtExtractor()
        elif file_format == FileFormat.PDF:
            if use_ocr:
                return OcrExtractor()
            # Try pypdfium2 first (fastest), fallback to PyMuPDF
            elif HAS_PYPDFIUM:
                return PypdfiumExtractor()
            elif HAS_PYMUPDF:
                return PymupdfExtractor()
        elif file_format == FileFormat.EPUB:
            return EpubExtractor()
        elif file_format == FileFormat.HTML:
            return HtmlExtractor()
        
        return None

    @staticmethod
    def extract_with_fallback(file_path: Path, file_format: FileFormat, use_ocr: bool = False) -> ExtractionResult:
        """
        Extract text with automatic fallback to alternative extractors.

        Args:
            file_path: Path to file
            file_format: Detected file format
            use_ocr: Whether to use OCR

        Returns:
            ExtractionResult from best available extractor
        """
        # For PDF, try pypdfium2 → PyMuPDF → OCR (if enabled)
        if file_format == FileFormat.PDF:
            # Try pypdfium2 first
            if HAS_PYPDFIUM:
                result = PypdfiumExtractor.extract(file_path)
                # If extraction successful and got reasonable text, use it
                if result.success and len(result.text.strip()) > 50:
                    return result
                # If failed or poor quality, try PyMuPDF
            
            # Try PyMuPDF fallback
            if HAS_PYMUPDF:
                result = PymupdfExtractor.extract(file_path)
                if result.success and len(result.text.strip()) > 10:
                    return result
            
            # If still no text and OCR enabled, try OCR
            if use_ocr and HAS_OCR:
                result = OcrExtractor.extract(file_path)
                if result.success:
                    return result

            # Return last result or error
            return ExtractionResult(
                success=False,
                error="All PDF extraction methods failed"
            )

        # For other formats, use standard extractor
        extractor = ExtractorFactory.get_extractor(file_format, use_ocr)
        if extractor:
            return extractor.extract(file_path)
        
        return ExtractionResult(
            success=False,
            error=f"No extractor available for format: {file_format}"
        )


# ============================================================================
# OUTPUT MANAGEMENT
# ============================================================================

class OutputManager:
    """Handle output file path generation and writing"""

    @staticmethod
    def get_output_path(
        input_path: Path,
        output_dir: Optional[Path] = None,
        base_dir: Optional[Path] = None
    ) -> Path:
        """
        Generate output path preserving directory structure.

        Args:
            input_path: Input file path
            output_dir: Output directory (None = same as input)
            base_dir: Base directory for structure preservation

        Returns:
            Output file path with .txt extension
        """
        # Generate .txt filename
        output_name = input_path.stem + '.txt'

        if output_dir is None:
            # Output next to input file
            return input_path.parent / output_name

        # Preserve directory structure
        if base_dir and input_path.is_relative_to(base_dir):
            rel_path = input_path.relative_to(base_dir)
            output_path = output_dir / rel_path.parent / output_name
        else:
            output_path = output_dir / output_name

        return output_path

    @staticmethod
    def get_versioned_path(output_path: Path) -> Path:
        """
        Get next available versioned filename if file exists.
        
        Args:
            output_path: Original output path
            
        Returns:
            Versioned path (e.g., file_v2.txt, file_v3.txt)
        """
        if not output_path.exists():
            return output_path
        
        # Find next available version number
        base_name = output_path.stem
        extension = output_path.suffix
        parent = output_path.parent
        
        version = 2
        while True:
            versioned_name = f"{base_name}_v{version}{extension}"
            versioned_path = parent / versioned_name
            if not versioned_path.exists():
                return versioned_path
            version += 1
            # Safety check (shouldn't need more than 1000 versions)
            if version > 1000:
                raise ValueError(f"Too many versions of {base_name}")

    @staticmethod
    def write_text(
        output_path: Path, 
        text: str, 
        overwrite: bool = False,
        auto_version: bool = True
    ) -> Tuple[bool, Optional[str], Path]:
        """
        Write text to output file with automatic versioning.

        Args:
            output_path: Output file path
            text: Text to write
            overwrite: Whether to overwrite existing files
            auto_version: Automatically version files if they exist (default: True)

        Returns:
            Tuple of (success, error_message, actual_output_path)
        """
        try:
            actual_path = output_path
            
            # Handle existing files
            if output_path.exists():
                if overwrite:
                    # Overwrite the file
                    actual_path = output_path
                elif auto_version:
                    # Create versioned filename
                    actual_path = OutputManager.get_versioned_path(output_path)
                else:
                    # Skip (old behavior)
                    return False, "File exists (use --overwrite to replace)", output_path

            # Create parent directories
            actual_path.parent.mkdir(parents=True, exist_ok=True)

            # Write file
            with open(actual_path, 'w', encoding='utf-8') as f:
                f.write(text)

            return True, None, actual_path

        except Exception as e:
            return False, f"Failed to write file: {str(e)}", output_path


# ============================================================================
# FILE PROCESSING
# ============================================================================

def process_file(
    input_path: Path,
    output_dir: Optional[Path] = None,
    base_dir: Optional[Path] = None,
    force_ascii: bool = False,
    use_ocr: bool = False,
    overwrite: bool = False
) -> Tuple[bool, str]:
    """
    Process a single file: detect format, extract text, clean, and write.

    Args:
        input_path: Input file path
        output_dir: Output directory (None = same as input)
        base_dir: Base directory for structure preservation
        force_ascii: Force ASCII-only output
        use_ocr: Use OCR for scanned PDFs
        overwrite: Overwrite existing output files

    Returns:
        Tuple of (success, message)
    """
    try:
        # Validate input
        if not input_path.exists():
            return False, "File not found"

        if not input_path.is_file():
            return False, "Not a file"

        # Detect format
        file_format = FormatDetector.detect(input_path)
        
        if file_format == FileFormat.UNKNOWN:
            return False, "Unsupported file format"

        # Extract text
        result = ExtractorFactory.extract_with_fallback(input_path, file_format, use_ocr)

        if not result.success:
            return False, result.error or "Extraction failed"

        # Clean text
        cleaned_text = TextCleaner.clean(result.text, force_ascii=force_ascii)

        if not cleaned_text:
            logging.warning(f"No text extracted from {input_path}")

        # Generate output path
        output_path = OutputManager.get_output_path(input_path, output_dir, base_dir)

        # Write output (with automatic versioning by default)
        success, error, actual_path = OutputManager.write_text(output_path, cleaned_text, overwrite)

        if not success:
            return False, error

        # Log warnings
        if result.warnings:
            for warning in result.warnings:
                logging.warning(f"{input_path.name}: {warning}")

        return True, str(actual_path)

    except Exception as e:
        logging.exception(f"Unexpected error processing {input_path}")
        return False, f"Unexpected error: {str(e)}"


def process_directory(
    input_dir: Path,
    output_dir: Optional[Path] = None,
    recursive: bool = False,
    force_ascii: bool = False,
    use_ocr: bool = False,
    overwrite: bool = False,
    workers: int = 4
) -> ProcessingStats:
    """
    Process all supported files in a directory.

    Args:
        input_dir: Input directory
        output_dir: Output directory
        recursive: Process subdirectories recursively
        force_ascii: Force ASCII-only output
        use_ocr: Use OCR for scanned PDFs
        overwrite: Overwrite existing output files
        workers: Number of parallel workers

    Returns:
        ProcessingStats with results
    """
    stats = ProcessingStats()

    # Find all supported files
    if recursive:
        pattern = '**/*'
    else:
        pattern = '*'

    files = []
    for file_path in input_dir.glob(pattern):
        if file_path.is_file():
            ext = file_path.suffix.lower().lstrip('.')
            if ext in SUPPORTED_EXTENSIONS:
                files.append(file_path)

    stats.total = len(files)

    if stats.total == 0:
        console.print("[yellow]No supported files found[/yellow]")
        return stats

    # Process files with progress bar
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        task = progress.add_task(
            f"Processing {stats.total} files...",
            total=stats.total
        )

        # Process in parallel
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = {
                executor.submit(
                    process_file,
                    file_path,
                    output_dir,
                    input_dir,  # base_dir for structure preservation
                    force_ascii,
                    use_ocr,
                    overwrite
                ): file_path
                for file_path in files
            }

            for future in as_completed(futures):
                file_path = futures[future]
                try:
                    success, message = future.result()
                    if success:
                        stats.successful += 1
                        logging.debug(f"✓ {file_path.name} → {message}")
                    elif "exists" in message:
                        stats.skipped += 1
                        logging.debug(f"⊘ {file_path.name}: {message}")
                    else:
                        stats.failed += 1
                        stats.errors.append((file_path, message))
                        logging.warning(f"✗ {file_path.name}: {message}")
                except Exception as e:
                    stats.failed += 1
                    stats.errors.append((file_path, str(e)))
                    logging.error(f"✗ {file_path.name}: {str(e)}")
                finally:
                    progress.update(task, advance=1)

    return stats


# ============================================================================
# LOGGING SETUP
# ============================================================================

def setup_logging(verbose: bool = False, log_file: Optional[Path] = None):
    """
    Configure logging with rich console output.

    Args:
        verbose: Enable verbose (DEBUG) logging
        log_file: Optional log file path
    """
    level = logging.DEBUG if verbose else logging.INFO

    handlers = [
        RichHandler(
            console=console,
            rich_tracebacks=True,
            show_time=False,
            show_path=False
        )
    ]

    if log_file:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        )
        handlers.append(file_handler)

    logging.basicConfig(
        level=level,
        format="%(message)s",
        handlers=handlers
    )


# ============================================================================
# CLI APPLICATION
# ============================================================================

@app.command()
def main(
    input_path: Path = typer.Argument(
        ...,
        help="Input file or directory to process",
        exists=True,
    ),
    output_dir: Optional[Path] = typer.Option(
        None,
        "--output-dir", "-o",
        help="Output directory (default: same as input)"
    ),
    recursive: bool = typer.Option(
        False,
        "--recursive", "-r",
        help="Process directories recursively"
    ),
    workers: int = typer.Option(
        4,
        "--workers", "-w",
        help="Number of parallel workers for batch processing",
        min=1,
        max=32
    ),
    ocr: bool = typer.Option(
        False,
        "--ocr",
        help="Use OCR for scanned PDFs (requires tesseract)"
    ),
    overwrite: bool = typer.Option(
        False,
        "--overwrite",
        help="Overwrite existing output files"
    ),
    force_ascii: bool = typer.Option(
        False,
        "--force-ascii",
        help="Remove non-ASCII characters from output"
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose", "-v",
        help="Enable verbose logging"
    ),
    log_file: Optional[Path] = typer.Option(
        None,
        "--log-file",
        help="Write logs to file"
    ),
):
    """
    Convert documents (PDF, EPUB, TXT, HTML) to clean plain text.
    
    By default, if an output file already exists, a versioned file will be created
    (e.g., document_v2.txt, document_v3.txt). Use --overwrite to replace existing files.

    Examples:

        # Single file (creates document.txt or document_v2.txt if exists)
        pyread document.pdf

        # Directory with output folder
        pyread docs/ --output-dir output/

        # Recursive with OCR
        pyread scanned_docs/ -r --ocr

        # Parallel processing
        pyread large_batch/ -w 8 --verbose
        
        # Overwrite existing files instead of versioning
        pyread docs/ --overwrite
    """
    # Setup logging
    setup_logging(verbose, log_file)

    # Dependency checks
    if ocr and not HAS_OCR:
        console.print("[red]Error:[/red] --ocr requires pytesseract and Pillow")
        console.print("Install with: pip install pytesseract Pillow")
        console.print("Also install tesseract: https://github.com/tesseract-ocr/tesseract")
        raise typer.Exit(1)

    # Check for critical dependencies
    if not HAS_PYPDFIUM and not HAS_PYMUPDF:
        console.print("[red]Error:[/red] No PDF extraction library available")
        console.print("Install with: pip install pypdfium2 OR pip install pymupdf")
        raise typer.Exit(1)

    # Process input
    if input_path.is_file():
        # Single file processing
        console.print(f"Processing: [cyan]{input_path}[/cyan]")
        
        success, message = process_file(
            input_path,
            output_dir,
            force_ascii=force_ascii,
            use_ocr=ocr,
            overwrite=overwrite
        )

        if success:
            console.print(f"[green]✓[/green] Output: {message}")
        else:
            console.print(f"[red]✗[/red] Error: {message}")
            raise typer.Exit(1)

    elif input_path.is_dir():
        # Directory processing
        console.print(f"Processing directory: [cyan]{input_path}[/cyan]")
        
        stats = process_directory(
            input_path,
            output_dir,
            recursive=recursive,
            force_ascii=force_ascii,
            use_ocr=ocr,
            overwrite=overwrite,
            workers=workers
        )

        # Print summary
        console.print("\n[bold]Summary:[/bold]")
        console.print(f"  Total files: {stats.total}")
        console.print(f"  [green]Successful: {stats.successful}[/green]")
        if stats.skipped > 0:
            console.print(f"  [yellow]Skipped: {stats.skipped}[/yellow]")
        if stats.failed > 0:
            console.print(f"  [red]Failed: {stats.failed}[/red]")

        # Show errors
        if stats.errors and verbose:
            console.print("\n[bold red]Errors:[/bold red]")
            for file_path, error in stats.errors[:10]:  # Show first 10
                console.print(f"  {file_path.name}: {error}")
            if len(stats.errors) > 10:
                console.print(f"  ... and {len(stats.errors) - 10} more")

        if stats.failed > 0:
            raise typer.Exit(1)

    else:
        console.print(f"[red]Error:[/red] {input_path} is not a file or directory")
        raise typer.Exit(1)


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    # Import BytesIO here to avoid issues if not used
    from io import BytesIO
    app()
