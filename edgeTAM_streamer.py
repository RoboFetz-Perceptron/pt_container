import copy
import threading
from collections import OrderedDict, deque
from typing import NamedTuple

import numpy as np
import torch
import cv2

import time

from sam2.build_sam import build_sam2_video_predictor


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
    input_buffer = deque()
    registered_frames = 0

    # output buffer
    output_buffer = deque()
    processed_frames = 0

    # communication with inference thread
    inf_thread = None
    inf_thread_continue = False
    in_mutex = threading.Lock()
    out_mutex = threading.Lock()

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
        self.processed_frames = -1 # to ensure first frame with id 0 gets processed on first call to inference_step()


    def buffer_input(self, image: np.ndarray, prompts: list[Prompt]):
        with self.in_mutex:
            buf_idx = self.registered_frames + 1
            curr_time = time.time()
            in_frame = InputFrame(buf_idx, curr_time, image.copy(), prompts)
            self.input_buffer.append(in_frame)
            self.registered_frames += 1


    # streaming behaviour settings:
    # - batch_size ... max number of frames processed in one inference call
    # - stale_latency ... time until buffered input frames are considered stale
    # - catch_up_latency ... maximum time between stale frames for inference to catch up to real time
    def inference_step(self, batch_size: int = 10, stale_latency: float = 0.1, catch_up_latency: float = 0.5) -> bool:
        # determine how many/which frames from input buffer to process
        batch_frames = []
        last_accepted_time = 0.0
        with self.in_mutex:
            while len(batch_frames) < batch_size and len(self.input_buffer) > 0:
                curr_frame = self.input_buffer.popleft()
                if curr_frame.in_time >= time.time()-stale_latency: # select if recent
                    batch_frames.append(curr_frame)
                    last_accepted_time = time.time()
                elif curr_frame.in_time - last_accepted_time > catch_up_latency: # select if required for "catching up" to recent frames
                    batch_frames.append(curr_frame)
                    last_accepted_time = time.time()
                elif len(curr_frame.prompts) == 0: # select if there is a prompt for the frame
                    batch_frames.append(curr_frame)
                    last_accepted_time = time.time()

        if len(batch_frames) == 0: # nothing to do
            return False

        # manipulate inference state to include selected frames
        self.vid_infer_state["num_frames"] += len(batch_frames)
        #self.vid_infer_state["images"] = [None] * self.processed_frames
        for frame in batch_frames:
            self.vid_infer_state["images"].append(self.to_tam_img(frame.image))
        #print(len(self.vid_infer_state["images"]))
        # TODO: DEALLOCATE OLD IMAGES
        #self.vid_infer_state["images"][0:self.processed_frames] = [None]
        #print(len(self.vid_infer_state["images"]))

        # add prompts from input frames to inference frames
        tam_start_idx = self.processed_frames + 1 # TAM-indices start from idx of first unprocessed frame
        for idx_offset, frame in enumerate(batch_frames):
            for prompt in frame.prompts:
                _, out_obj_ids, out_mask_logits = self.vid_predictor.add_new_points_or_box(
                    inference_state=self.vid_infer_state,
                    frame_idx=tam_start_idx + idx_offset,
                    obj_id=prompt.obj_id,
                    points=prompt.points,
                    labels=prompt.labels
                    # box prompts not allowed here!
                )

        # run inference and register resulting masks, link them to the in_buffer frames they were generated from
        tam_results = self.vid_predictor.propagate_in_video(self.vid_infer_state, tam_start_idx)
        with self.out_mutex:
            for buffer_in_frame, tam_result in zip(batch_frames, tam_results):
                # tam_result :=  [tam_out_idx, out_obj_ids, out_mask_logits]
                masks = {out_obj_id: (tam_result[2][i] > 0.0).cpu().numpy().squeeze() for i, out_obj_id in enumerate(tam_result[1])}
                out_frame = OutputFrame(buffer_in_frame.buf_idx, buffer_in_frame.in_time, time.time(), masks)
                self.output_buffer.append(out_frame)
            self.processed_frames += len(batch_frames)
        return True


    def async_inference(self, poll_rate: float = 0.05, batch_size: int = 10, stale_latency: float = 0.1, catch_up_latency: float = 0.5):
        # spawn new thread that continously runs inference_step (with a max. polling rate) and manages the output buffer
        def inference_loop(poll_rate: float = 0.05):
            with torch.autocast("cuda", dtype=torch.bfloat16): # TODO: better solution that cares about system capabilities
                while self.inf_thread_continue:
                    if not self.inference_step(batch_size, stale_latency, catch_up_latency):
                        time.sleep(poll_rate) # dont busy-wait if there is nothing to do

                # TODO output buffer

        self.inf_thread_continue = True
        self.inf_thread = threading.Thread(target=inference_loop, args=(poll_rate,), kwargs={})
        self.inf_thread.start()


    def stop_inference(self):
        self.inf_thread_continue = False
        if self.inf_thread is not None:
            self.inf_thread.join()
        else:
            raise RuntimeError(f"No inference thread running")


    def poll_output(self):
        with self.out_mutex:
            if len(self.output_buffer) > 0:
                out = self.output_buffer[-1] # save returned masks from de-allocation
                return OutputFrame(out.buf_idx, out.in_time, out.out_time, copy.deepcopy(out.masks))
            else:
                return None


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