# PDF Watermark Removal Tool

## Advanced PDF/Document Watermark Detection and Removal with Interactive GUI

A powerful desktop application that intelligently removes watermarks from PDF and document images while preserving document quality. Uses polygon-based region selection, automatic color detection, and multiple detection algorithms.

## Features

### Core Functionality

- **Interactive Polygon Drawing**: Draw custom regions to target watermark removal
- **Automatic Color Detection**: Auto-detects background and watermark colors from selected region
- **Multiple Detection Methods**:
  - Color Distance Method (Euclidean distance threshold)
  - Projection-based Method (vector projection with residual analysis)
- **Batch Processing**: Process entire PDFs or apply to specific pages
- **Real-time Preview**: See removal results before applying
- **Non-destructive**: Creates new PDF while keeping originals intact

### Advanced Features

- **DPI Selection**: 72-600 DPI rendering for different quality needs
- **Zoom & Pan**: Precise navigation through document
- **Undo/Redo**: Full history support for operations
- **Color Fine-tuning**: Adjust detection sensitivity
- **Mask Refinement**: Manual adjustment of removal masks
- **Export Options**: Save as PDF or PNG

## Installation

### Requirements

- Python 3.6 or higher
- pip (Python package manager)
- PyPDF2, OpenCV, PyQt5/PySide2
- Ghostscript (for PDF rendering)

### Setup

```bash
git clone https://github.com/Shiv-0707/watermark_removal.git
cd watermark_removal
pip install -r requirements.txt
```

## Usage

### Running the Application

```bash
python main_app.py
```

### Step-by-Step Workflow

1. Open PDF file using File > Open
2. Select removal method (Color Distance or Projection)
3. Draw polygon around watermark region
4. Adjust color thresholds using sliders
5. Preview changes
6. Apply and save result

### Configuration Options

- **Detection Threshold**: Controls sensitivity to color variations
- **Morphological Operations**: Kernel size for cleaning
- **Color Space**: RGB or HSV selection
- **Rendering DPI**: Document quality setting

## Algorithm Details

### Color Distance Method

Compares each pixel's color distance to detected watermark color:
- Calculates Euclidean distance in RGB space
- Applies threshold to identify watermark pixels
- Removes pixels exceeding distance threshold

### Projection Method

Uses vector projection for color removal:
- Projects each pixel onto watermark color vector
- Analyzes residual component
- Removes pixels with high residual values

## Example Use Cases

- Remove copyright watermarks from documents
- Clean scanned documents with background stamps
- Remove invisible watermarks from PDFs
- Batch process large document sets
- Extract content from watermarked PDFs

## Technical Architecture

### Key Classes

- **PDFProcessor**: Handles PDF loading and rendering
- **WatermarkDetector**: Implements detection algorithms
- **ImageProcessor**: Image manipulation and filtering
- **GUIManager**: PyQt5 interface management

### File Structure

```
watermark_removal/
├── main_app.py           # Main application entry
├── watermark_detector.py # Detection algorithms
├── image_processor.py    # Image operations
├── gui/                  # GUI components
├── utils/                # Utility functions
└── requirements.txt      # Dependencies
```

## Keyboard Shortcuts

- Ctrl+O: Open file
- Ctrl+S: Save result
- Ctrl+Z: Undo
- Ctrl+Y: Redo
- Delete: Clear polygon
- Space: Apply removal

## Important Notes

- Always backup original files before processing
- Test on small documents first
- Some watermarks may require manual adjustment
- Quality depends on PDF source quality
- Large PDFs may take time to process

## Troubleshooting

### Issue: "Cannot open PDF"

- Ensure PDF is not corrupted
- Check if PDF is password protected
- Try updating PDF reader

### Issue: Watermark not fully removed

- Increase detection threshold
- Use different detection method
- Refine polygon selection area
- Adjust DPI settings

### Issue: Important content removed

- Decrease detection threshold
- Reduce morphological kernel size
- Select watermark region more precisely
- Use color-based detection instead

## Advanced Configuration

### Fine-tuning Detection

Edit config file to adjust:
- Euclidean distance threshold
- Morphological kernel parameters
- Color space selection
- PDF rendering quality

## Performance Tips

- Use lower DPI for faster processing
- Reduce image resolution for large files
- Close other applications
- Use SSD for faster file I/O
- Batch process during off-hours

## Limitations

- Does not work with encrypted PDFs
- Image-based watermarks only
- Requires visible region selection
- Not suitable for forensic removal
- Performance depends on document size

## License

MIT License - Open source and free to use

## Contributing

Contributions welcome! Please submit pull requests or report issues.

## Contact

For questions or feedback: Shiv Pratap Singh (Shiv-0707)
