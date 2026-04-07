# Automatic File Versioning

## Overview

PyRead now automatically creates versioned output files instead of skipping or overwriting existing files. This is the new default behavior as of this update.

## How It Works

### Default Behavior (Auto-Versioning)

When you process a file and the output already exists, PyRead automatically creates a versioned filename:

```bash
# First run
python pyread.py document.pdf
# Output: document.txt

# Second run - creates versioned file
python pyread.py document.pdf
# Output: document_v2.txt (original preserved)

# Third run
python pyread.py document.pdf
# Output: document_v3.txt (both originals preserved)
```

### Version Numbering

- Versions start at `_v2` (the first file has no version number)
- Format: `filename_v2.txt`, `filename_v3.txt`, etc.
- PyRead automatically finds the next available version number
- Supports up to 1000 versions (safety limit)

### Overwrite Mode

Use the `--overwrite` flag to replace existing files instead of versioning:

```bash
python pyread.py document.pdf --overwrite
# Output: document.txt (replaces existing file)
```

## Use Cases

### Iterative Processing

Perfect for testing different settings on the same file:

```bash
# Try without OCR
python pyread.py scan.pdf
# Output: scan.txt

# Try with OCR
python pyread.py scan.pdf --ocr
# Output: scan_v2.txt (can compare both)

# Try with ASCII forcing
python pyread.py scan.pdf --ocr --force-ascii
# Output: scan_v3.txt
```

### Multiple Extraction Methods

Compare outputs from different PDF extraction methods:

```bash
# Process with default settings
python pyread.py complex.pdf
# Output: complex.txt

# Process again after tweaking (different pypdfium2 vs PyMuPDF behavior)
python pyread.py complex.pdf
# Output: complex_v2.txt (can compare quality)
```

### Batch Processing

In batch mode, versioning applies to each file independently:

```bash
# First batch run
python pyread.py documents/ -o output/ -r
# Creates: output/file1.txt, output/file2.txt, etc.

# Second batch run (different settings)
python pyread.py documents/ -o output/ -r --force-ascii
# Creates: output/file1_v2.txt, output/file2_v2.txt, etc.
```

## Behavior Comparison

| Scenario | Old Behavior | New Behavior |
|----------|-------------|--------------|
| Output exists, no flags | Skip with warning | Create versioned file (_v2, _v3, etc.) |
| Output exists, `--overwrite` | Replace file | Replace file (same) |
| Batch processing | Skip existing files | Create versioned files for each |

## Implementation Details

### Code Changes

The `OutputManager.write_text()` method now:

1. Checks if output file exists
2. If `--overwrite` is set: overwrites the file
3. If `auto_version=True` (default): calls `get_versioned_path()`
4. Returns actual path used (may be versioned)

### API

```python
# New signature
success, error, actual_path = OutputManager.write_text(
    output_path,
    text,
    overwrite=False,      # Replace existing files
    auto_version=True     # Create versioned files
)

# New helper method
versioned_path = OutputManager.get_versioned_path(original_path)
# Returns: Path with next available version number
```

## Migration Guide

### For Users

No action needed! The new behavior is better for most use cases:

- **Before**: Had to use `--overwrite` or manually manage output filenames
- **After**: Just run the command again, versioned files created automatically

If you want the old "skip" behavior, you can delete existing files before running, or use a script to check for existence.

### For Developers/Integrators

If you're using PyRead programmatically:

```python
# Old code (still works)
success, error = OutputManager.write_text(path, text, overwrite=True)

# New code (returns 3-tuple)
success, error, actual_path = OutputManager.write_text(
    path, text, overwrite=True
)

# To disable versioning
success, error, actual_path = OutputManager.write_text(
    path, text, overwrite=False, auto_version=False
)
```

## Rationale

### Why Auto-Versioning?

1. **Never lose data**: Original files are always preserved
2. **Easier comparison**: Compare outputs from different settings
3. **Better UX**: No need to manually rename files or clean directories
4. **Iterative workflow**: Supports trial-and-error testing naturally

### Why Not Skip by Default?

The old behavior (skip with warning) required users to:
- Manually delete files or use `--overwrite`
- Remember to clean output directories
- Choose between losing data or managing filenames

Auto-versioning solves all these issues while being more intuitive.

## Examples

### Real-World Scenario

Testing OCR quality on a scanned PDF:

```bash
# Try different OCR settings
python pyread.py scan.pdf --ocr
python pyread.py scan.pdf --ocr --force-ascii
python pyread.py scan.pdf  # without OCR for comparison

# Now you have:
# - scan.txt (first OCR attempt)
# - scan_v2.txt (OCR with ASCII)
# - scan_v3.txt (no OCR)

# Compare which is best
diff scan.txt scan_v2.txt
diff scan.txt scan_v3.txt

# Use the best one
cp scan_v2.txt final.txt
```

### Batch Testing

Process a directory with different settings:

```bash
# Test 1: Default settings
python pyread.py papers/ -o output/ -r
# Creates output/paper1.txt, output/paper2.txt, etc.

# Test 2: With ASCII forcing
python pyread.py papers/ -o output/ -r --force-ascii  
# Creates output/paper1_v2.txt, output/paper2_v2.txt, etc.

# Test 3: With OCR
python pyread.py papers/ -o output/ -r --ocr
# Creates output/paper1_v3.txt, output/paper2_v3.txt, etc.

# Compare quality across all versions
```

## Technical Notes

- Version detection uses `Path.exists()` check (fast, O(1) per version)
- Safety limit of 1000 versions prevents infinite loops
- Works with any file extension (not just .txt)
- Preserves parent directory structure with versioning
- Thread-safe (each worker gets unique version numbers)

## Future Enhancements

Potential future additions:

- `--version-format` flag to customize format (e.g., `file (2).txt` vs `file_v2.txt`)
- `--no-version` flag to restore old skip behavior
- Version cleanup utility (`--clean-versions` to remove all but latest)
- Timestamp-based versioning (`file_20240407.txt`)

## See Also

- [README.md](README.md) - Main documentation
- [EXAMPLES.md](EXAMPLES.md) - Usage examples with versioning scenarios
- [test_pyread.py](test_pyread.py) - Automated tests for versioning logic
