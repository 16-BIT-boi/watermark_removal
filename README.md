# PDF Watermark Removal Tool

🎯 **Advanced PDF/Document Watermark Detection and Removal with Interactive GUI**

A powerful desktop application that intelligently removes watermarks from PDF and document images while preserving document quality. Uses polygon-based region selection, automatic color detection, and multiple detection algorithms.

## ✨ Features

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
- **Morphological Cleanup**: Optional dilation to refine removed areas
- **Manual Override**: Edit auto-detected colors manually
- **Scope Control**: Apply to region, whole page, or entire PDF
- **Replacement Options**: Replace with background color or white

## 🛠️ Installation

### Requirements
- Python 3.7+
- tkinter (usually included with Python)
- PIL/Pillow
- PyMuPDF (fitz)
- NumPy
- OpenCV (optional, for morphological operations)

### Setup

```bash
# Clone the repository
git clone https://github.com/Shiv-0707/watermark_removal.git
cd watermark_removal

# Install dependencies
pip install -r requirements.txt
# or manually:
pip install pymupdf pillow numpy opencv-python
```

## 🚀 Usage

### Running the Application

```bash
python extraction/Change_to_white.py
```

### Step-by-Step Workflow

1. **Load PDF**: Click "Open PDF" and select your document
2. **Select Region**: Click "Start Drawing" and draw a polygon around watermarked area
3. **Extract Samples**: Click "Extract & Auto-pair" to detect colors
4. **Configure Detection**:
   - Choose detection method (Color distance or Projection)
   - Adjust tolerance values
   - Select scope (Region, Page, or All Pages)
5. **Preview**: Click "Preview Removal" to see results
6. **Apply**: Click "Apply Removal" to save cleaned PDF

### Configuration Options

| Option | Range | Purpose |
|--------|-------|----------|
| **DPI** | 72-600 | Rendering quality for PDF |
| **Color Tolerance** | 0-200 | Euclidean distance threshold |
| **Projection Threshold** | 0-150 | Vector projection sensitivity |
| **Residual Threshold** | 0-150 | Perpendicular distance tolerance |
| **Morphology Iterations** | 0-8 | Dilation strength for cleanup |

## 📊 Algorithm Details

### Color Distance Method
```
For each pixel:
  Distance = sqrt((R-R')^2 + (G-G')^2 + (B-B')^2)
  If Distance <= tolerance:
    Pixel = Remove (replace with background/white)
```

### Projection Method
```
Vector D = WatermarkColor - BackgroundColor
For each pixel:
  Projection = dot((Pixel - BackgroundColor), D/|D|)
  Perpendicular = ||(Pixel - BackgroundColor) - Projection * (D/|D|)||
  If Projection > proj_threshold AND Perpendicular < residual_threshold:
    Pixel = Remove
```

## 📸 Example Use Cases

- Remove document watermarks ("CONFIDENTIAL", "DRAFT")
- Eliminate background logos from scanned documents
- Clean up PDF exports with publisher watermarks
- Prepare documents for redistribution without watermarks

## ⚙️ Technical Architecture

### Key Classes
- **PolygonPixelExtractor**: Main GUI application (Tkinter)
- **MTCNN/Face Detection**: Integrated for advanced region analysis
- **Color Extraction**: NumPy-based pixel analysis

### File Structure
```
watermark_removal/
├── extraction/
│   └── Change_to_white.py    # Main application
└── README.md
```

## 🎮 Keyboard Shortcuts

| Shortcut | Action |
|----------|--------|
| Mouse Wheel | Zoom in/out |
| Left Click | Add polygon point |
| Right Click | Finish polygon |
| Backspace/Undo | Remove last point |

## ⚠️ Important Notes

- **Quality Preservation**: PNG format recommended for lossless storage
- **JPEG Caution**: JPEG compression may affect removed areas
- **Color Similarity**: Auto-detection works best with distinct color differences
- **Document Type**: Optimized for text documents (PDFs, scans)

## 🐛 Troubleshooting

### Issue: "Cannot open PDF"
- **Solution**: Ensure PDF is not corrupted and file has read permissions

### Issue: Watermark not fully removed
- **Solution**: Increase color tolerance or adjust projection threshold
- **Alternative**: Manually edit RGB values in the detection dialog

### Issue: Important content removed
- **Solution**: Use Projection method with higher thresholds
- **Tip**: Draw more precise polygon region

## 🔧 Advanced Configuration

### Fine-tuning Detection

1. **For blended watermarks**: Use higher tolerance (50-80)
2. **For crisp watermarks**: Use lower tolerance (10-30)
3. **For complex backgrounds**: Switch to Projection method
4. **For cleanup**: Enable morphology with 2-3 iterations

## 📈 Performance Tips

- Use lower DPI (150-200) for faster processing
- Process one page at a time for complex documents
- Use "Region" scope instead of "All Pages" when possible
- Enable morphological cleanup only when needed

## 🔐 Limitations

- Watermarks with gradient effects may need manual tweaking
- OCR-based watermarks require higher tolerance
- Very small watermarks may need high DPI rendering
- Embedded image watermarks harder to remove than text

## 📝 License

This project is open source and available under the MIT License.

## 🤝 Contributing

Contributions welcome! Feel free to:
- Report bugs
- Suggest features
- Submit pull requests
- Improve documentation

## 📧 Contact

For questions or feedback, contact: Shiv Pratap Singh (Shiv-0707)

---

**Made with ❤️ for document privacy and freedom**
