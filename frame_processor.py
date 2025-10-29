#!/usr/bin/env python3
"""
Frame Processor for Container Detection Pipeline
Handles frame processing, detection, cropping, and OCR
"""

import cv2
import os
import time
from datetime import datetime
from loguru import logger
from config import config
from iso_validator import ISO6346Validator
import json
from collections import deque

class FrameProcessor:
    """Processes individual frames for container detection and OCR"""
    
    def __init__(self, model_manager):
        self.model_manager = model_manager
        self.frame_count = 0
        self.saved_frames: deque[str] = deque(maxlen=config.processing.processed_frames_max)
        
        # Create output directories
        os.makedirs(config.processing.crops_dir, exist_ok=True)
        os.makedirs(config.processing.results_dir, exist_ok=True)
        
        logger.info("Frame processor initialized")
    
    def process_frame(self, frame):
        """Process a single frame and return detection results"""
        try:
            self.frame_count += 1
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            frame_id = self.frame_count
            
            logger.debug(f"Processing frame {self.frame_count}")
            
            frame_results = []
            
            # Save full frame to processed_frames with rolling buffer
            saved_path = self._save_full_frame(frame, frame_id, timestamp)

            # Step 1: Detect ISO containers
            iso_detections = self.model_manager.detect_iso_containers(frame)

            # Step 2: Process each ISO detection (includes OCR + validation)
            processed_iso = []
            for i, detection in enumerate(iso_detections):
                iso_result = self._process_iso_detection(
                    frame, detection, i, timestamp
                )
                if iso_result:
                    frame_results.append(iso_result)
                    processed_iso.append(iso_result)

            # Step 3: Detect locks
            lock_detections = self.model_manager.detect_locks(frame)
            # Locks model diagnostics to dedicated log
            try:
                os.makedirs('logs', exist_ok=True)
                # Add sink once
                if not hasattr(self, '_locks_log_sink_id'):
                    self._locks_log_sink_id = logger.add(os.path.join('logs', 'locks_model.log'), level="DEBUG", enqueue=True)
                if not lock_detections:
                    logger.warning(f"⚠️ Locks model returned no predictions for frame {frame_id}")
                else:
                    logger.info(f"Locks model predictions for frame {frame_id}: {lock_detections}")
            except Exception:
                pass

            # Step 4: Process lock detections
            processed_locks = []
            for i, detection in enumerate(lock_detections):
                lock_result = self._process_lock_detection(
                    detection, i, timestamp
                )
                if lock_result:
                    frame_results.append(lock_result)
                    processed_locks.append(lock_result)

            # Step 5: Save results if any detections found
            if frame_results:
                self._save_frame_results(frame_results, timestamp)
            # Update frames index with canonical predictions for this frame
            self._update_frames_index(frame_id, timestamp, processed_iso, processed_locks, saved_path)
            
            return frame_results
            
        except Exception as e:
            logger.error(f"Error processing frame: {e}")
            return []
    
    def _process_iso_detection(self, frame, detection, index, timestamp):
        """Process a single ISO container detection"""
        try:
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            
            # Add padding to bounding box
            h, w = frame.shape[:2]
            pad_x1 = max(0, x1 - config.processing.crop_padding)
            pad_y1 = max(0, y1 - config.processing.crop_padding)
            pad_x2 = min(w, x2 + config.processing.crop_padding)
            pad_y2 = min(h, y2 + config.processing.crop_padding)
            
            # Crop the region
            crop = frame[pad_y1:pad_y2, pad_x1:pad_x2]
            
            if crop.size == 0:
                logger.warning(f"Invalid crop for detection {index}")
                return None
            
            # Save cropped image if enabled
            crop_filename = None
            if config.processing.save_crops:
                crop_filename = self._save_crop_image(
                    crop, index, timestamp, 'iso'
                )
            
            # Run OCR on the cropped region
            ocr_text = self.model_manager.extract_text(crop)
            ocr_confidence = None  # TrOCR confidence not directly available
            # Validate & rectify ISO (container number unknown here)
            iso_validation = ISO6346Validator.validate_and_rectify(container_number="", iso_code=ocr_text)
            
            # Prepare result
            result = {
                'frame': self.frame_count,
                'timestamp': timestamp,
                'type': 'iso_container',
                'bbox': (x1, y1, x2, y2),
                'confidence': confidence,
                'crop_file': crop_filename,
                'ocr_text': ocr_text,
                'corrected_text': None,
                'crop_bbox': (pad_x1, pad_y1, pad_x2, pad_y2),
                'confidences': {
                    'iso': confidence,
                    'ocr': ocr_confidence
                },
                'global_confidence': self._compute_global_confidence([confidence, ocr_confidence]),
                'lock_result': None,
                # ISO validation artifacts for UI + exports
                'raw_iso_prediction': ocr_text,
                'validated_iso_prediction': iso_validation.get('iso_code'),
                'iso_valid': bool(iso_validation.get('valid')),
                'iso_rectified': bool(iso_validation.get('rectified')),
                'iso_validation_summary': iso_validation.get('summary')
            }
            
            logger.debug(f"ISO detection {index}: bbox={detection['bbox']}, OCR='{ocr_text}'")
            return result
            
        except Exception as e:
            logger.error(f"Error processing ISO detection {index}: {e}")
            return None
    
    def _process_lock_detection(self, detection, index, timestamp):
        """Process a single lock detection"""
        try:
            x1, y1, x2, y2 = detection['bbox']
            confidence = detection['confidence']
            label = detection.get('label') or 'lock'
            
            # Prepare result
            result = {
                'frame': self.frame_count,
                'timestamp': timestamp,
                'type': 'lock',
                'lock_id': int(index + 1),
                'bbox': (x1, y1, x2, y2),
                'confidence': confidence,
                'ocr_text': 'LOCK_DETECTION',
                'corrected_text': None,
                'confidences': {
                    'lock': confidence
                },
                'global_confidence': self._compute_global_confidence([confidence]),
                'lock_result': label
            }
            
            logger.debug(f"Lock detection {index}: bbox={detection['bbox']}")
            return result
            
        except Exception as e:
            logger.error(f"Error processing lock detection {index}: {e}")
            return None
    
    def _save_crop_image(self, crop, index, timestamp, detection_type):
        """Save cropped image to file"""
        try:
            if not config.processing.save_crops:
                return None
            
            # Generate filename
            filename = f"{detection_type}_{timestamp}_frame{self.frame_count:06d}_{index:02d}.jpg"
            filepath = os.path.join(config.processing.crops_dir, filename)
            
            # Save image
            success = cv2.imwrite(filepath, crop)
            
            if success:
                logger.debug(f"Saved crop image: {filepath}")
                return filepath
            else:
                logger.warning(f"Failed to save crop image: {filepath}")
                return None
                
        except Exception as e:
            logger.error(f"Error saving crop image: {e}")
            return None
    
    def _save_frame_results(self, frame_results, timestamp):
        """Save frame processing results to file"""
        try:
            if not config.output.save_detections:
                return
            
            # Generate results filename
            filename = f"results_{timestamp}_frame{self.frame_count:06d}.txt"
            filepath = os.path.join(config.processing.results_dir, filename)
            
            # Write results
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(f"Frame Processing Results - Frame {self.frame_count}\n")
                f.write("=" * 50 + "\n")
                f.write(f"Timestamp: {timestamp}\n")
                f.write(f"Total Detections: {len(frame_results)}\n\n")
                
                for i, result in enumerate(frame_results):
                    f.write(f"Detection {i+1}:\n")
                    f.write(f"  Type: {result['type']}\n")
                    f.write(f"  BBox: {result['bbox']}\n")
                    f.write(f"  Confidence: {result['confidence']:.3f}\n")
                    # Per-model confidences
                    if 'confidences' in result:
                        for model_name, conf_val in result['confidences'].items():
                            if conf_val is None:
                                continue
                            f.write(f"  {model_name.upper()} Confidence: {conf_val:.3f}\n")
                    if result.get('global_confidence') is not None:
                        f.write(f"  Global Confidence: {result['global_confidence']:.3f}\n")
                    
                    if result['type'] == 'iso_container':
                        f.write(f"  OCR Text: '{result['ocr_text']}'\n")
                        if result.get('corrected_text'):
                            f.write(f"  Corrected Text: '{result['corrected_text']}'\n")
                        if result.get('crop_file'):
                            f.write(f"  Crop File: {result['crop_file']}\n")
                    if result['type'] == 'lock' and result.get('lock_result'):
                        f.write(f"  Lock Result: {result['lock_result']}\n")
                    
                    f.write("\n")
            
            logger.debug(f"Saved frame results: {filepath}")
            
        except Exception as e:
            logger.error(f"Error saving frame results: {e}")
    
    def get_stats(self):
        """Get processing statistics"""
        return {
            'frames_processed': self.frame_count,
            'crops_dir': config.processing.crops_dir,
            'results_dir': config.processing.results_dir,
            'save_crops': config.processing.save_crops,
            'save_detections': config.output.save_detections
        }

    def _compute_global_confidence(self, confidences):
        """Compute average of available confidences, ignoring None values."""
        numeric = [c for c in confidences if isinstance(c, (int, float))]
        if not numeric:
            return None
        return sum(numeric) / len(numeric)

    def _save_full_frame(self, frame, frame_id: int, timestamp: str):
        try:
            filename = f"frame_{frame_id}_{timestamp}.jpg"
            path = os.path.join(config.processing.processed_frames_dir, filename)
            cv2.imwrite(path, frame)
            self.saved_frames.append(path)
            # Enforce rolling buffer by manual cleanup if deque overflow would discard silently
            # Since maxlen handles pop-left automatically, ensure disk cleanup when length exceeds
            self._cleanup_processed_frames_dir()
            return path
        except Exception as e:
            logger.error(f"Failed to save full frame: {e}")
            return None

    def _cleanup_processed_frames_dir(self):
        try:
            # If too many files exist, remove oldest beyond configured max
            dir_path = config.processing.processed_frames_dir
            files = sorted(
                [os.path.join(dir_path, f) for f in os.listdir(dir_path) if f.lower().endswith('.jpg')],
                key=lambda p: os.path.getmtime(p)
            )
            excess = max(0, len(files) - config.processing.processed_frames_max)
            for i in range(excess):
                try:
                    os.remove(files[i])
                except Exception:
                    pass
        except Exception as e:
            logger.warning(f"Processed frames cleanup failed: {e}")

    def _update_frames_index(self, frame_id: int, timestamp: str, iso_results, lock_results, frame_path: str):
        try:
            index_path = config.processing.frames_index_file
            os.makedirs(os.path.dirname(index_path), exist_ok=True)
            index = {}
            if os.path.exists(index_path):
                try:
                    with open(index_path, 'r', encoding='utf-8') as f:
                        index = json.load(f) or {}
                except Exception:
                    index = {}
            # Build canonical predictions object
            locks = []
            for li, lr in enumerate(lock_results or []):
                bx = lr.get('bbox') or (0, 0, 0, 0)
                x1, y1, x2, y2 = [int(v) for v in bx]
                locks.append({
                    'id': li + 1,
                    'bbox': [x1, y1, max(0, x2 - x1), max(0, y2 - y1)],
                    'confidence': float(lr.get('confidence', 0.0)),
                    'label': lr.get('lock_result') or lr.get('label') or 'lock'
                })
            # In this pipeline we may have multiple iso crops; record the first as primary
            raw_iso = None
            validated_iso = None
            iso_rectified = False
            if iso_results:
                raw_iso = iso_results[0].get('raw_iso_prediction') or iso_results[0].get('ocr_text')
                validated_iso = iso_results[0].get('validated_iso_prediction') or raw_iso
                iso_rectified = bool(iso_results[0].get('iso_rectified'))

            predictions = {
                'raw_iso': raw_iso,
                'validated_iso': validated_iso,
                'iso_rectified': iso_rectified,
                'locks': locks,
            }

            logger.debug(f"Locks preds for frame {frame_id}: {locks}")

            index[str(frame_id)] = {
                'timestamp': timestamp,
                'frame_path': frame_path,
                'predictions': predictions,
            }
            with open(index_path, 'w', encoding='utf-8') as f:
                json.dump(index, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to update frames index: {e}")
