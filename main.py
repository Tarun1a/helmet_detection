from flask import Flask, request, jsonify, send_from_directory
import base64
import numpy as np
import cv2
import io
from PIL import Image
import json
from datetime import datetime
import os
import re
import math
from flask_cors import CORS

from ultralytics import YOLO
from paddleocr import PaddleOCR

from flask_cors import CORS

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
model2 = YOLO("D:/project/helmetdetectionproject/best.pt")

ocr = PaddleOCR(use_angle_cls=True, use_gpu=False)

helmet_fine = 1000

colors = {
    "model2": (0, 255, 0),  

}


def process_frame(frame):
    try:
        
        results = model2(frame)
        
        for result in results:
            for box in result.boxes:
                classNameInt = int(box.cls[0])
                label = str(result.names[classNameInt])
                
                if "helmet" in label.lower():
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = math.ceil(box.conf[0] * 100) / 100

                    fine_text = ""
                    color = (0, 255, 0)  # Default green color
                    
                    if "without helmet" in label.lower():
                        fine_text = f"Helmet Fine: Rs{helmet_fine}"
                        color = (0, 0, 255)  # Red for helmet violations

                    # Draw detection box
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    
                    # Draw fine text if applicable
                    if fine_text:
                        fine_text_size = cv2.getTextSize(fine_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
                        cv2.rectangle(frame, 
                                    (x1, y1 - 25), 
                                    (x1 + fine_text_size[0], y1), 
                                    color, 
                                    -1)
                        cv2.putText(frame, 
                                  fine_text, 
                                  (x1, y1 - 5), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 
                                  0.5, 
                                  (255, 255, 255), 
                                  2)

                    # Draw label text
                    label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
                    cv2.rectangle(frame, 
                                (x1, y2), 
                                (x1 + label_size[0], y2 + 25), 
                                color, 
                                -1)
                    cv2.putText(frame, 
                              label, 
                              (x1, y2 + 20), 
                              cv2.FONT_HERSHEY_SIMPLEX, 
                              0.5, 
                              (255, 255, 255), 
                              2)

        return frame
    except Exception as e:
        print(f"Error in process_frame: {e}")
        return frame  # Return original frame if processing fails

@app.route('/')
def home():
    return send_from_directory('.', 'vehicle.html')

from threading import Lock
import time

frame_processing_lock = Lock()
last_processed_time = {}

@app.route('/process-webcam', methods=['POST'])
def process_webcam():
    try:
        
        client_ip = request.remote_addr
        current_time = time.time()
        
        with frame_processing_lock:
            if client_ip in last_processed_time:
                time_diff = current_time - last_processed_time[client_ip]
                if time_diff < 0.1:  # Minimum 100ms between frames
                    return jsonify({'error': 'Too many requests'}), 429
            
            last_processed_time[client_ip] = current_time
        
        data = request.json['image']
        image_data = data.split(',')[1]
        image_bytes = base64.b64decode(image_data)
        
        image_array = np.array(Image.open(io.BytesIO(image_bytes)))
        frame = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)
        
        
        processed_frame = process_frame(frame)
        
        processed_frame_rgb = cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB)
        _, buffer = cv2.imencode('.jpg', processed_frame_rgb, [cv2.IMWRITE_JPEG_QUALITY, 70])
        processed_image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        return jsonify({
            'image': f'data:image/jpeg;base64,{processed_image_b64}',
            
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def cleanup_rate_limiting():
    while True:
        time.sleep(60)  # Cleanup every minute
        current_time = time.time()
        with frame_processing_lock:
            for ip in list(last_processed_time.keys()):
                if current_time - last_processed_time[ip] > 60:
                    del last_processed_time[ip]

from flask import Flask, request, jsonify
import cv2
import numpy as np
import base64
from PIL import Image
import io
import threading
import time

@app.route('/process-live-frame', methods=['POST'])
def process_live_frame():
    try:
        data = request.json['image']
        image_data = data.split(',')[1]
        image_bytes = base64.b64decode(image_data)
        
        # Convert to numpy array for processing
        image_array = np.array(Image.open(io.BytesIO(image_bytes)))
        frame = cv2.cvtColor(image_array, cv2.COLOR_RGB2BGR)
        
        # Process the frame
        
        processed_frame = process_frame(frame)
        
        processed_frame_rgb = cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB)
        _, buffer = cv2.imencode('.jpg', processed_frame_rgb, [cv2.IMWRITE_JPEG_QUALITY, 70])
        processed_image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        return jsonify({
            'image': f'data:image/jpeg;base64,{processed_image_b64}',
            
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

last_process_time = {}
process_interval = 0.1  # Minimum time between frames (seconds)

def can_process_frame(client_ip):
    current_time = time.time()
    if client_ip in last_process_time:
        if current_time - last_process_time[client_ip] < process_interval:
            return False
    last_process_time[client_ip] = current_time
    return True


def process_frame(frame):
    try:
        results = model2(frame)
        
        for result in results:
            for box in result.boxes:
                classNameInt = int(box.cls[0])
                label = str(result.names[classNameInt])
                
                if "helmet" in label.lower():
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    conf = math.ceil(box.conf[0] * 100) / 100

                    fine_text = ""
                    color = (0, 255, 0)  # Default green color
                    
                    if "without helmet" in label.lower():
                        fine_text = f"Helmet Fine: Rs{helmet_fine}"
                        color = (0, 0, 255)  # Red for helmet violations

                    # Draw detection box
                    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                    
                    # Draw fine text if applicable
                    if fine_text:
                        fine_text_size = cv2.getTextSize(fine_text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
                        cv2.rectangle(frame, 
                                    (x1, y1 - 25), 
                                    (x1 + fine_text_size[0], y1), 
                                    color, 
                                    -1)
                        cv2.putText(frame, 
                                  fine_text, 
                                  (x1, y1 - 5), 
                                  cv2.FONT_HERSHEY_SIMPLEX, 
                                  0.5, 
                                  (255, 255, 255), 
                                  2)

                    # Draw label text
                    label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 2)[0]
                    cv2.rectangle(frame, 
                                (x1, y2), 
                                (x1 + label_size[0], y2 + 25), 
                                color, 
                                -1)
                    cv2.putText(frame, 
                              label, 
                              (x1, y2 + 20), 
                              cv2.FONT_HERSHEY_SIMPLEX, 
                              0.5, 
                              (255, 255, 255), 
                              2)

        return frame
    except Exception as e:
        print(f"Error in process_frame: {e}")
        return frame  # Return original frame if processing fails

def cleanup_processing_times():
    while True:
        time.sleep(60)
        current_time = time.time()
        for ip in list(last_process_time.keys()):
            if current_time - last_process_time[ip] > 60:
                del last_process_time[ip]

cleanup_thread = threading.Thread(target=cleanup_processing_times, daemon=True)
cleanup_thread.start()
@app.route('/finalize-live-recording', methods=['POST'])
def finalize_live_recording():
    try:
        session_id = request.remote_addr
        if session_id not in active_sessions:
            return jsonify({'error': 'No active recording session'}), 400
            
        session = active_sessions[session_id]
        
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f'live_recording_{timestamp}.mp4'
        output_path = os.path.join(PROCESSED_DIR, output_filename)
        
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.txt') as f:
            
            for i in range(session.chunk_count):
                chunk_path = os.path.join(session.processed_dir, f'chunk_{i}.mp4')
                if os.path.exists(chunk_path):
                    f.write(f"file '{chunk_path}'\n")
            f.flush()
            
            subprocess.run([
                'ffmpeg', '-f', 'concat', '-safe', '0',
                '-i', f.name, '-c', 'copy', output_path
            ], check=True)
            
        shutil.rmtree(session.chunk_dir)
        shutil.rmtree(session.processed_dir)
        del active_sessions[session_id]
        
        return jsonify({
            'status': 'success',
            'video_url': f'/static/processed_live/{output_filename}',
            
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def cleanup_old_files():
    while True:
        time.sleep(3600)  # Run every hour
        try:
            
            current_time = time.time()
            for dir_path in [TEMP_DIR, PROCESSED_DIR]:
                for filename in os.listdir(dir_path):
                    file_path = os.path.join(dir_path, filename)
                    if os.path.getctime(file_path) < current_time - 86400:  # 24 hours
                        if os.path.isfile(file_path):
                            os.remove(file_path)
                        elif os.path.isdir(file_path):
                            shutil.rmtree(file_path)
        except Exception as e:
            print(f"Error in cleanup: {e}")

cleanup_thread = threading.Thread(target=cleanup_old_files, daemon=True)
cleanup_thread.start()

@app.route('/process-image', methods=['POST'])
def process_image():
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
            
        file = request.files['file']
        image_bytes = file.read()
        
        image_array = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
        
       
        processed_frame = process_frame(image_array)
        
        _, buffer = cv2.imencode('.jpg', processed_frame)
        processed_image_b64 = base64.b64encode(buffer).decode('utf-8')
        
        return jsonify({
            'image': f'data:image/jpeg;base64,{processed_image_b64}',
            
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/process-video', methods=['POST'])
def process_video():
    try:
        if 'file' not in request.files:
            print("No file uploaded")  # Debug print
            return jsonify({'error': 'No file uploaded'}), 400
            
        file = request.files['file']
        
        if file.filename == '':
            print("No selected file")  # Debug print
            return jsonify({'error': 'No selected file'}), 400
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_filename = f'processed_video_{timestamp}.mp4'
        output_path = os.path.join('static', output_filename)
        
        os.makedirs('static', exist_ok=True)
        
        temp_path = os.path.join('static', 'temp_input.mp4')
        file.save(temp_path)
        
        cap = cv2.VideoCapture(temp_path)
        if not cap.isOpened():
            print("Error opening video file")  # Debug print
            return jsonify({'error': 'Could not open video file'}), 500
        
        frames = []
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            processed_frame = process_frame(frame)
            frames.append(processed_frame)
        
        cap.release()
        os.remove(temp_path)  
        
        if not frames:
            print("No frames processed")  # Debug print
            return jsonify({'error': 'No frames processed'}), 500
        
        height, width = frames[0].shape[:2]
        fourcc = cv2.VideoWriter_fourcc(*'avc1')
        out = cv2.VideoWriter(output_path, fourcc, 30.0, (width, height))
        
        for frame in frames:
            out.write(frame)
        out.release()
        
        if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
            print(f"Failed to create video at {output_path}")  # Debug print
            return jsonify({'error': 'Failed to create output video'}), 500
        
        video_url = f'/static/{output_filename}'
        return jsonify({
            'video_url': video_url,
        })
    
    except Exception as e:
        print(f"Comprehensive error processing video: {str(e)}")  # Detailed error logging
        return jsonify({'error': str(e)}), 500

@app.route('/static/<path:filename>')
def serve_static(filename):
    try:
        
        response = send_from_directory('static', filename)
        if filename.endswith('.mp4'):
            response.headers['Content-Type'] = 'video/mp4'
        return response
    except Exception as e:
        print(f"Error serving static file: {str(e)}")  # Debug print
        return str(e), 404
if __name__ == '__main__':
    os.makedirs('static', exist_ok=True)
    app.run(debug=True)