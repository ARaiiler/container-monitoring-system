#!/usr/bin/env python3
"""
RectifyPopup: Popup window for manual correction of predictions and seals.
"""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict
from loguru import logger
import os
import cv2
from dataset_exporter import DatasetExporter
from ui_theme import apply_app_theme

# Import ISO decoding function
from iso_interpretation import decode_iso


class RectifyPopup:
    def __init__(self, parent, detection: Dict[str, Any], feedback_manager) -> None:
        self.parent = parent
        self.det = detection
        self.feedback = feedback_manager
        self.window = tk.Toplevel(parent)
        self.window.title("Rectify Predictions")
        self.window.geometry("1000x700")
        self.window.grab_set()

        # Apply theme to this toplevel
        try:
            apply_app_theme(self.window)
        except Exception:
            pass

        # Layout: left main content (scrollable), right side controls
        left_container = ttk.Frame(self.window)
        left_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Scrollable canvas setup
        self.main_canvas = tk.Canvas(left_container, highlightthickness=0, bg='#F5F5F5')
        self.main_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.main_scrollbar = ttk.Scrollbar(left_container, orient=tk.VERTICAL, command=self.main_canvas.yview)
        self.main_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.main_canvas.configure(yscrollcommand=self.main_scrollbar.set)

        # Inner frame that will hold all main content
        main = ttk.Frame(self.main_canvas)
        self.main_window_id = self.main_canvas.create_window((0, 0), window=main, anchor="nw")

        def _on_frame_configure(event=None):
            try:
                self.main_canvas.configure(scrollregion=self.main_canvas.bbox("all"))
                # Expand inner frame width to canvas width
                self.main_canvas.itemconfigure(self.main_window_id, width=self.main_canvas.winfo_width())
            except Exception:
                pass

        def _on_mousewheel(event):
            try:
                delta = -1 * (event.delta // 120)
                self.main_canvas.yview_scroll(delta, "units")
            except Exception:
                pass

        main.bind("<Configure>", _on_frame_configure)
        self.main_canvas.bind_all("<MouseWheel>", _on_mousewheel)

        right = ttk.Frame(self.window)
        right.pack(side=tk.RIGHT, fill=tk.Y, padx=10, pady=10)

        # Top section: frame image
        img_frame = ttk.LabelFrame(main, text="Captured Frame")
        img_frame.pack(fill=tk.BOTH, expand=False)
        self.image_label = ttk.Label(img_frame, style='Video.TLabel')
        self.image_label.pack(fill=tk.BOTH, expand=True)
        self._render_frame_preview()

        # Prediction section
        pred_frame = ttk.LabelFrame(main, text="Predictions (Editable)")
        pred_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        # ISO and Container predictions
        self.iso_entries: Dict[str, tk.Entry] = {}
        self.iso_labels: Dict[str, tk.Label] = {}
        self.container_entries: Dict[str, tk.Entry] = {}

        row = 0
        ttk.Label(pred_frame, text="ISO Predictions").grid(row=row, column=0, sticky=tk.W, pady=2)
        row += 1

        validated_iso, raw_iso = self._load_iso_from_index()

        # Show validated and raw ISO
        for key, label, value in (
            ('validated', 'Raw OCR', validated_iso),
            ('raw', 'ISO (Corrected/Validated)', raw_iso or self.det.get('ocr_text', ''))
        ):
            ttk.Label(pred_frame, text=label).grid(row=row, column=0, sticky=tk.W)

            entry = ttk.Entry(pred_frame, width=20)
            entry.insert(0, value or '')
            entry.grid(row=row, column=1, sticky=tk.W, padx=6, pady=2)
            self.iso_entries[key] = entry

            # Add interpretation label next to entry
            interp_text = self._interpret_iso(entry.get())
            interpretation_label = ttk.Label(
                pred_frame,
                text=interp_text,
                foreground='#2563eb',
                wraplength=280,
                justify="left"
            )
            interpretation_label.grid(row=row, column=2, sticky=tk.W, padx=6)
            self.iso_labels[key] = interpretation_label

            # Bind update on key release
            entry.bind('<KeyRelease>', lambda e, k=key: self._update_iso_interpretation(k))

            row += 1

        try:
            if not validated_iso:
                # Highlight invalid in red
                self.iso_entries['validated'].configure(foreground='#b91c1c')
        except Exception:
            pass

        ttk.Label(pred_frame, text="Container Predictions").grid(row=row, column=0, sticky=tk.W, pady=(8, 2))
        row += 1
        for key, label in (('ocr', 'Container (OCR)'), ('iso', 'Container (Detector)')):
            ttk.Label(pred_frame, text=label).grid(row=row, column=0, sticky=tk.W)
            entry = ttk.Entry(pred_frame, width=40)
            entry.insert(0, self.det.get('ocr_text', '') if key == 'ocr' else '')
            entry.grid(row=row, column=1, sticky=tk.W, padx=6, pady=2)
            self.container_entries[key] = entry
            row += 1

        # Locks predictions section
        locks_frame = ttk.LabelFrame(main, text="Locks Predictions (Editable)")
        locks_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        self.lock_vars: Dict[str, tk.StringVar] = {}
        locks = self._load_locks_from_index()
        if locks:
            for lk in locks:
                rowf = ttk.Frame(locks_frame)
                rowf.pack(fill=tk.X, pady=2)
                info = f"Lock {lk.get('id')}  conf={lk.get('confidence', 0.0):.2f}  bbox={lk.get('bbox')}"
                ttk.Label(rowf, text=info).pack(side=tk.LEFT)
                var = tk.StringVar(value=str(lk.get('label') or 'lock'))
                self.lock_vars[str(lk.get('id'))] = var
                ttk.Entry(rowf, textvariable=var, width=18).pack(side=tk.RIGHT, padx=6)
        else:
            ttk.Label(
                locks_frame,
                text="No locks predictions available for this frame (see logs).",
                foreground='#b45309'
            ).pack(anchor=tk.W)
            try:
                logger.warning("RectifyPopup: no locks found in frames_index for this frame")
            except Exception:
                pass

        # Seal detections section
        seals_frame = ttk.LabelFrame(main, text="Seal Detections")
        seals_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        ttk.Label(seals_frame, text="For each detected seal, choose label:").pack(anchor=tk.W)

        # Placeholder list; current pipeline flags lock detections as lock_result; treat each lock as a seal candidate
        self.seal_vars: Dict[str, tk.StringVar] = {}
        seal_items = []
        if self.det.get('type') == 'lock':
            seal_items = [self.det]

        for idx, s in enumerate(seal_items):
            var = tk.StringVar(value='seal')
            self.seal_vars[f'seal_{idx}'] = var
            rowf = ttk.Frame(seals_frame)
            rowf.pack(fill=tk.X, pady=2)
            ttk.Label(rowf, text=f"Seal {idx+1}").pack(side=tk.LEFT)
            ttk.Radiobutton(rowf, text="seal", variable=var, value='seal').pack(side=tk.LEFT, padx=6)
            ttk.Radiobutton(rowf, text="no_seal", variable=var, value='no_seal').pack(side=tk.LEFT, padx=6)

        # Side controls
        ttk.Button(right, text="Highlight seal", command=self._open_highlighter).pack(fill=tk.X, pady=6)
        ttk.Button(right, text="Save new predictions", command=self._save_predictions).pack(fill=tk.X, pady=6)
        ttk.Button(right, text="Cancel", command=self.window.destroy).pack(fill=tk.X, pady=6)

        # Save confirmation overlay
        self.overlay = tk.Canvas(self.window, width=80, height=80, highlightthickness=0, bg='#FFFFFF')
        self.overlay.place_forget()

    def _interpret_iso(self, code: str) -> str:
        if not code:
            return ""
        try:
            text = decode_iso(code)
            # Convert multi-line to a single readable line
            return " | ".join(text.split("\n"))
        except Exception:
            return "Invalid code"

    def _update_iso_interpretation(self, key: str) -> None:
        code = self.iso_entries[key].get()
        self.iso_labels[key].configure(text=self._interpret_iso(code))

    def _render_frame_preview(self) -> None:
        try:
            img_path = self._frame_path_from_index()
            if img_path and os.path.exists(img_path):
                img = cv2.imread(img_path)
                if img is None:
                    return
                img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                from PIL import Image, ImageTk
                pil = Image.fromarray(img)
                pil = pil.resize((640, 360))
                photo = ImageTk.PhotoImage(pil)
                self.image_label.photo = photo
                self.image_label.configure(image=photo)
        except Exception as e:
            logger.error(f"Failed to render frame preview: {e}")

    def _open_highlighter(self) -> None:
        try:
            from seal_highlighter import SealHighlighter
            SealHighlighter(self.window, self.det)
        except Exception as e:
            logger.error(f"Failed to open seal highlighter: {e}")

    def _save_predictions(self) -> None:
        try:
            iso_preds = {k: v.get() for k, v in self.iso_entries.items()}
            cont_preds = {k: v.get() for k, v in self.container_entries.items()}
            seals = {k: v.get() for k, v in self.seal_vars.items()}
            locks = {k: v.get() for k, v in getattr(self, 'lock_vars', {}).items()}
            meta = {
                'type': self.det.get('type'),
                'timestamp': self.det.get('timestamp'),
                'frame': self.det.get('frame'),
                'bbox': self.det.get('bbox'),
                'crop_file': self.det.get('crop_file'),
                'frame_path': self._frame_path_from_index(),
            }
            annotations = self.det.get('manual_seal_annotations', [])
            self.feedback.save_rectification(meta, iso_preds, cont_preds, seals, annotations, locks)
            try:
                exporter = DatasetExporter()
                exporter.regenerate_from_feedback()
                created = self._verify_latest_label()
                if not created:
                    logger.error("YOLO label verification failed for latest feedback item")
                    return
                exporter.zip_async()
            except Exception as e:
                logger.error(f"Failed to regenerate/export YOLO dataset: {e}")
            self._show_checkmark()
        except Exception as e:
            logger.error(f"Failed to save predictions: {e}")

    def _frame_path_from_index(self):
        try:
            from config import config
            index_path = config.processing.frames_index_file
            if not os.path.exists(index_path):
                return self.det.get('crop_file')
            import json
            with open(index_path, 'r', encoding='utf-8') as f:
                index = json.load(f) or {}
            key = str(self.det.get('frame'))
            item = index.get(key) or {}
            return item.get('frame_path') or self.det.get('crop_file')
        except Exception:
            return self.det.get('crop_file')

    def _load_iso_from_index(self):
        try:
            from config import config
            index_path = config.processing.frames_index_file
            if not os.path.exists(index_path):
                return None, self.det.get('ocr_text', '')
            import json
            with open(index_path, 'r', encoding='utf-8') as f:
                index = json.load(f) or {}
            key = str(self.det.get('frame'))
            entry = index.get(key) or {}
            preds = entry.get('predictions') or {}
            return preds.get('validated_iso'), preds.get('raw_iso')
        except Exception:
            return None, self.det.get('ocr_text', '')

    def _load_locks_from_index(self):
        try:
            from config import config
            index_path = config.processing.frames_index_file
            if not os.path.exists(index_path):
                return []
            import json
            with open(index_path, 'r', encoding='utf-8') as f:
                index = json.load(f) or {}
            key = str(self.det.get('frame'))
            entry = index.get(key) or {}
            preds = entry.get('predictions') or {}
            return preds.get('locks') or []
        except Exception:
            return []

    def _show_checkmark(self) -> None:
        self.overlay.place(relx=0.5, rely=0.5, anchor=tk.CENTER)
        self.overlay.delete("all")
        self.overlay.configure(width=80, height=80)
        text_id = self.overlay.create_text(40, 40, text='✔', fill='#22c55e', font=('Arial', 48, 'bold'))

        steps = 25
        duration_ms = 2500
        interval = max(1, duration_ms // steps)

        def step(i=0):
            if i >= steps:
                self.overlay.place_forget()
                return
            r, g, b = 34, 197, 94
            factor = (steps - i) / steps
            cr = int(255 - (255 - r) * factor)
            cg = int(255 - (255 - g) * factor)
            cb = int(255 - (255 - b) * factor)
            self.overlay.itemconfig(text_id, fill=f'#{cr:02x}{cg:02x}{cb:02x}')
            self.window.after(interval, lambda: step(i + 1))

        step(0)

    def _verify_latest_label(self) -> bool:
        try:
            from config import config
            import json
            dataset_path = config.processing.feedback_dataset_file
            if not os.path.exists(dataset_path):
                return False
            with open(dataset_path, 'r', encoding='utf-8') as f:
                data = json.load(f) or []
            if not data:
                return False
            idx = len(data) - 1
            img_basename = f"fb_{idx:06d}.jpg"
            lbl_basename = img_basename.replace('.jpg', '.txt')
            labels_dir = os.path.join(config.processing.feedback_yolo_dir, 'labels')
            label_path = os.path.join(labels_dir, lbl_basename)
            ann = data[idx].get('seal_annotations') or []
            if ann:
                if not os.path.exists(label_path):
                    return False
                try:
                    with open(label_path, 'r', encoding='utf-8') as lf:
                        content = lf.read().strip()
                        return len(content) > 0
                except Exception:
                    return False
            if not os.path.exists(label_path):
                try:
                    with open(label_path, 'w', encoding='utf-8') as lf:
                        lf.write("")
                except Exception:
                    return False
            return True
        except Exception as e:
            logger.error(f"Label verification error: {e}")
            return False