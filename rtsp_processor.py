#!/usr/bin/env python3
"""
RTSP Stream Processor for Container Detection Pipeline
Handles RTSP connection, frame capture, and processing coordination
"""

import cv2
import time
import threading
from queue import Queue
from loguru import logger
from config import config
from models import ModelManager
from frame_processor import FrameProcessor

class RTSPProcessor:
    """Handles RTSP stream processing and frame management"""
    
    def __init__(self, rtsp_url):
        self.rtsp_url = rtsp_url
        self.cap = None
        self.is_connected = False
        self.is_running = False
        self.capture_backend = None  # 'ffmpeg' | 'gstreamer' | None
        
        # Frame buffer and processing
        self.frame_buffer = Queue(maxsize=config.rtsp.buffer_size)
        self.latest_frame = None
        self.frame_lock = threading.Lock()
        
        # Initialize components
        self.model_manager = ModelManager()
        self.frame_processor = FrameProcessor(self.model_manager)
        
        # Processing thread
        self.processing_thread = None
        self.stop_event = threading.Event()
        
        logger.info(f"RTSP processor initialized for: {rtsp_url}")
    
    def connect(self) -> bool:
        """Connect to RTSP stream with backend fallback (FFmpeg → GStreamer)."""
        try:
            logger.info(f"Connecting to RTSP stream: {self.rtsp_url}")
            self._maybe_enable_debug_logging()

            # AUTHENTIFICATION
            # FFmpeg
            if self._open_with_ffmpeg(self.rtsp_url):
                self.capture_backend = 'ffmpeg'
                logger.info("RTSP backend selected: FFmpeg (cv2.CAP_FFMPEG)")
            else:
                logger.warning("FFmpeg backend failed to open stream. Attempting GStreamer fallback...")
                # GStreamer
                if self._open_with_gstreamer(self.rtsp_url):
                    self.capture_backend = 'gstreamer'
                    logger.info("RTSP backend selected: GStreamer (cv2.CAP_GSTREAMER)")
                else:
                    logger.error("Failed to open RTSP stream with both FFmpeg and GStreamer backends")
                    return False

            # Get stream properties
            fps = self.cap.get(cv2.CAP_PROP_FPS)
            width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            logger.info("RTSP stream connected successfully")
            logger.info(f"Stream properties: {width}x{height} @ {fps:.2f} FPS")

            self.is_connected = True

            # Start frame capture thread
            self._start_frame_capture()

            return True

        except Exception as e:
            message = str(e)
            # Heuristic: surface suspected auth errors
            if '401' in message or 'Unauthorized' in message:
                logger.error("RTSP connection failed: authentication error suspected (HTTP 401)")
            logger.error(f"Error connecting to RTSP stream: {e}")
            return False

    def _maybe_enable_debug_logging(self):
        """Optionally enable verbose OpenCV logging for troubleshooting (FFmpeg/GStreamer)."""
        try:
            # Enable via config flag if present; keeps backward compatibility if missing
            debug_flag = getattr(getattr(config, 'rtsp', object()), 'debug_logging', False)
            if debug_flag:
                try:
                    cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_DEBUG)
                    logger.debug("Enabled OpenCV debug logging for RTSP connection attempts")
                except Exception:
                    pass
        except Exception:
            pass

    def _open_with_ffmpeg(self, rtsp_url: str) -> bool:
        """Attempt to open the RTSP stream using the FFmpeg backend."""
        try:
            # Use FFmpeg-capable backend to support Digest authentication
            cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
            if not cap or not cap.isOpened():
                if cap:
                    cap.release()
                return False

            # Reduce internal buffering to lower latency when supported
            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, config.rtsp.buffer_size)
            except Exception:
                pass

            self.cap = cap
            return True
        except Exception as e:
            msg = str(e)
            if '401' in msg or 'Unauthorized' in msg:
                logger.error("FFmpeg backend reported 401 Unauthorized while opening RTSP stream")
            else:
                logger.warning(f"FFmpeg backend failed to open stream: {e}")
            return False

    def _build_gstreamer_pipeline(self, rtsp_url: str) -> str:
        """Construct a GStreamer pipeline string for RTSP capture."""
        # Note: appsink options drop/sync help reduce latency and avoid blocking
        pipeline = (
            f"rtspsrc location=\"{rtsp_url}\" latency=0 ! "
            "rtpjitterbuffer drop-on-late=true ! "
            "rtph264depay ! h264parse ! avdec_h264 ! "
            "videoconvert ! appsink drop=true sync=false"
        )
        return pipeline

    def _open_with_gstreamer(self, rtsp_url: str) -> bool:
        """Attempt to open the RTSP stream using the GStreamer backend."""
        try:
            pipeline = self._build_gstreamer_pipeline(rtsp_url)
            cap = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)
            if not cap or not cap.isOpened():
                if cap:
                    cap.release()
                return False

            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, config.rtsp.buffer_size)
            except Exception:
                pass

            self.cap = cap
            return True
        except Exception as e:
            msg = str(e)
            if '401' in msg or 'Unauthorized' in msg:
                logger.error("GStreamer backend reported 401 Unauthorized while opening RTSP stream")
            else:
                logger.warning(f"GStreamer backend failed to open stream: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from RTSP stream"""
        try:
            logger.info("Disconnecting from RTSP stream...")
            
            # Stop frame capture
            self.stop_event.set()
            if self.processing_thread and self.processing_thread.is_alive():
                self.processing_thread.join(timeout=5.0)
            
            # Close video capture
            if self.cap:
                self.cap.release()
                self.cap = None
            
            self.is_connected = False
            self.is_running = False
            
            logger.info("RTSP stream disconnected")
            
        except Exception as e:
            logger.error(f"Error disconnecting from RTSP stream: {e}")
    
    def _start_frame_capture(self):
        """Start frame capture thread"""
        self.stop_event.clear()
        self.processing_thread = threading.Thread(target=self._frame_capture_loop, daemon=True)
        self.processing_thread.start()
        logger.info("Frame capture thread started")
    
    def _frame_capture_loop(self):
        """Continuous frame capture loop"""
        logger.info("Frame capture loop started")
        
        while not self.stop_event.is_set():
            try:
                if not self.is_connected or not self.cap:
                    time.sleep(1.0)
                    continue
                
                # Read frame from RTSP stream
                ret, frame = self.cap.read()
                
                if not ret:
                    logger.warning("Failed to read frame from RTSP stream")
                    time.sleep(0.1)
                    continue
                
                # Update latest frame
                with self.frame_lock:
                    self.latest_frame = frame.copy()
                
                # Add to buffer (non-blocking)
                try:
                    self.frame_buffer.put_nowait(frame)
                except:
                    # Buffer is full, remove oldest frame
                    try:
                        self.frame_buffer.get_nowait()
                        self.frame_buffer.put_nowait(frame)
                    except:
                        pass
                
            except Exception as e:
                logger.error(f"Error in frame capture loop: {e}")
                time.sleep(1.0)
        
        logger.info("Frame capture loop stopped")
    
    def process_frame(self):
        """Process the current frame and return results"""
        try:
            if not self.is_connected or self.latest_frame is None:
                return None
            
            # Get current frame
            with self.frame_lock:
                frame = self.latest_frame.copy()
            
            if frame is None:
                return None
            
            # Process frame through detection pipeline
            frame_results = self.frame_processor.process_frame(frame)
            # Ensure each detection carries a frame id
            try:
                if frame_results:
                    cur_frame_id = getattr(self.frame_processor, 'frame_count', None)
                    for item in frame_results:
                        if isinstance(item, dict) and 'frame' not in item and cur_frame_id is not None:
                            item['frame'] = cur_frame_id
            except Exception:
                pass

            return frame_results
            
        except Exception as e:
            logger.error(f"Error processing frame: {e}")
            return None
    
    def get_frame(self):
        """Get the latest frame from the stream"""
        with self.frame_lock:
            return self.latest_frame.copy() if self.latest_frame is not None else None
    
    def get_stats(self):
        """Get current processor statistics"""
        return {
            'is_connected': self.is_connected,
            'is_running': self.is_running,
            'buffer_size': self.frame_buffer.qsize(),
            'buffer_maxsize': self.frame_buffer.maxsize,
            'rtsp_url': self.rtsp_url
        }
