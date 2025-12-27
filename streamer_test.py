import os
from threading import Thread, Lock
import time
import numpy as np
import cv2

import edgeTAM_streamer
from edgeTAM_utils import init_torch, pick_prompt

in_dir = "./testdata/2025/"
out_dir = "./testdata/2025_output/"

threads_running = True
mutex_in = Lock()
mutex_out = Lock()
img_in = None
img_in_idx = -1
img_out = None
img_out_idx = -1
out_latencies = []

def feed_input(frequency):
    global img_in, img_in_idx, threads_running
    for i in range(1, len(os.listdir(in_dir))):
        with mutex_in:
            img_in_idx = i
            img_in = cv2.imread(in_dir + str(i).zfill(5) + '.jpg')
        streamer.buffer_input(img_in)
        if threads_running:
            time.sleep(1/frequency)
        else:
            break
    threads_running = False

def read_output(frequency):
    global img_out, img_out_idx
    while threads_running:
        out = streamer.poll_output()
        if out is not None:
            with mutex_out:
                img_out_idx = out.buf_idx
                img_out = cv2.cvtColor(np.astype(out.masks[1], np.uint8)*255, cv2.COLOR_GRAY2BGR)
        time.sleep(1/frequency)

def out_callback(out_frames: list[edgeTAM_streamer.OutputFrame]):
    global out_latencies
    for out_frame in out_frames:
        out_latencies.append(out_frame.out_time - out_frame.in_time)


if __name__ == "__main__":
    init_frame = cv2.imread(in_dir + "00000.jpg")
    points, labels, box = pick_prompt(init_frame.copy())

    prompt = edgeTAM_streamer.Prompt(1, points, labels, box)

    init_torch()
    streamer = edgeTAM_streamer.TamStreamer()
    streamer.register_output_callback(out_callback)
    streamer.init_tracking(init_frame, [prompt])
    streamer.async_inference(0.025, 3, 0.025, 3.0)

    in_thread = Thread(target=feed_input, args=(30.0,))
    out_thread = Thread(target=read_output, args=(10.0,))
    in_thread.start()
    out_thread.start()

    # imshow in main thread because it is not thread-safe
    cv2.namedWindow("Input video stream")
    cv2.namedWindow("Output mask stream")
    cv2.namedWindow("Merged stream")
    start_time = time.time()
    last_status = start_time
    while threads_running:
        with mutex_in:
            if img_in is not None:
                cv2.putText(img_in, f"{img_in_idx}", (20,30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0,0,255), 2)
                cv2.imshow("Input video stream", img_in)
        with mutex_out:
            if img_out is not None:
                cv2.putText(img_out, f"{img_out_idx}", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                cv2.imshow("Output mask stream", img_out)
        with mutex_in, mutex_out:
            if img_out is not None:
                img_merged = cv2.imread(in_dir + str(img_out_idx).zfill(5) + '.jpg')
                img_merged[:, :, 2] = np.where(img_out[:,:,0], 255, img_merged[:, :, 2])
                cv2.imshow("Merged stream", img_merged)

        if time.time() - last_status > 1:
            last_status = time.time()
            print("---")
            print(f"frames passed/received: {img_in_idx}/{img_out_idx} --> {(1-img_out_idx/img_in_idx)*100}% drop rate")
            print(f"input FPS: {img_in_idx/(time.time()-start_time)}")
            print(f"output FPS: {img_out_idx/(time.time()-start_time)}")
            print(f"average output latency: {np.array(out_latencies).mean()}")

        if cv2.waitKey(10) == 32 or not threads_running: # exited with spacebar or no more input images
            threads_running = False

    in_thread.join(timeout=10)
    out_thread.join(timeout=10)

    streamer.stop_inference()
    cv2.destroyAllWindows()