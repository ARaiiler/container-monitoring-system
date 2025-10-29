#!/usr/bin/env python3
"""
DatasetExporter: Builds YOLO dataset from feedback corrections and annotations,
and asynchronously zips it for download.
"""

import os
import json
import threading
import shutil
from typing import Dict, Any, List
from loguru import logger
from config import config
import cv2


class DatasetExporter:
    def __init__(self) -> None:
        self.images_dir = os.path.join(config.processing.feedback_yolo_dir, 'images')
        self.labels_dir = os.path.join(config.processing.feedback_yolo_dir, 'labels')
        self.export_zip_path = os.path.join(config.processing.exports_dir, 'feedback_yolo.zip')
        os.makedirs(self.images_dir, exist_ok=True)
        os.makedirs(self.labels_dir, exist_ok=True)

    def regenerate_from_feedback(self) -> None:
        """Rebuild YOLO dataset from feedback_dataset.json."""
        try:
            dataset_path = config.processing.feedback_dataset_file
            if not os.path.exists(dataset_path):
                logger.warning("No feedback_dataset.json found to export")
                return
            with open(dataset_path, 'r', encoding='utf-8') as f:
                data = json.load(f) or []

            # Load frames index for locks predictions
            frames_index_path = config.processing.frames_index_file
            frames_index: Dict[str, Any] = {}
            if os.path.exists(frames_index_path):
                try:
                    with open(frames_index_path, 'r', encoding='utf-8') as ff:
                        frames_index = json.load(ff) or {}
                except Exception as e:
                    logger.warning(f"Could not read frames_index.json: {e}")

            # Clear existing labels/images
            for d in (self.images_dir, self.labels_dir):
                for name in os.listdir(d):
                    try:
                        os.remove(os.path.join(d, name))
                    except Exception:
                        pass

            # Class mapping
            class_map = {
                'seal': 0,
                'no_seal': 1,
            }

            # Rebuild
            for i, item in enumerate(data):
                try:
                    det_meta = item.get('det_meta') or {}
                    frame_path = det_meta.get('frame_path') or det_meta.get('crop_file')
                    if not frame_path or not os.path.exists(frame_path):
                        continue
                    # Copy image
                    img_basename = f"fb_{i:06d}.jpg"
                    out_img_path = os.path.join(self.images_dir, img_basename)
                    shutil.copyfile(frame_path, out_img_path)

                    # Read image size for normalization
                    try:
                        img = cv2.imread(frame_path)
                        ih, iw = img.shape[:2] if img is not None else (0, 0)
                    except Exception:
                        ih, iw = 0, 0

                    # Build labels from seals and locks
                    labels: List[str] = []
                    ann = item.get('seal_annotations') or []
                    for a in ann:
                        bbox = a.get('bbox') if isinstance(a, dict) else a
                        label = (a.get('label') if isinstance(a, dict) else 'seal') or 'seal'
                        if not bbox:
                            continue
                        x1 = float(bbox.get('x1', 0.0))
                        y1 = float(bbox.get('y1', 0.0))
                        x2 = float(bbox.get('x2', 0.0))
                        y2 = float(bbox.get('y2', 0.0))
                        x1, x2 = sorted([max(0.0, min(1.0, x1)), max(0.0, min(1.0, x2))])
                        y1, y2 = sorted([max(0.0, min(1.0, y1)), max(0.0, min(1.0, y2))])
                        if label in class_map:
                            cls = class_map[label]
                            xc = (x1 + x2) / 2.0
                            yc = (y1 + y2) / 2.0
                            w = max(1e-6, x2 - x1)
                            h = max(1e-6, y2 - y1)
                            labels.append(f"{cls} {xc:.6f} {yc:.6f} {w:.6f} {h:.6f}")

                    # Locks from frames_index using det_meta.frame and optional lock_labels overrides
                    try:
                        frame_id = str(det_meta.get('frame')) if det_meta.get('frame') is not None else None
                        lock_labels = item.get('lock_labels') or {}
                        if frame_id and frame_id in frames_index:
                            pred_entry = frames_index.get(frame_id) or {}
                            preds = pred_entry.get('predictions') or {}
                            locks = preds.get('locks') or []
                            if not locks:
                                logger.debug(f"No locks in frames_index for frame {frame_id}")
                            if iw > 0 and ih > 0:
                                for lk in locks:
                                    lbl = str(lock_labels.get(str(lk.get('id')), lk.get('label') or '')).strip()
                                    if not lbl:
                                        lbl = 'no_seal'
                                    if lbl not in class_map:
                                        continue
                                    cls = class_map[lbl]
                                    bbox = lk.get('bbox') or [0, 0, 0, 0]
                                    x, y, w, h = [float(v) for v in bbox]
                                    # Convert absolute pixels to normalized YOLO
                                    xc = (x + w / 2.0) / max(1.0, iw)
                                    yc = (y + h / 2.0) / max(1.0, ih)
                                    wn = max(1e-6, w / max(1.0, iw))
                                    hn = max(1e-6, h / max(1.0, ih))
                                    # Clamp
                                    xc = min(1.0, max(0.0, xc))
                                    yc = min(1.0, max(0.0, yc))
                                    wn = min(1.0, max(1e-6, wn))
                                    hn = min(1.0, max(1e-6, hn))
                                    labels.append(f"{cls} {xc:.6f} {yc:.6f} {wn:.6f} {hn:.6f}")
                            else:
                                logger.warning(f"Skipping lock export for frame {frame_id}: unknown image size")
                        else:
                            if frame_id is None:
                                logger.debug("Feedback item missing frame id; cannot attach locks")
                            else:
                                logger.debug(f"Frame {frame_id} not found in frames_index for locks")
                    except Exception as e:
                        logger.warning(f"Failed to include locks for feedback item {i}: {e}")

                    # Write label file
                    label_basename = img_basename.replace('.jpg', '.txt')
                    out_label_path = os.path.join(self.labels_dir, label_basename)
                    with open(out_label_path, 'w', encoding='utf-8') as lf:
                        lf.write("\n".join(labels))
                except Exception as e:
                    logger.warning(f"Skipping feedback item due to error: {e}")

            logger.info("YOLO dataset regenerated from feedback")
        except Exception as e:
            logger.error(f"Failed to regenerate YOLO dataset: {e}")

    def zip_async(self) -> None:
        """Create ZIP of YOLO dataset asynchronously (non-blocking) if dataset is large enough."""
        # Count pairs (image/label)
        try:
            imgs = [f for f in os.listdir(self.images_dir) if f.lower().endswith('.jpg')]
            pairs = 0
            for img in imgs:
                lbl = os.path.join(self.labels_dir, img.replace('.jpg', '.txt'))
                if os.path.exists(lbl):
                    pairs += 1
            if pairs < 400:
                logger.info(f"Skipping zip: dataset too small ({pairs} pairs < 400)")
                return
        except Exception as e:
            logger.warning(f"Could not count dataset pairs before zipping: {e}")
            return

        def worker():
            try:
                # Overwrite existing zip
                if os.path.exists(self.export_zip_path):
                    try:
                        os.remove(self.export_zip_path)
                    except Exception:
                        pass
                base_dir = config.processing.feedback_yolo_dir
                # shutil.make_archive produces base_name + .zip
                base_name = os.path.join(config.processing.exports_dir, 'feedback_yolo')
                # Remove any previous .zip
                for ext in ('.zip', '.tar', '.gztar'):
                    path = base_name + ext
                    if os.path.exists(path):
                        try:
                            os.remove(path)
                        except Exception:
                            pass
                shutil.make_archive(base_name, 'zip', base_dir)
                logger.info(f"Asynchronous ZIP created at {base_name + '.zip'}")
            except Exception as e:
                logger.error(f"Failed to create ZIP: {e}")

        threading.Thread(target=worker, daemon=True).start()


