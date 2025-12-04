import os
# if using Apple MPS, fall back to CPU for unsupported ops
#os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
import numpy as np
import torch
import cv2
import matplotlib.pyplot as plt
from PIL import Image
from datetime import datetime

from sam2.build_sam import build_sam2
from sam2.sam2_image_predictor import SAM2ImagePredictor

from edgeTAM_utils import show_masks, init_torch


init_torch()

in_points = []
in_labels = []

def click_callback(event,x,y,flags,param):
    if event == cv2.EVENT_LBUTTONDOWN:
        in_points.append([x,y])
        in_labels.append(1)
    if event == cv2.EVENT_RBUTTONDOWN:
        in_points.append([x, y])
        in_labels.append(0)
    if event == cv2.EVENT_MBUTTONDOWN:
        in_points.pop(len(in_points) - 1)
        in_labels.pop(len(in_labels) - 1)


if __name__ == '__main__':
    in_dir = "./testdata/test_1/"
    out_dir = "./testdata/test_1_output/"
    max_frames = 2500

    checkpoint = "../../pyModules/edgeTAM/checkpoints/edgetam.pt"
    model_cfg = "configs/edgetam.yaml" # for some reason, hydra requires folder named config to be in current directory
    predictor = SAM2ImagePredictor(build_sam2(model_cfg, checkpoint))

    cv2.namedWindow('edgeTAM tracker', cv2.WINDOW_GUI_NORMAL)
    cv2.setMouseCallback('edgeTAM tracker', click_callback)


    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):

        # prompt EdgeTAM/SAM2 to segment object in first frame
        image_pil = Image.open(in_dir + '00000.jpg')
        image_rgb = np.array(image_pil.convert("RGB"))
        predictor.set_image(image_rgb)

        cv2.imshow("edgeTAM tracker", image_rgb[:, :, ::-1])
        cv2.waitKey(0)


        masks, scores, logits = predictor.predict(point_coords=np.array(in_points), point_labels=np.array(in_labels))

        # rank masks based on score
        sorted_ind = np.argsort(scores)[::-1]
        masks = masks[sorted_ind]
        scores = scores[sorted_ind]
        logits = logits[sorted_ind]
        show_masks(image_rgb, masks, scores, point_coords=np.array(in_points), input_labels=np.array(in_labels), borders=True)


        # propagate best mask to through rest of frames
        frame_idx = 1
        propagated_masks = [masks[0]]
        prev_logits = logits[0, :, :]
        start = datetime.now()
        while os.path.isfile(in_dir + str(frame_idx).zfill(5) + '.jpg') and frame_idx < max_frames:
            print('propagating to frame ' + str(frame_idx).zfill(5) + '.jpg')
            image_pil = Image.open(in_dir + str(frame_idx).zfill(5) + '.jpg')
            image_rgb = np.array(image_pil.convert("RGB"))
            predictor.set_image(image_rgb)
            masks, scores, logits = predictor.predict(
               point_coords=None,
               point_labels=None,
               mask_input=prev_logits[None, :, :],
               multimask_output=True,
            )

            sorted_ind = np.argsort(scores)[::-1]
            masks = masks[sorted_ind]
            scores = scores[sorted_ind]
            logits = logits[sorted_ind]

            propagated_masks.append(masks[0])
            #cv2.imshow("edgeTAM tracker", image_rgb[:, :, ::-1])

            prev_logits = logits[0, :, :]
            frame_idx += 1

        end = datetime.now()
        duration_dt = end - start
        duration_s = duration_dt.total_seconds()
        print(f'Processed all {frame_idx} frames in {duration_s} seconds --> {frame_idx/duration_s:.3f} FPS')
        print("writing masks to files...")
        max_red = np.ones_like(masks[0])*255
        for mask, idx in zip(propagated_masks, range(len(propagated_masks))):
            masked = cv2.imread(in_dir + str(idx).zfill(5) + '.jpg')
            masked[:, :, 2] = np.where(mask, 255, masked[:, :, 2]) # np.max(np.array([masked[:, :, 2] + mask*128, max_red]))
            cv2.imwrite(out_dir + str(idx).zfill(5) + '.jpg', masked)

        print("finished writing masks to files")
