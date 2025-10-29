#!/usr/bin/env python3
"""
SealHighlighter: Tool to draw rectangles on the FULL FRAME to annotate seals.
After each rectangle, prompts for 'seal' or 'no_seal'. Stores annotations on the
provided detection dict under 'manual_seal_annotations' with normalized bbox + label.
"""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List
from loguru import logger
import os
import cv2
from ui_theme import apply_app_theme


class SealHighlighter:
    def __init__(self, parent, detection: Dict[str, Any]) -> None:
        self.parent = parent
        self.det = detection
        self.window = tk.Toplevel(parent)
        self.window.title("Highlight Seal")
        self.window.geometry("900x600")
        self.window.grab_set()

        # Apply theme to this toplevel
        try:
            apply_app_theme(self.window)
        except Exception:
            pass

        self.canvas = tk.Canvas(self.window, bg="#000000", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.image_photo = None
        self.image_id = None
        self.start_x = None
        self.start_y = None
        self.current_rect = None
        self.rects: List[Dict[str, float]] = []

        self._load_image()
        self.canvas.bind('<ButtonPress-1>', self._on_press)
        self.canvas.bind('<B1-Motion>', self._on_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_release)

        bottom = ttk.Frame(self.window)
        bottom.pack(fill=tk.X)
        ttk.Button(bottom, text="Clear", command=self._clear).pack(side=tk.LEFT, padx=6, pady=6)
        ttk.Button(bottom, text="Done", command=self._done).pack(side=tk.RIGHT, padx=6, pady=6)

    def _load_image(self) -> None:
        try:
            img_path = self._frame_path_from_index()
            if not img_path or not os.path.exists(img_path):
                return
            img = cv2.imread(img_path)
            if img is None:
                return
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            from PIL import Image, ImageTk
            h, w = img.shape[:2]
            scale = 900 / max(w, h)
            new_w, new_h = int(w * scale), int(h * scale)
            pil = Image.fromarray(img).resize((new_w, new_h))
            self.image_photo = ImageTk.PhotoImage(pil)
            self.image_id = self.canvas.create_image(10, 10, anchor=tk.NW, image=self.image_photo)
            self.canvas.config(scrollregion=self.canvas.bbox(tk.ALL))
        except Exception as e:
            logger.error(f"Failed to load image for highlighter: {e}")

    def _on_press(self, event) -> None:
        self.start_x = event.x
        self.start_y = event.y
        if self.current_rect:
            self.canvas.delete(self.current_rect)
            self.current_rect = None

    def _on_drag(self, event) -> None:
        if self.start_x is None or self.start_y is None:
            return
        if self.current_rect:
            self.canvas.coords(self.current_rect, self.start_x, self.start_y, event.x, event.y)
        else:
            self.current_rect = self.canvas.create_rectangle(self.start_x, self.start_y, event.x, event.y, outline='#22c55e', width=2)

    def _on_release(self, event) -> None:
        if self.start_x is None or self.start_y is None:
            return
        x1, y1, x2, y2 = self.start_x, self.start_y, event.x, event.y
        self.start_x = None
        self.start_y = None
        if self.current_rect:
            bbox = self._to_normalized_bbox(x1, y1, x2, y2)
            self._prompt_label_and_store(bbox)
        self.current_rect = None

    def _to_normalized_bbox(self, x1, y1, x2, y2) -> Dict[str, float]:
        # Normalize to the displayed image rectangle within the canvas
        bbox = self.canvas.bbox(self.image_id)
        if not bbox:
            return {"x1": 0, "y1": 0, "x2": 0, "y2": 0}
        img_x1, img_y1, img_x2, img_y2 = bbox
        disp_w = max(1.0, float(img_x2 - img_x1))
        disp_h = max(1.0, float(img_y2 - img_y1))
        # Clamp draw coords to image bounds
        x1 = max(img_x1, min(img_x2, x1))
        x2 = max(img_x1, min(img_x2, x2))
        y1 = max(img_y1, min(img_y2, y1))
        y2 = max(img_y1, min(img_y2, y2))
        # Convert to image-local normalized coords
        nx1 = (min(x1, x2) - img_x1) / disp_w
        ny1 = (min(y1, y2) - img_y1) / disp_h
        nx2 = (max(x1, x2) - img_x1) / disp_w
        ny2 = (max(y1, y2) - img_y1) / disp_h
        return {"x1": max(0.0, min(1.0, nx1)), "y1": max(0.0, min(1.0, ny1)), "x2": max(0.0, min(1.0, nx2)), "y2": max(0.0, min(1.0, ny2))}

    def _clear(self) -> None:
        for item in list(self.canvas.find_all()):
            if item != self.image_id:
                self.canvas.delete(item)
        self.rects.clear()

    def _done(self) -> None:
        try:
            self.det['manual_seal_annotations'] = list(self.rects)
        except Exception:
            pass
        self.window.destroy()

    def _prompt_label_and_store(self, bbox: Dict[str, float]) -> None:
        # Modal to choose label for this bbox
        modal = tk.Toplevel(self.window)
        modal.title("Label annotation")
        modal.geometry("260x120")
        modal.transient(self.window)
        modal.grab_set()
        var = tk.StringVar(value='seal')
        ttk.Label(modal, text="Choose label for this box:").pack(pady=6)
        row = ttk.Frame(modal)
        row.pack(pady=6)
        ttk.Radiobutton(row, text="seal", variable=var, value='seal').pack(side=tk.LEFT, padx=8)
        ttk.Radiobutton(row, text="no_seal", variable=var, value='no_seal').pack(side=tk.LEFT, padx=8)
        btns = ttk.Frame(modal)
        btns.pack(pady=8)

        def accept():
            label = var.get()
            self.rects.append({"bbox": bbox, "label": label})
            try:
                self.window.focus_set()
            except Exception:
                pass
            modal.destroy()

        def cancel():
            # Remove only the last drawn rectangle (current one)
            try:
                if self.current_rect:
                    try:
                        self.canvas.delete(self.current_rect)
                    except Exception:
                        pass
                    self.current_rect = None
                self.window.focus_set()
            except Exception:
                pass
            modal.destroy()

        ttk.Button(btns, text="OK", command=accept).pack(side=tk.LEFT, padx=10)
        ttk.Button(btns, text="Cancel", command=cancel).pack(side=tk.LEFT, padx=10)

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


