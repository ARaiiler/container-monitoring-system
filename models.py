#!/usr/bin/env python3
"""
Model Manager for Container Detection Pipeline
Handles loading and management of all AI models
"""

import torch
import os
from loguru import logger
from ultralytics import YOLO
from transformers import TrOCRProcessor, VisionEncoderDecoderModel
from config import config
import cv2

class ModelManager:
    """Manages all AI models for the pipeline"""
    
    def __init__(self):
        self.device = torch.device(config.models.device)
        self.confidence_threshold = config.models.confidence_threshold
        
        # Model instances
        self.iso_model = None
        self.lock_model = None
        self.ocr_model = None
        self.ocr_processor = None
        
        # Load all models
        self._load_models()
        
        logger.info(f"Model manager initialized on device: {self.device}")
    
    def _load_models(self):
        """Load all required AI models"""
        try:
            logger.info("Loading AI models...")
            
            # Check device availability
            if torch.cuda.is_available() and self.device.type == "cuda":
                logger.info("Loading models with CUDA acceleration")
            else:
                logger.info("Loading models with CPU (CUDA not available)")
            
            # Load ISO detection model (YOLO)
            logger.info(f"Loading ISO detection model from: {config.models.iso_model_path}")
            if os.path.exists(config.models.iso_model_path):
                self.iso_model = YOLO(config.models.iso_model_path)
                logger.info("✅ ISO detection model loaded successfully")
            else:
                logger.error(f"❌ ISO model not found: {config.models.iso_model_path}")
                raise FileNotFoundError(f"ISO model not found: {config.models.iso_model_path}")
            
            # Load lock detection model (YOLO)
            logger.info(f"Loading lock detection model from: {config.models.lock_model_path}")
            if os.path.exists(config.models.lock_model_path):
                self.lock_model = YOLO(config.models.lock_model_path)
                logger.info("✅ Lock detection model loaded successfully")
            else:
                logger.error(f"❌ Lock model not found: {config.models.lock_model_path}")
                raise FileNotFoundError(f"Lock model not found: {config.models.lock_model_path}")
            
            # Load TrOCR model for text recognition
            logger.info(f"Loading TrOCR model from: {config.models.ocr_model_path}")
            if os.path.exists(config.models.ocr_model_path):
                self.ocr_processor = TrOCRProcessor.from_pretrained(config.models.ocr_model_path)
                self.ocr_model = VisionEncoderDecoderModel.from_pretrained(config.models.ocr_model_path)
                self.ocr_model.to(self.device)
                logger.info("✅ TrOCR model loaded successfully")
            else:
                logger.error(f"❌ TrOCR model not found: {config.models.ocr_model_path}")
                raise FileNotFoundError(f"TrOCR model not found: {config.models.ocr_model_path}")
            
            logger.info("🎉 All models loaded successfully!")
            
        except Exception as e:
            logger.error(f"Error loading models: {e}")
            raise
    
    def detect_iso_containers(self, frame):
        """Detect ISO containers in frame using YOLO model"""
        try:
            if self.iso_model is None:
                logger.error("ISO model not loaded")
                return []
            
            # Run inference
            results = self.iso_model(frame, conf=self.confidence_threshold, verbose=False)
            
            detections = []
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        # Extract bounding box coordinates
                        x1, y1, x2, y2 = map(int, box.xyxy[0].cpu().numpy())
                        confidence = float(box.conf[0].cpu().numpy())
                        
                        detection = {
                            'bbox': (x1, y1, x2, y2),
                            'confidence': confidence,
                            'type': 'iso_container'
                        }
                        detections.append(detection)
            
            return detections
            
        except Exception as e:
            logger.error(f"Error in ISO detection: {e}")
            return []
    
    def detect_locks(self, frame):
        """Detect locks in frame using YOLO model"""
        try:
            if self.lock_model is None:
                logger.error("Lock model not loaded")
                return []
            
            # Run inference
            results = self.lock_model(frame, conf=self.confidence_threshold, verbose=False)
            
            detections = []
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        # Extract bounding box coordinates
                        x1, y1, x2, y2 = map(int, box.xyxy[0].cpu().numpy())
                        confidence = float(box.conf[0].cpu().numpy())
                        cls_idx = None
                        try:
                            cls_idx = int(box.cls[0].cpu().numpy())
                        except Exception:
                            cls_idx = None
                        label = None
                        try:
                            names = getattr(self.lock_model, 'names', {}) or {}
                            if isinstance(names, dict) and cls_idx is not None:
                                label = names.get(cls_idx)
                            elif isinstance(names, list) and cls_idx is not None and 0 <= cls_idx < len(names):
                                label = names[cls_idx]
                        except Exception:
                            label = None
                        if not label:
                            label = 'lock'
                        
                        detection = {
                            'bbox': (x1, y1, x2, y2),
                            'confidence': confidence,
                            'type': 'lock',
                            'label': label
                        }
                        detections.append(detection)
            
            return detections
            
        except Exception as e:
            logger.error(f"Error in lock detection: {e}")
            return []
    
    def extract_text(self, crop_image):
        """Extract text from cropped image using TrOCR"""
        try:
            if self.ocr_model is None or self.ocr_processor is None:
                logger.error("OCR model not loaded")
                return ""
            
            # Convert BGR to RGB
            crop_rgb = cv2.cvtColor(crop_image, cv2.COLOR_BGR2RGB)
            
            # Convert to PIL Image
            from PIL import Image
            pil_image = Image.fromarray(crop_rgb)
            
            # Process image for TrOCR
            pixel_values = self.ocr_processor(images=pil_image, return_tensors="pt").pixel_values
            pixel_values = pixel_values.to(self.device)
            
            # Generate text
            with torch.no_grad():
                generated_ids = self.ocr_model.generate(pixel_values)
                generated_text = self.ocr_processor.batch_decode(generated_ids, skip_special_tokens=True)[0]
            
            # Clean up text
            cleaned_text = generated_text.strip()
            
            logger.debug(f"TrOCR extracted text: '{generated_text}' -> '{cleaned_text}'")
            return cleaned_text
            
        except Exception as e:
            logger.error(f"Error in OCR text extraction: {e}")
            return ""
    
    def get_model_info(self):
        """Get information about loaded models"""
        return {
            'device': str(self.device),
            'cuda_available': torch.cuda.is_available(),
            'models_loaded': {
                'iso_model': self.iso_model is not None,
                'lock_model': self.lock_model is not None,
                'ocr_model': self.ocr_model is not None
            },
            'confidence_threshold': self.confidence_threshold
        }
