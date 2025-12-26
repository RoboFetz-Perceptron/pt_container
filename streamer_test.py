import PIL.Image
import numpy as np
import cv2

import edgeTAM_streamer
from edgeTAM_utils import init_torch, pick_prompt

in_dir = "./testdata/2025_short/"
out_dir = "./testdata/2025_output/"



init_frame = cv2.imread(in_dir + "00000.jpg")
points, labels = pick_prompt(init_frame.copy())

prompt = edgeTAM_streamer.Prompt(1, points, labels)

init_torch()
streamer = edgeTAM_streamer.TamStreamer()

first_frame = cv2.imread('testdata/2025/00000.jpg')
print(first_frame.shape)


streamer.init_tracking(first_frame, [prompt])

for i in range(1, 100):
    img = cv2.imread(in_dir + str(i).zfill(5) + '.jpg')
    streamer.buffer_input(img, [])

streamer.inference_step()

out = streamer.poll_output()


cv2.imshow("output", np.array(out.masks[1], dtype=np.uint8)*255)
cv2.waitKey(0)