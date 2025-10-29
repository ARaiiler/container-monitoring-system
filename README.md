# 🚢 Container Detection Pipeline (Desktop)

A Python pipeline for detecting and validating container information from RTSP IP camera streams using AI models, with a simple desktop UI to view live frames and recent detections.

## ✨ **Features**

- **Multi-Camera Support**: Process multiple RTSP streams simultaneously
- **AI-Powered Detection**: YOLO models for ISO containers and locks detection
- **OCR Processing**: TrOCR for text extraction from container images
- **Desktop Viewing**: Local UI for live frame and detections
- **Configurable FPS**: Process frames at your desired rate (default: 2 FPS)
- **CUDA Acceleration**: GPU support with CPU fallback
- **Modular Architecture**: Clean, maintainable code structure

## 🏗️ **Architecture**

```
RTSP Camera → AI Detection Pipeline → Desktop UI
```

## 📋 **Requirements**

- Python 3.8+
- CUDA-capable GPU (optional, for acceleration)
- RTSP camera streams
 - Desktop environment (Tkinter)

## 🚀 **Quick Start**

### 1. **Install Dependencies**
```bash
pip install -r requirements.txt
```

### 2. **Run Desktop App**
```bash
python desktop_app.py --rtsp-url <rtsp_url> --camera-id camera1 --fps 2
```

### 3. **Configure Your Camera**
Pass your RTSP URL and desired FPS via CLI flags.

### 4. **Start Processing Only**
```bash
python main.py --rtsp-url rtsp://camera1:554/stream1 --camera-id camera1 --fps 2
```

### 5. **Web Dashboard**
Removed. Use the desktop app.

## 📁 **Project Structure**

```
container-detection-pipeline/
├── main.py                 # Main pipeline orchestrator
├── config.py              # Configuration management
├── rtsp_processor.py      # RTSP stream handling
├── models.py              # AI model management
├── frame_processor.py     # Frame processing logic
├── desktop_app.py         # Desktop UI
├── templates/             # HTML templates
│   ├── dashboard.html     # Main dashboard
│   └── camera.html        # Individual camera page
├── models/                # AI model files
│   ├── iso.pt            # ISO container detection
│   ├── lock.pt           # Lock detection
│   └── ocr/              # TrOCR model
├── start_all_cameras.sh   # Linux/Mac startup script
├── start_all_cameras.bat  # Windows startup script
└── requirements.txt       # Python dependencies
```

## 🔧 **Configuration**

### **Camera Settings**
Edit the startup scripts to configure your cameras:

```bash
# Example camera configuration
declare -A cameras=(
    ["camera1"]="rtsp://192.168.1.100:554/stream1"
    ["camera2"]="rtsp://192.168.1.101:554/stream2"
    ["camera3"]="rtsp://192.168.1.102:554/stream3"
)
```

### **UI Configuration**
The desktop app has minimal configuration via CLI.

### **Processing Settings**
```python
@dataclass
class ProcessingConfig:
    default_fps: int = 2
    crop_padding: int = 10
    save_crops: bool = True
```

## 🖥️ **Desktop App**
Shows the current frame and a table of recent detections.

## 🌐 **Web Dashboard**
Removed.

## 🎯 **Usage Examples**

### **Start Single Camera**
```bash
python main.py --rtsp-url rtsp://camera1:554/stream1 --camera-id camera1 --fps 2
```

### **Start Multiple Cameras**
Run multiple instances of `desktop_app.py` with different `--camera-id`.

### **Custom FPS Settings**
```bash
python main.py --rtsp-url rtsp://camera1:554/stream1 --camera-id camera1 --fps 5
```

## 📊 **Output Format**

### **Detection Results**
```json
{
    "camera_id": "camera1",
    "timestamp": 1703123456.789,
    "detection": {
        "type": "iso_container",
        "bbox": [100, 150, 300, 400],
        "confidence": 0.95,
        "ocr_text": "ABCD1234567",
        "crop_file": "crops/iso_20231221_143022_000001_00.jpg"
    }
}
```

### **Video Frames**
Shown directly in the desktop app.

## 🔍 **Monitoring & Logging**

- **Log Files**: `logs/pipeline_{camera_id}.log`
- **Real-time Status**: Shown in desktop app
- **Performance Metrics**: FPS, detection counts, uptime

## 🚨 **Troubleshooting**

### **Common Issues**

1. **Kafka Connection Failed**
   - Ensure Kafka server is running
   - Check `bootstrap_servers` in config
   - Verify network connectivity

2. **RTSP Connection Failed**
   - Verify RTSP URL format
   - Check camera network access
   - Ensure camera is streaming

3. **Model Loading Errors**
   - Verify model files exist in `models/` directory
   - Check CUDA availability
   - Ensure sufficient memory

4. **Desktop UI Issues**
   - Ensure Tkinter is installed and GUI environment available

### **Performance Optimization**

- **GPU Usage**: Ensure CUDA is properly configured
- **Memory Management**: Adjust buffer sizes in config
- **Network**: Use wired connections for RTSP streams
- **FPS Tuning**: Balance detection accuracy vs. performance

## 🔧 **Development**

### **Adding New Cameras**
1. Run another instance with a different `--camera-id`

### **Custom Models**
1. Place new model files in `models/` directory
2. Update `models.py` to load new models
3. Modify detection logic as needed

### **Extending UI**
1. Modify `desktop_app.py` to add columns and interactions

## 📈 **Scaling Considerations**

- **Horizontal Scaling**: Run multiple instances on different machines
- **Database Integration**: Add persistent storage for historical data
- **API Development**: Create REST endpoints for external integrations if needed

## 🤝 **Contributing**

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 **License**

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 **Support**

For issues and questions:
1. Check the troubleshooting section
2. Review logs in the `logs/` directory
3. Verify desktop app is running

---

**Happy Container Detection! 🚢✨**
