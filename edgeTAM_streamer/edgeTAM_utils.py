import numpy as np
import torch
import cv2
import matplotlib.pyplot as plt


def init_torch():
    # select the device for computation
    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        device = torch.device("cpu")
    print(f"using device: {device}")

    if device.type == "cuda":
        # use bfloat16 until further notice
        torch.autocast("cuda", dtype=torch.bfloat16).__enter__()  # sus
        # turn on tfloat32 for Ampere GPUs (https://pytorch.org/docs/stable/notes/cuda.html#tensorfloat-32-tf32-on-ampere-devices)
        if torch.cuda.get_device_properties(0).major >= 8:
            torch.backends.cuda.matmul.allow_tf32 = True
            torch.backends.cudnn.allow_tf32 = True
    elif device.type == "mps":
        print(
            "\nSupport for MPS devices is preliminary. EdgeTAM is trained with CUDA and might "
            "give numerically different outputs and sometimes degraded performance on MPS. "
            "See e.g. https://github.com/pytorch/pytorch/issues/84936 for a discussion."
        )
    return device


def pick_prompt(image, winname: str = "pick_prompt"):
    in_points = []
    in_labels = []
    box_init = None
    in_box = None
    img = image.copy() # local copy for annotations
    def click_callback(event, x, y, flags, param):
        nonlocal in_points, in_labels, box_init, in_box
        if event == cv2.EVENT_LBUTTONDOWN:
            in_points.append([x, y])
            in_labels.append(1)
            cv2.circle(img, (x, y), 2, (0, 255, 0), -1)
        if event == cv2.EVENT_RBUTTONDOWN:
            in_points.append([x, y])
            in_labels.append(0)
            cv2.circle(img, (x, y), 2, (0, 0, 255), -1)
        if event == cv2.EVENT_MBUTTONDOWN:
            if box_init is None:
                box_init = [x, y]
            else:
                in_box = np.array([min(box_init[0], x), min(box_init[1], y), max(box_init[0], x), max(box_init[1], y)])
                cv2.rectangle(img, [in_box[0], in_box[1]], [in_box[2], in_box[3]], [0, 255, 0], 2)

    cv2.namedWindow(winname, cv2.WINDOW_GUI_NORMAL)
    cv2.setMouseCallback(winname, click_callback)
    done = False
    while not done:
        cv2.imshow(winname, img)
        if cv2.waitKey(100) == 32: # wait for spacebar
            done = True
    cv2.destroyWindow(winname)
    return in_points, in_labels, in_box


def show_mask(mask, ax, random_color=False, borders = True):
    if random_color:
        color = np.concatenate([np.random.random(3), np.array([0.6])], axis=0)
    else:
        color = np.array([30/255, 144/255, 255/255, 0.6])
    h, w = mask.shape[-2:]
    mask = mask.astype(np.uint8)
    mask_image =  mask.reshape(h, w, 1) * color.reshape(1, 1, -1)
    if borders:
        import cv2
        contours, _ = cv2.findContours(mask,cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        # Try to smooth contours
        contours = [cv2.approxPolyDP(contour, epsilon=0.01, closed=True) for contour in contours]
        mask_image = cv2.drawContours(mask_image, contours, -1, (1, 1, 1, 0.5), thickness=2)
    ax.imshow(mask_image)

def show_points(coords, labels, ax, marker_size=375):
    pos_points = coords[labels==1]
    neg_points = coords[labels==0]
    ax.scatter(pos_points[:, 0], pos_points[:, 1], color='green', marker='*', s=marker_size, edgecolor='white', linewidth=1.25)
    ax.scatter(neg_points[:, 0], neg_points[:, 1], color='red', marker='*', s=marker_size, edgecolor='white', linewidth=1.25)

def show_box(box, ax):
    x0, y0 = box[0], box[1]
    w, h = box[2] - box[0], box[3] - box[1]
    ax.add_patch(plt.Rectangle((x0, y0), w, h, edgecolor='green', facecolor=(0, 0, 0, 0), lw=2))

def show_masks(image, masks, scores, point_coords=None, box_coords=None, input_labels=None, borders=True):
    for i, (mask, score) in enumerate(zip(masks, scores)):
        plt.figure(figsize=(10, 10))
        plt.imshow(image)
        show_mask(mask, plt.gca(), borders=borders)
        if point_coords is not None:
            assert input_labels is not None
            show_points(point_coords, input_labels, plt.gca())
        if box_coords is not None:
            # boxes
            show_box(box_coords, plt.gca())
        if len(scores) > 1:
            plt.title(f"Mask {i+1}, Score: {score:.3f}", fontsize=18)
        plt.axis('off')
        plt.show()
