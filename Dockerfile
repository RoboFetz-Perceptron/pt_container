FROM nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04

ARG TORCH_CUDA_ARCH_LIST
WORKDIR /home

# Install necessary packages
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    openssh-client \
    build-essential \
    libgl1 \
    libglib2.0-0 \
    xcb \
    freeglut3-dev \
    wget \
    git \
    git-lfs

# Install large python base dependencies
COPY ./requirements_base.txt /home/shared/requirements_base.txt
RUN pip install -r /home/shared/requirements_base.txt

# clone and install EdgeTAM
RUN git clone https://github.com/facebookresearch/EdgeTAM.git /home/pyModules/edgeTAM
RUN pip install -e /home/pyModules/edgeTAM

# install additional python dependencies likely to change
COPY ./requirements_additional.txt /home/shared/requirements_additional.txt
RUN pip install -r /home/shared/requirements_additional.txt

# delete temporary files before volume gets mounted
RUN rm /home/shared/requirements_base.txt /home/shared/requirements_additional.txt

ENV PYTHONPATH="/home/pyModules2"
# ENV PYTHONPATH="/home/pyModules2:${PYTHONPATH}" # appending more correct, but causes warning bc PYTHONPATH empty

# user management
ARG USER_ID
ARG GROUP_ID
ARG USERNAME
RUN groupadd --gid $GROUP_ID $USERNAME
RUN useradd --uid $USER_ID --gid $GROUP_ID -m $USERNAME
RUN apt-get update && apt-get install -y sudo # this should go all the way at the top
RUN echo $USERNAME ALL=\(root\) NOPASSWD:ALL > /etc/sudoers.d/$USERNAME
RUN chmod 0440 /etc/sudoers.d/$USERNAME
RUN usermod -a -G dialout $USERNAME
RUN usermod -a -G tty $USERNAME
RUN usermod -a -G video $USERNAME

# supress excessive progress bars of edgeTAM
ENV TQDM_DISABLE=True

WORKDIR /home/projects/robofetz
CMD ["/bin/bash", "-l"]