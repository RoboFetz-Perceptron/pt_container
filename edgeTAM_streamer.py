import itertools
from collections import OrderedDict, deque
from typing import NamedTuple

import numpy as np
import torch
import cv2
from PIL import Image
#from datetime import datetime, time
import time

from sam2.build_sam import build_sam2, build_sam2_video_predictor
from sam2.sam2_image_predictor import SAM2ImagePredictor
from sam2.utils.misc import _load_img_as_tensor
from sympy.logic.boolalg import Boolean
from torch.quantization import default_eval_fn
from tqdm import tqdm

class Prompt(NamedTuple):
    obj_id: int
    points: list[int]
    labels: list[int]
    #box: TODO

#class InputFrame(NamedTuple):
#    image: np.ndarray
#    prompt: Prompt

class InputFrame(NamedTuple): # for internal use!
    buf_idx: int # index of this frame in the input buffer
    in_time: float # time at which frame was received
    image: np.ndarray
    prompts: list[Prompt] # optional prompts for acquiring objects/refining masks

class OutputFrame(NamedTuple):
    buf_idx: int
    in_time: float
    out_time: float
    masks: dict[int, np.ndarray] # segmented masks by object id


class TamStreamer:

    vid_predictor = None
    vid_infer_state = {} # for easy access

    # input buffer
    input_buffer = deque[InputFrame]
    registered_frames = 0

    # output buffer
    output_buffer = deque[OutputFrame]
    processed_frames = 0

    # streaming behaviour settings
    batch_size = 10 # max number of frames processed in one inference call
    stale_latency = 0.25  # time until buffered input frames are considered stale
    catch_up_latency = 0.5 # maximum time between stale frames for inference to catch up to real time

    def __init__(self, model_path: str = "models/edgetam.pt", config_path: str = "configs/edgetam.yaml", device: str = "cuda"):

    #def prepare_streamer(self, model_path: str = "models/edgetam.pt", config_path: str = "configs/edgetam.yaml",
    #                        working_dir: str = "working_dir/", device: str = "cuda"):

        # load model
        self.vid_predictor = build_sam2_video_predictor(config_path, model_path, device=device)

        # create (most of) the inference state
        self.vid_infer_state = {"device": device, "offload_video_to_cpu": True, "offload_state_to_cpu": True,
                                "storage_device": torch.device("cpu"), "constants": {},
                                "tracking_has_started": False, "frames_already_tracked": {},
                                "obj_ids": [], "obj_id_to_idx": OrderedDict(), "obj_idx_to_id": OrderedDict(),
                                "point_inputs_per_obj": {}, "mask_inputs_per_obj": {}, "cached_features": {},
                                "output_dict_per_obj": {}, "temp_output_dict_per_obj": {},
                                "output_dict": {
                                    "cond_frame_outputs": {}, "non_cond_frame_outputs": {},
                                },
                                "consolidated_frame_inds": {
                                    "cond_frame_outputs": set(), "non_cond_frame_outputs": set(),
                                }}
        self.vid_predictor.inference_state = self.vid_infer_state

        # prepare buffers
        self.input_buffer = deque()
        self.output_buffer = deque()



    def init_tracking(self, init_image: np.ndarray, prompts: list[Prompt]):
        img = init_image.copy() # make sure to leave passed image unchanged
        # remember original frame dimensions, then scale to input size of edgeTAM model
        self.vid_infer_state["video_height"] = img.shape[0]
        self.vid_infer_state["video_width"] = img.shape[1]
        self.vid_infer_state["images"] = [self.to_tam_img(img)]
        self.vid_infer_state["num_frames"] = 1

        # "warm up" predictor
        self.vid_predictor._get_image_feature(self.vid_infer_state, frame_idx=0, batch_size=1)

        for prompt in prompts:
            _, out_obj_ids, out_mask_logits = self.vid_predictor.add_new_points_or_box(
                inference_state=self.vid_infer_state,
                frame_idx=0,
                obj_id=prompt.obj_id,
                points=prompt.points,
                labels=prompt.labels
                # boxes=prompt["box"], # TODO: allow initialization with box prompt
            )


    def refine_object(self, prompt: Prompt):
        # could be used for marking debris as no longer part of target or re-acquiring target after tracking is lost
        pass


    def buffer_input(self, image: np.ndarray, prompts: list[Prompt]):
        buf_idx = self.registered_frames + 1
        curr_time = time.time()
        in_frame = InputFrame(buf_idx, curr_time, image.copy(), prompts)
        self.input_buffer.append(in_frame)
        self.registered_frames += 1


    def inference_step(self):
        # determine how many/which frames from input buffer to process
        batch_frames = []
        last_accepted_time = 0.0
        while len(batch_frames) < self.batch_size and len(self.input_buffer) > 0:
            curr_frame = self.input_buffer.popleft()
            if curr_frame.in_time >= time.time()-self.stale_latency: # select if recent
                batch_frames.append(curr_frame)
                last_accepted_time = time.time()
            elif curr_frame.in_time - last_accepted_time > self.catch_up_latency: # select if required for "catching up" to recent frames
                batch_frames.append(curr_frame)
                last_accepted_time = time.time()
            elif len(curr_frame.prompts) == 0: # select if there is a prompt for the frame
                batch_frames.append(curr_frame)
                last_accepted_time = time.time()

        if len(batch_frames) == 0: # nothing to do
            return

        # TODO: handle prompts?

        # manipulate inference state to include selected frames
        self.vid_infer_state["num_frames"] += len(batch_frames)
        #self.vid_infer_state["images"] = [None] * self.processed_frames
        for frame in batch_frames:
            self.vid_infer_state["images"].append(self.to_tam_img(frame.image))
        print(len(self.vid_infer_state["images"]))
        # TODO: DEALLOCATE OLD IMAGES

        # TODO: handle prompts?

        # run inference and register resulting masks
        for out_frame_idx, out_obj_ids, out_mask_logits in self.vid_predictor.propagate_in_video(self.vid_infer_state):
            masks = {out_obj_id: (out_mask_logits[i] > 0.0).cpu().numpy().squeeze() for i, out_obj_id in enumerate(out_obj_ids)}
            out_frame = OutputFrame(0, 0.0, time.time(), masks) # TODO: link this with input frame to get in_time
            self.output_buffer.append(out_frame)


    def async_inference(self):
        # spawn new thread that continously runs inference_step (with a max. polling rate) and manages the output buffer
        pass


    def poll_output(self):
        return self.output_buffer[-1]


    # convert np image (uint8 or float32) to float32 pytorch tensor scaled and normalized for edgeTAM
    def to_tam_img(self, image: np.ndarray):
        image = cv2.resize(image, (1024, 1024)) # create rescaled copy with size equal to input size of edgeTAM
        if image.dtype == np.uint8:  # np.uint8 is expected for JPEG images
            image = np.astype(image, np.float32) / 255.0
        elif not (image.dtype == np.float32 and 0.0 < image.all() < 1.0):
            raise RuntimeError(f"Unexpected image format")
        image = torch.from_numpy(image)
        image -= torch.tensor([0.485, 0.456, 0.406], dtype=torch.float32)
        image /= torch.tensor([0.229, 0.224, 0.225], dtype=torch.float32)
        return image.permute(2, 0, 1)