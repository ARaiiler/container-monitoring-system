#!/usr/bin/env python3
"""
Configuration file for Container Detection Pipeline
"""

import os
from dataclasses import dataclass
from typing import List, Dict, Any

@dataclass
class ModelConfig:
    """Configuration for AI models"""
    models_dir: str = "models"
    iso_model_path: str = "models/iso.pt"
    lock_model_path: str = "models/lock.pt"
    ocr_model_path: str = "models/TrOCR"
    confidence_threshold: float = 0.3
    device: str = "cuda" if os.environ.get('CUDA_VISIBLE_DEVICES') != "" else "cpu"

@dataclass
class RTSPConfig:
    """Configuration for RTSP streams"""
    connection_timeout: int = 10
    reconnect_attempts: int = 3
    reconnect_delay: float = 5.0
    buffer_size: int = 1000

@dataclass
class ProcessingConfig:
    """Configuration for frame processing"""
    default_fps: int = 2
    crop_padding: int = 10
    save_crops: bool = True
    crops_dir: str = "crops"
    results_dir: str = "results"
    processed_frames_dir: str = "processed_frames"
    processed_frames_max: int = 200
    frames_index_file: str = "results/frames_index.json"
    feedback_dataset_file: str = "results/feedback_dataset.json"
    feedback_yolo_dir: str = "feedback_yolo"
    exports_dir: str = "exports"

@dataclass
class OutputConfig:
    """Configuration for output and logging"""
    log_level: str = "INFO"
    log_file: str = "logs/pipeline.log"
    save_detections: bool = True
    save_crops: bool = True


@dataclass
class Config:
    """Main configuration class"""
    models: ModelConfig = ModelConfig()
    rtsp: RTSPConfig = RTSPConfig()
    processing: ProcessingConfig = ProcessingConfig()
    output: OutputConfig = OutputConfig()
    
    def __post_init__(self):
        """Create necessary directories after initialization"""
        os.makedirs(self.output.log_file.rsplit('/', 1)[0], exist_ok=True)
        os.makedirs(self.processing.crops_dir, exist_ok=True)
        os.makedirs(self.processing.results_dir, exist_ok=True)
        os.makedirs(self.processing.processed_frames_dir, exist_ok=True)
        os.makedirs(self.processing.feedback_yolo_dir, exist_ok=True)
        os.makedirs(os.path.join(self.processing.feedback_yolo_dir, 'images'), exist_ok=True)
        os.makedirs(os.path.join(self.processing.feedback_yolo_dir, 'labels'), exist_ok=True)
        os.makedirs(self.processing.exports_dir, exist_ok=True)

# Global configuration instance
config = Config()
