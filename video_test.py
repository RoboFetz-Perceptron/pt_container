import os
# if using Apple MPS, fall back to CPU for unsupported ops
#os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
import numpy as np
import torch
import cv2
import matplotlib.pyplot as plt
from PIL import Image
from datetime import datetime

from sam2.build_sam import build_sam2, build_sam2_video_predictor
from sam2.sam2_image_predictor import SAM2ImagePredictor
from sam2.utils.misc import _load_img_as_tensor
from torch.quantization import default_eval_fn
from tqdm import tqdm

from edgeTAM_utils import show_masks, init_torch


device = init_torch()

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
    in_dir = "./testdata/test_1_short/"
    out_dir = "./testdata/test_1_output/"
    max_frames = 2500

    checkpoint = "../../pyModules/edgeTAM/checkpoints/edgetam.pt"
    model_cfg = "configs/edgetam.yaml" # for some reason, hydra requires folder named config to be in current directory


    # create "video"/list of frames
    predictor = build_sam2_video_predictor(model_cfg, checkpoint, device=device)
    inference_state = predictor.init_state(video_path=in_dir, offload_video_to_cpu=True, async_loading_frames=False) #, offload_state_to_cpu=True)

    #frames = {}
    #frame_idx = 0
    #while os.path.isfile(in_dir + str(frame_idx).zfill(5) + '.jpg') and frame_idx < max_frames:
    #    image_pil = Image.open(in_dir + str(frame_idx).zfill(5) + '.jpg')
    #    frames.append(np.array(image_pil.convert("RGB")))
    #    frame_idx += 1

    # set up UI
    cv2.namedWindow('edgeTAM tracker', cv2.WINDOW_GUI_NORMAL)
    cv2.setMouseCallback('edgeTAM tracker', click_callback)

    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):

        # determine prompts
        frame_pil = Image.open(in_dir + '00000.jpg')
        frame_bgr = np.array(frame_pil.convert("RGB"))[:,:,::-1]
        cv2.imshow("edgeTAM tracker", frame_bgr)
        cv2.waitKey(0)

        # annotate object in first frame
        labels = np.array([1], np.int32)
        _, out_obj_ids, out_mask_logits = predictor.add_new_points_or_box(
            inference_state=inference_state,
            frame_idx=0,
            obj_id=1,
            points=in_points,
            labels=in_labels,
        )

        # segment and propagate through video
        start = datetime.now()
        results = {}
        for out_frame_idx, out_obj_ids, out_mask_logits in predictor.propagate_in_video(inference_state):
            results[out_frame_idx] = {
                out_obj_id: (out_mask_logits[i] > 0.0).cpu().numpy()
                for i, out_obj_id in enumerate(out_obj_ids)
            }
        end = datetime.now()
        duration_dt = end - start
        duration_s = duration_dt.total_seconds()
        print(f'Processed all {len(results)} frames in {duration_s} seconds --> {len(results)/duration_s:.3f} FPS')


        # test: fuck with the inference state manually
        # images need to be scaled to 1024x1024 (see edgeTAM config)
        new_images = torch.zeros(250, 3, 1024, 1024, dtype=torch.float32)
        new_paths = ("./testdata/test_1/" + str(idx).zfill(5) + '.jpg' for idx in range(250, 500))
        for n, img_path in enumerate(tqdm(new_paths, desc="frame loading (JPEG)")):
            new_images[n], video_height, video_width = _load_img_as_tensor(img_path, 1024)
        # images need to be normalized (according to empirical default values from source code)
        new_images -= torch.tensor([0.485, 0.456, 0.406], dtype=torch.float32)[:, None, None]
        new_images /= torch.tensor([0.229, 0.224, 0.225], dtype=torch.float32)[:, None, None]
        # add to inference state and try propagating
        inference_state["num_frames"] = 500
        inference_state["images"] = torch.cat((inference_state["images"], new_images))
        results_new = {}
        for out_frame_idx, out_obj_ids, out_mask_logits in predictor.propagate_in_video(inference_state, start_frame_idx=250):
            results_new[out_frame_idx] = {
                out_obj_id: (out_mask_logits[i] > 0.0).cpu().numpy()
                for i, out_obj_id in enumerate(out_obj_ids)
            }

        # Seems like images stored by predictor on either cpu or gpu only get used once, when they are turned to image features on gpu
        # --> possible to replace image in list with None after frame has been processed?
        # might be able to actively de-allocate old masks on GPU as well?

        print(results_new)

        print("writing masks to files...")
        for idx in range(0, inference_state["num_frames"]):
            try: # due to test setup
                masked = cv2.imread(in_dir + str(idx).zfill(5) + '.jpg')
                masked[:, :, 2] = np.where(results[idx][1], 255, masked[:, :, 2])  # take masks of obj 1 in current frame
            except FileNotFoundError:
                masked = cv2.imread("./testdata/test_1/" + str(idx).zfill(5) + '.jpg')
                masked[:, :, 2] = np.where(results_new[idx][1], 255, masked[:, :, 2])  # take masks of obj 1 in current frame

            cv2.imwrite(out_dir + str(idx).zfill(5) + '.jpg', masked)

        print("finished writing masks to files")
