#!/usr/bin/env python3
"""
Desktop UI (Tkinter) for Container Detection Pipeline
Shows live frame and a table of recent detections from the local processing loop.
"""

import argparse
import os
import sys
import threading
import time
from collections import deque
from typing import List, Dict, Any

import cv2
from loguru import logger

try:
    import tkinter as tk
    from tkinter import ttk
except Exception as e:
    print("Tkinter is required to run the desktop UI.")
    raise

from rtsp_processor import RTSPProcessor
from feedback_manager import FeedbackManager
from ui_theme import apply_app_theme


class DesktopApp:
    def __init__(self, rtsp_url: str | None, camera_id: str, fps: int) -> None:
        self.rtsp_url = rtsp_url or ""
        self.camera_id = camera_id
        self.fps = fps
        self.frame_interval = 1.0 / max(1, fps)

        # Processing
        self.processor = RTSPProcessor(self.rtsp_url) if self.rtsp_url else None
        self.running = False

        # Memory of last successful RTSP URLs (most recent first, max 5)
        self.recent_rtsp_urls: List[str] = []

        # Data
        self.latest_bgr_frame = None
        self.recent_detections: deque[Dict[str, Any]] = deque(maxlen=200)
        self.stats: Dict[str, Any] = {
            'frames_processed': 0,
            'containers_detected': 0,
            'locks_detected': 0,
            'start_time': time.time(),
        }
        # Feedback manager
        self.feedback = FeedbackManager(dataset_dir="results", dataset_file="feedback.jsonl")
        # Inline edit state flag
        self._is_editing_cell = False

        # UI
        self.root = tk.Tk()
        self.root.title(f"Container Detection - {camera_id}")
        self.root.geometry("1100x700")

        # Apply global ttk theme
        try:
            apply_app_theme(self.root)
        except Exception:
            pass

        # Top frame: video
        video_frame = ttk.LabelFrame(self.root, text="Live Video")
        video_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=10, pady=10)
        # Fixed display area to prevent growth
        self.display_width = 960
        self.display_height = 540
        video_container = ttk.Frame(video_frame, width=self.display_width, height=self.display_height, style='Video.TFrame')
        video_container.pack(fill=tk.NONE, expand=False)
        video_container.pack_propagate(False)
        self.video_label = ttk.Label(video_container, style='Video.TLabel')
        self.video_label.pack(fill=tk.BOTH, expand=True)

        # Controls
        controls = ttk.Frame(self.root)
        controls.pack(fill=tk.X, padx=10)
        self.start_btn = ttk.Button(controls, text="Start", command=self.start)
        self.start_btn.pack(side=tk.LEFT, padx=5)
        self.stop_btn = ttk.Button(controls, text="Stop", command=self.stop, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5)
        self.export_btn = ttk.Button(controls, text="Export Feedback", command=self._export_feedback)
        self.export_btn.pack(side=tk.LEFT, padx=5)
        self.retrain_btn = ttk.Button(controls, text="Retrain Hook", command=self._retrain_hook)
        self.retrain_btn.pack(side=tk.LEFT, padx=5)
        self.open_exports_btn = ttk.Button(controls, text="Open Exports Folder", command=self._open_exports)
        self.open_exports_btn.pack(side=tk.LEFT, padx=5)

        # Stats
        self.stats_var = tk.StringVar(value="Frames: 0 | Containers: 0 | Locks: 0 | FPS: 0")
        self.stats_label = ttk.Label(controls, textvariable=self.stats_var, style='Status.TLabel')
        self.stats_label.pack(side=tk.RIGHT)

        # Bottom frame: detections table
        table_frame = ttk.LabelFrame(self.root, text="Recent Detections")
        table_frame.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True, padx=10, pady=10)

        columns = (
            "type",
            "global_conf",
            "per_model_conf",
            "ocr_text",
            "rectify",
            "lock_result",
            "time",
        )
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=10)
        self.tree.heading("type", text="Type")
        self.tree.heading("global_conf", text="Global Conf")
        self.tree.heading("per_model_conf", text="Per-Model Conf")
        self.tree.heading("ocr_text", text="TrOCR Pred.")
        self.tree.heading("rectify", text="Rectify")
        self.tree.heading("lock_result", text="Lock Result")
        self.tree.heading("time", text="Time")
        self.tree.column("type", width=100, anchor=tk.W)
        self.tree.column("global_conf", width=100, anchor=tk.W)
        self.tree.column("per_model_conf", width=240, anchor=tk.W)
        self.tree.column("ocr_text", width=240, anchor=tk.W)
        self.tree.column("rectify", width=120, anchor=tk.W)
        self.tree.column("lock_result", width=140, anchor=tk.W)
        self.tree.column("time", width=120, anchor=tk.W)
        self.tree.pack(fill=tk.BOTH, expand=True)

        # Zebra striping for readability
        try:
            self.tree.tag_configure('oddrow', background='#FAFAFA')
            self.tree.tag_configure('evenrow', background='#FFFFFF')
        except Exception:
            pass

        # Bind clicks for Rectify button
        self.tree.bind('<Button-1>', self._on_tree_click)

        # Periodic UI refresh
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(100, self._update_ui_loop)

        logger.info("Desktop app initialized")

    def start(self) -> None:
        if self.running:
            return
        # Always prompt for RTSP URL via modal popup (allows selecting previous URLs)
        self._open_rtsp_popup()

    def _begin_processing(self) -> None:
        # Assumes self.processor is connected successfully
        try:
            if not self.processor:
                return
            self.running = True
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
            self.worker_thread = threading.Thread(target=self._processing_loop, daemon=True)
            self.worker_thread.start()
        except Exception:
            # Keep UI responsive even if something unexpected happens
            self.running = False

    def _open_rtsp_popup(self) -> None:
        # Modal popup to enter RTSP URL
        popup = tk.Toplevel(self.root)
        popup.title("Connect to RTSP Stream")
        popup.geometry("480x200")
        popup.transient(self.root)
        popup.grab_set()

        # Apply theme if available
        try:
            from ui_theme import apply_app_theme
            apply_app_theme(popup)
        except Exception:
            pass

        container = ttk.Frame(popup)
        container.pack(fill=tk.BOTH, expand=True, padx=16, pady=16)

        ttk.Label(container, text="Enter RTSP URL", style='Subheader.TLabel').pack(anchor=tk.W)
        entry_var = tk.StringVar(value=self.rtsp_url or (self.recent_rtsp_urls[0] if self.recent_rtsp_urls else ""))
        combo = ttk.Combobox(container, textvariable=entry_var, values=self.recent_rtsp_urls, width=56)
        combo.pack(fill=tk.X, pady=(8, 4))
        try:
            combo.configure(state='normal')  # allow typing
        except Exception:
            pass
        combo.focus_set()

        status_label = ttk.Label(container, text="", foreground="#1B9AAA")
        status_label.pack(anchor=tk.W)
        error_label = ttk.Label(container, text="", foreground="#b91c1c")
        error_label.pack(anchor=tk.W, pady=(2, 8))

        btn_row = ttk.Frame(container)
        btn_row.pack(fill=tk.X)

        def on_connect() -> None:
            url = (entry_var.get() or '').strip()
            # Reset messages
            try:
                status_label.configure(text="")
                error_label.configure(text="")
            except Exception:
                pass
            if not url or not url.lower().startswith('rtsp://'):
                try:
                    error_label.configure(text="Invalid URL. It must start with rtsp://")
                except Exception:
                    pass
                return

            # Disable connect button during attempt
            try:
                connect_btn.configure(state=tk.DISABLED)
                cancel_btn.configure(state=tk.DISABLED)
                status_label.configure(text="Connecting...")
            except Exception:
                pass

            def do_connect():
                success = False
                failure_reason = ""
                proc = None
                try:
                    proc = RTSPProcessor(url)
                    if proc.connect():
                        success = True
                    else:
                        failure_reason = "Cannot connect"
                except Exception as e:
                    # Capture a concise reason for UI
                    failure_reason = str(e) or "Cannot connect"

                def on_finish():
                    # Re-enable buttons
                    try:
                        connect_btn.configure(state=tk.NORMAL)
                        cancel_btn.configure(state=tk.NORMAL)
                        status_label.configure(text="")
                    except Exception:
                        pass
                    if success and proc is not None:
                        # Save URL and processor, remember in MRU list
                        self.rtsp_url = url
                        self.processor = proc
                        # Update MRU (most recent first, unique, max 5)
                        try:
                            if url in self.recent_rtsp_urls:
                                self.recent_rtsp_urls.remove(url)
                            self.recent_rtsp_urls.insert(0, url)
                            if len(self.recent_rtsp_urls) > 5:
                                self.recent_rtsp_urls.pop()
                        except Exception:
                            pass
                        # Close popup and begin processing
                        try:
                            popup.grab_release()
                        except Exception:
                            pass
                        popup.destroy()
                        self._begin_processing()
                    else:
                        # Show failure reason, keep popup open for retry
                        try:
                            error_label.configure(text=failure_reason or "Cannot connect")
                        except Exception:
                            pass

                # Marshal UI updates back on main thread
                self.root.after(0, on_finish)

            threading.Thread(target=do_connect, daemon=True).start()

        def on_cancel() -> None:
            try:
                popup.grab_release()
            except Exception:
                pass
            popup.destroy()

        connect_btn = ttk.Button(btn_row, text="Connect", command=on_connect, style='Accent.TButton')
        connect_btn.pack(side=tk.RIGHT)
        cancel_btn = ttk.Button(btn_row, text="Cancel", command=on_cancel)
        cancel_btn.pack(side=tk.RIGHT, padx=(0, 8))

        # Handle Enter/Escape keys
        popup.bind('<Return>', lambda e: on_connect())
        popup.bind('<Escape>', lambda e: on_cancel())

    def stop(self) -> None:
        if not self.running:
            return
        logger.info("Stopping processing...")
        self.running = False
        try:
            if self.processor:
                self.processor.disconnect()
        except Exception:
            pass
        # Forget the last URL and processor so Start always prompts
        self.rtsp_url = ""
        self.processor = None
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)

    def _processing_loop(self) -> None:
        last_time = 0.0
        while self.running:
            try:
                now = time.time()
                if now - last_time < self.frame_interval:
                    time.sleep(0.005)
                    continue
                frame = self.processor.get_frame()
                if frame is None:
                    time.sleep(0.01)
                    continue

                # Keep latest frame
                self.latest_bgr_frame = frame

                # Process detections
                results = self.processor.process_frame() or []
                if results:
                    for res in results:
                        enriched = dict(res)
                        enriched['timestamp'] = time.time()
                        self.recent_detections.append(enriched)
                        if res.get('type') == 'lock':
                            self.stats['locks_detected'] += 1
                        else:
                            self.stats['containers_detected'] += 1

                self.stats['frames_processed'] += 1
                last_time = now

            except Exception as e:
                logger.error(f"Error in processing loop: {e}")
                time.sleep(0.2)

    def _update_ui_loop(self) -> None:
        # Update video label
        if self.latest_bgr_frame is not None:
            try:
                self._render_frame(self.latest_bgr_frame)
            except Exception as e:
                logger.warning(f"Failed to render frame: {e}")

        # Update detections table periodically
        if not self._is_editing_cell:
            self._refresh_table()

        # Update stats
        uptime = max(0.0, time.time() - self.stats['start_time'])
        self.stats_var.set(
            f"Frames: {self.stats['frames_processed']} | "
            f"Containers: {self.stats['containers_detected']} | "
            f"Locks: {self.stats['locks_detected']} | "
            f"FPS: {self.fps}"
        )

        self.root.after(200, self._update_ui_loop)

    def _render_frame(self, bgr_frame) -> None:
        # Convert to RGB then to PhotoImage
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        # Resize to fixed display size while keeping aspect ratio
        lbl_w = self.display_width
        lbl_h = self.display_height
        h, w = rgb.shape[:2]
        scale = min(lbl_w / max(1, w), lbl_h / max(1, h))
        new_w, new_h = max(1, int(w * scale)), max(1, int(h * scale))
        resized = cv2.resize(rgb, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        # Avoid importing PIL at module top if not installed; Pillow is in requirements
        from PIL import Image, ImageTk
        img = Image.fromarray(resized)
        photo = ImageTk.PhotoImage(image=img)
        # Keep reference to prevent garbage collection
        self.video_label.photo = photo
        self.video_label.configure(image=photo)

    def _refresh_table(self) -> None:
        # Clear existing rows
        for item in self.tree.get_children():
            self.tree.delete(item)

        # Show last 50 detections newest first
        rows = list(self.recent_detections)[-50:][::-1]
        insert_count = 0
        for idx, det in enumerate(rows):
            det_type = 'Container' if det.get('type') == 'iso_container' else 'Lock'
            global_conf = det.get('global_confidence')
            if isinstance(global_conf, (int, float)):
                global_conf_text = f"{global_conf*100:.1f}%"
            else:
                # fallback to main confidence
                conf = det.get('confidence', 0.0)
                global_conf_text = f"{conf*100:.1f}%"

            # per-model confidence listing
            per_model_items = []
            confs = det.get('confidences', {}) or {}
            for k, v in confs.items():
                if isinstance(v, (int, float)):
                    per_model_items.append(f"{k}:{v*100:.1f}%")
                elif v is not None:
                    per_model_items.append(f"{k}:N/A")
            per_model_text = ", ".join(per_model_items) if per_model_items else ""

            ocr_text = det.get('ocr_text', 'N/A')
            # Rectify pseudo-button text
            rectify_label = "Rectify"
            lock_res = det.get('lock_result', '') or ''
            if det.get('type') == 'lock':
                try:
                    resolved = self._resolve_lock_result(det)
                    if isinstance(resolved, str) and resolved:
                        lock_res = resolved
                except Exception:
                    pass
            t = time.strftime('%H:%M:%S', time.localtime(det.get('timestamp', time.time())))
            tag = 'oddrow' if (insert_count % 2 == 0) else 'evenrow'
            self.tree.insert('', tk.END, values=(det_type, global_conf_text, per_model_text, ocr_text, rectify_label, lock_res, t), tags=(tag,))
            insert_count += 1

            # Insert separator after finishing a frame's detections
            cur_frame = det.get('frame')
            next_frame = rows[idx + 1].get('frame') if idx + 1 < len(rows) else None
            if next_frame != cur_frame:
                # Plain text separator in first column, others blank
                tag = 'oddrow' if (insert_count % 2 == 0) else 'evenrow'
                self.tree.insert('', tk.END, values=("----------------------", "", "", "", "", "", ""), tags=(tag,))
                insert_count += 1

    def _on_tree_click(self, event) -> None:
        # Open Rectify popup if Rectify column clicked
        region = self.tree.identify('region', event.x, event.y)
        if region != 'cell':
            return
        row_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)
        if not row_id or col_id != '#5':  # rectify column position
            return
        # Map to detection
        visible_rows = list(self.recent_detections)[-50:][::-1]
        try:
            row_index = self.tree.index(row_id)
        except Exception:
            return
        if row_index < 0 or row_index >= len(visible_rows):
            return
        det = visible_rows[row_index]
        try:
            from rectify_popup import RectifyPopup
            RectifyPopup(self.root, det, self.feedback)
        except Exception as e:
            logger.error(f"Failed to open Rectify popup: {e}")

    def _resolve_lock_result(self, det: Dict[str, Any]) -> str:
        try:
            from config import config as cfg
            import json
            frame_id = str(det.get('frame')) if det.get('frame') is not None else ''
            lock_id = str(det.get('lock_id')) if det.get('lock_id') is not None else ''
            if not frame_id:
                return ''
            # Prefer latest feedback lock labels
            fb_path = cfg.processing.feedback_dataset_file
            try:
                with open(fb_path, 'r', encoding='utf-8') as f:
                    data = json.load(f) or []
                for item in reversed(data):
                    meta = item.get('det_meta') or {}
                    if str(meta.get('frame')) == frame_id:
                        labels = item.get('lock_labels') or {}
                        if lock_id and lock_id in labels:
                            return str(labels.get(lock_id))
                        if not lock_id and labels:
                            # any label as fallback
                            return str(next(iter(labels.values())))
            except Exception:
                pass

            # Fallback to frames_index predictions
            try:
                idx_path = cfg.processing.frames_index_file
                with open(idx_path, 'r', encoding='utf-8') as f:
                    index = json.load(f) or {}
                entry = index.get(frame_id) or {}
                preds = entry.get('predictions') or {}
                locks = preds.get('locks') or []
                if lock_id:
                    for lk in locks:
                        if str(lk.get('id')) == lock_id:
                            return str(lk.get('label') or '')
                if locks:
                    return str((locks[0].get('label') or ''))
            except Exception:
                pass
            return ''
        except Exception:
            return ''

    def _export_feedback(self) -> None:
        try:
            export_path = os.path.join('results', 'feedback_export.json')
            self.feedback.export_to_json(export_path)
            logger.info(f"Feedback exported to {export_path}")
        except Exception as e:
            logger.error(f"Export failed: {e}")

    def _retrain_hook(self) -> None:
        try:
            self.feedback.retrain_with_feedback()
        except Exception as e:
            logger.error(f"Retrain hook failed: {e}")

    def _open_exports(self) -> None:
        try:
            from config import config as cfg
            path = os.path.abspath(cfg.processing.exports_dir)
            if sys.platform.startswith('win'):
                os.startfile(path)
            elif sys.platform == 'darwin':
                import subprocess
                subprocess.Popen(['open', path])
            else:
                import subprocess
                subprocess.Popen(['xdg-open', path])
        except Exception as e:
            logger.error(f"Failed to open exports folder: {e}")

    def _on_close(self) -> None:
        try:
            self.stop()
        finally:
            self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser(description='Desktop UI for Container Detection')
    # RTSP URL removed from CLI to support GUI-based input for PyInstaller-friendly flow
    parser.add_argument('--camera-id', required=False, help='Camera identifier')
    parser.add_argument('--fps', type=int, default=2, help='Processing FPS')

    args = parser.parse_args()

    logger.remove()
    logger.add(sys.stderr, level="INFO")

    # RTSP URL will be requested in the GUI when Start is clicked
    app = DesktopApp(rtsp_url=None, camera_id=args.camera_id, fps=args.fps)
    app.run()


if __name__ == '__main__':
    main()


