#!/usr/bin/env python3
"""
Container Detection Pipeline - Main Orchestrator
Processes RTSP stream at 2 FPS for container detection and OCR
"""

import time
import signal
import sys
from loguru import logger
import argparse
from rtsp_processor import RTSPProcessor
from config import config


class ContainerDetectionPipeline:
    """Main pipeline orchestrator for container detection from RTSP stream"""
    
    def __init__(self, rtsp_url, camera_id, fps=2):
        self.rtsp_url = rtsp_url
        self.camera_id = camera_id
        self.fps = fps
        self.frame_interval = 1.0 / fps  # Time between frames in seconds
        
        # Initialize RTSP processor
        self.processor = RTSPProcessor(rtsp_url)
        
        # Kafka removed; no streaming
        
        # Pipeline state
        self.is_running = False
        self.stats = {
            'frames_processed': 0,
            'containers_detected': 0,
            'locks_detected': 0,
            'start_time': time.time()
        }
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        logger.info(f"Container detection pipeline initialized for camera {camera_id} at {rtsp_url} ({fps} FPS)")
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        logger.info(f"Received signal {signum}, shutting down gracefully...")
        self.stop()
        sys.exit(0)
    
    def start(self):
        """Start the pipeline processing"""
        if self.is_running:
            logger.warning("Pipeline is already running")
            return
        
        try:
            # Initialize RTSP connection
            if not self.processor.connect():
                raise Exception("Failed to connect to RTSP stream")
            
            # Kafka removed: no status send
            
            self.is_running = True
            logger.info("Container detection pipeline started successfully")
            
            # Start processing loop
            self._processing_loop()
            
        except Exception as e:
            logger.error(f"Failed to start pipeline: {e}")
            raise
    
    def stop(self):
        """Stop the pipeline"""
        if not self.is_running:
            logger.warning("Pipeline is not running")
            return
        
        try:
            # Kafka removed: no final status
            
            self.processor.disconnect()
            self.is_running = False
            logger.info("Container detection pipeline stopped successfully")
            
        except Exception as e:
            logger.error(f"Error stopping pipeline: {e}")
    
    def _processing_loop(self):
        """Main processing loop at specified FPS"""
        logger.info(f"Starting processing loop at {self.fps} FPS")
        
        last_frame_time = 0
        
        while self.is_running:
            try:
                current_time = time.time()
                
                # Check if it's time to process next frame
                if current_time - last_frame_time >= self.frame_interval:
                    # Get current frame
                    frame = self.processor.get_frame()
                    
                    if frame is not None:
                        # Process current frame
                        frame_results = self.processor.process_frame()
                        
                        if frame_results:
                            self._update_stats(frame_results)
                            self._log_results(frame_results)
                            
                            # Kafka removed: no streaming
                        
                        last_frame_time = current_time
                        self.stats['frames_processed'] += 1
                
                # Small sleep to prevent excessive CPU usage
                time.sleep(0.01)
                
            except Exception as e:
                logger.error(f"Error in processing loop: {e}")
                time.sleep(1.0)  # Wait before retrying
        
        logger.info("Processing loop stopped")
    
    # Kafka removed: no _send_to_kafka method
    
    def _update_stats(self, frame_results):
        """Update pipeline statistics"""
        for result in frame_results:
            if result.get('type') == 'lock':
                self.stats['locks_detected'] += 1
            else:
                self.stats['containers_detected'] += 1
    
    def _log_results(self, frame_results):
        """Log processing results"""
        for result in frame_results:
            if result.get('type') == 'lock':
                logger.info(f"Camera {self.camera_id} - Lock detected: {result['bbox']} (conf: {result['confidence']:.3f})")
            else:
                logger.info(f"Camera {self.camera_id} - Container detected: {result['bbox']} | OCR: '{result['ocr_text']}' (conf: {result['confidence']:.3f})")
    
    def get_stats(self):
        """Get current pipeline statistics"""
        uptime = time.time() - self.stats['start_time']
        return {
            'camera_id': self.camera_id,
            'is_running': self.is_running,
            'uptime_seconds': uptime,
            'uptime_minutes': uptime / 60,
            'frames_processed': self.stats['frames_processed'],
            'containers_detected': self.stats['containers_detected'],
            'locks_detected': self.stats['locks_detected'],
            'processing_fps': self.fps,
            'rtsp_url': self.rtsp_url
        }

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Container Detection Pipeline - RTSP Stream')
    parser.add_argument('--rtsp-url', required=True, help='RTSP stream URL')
    parser.add_argument('--camera-id', required=True, help='Camera identifier (e.g., camera1, camera2)')
    parser.add_argument('--fps', type=int, default=2, help='Processing FPS (default: 2)')
    parser.add_argument('--log-level', default='INFO', help='Logging level')
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level=args.log_level)
    logger.add(f"logs/pipeline_{args.camera_id}.log", rotation="1 day", retention="7 days", level=args.log_level)
    
    try:
        # Create and start pipeline
        pipeline = ContainerDetectionPipeline(args.rtsp_url, args.camera_id, args.fps)
        pipeline.start()
        
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.error(f"Pipeline failed: {e}")
        sys.exit(1)
    finally:
        if 'pipeline' in locals():
            pipeline.stop()

if __name__ == "__main__":
    main()
    