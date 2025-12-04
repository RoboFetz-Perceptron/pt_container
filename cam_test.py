import os
# if using Apple MPS, fall back to CPU for unsupported ops
#os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
import numpy as np
import cv2
import torch
import matplotlib.pyplot as plt
from PIL import Image

from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

from edgeTAM_utils import show_masks, init_torch

init_torch()

in_point = None
in_label = None

def click_callback(event,x,y,flags,param):
    global in_point, in_label
    if event == cv2.EVENT_LBUTTONDOWN:
        in_point = [[x,y]]
        in_label = [1]
    if event == cv2.EVENT_RBUTTONDOWN:
        in_point = [[x, y]]
        in_label = [0]


if __name__ == '__main__':
    # Open the default camera
    cam = cv2.VideoCapture(0)

    # Get the default frame width and height
    #frame_width = int(cam.get(cv2.CAP_PROP_FRAME_WIDTH))
    #frame_height = int(cam.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    # Define the codec and create VideoWriter object
    #fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    #out = cv2.VideoWriter('output.mp4', fourcc, 20.0, (frame_width, frame_height))

    # initialize cv2 gui
    cv2.namedWindow('edgeTAM tracker', cv2.WINDOW_GUI_NORMAL)
    cv2.setMouseCallback('edgeTAM tracker', click_callback)

    # initialize edgeTAM
    checkpoint = "../../pyModules/edgeTAM/checkpoints/edgetam.pt"
    model_cfg = "configs/edgetam.yaml"
    predictor = SAM2ImagePredictor(build_sam2(model_cfg, checkpoint))

    prev_logits = None
    while True:
        ret, frame_bgr = cam.read()

        print(in_point, in_label)

        # run inference and pick best mask
        frame_rgb = frame_bgr[:, :, ::-1].copy() # copy because torch does not like negative strides
        predictor.set_image(frame_rgb)
        masks, scores, logits = predictor.predict(
            point_coords=in_point,
            point_labels=in_label,
            mask_input=prev_logits,
            multimask_output=True,
        )
        sorted_ind = np.argsort(scores)[::-1]
        masks = masks[sorted_ind]
        scores = scores[sorted_ind]
        logits = logits[sorted_ind]

        # highlight/show frame
        frame_bgr[:, :, 2] = np.where(masks[0], 255, frame_bgr[:, :, 2])
        cv2.imshow('edgeTAM tracker', frame_bgr)

        # get ready for next iteration
        in_point = None
        in_label = None
        prev_logits = logits[0, :, :][None, :, :] # immediately do dimension expansion to make logic easier

        # Press 'q' to exit the loop
        if cv2.waitKey(1) == ord('q'):
            break

    # Release the capture and writer objects
    cam.release()
    #out.release()
    cv2.destroyAllWindows()