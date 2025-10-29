#!/usr/bin/env python3
"""
Test Setup Script for Container Detection Pipeline
Verifies that all components are working correctly
"""

import os
import sys
from pathlib import Path

def test_imports():
    """Test if all required modules can be imported"""
    print("🔍 Testing module imports...")
    
    try:
        import cv2
        print("✅ OpenCV imported successfully")
    except ImportError as e:
        print(f"❌ OpenCV import failed: {e}")
        return False
    
    try:
        import torch
        print(f"✅ PyTorch imported successfully (version: {torch.__version__})")
    except ImportError as e:
        print(f"❌ PyTorch import failed: {e}")
        return False
    
    try:
        from ultralytics import YOLO
        print("✅ Ultralytics imported successfully")
    except ImportError as e:
        print(f"❌ Ultralytics import failed: {e}")
        return False
    
    try:
        from transformers import TrOCRProcessor, VisionEncoderDecoderModel
        print("✅ Transformers imported successfully")
    except ImportError as e:
        print(f"❌ Transformers import failed: {e}")
        return False
    
    try:
        from loguru import logger
        print("✅ Loguru imported successfully")
    except ImportError as e:
        print(f"❌ Loguru import failed: {e}")
        return False
    
    return True

def test_config():
    """Test configuration loading"""
    print("\n⚙️  Testing configuration...")
    
    try:
        from config import config
        print("✅ Configuration loaded successfully")
        print(f"   Models directory: {config.models.models_dir}")
        print(f"   Default FPS: {config.processing.default_fps}")
        print(f"   Device: {config.models.device}")
        return True
    except Exception as e:
        print(f"❌ Configuration loading failed: {e}")
        return False

def test_models_directory():
    """Test models directory structure"""
    print("\n🤖 Testing models directory...")
    
    models_dir = Path("models")
    
    if not models_dir.exists():
        print(f"❌ Models directory not found: {models_dir}")
        print("   Please create the models directory and add your models")
        return False
    
    print(f"✅ Models directory exists: {models_dir}")
    
    # Check for required model files
    required_models = [
        ("iso.pt", "ISO detection model"),
        ("lock.pt", "Lock detection model"),
        ("ocr", "TrOCR model directory")
    ]
    
    all_models_present = True
    
    for model_name, description in required_models:
        model_path = models_dir / model_name
        if model_path.exists():
            if model_path.is_file():
                size_mb = model_path.stat().st_size / (1024 * 1024)
                print(f"✅ {description}: {model_name} ({size_mb:.1f} MB)")
            else:
                print(f"✅ {description}: {model_name} (directory)")
        else:
            print(f"❌ {description}: {model_name} (missing)")
            all_models_present = False
    
    return all_models_present

def test_cuda():
    """Test CUDA availability"""
    print("\n🖥️  Testing CUDA availability...")
    
    try:
        import torch
        
        if torch.cuda.is_available():
            device_count = torch.cuda.device_count()
            print(f"✅ CUDA available with {device_count} device(s)")
            
            for i in range(device_count):
                device_name = torch.cuda.get_device_name(i)
                print(f"   Device {i}: {device_name}")
        else:
            print("⚠️  CUDA not available, will use CPU")
            print("   This may result in slower processing")
        
        return True
        
    except Exception as e:
        print(f"❌ CUDA test failed: {e}")
        return False

def test_output_directories():
    """Test output directory creation"""
    print("\n📁 Testing output directories...")
    
    try:
        from config import config
        
        # Test crops directory
        crops_dir = Path(config.processing.crops_dir)
        crops_dir.mkdir(exist_ok=True)
        print(f"✅ Crops directory: {crops_dir}")
        
        # Test results directory
        results_dir = Path(config.processing.results_dir)
        results_dir.mkdir(exist_ok=True)
        print(f"✅ Results directory: {results_dir}")
        
        # Test logs directory
        logs_dir = Path(config.output.log_file).parent
        logs_dir.mkdir(exist_ok=True)
        print(f"✅ Logs directory: {logs_dir}")
        
        return True
        
    except Exception as e:
        print(f"❌ Output directory test failed: {e}")
        return False

def main():
    """Run all tests"""
    print("🚢 Container Detection Pipeline - Setup Test")
    print("=" * 50)
    
    tests = [
        ("Module Imports", test_imports),
        ("Configuration", test_config),
        ("Models Directory", test_models_directory),
        ("CUDA Availability", test_cuda),
        ("Output Directories", test_output_directories)
    ]
    
    passed = 0
    total = len(tests)
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                print(f"❌ {test_name} test failed")
        except Exception as e:
            print(f"❌ {test_name} test failed with error: {e}")
    
    print("\n" + "=" * 50)
    print(f"📊 Test Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Your setup is ready.")
        print("\n🚀 You can now run the pipeline:")
        print("   python main.py --rtsp-url rtsp://your-camera:554/stream")
    else:
        print("⚠️  Some tests failed. Please fix the issues before running the pipeline.")
        print("\n🔧 Common fixes:")
        print("   1. Install missing dependencies: pip install -r requirements.txt")
        print("   2. Create models directory and add your AI models")
        print("   3. Check file permissions and paths")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
