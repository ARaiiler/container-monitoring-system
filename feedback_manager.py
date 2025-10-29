#!/usr/bin/env python3
"""
Feedback Manager for collecting user corrections and exporting datasets.
Stores feedback as JSON Lines for easy appends and later training.
"""

import json
import os
import time
from typing import Dict, Any, List, Optional
from loguru import logger


class FeedbackManager:
    """Manages saving/loading/exporting user correction feedback."""

    def __init__(self, dataset_dir: str = "results", dataset_file: str = "feedback.jsonl") -> None:
        self.dataset_dir = dataset_dir
        self.dataset_file = dataset_file
        os.makedirs(self.dataset_dir, exist_ok=True)
        self.dataset_path = os.path.join(self.dataset_dir, self.dataset_file)
        # Ensure file exists
        if not os.path.exists(self.dataset_path):
            with open(self.dataset_path, 'w', encoding='utf-8') as f:
                pass
        logger.info(f"FeedbackManager initialized with dataset at: {self.dataset_path}")
        # Structured feedback dataset (JSON array) for retraining
        from config import config
        self.feedback_dataset_json = config.processing.feedback_dataset_file
        if not os.path.exists(self.feedback_dataset_json):
            with open(self.feedback_dataset_json, 'w', encoding='utf-8') as f:
                f.write('[]')
        # Frames index lives elsewhere; managed by FrameProcessor

    def save_correction(self, original_text: str, corrected_text: str, metadata: Optional[Dict[str, Any]] = None) -> None:
        """Append a single correction example to the dataset as JSONL."""
        try:
            record: Dict[str, Any] = {
                "timestamp": time.time(),
                "original": original_text,
                "corrected": corrected_text,
            }
            if metadata:
                record["meta"] = metadata
            with open(self.dataset_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            logger.debug("Saved feedback correction")
        except Exception as e:
            logger.error(f"Failed to save correction: {e}")

    def load_all(self) -> List[Dict[str, Any]]:
        """Load all feedback examples from the dataset."""
        examples: List[Dict[str, Any]] = []
        try:
            with open(self.dataset_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        examples.append(json.loads(line))
                    except Exception:
                        logger.warning("Skipping malformed feedback line")
        except FileNotFoundError:
            logger.warning("Feedback dataset not found when loading; returning empty list")
        return examples

    def export_to_json(self, export_path: str) -> str:
        """Export all feedback to a single JSON file and return the export path."""
        try:
            data = self.load_all()
            export_dir = os.path.dirname(export_path)
            if export_dir:
                os.makedirs(export_dir, exist_ok=True)
            with open(export_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(f"Exported feedback dataset to: {export_path}")
            return export_path
        except Exception as e:
            logger.error(f"Failed to export feedback: {e}")
            raise

    def retrain_with_feedback(self) -> None:
        """Placeholder: Hook to connect feedback dataset to a retraining pipeline."""
        logger.info("Retraining hook called. Connect this to your fine-tuning pipeline.")

    def save_rectification(self,
                           det_metadata: Dict[str, Any],
                           iso_predictions: Dict[str, Any],
                           container_predictions: Dict[str, Any],
                           seal_labels: Dict[str, str],
                           seal_annotations: Any = None,
                           lock_labels: Dict[str, str] = None) -> None:
        """Save a full rectification payload including predictions and seals.

        det_metadata: carries frame/timestamp/bbox/crop_file references
        iso_predictions: per-model ISO text fields before/after corrections
        container_predictions: per-model container number fields before/after
        seal_labels: mapping seal_id -> 'seal'|'no_seal'
        seal_annotations: optional list of new annotations (bboxes), normalized
        """
        try:
            record: Dict[str, Any] = {
                "timestamp": time.time(),
                "type": "rectification",
                "det_meta": det_metadata,
                "iso_predictions": iso_predictions,
                "container_predictions": container_predictions,
                "seal_labels": seal_labels,
                "seal_annotations": seal_annotations or [],
                "lock_labels": lock_labels or {},
            }
            with open(self.dataset_path, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            logger.debug("Saved rectification payload")
            # Also append into structured feedback_dataset.json (array)
            data = []
            try:
                with open(self.feedback_dataset_json, 'r', encoding='utf-8') as f:
                    data = json.load(f) or []
            except Exception:
                data = []
            data.append(record)
            with open(self.feedback_dataset_json, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"Failed to save rectification: {e}")


