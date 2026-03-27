FROM nvidia/cuda:13.1.1-cudnn-devel-ubuntu24.04

ARG TORCH_CUDA_ARCH_LIST
ARG USERNAME
WORKDIR /home/$USERNAME

# tools needed for container build
RUN apt update && apt install -y locales software-properties-common curl

# prepare locale for ROS installation
RUN locale-gen en_US en_US.UTF-8
RUN update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
RUN export LANG=en_US.UTF-8

# configure apt to find ROS repos
RUN add-apt-repository universe
RUN export ROS_APT_SOURCE_VERSION=$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F "tag_name" | awk -F\" '{print $4}') && \
    curl -L -o /tmp/ros2-apt-source.deb \
    "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo ${UBUNTU_CODENAME:-${VERSION_CODENAME}})_all.deb"
RUN dpkg -i /tmp/ros2-apt-source.deb

# pass dependency lists to file system ahead of mounting volume
COPY ../apt_deps.txt apt_deps.txt
COPY ../pip_deps.txt pip_deps.txt

# Install necessary apt packages and python packages
RUN export DEBIAN_FRONTEND=noninteractive && apt-get update && xargs apt-get install -y < apt_deps.txt
RUN pip install --break-system-packages -r pip_deps.txt

# delete temporary files before volume gets mounted
RUN rm apt_deps.txt pip_deps.txt

# clone and install EdgeTAM
RUN git clone https://github.com/facebookresearch/EdgeTAM.git /home/$USERNAME/pyModules/edgeTAM
RUN pip install --break-system-packages -e /home/$USERNAME/pyModules/edgeTAM
ENV PYTHONPATH="/home/$USERNAME/pyModules"
# ENV PYTHONPATH="/home/pyModules:${PYTHONPATH}" # appending more correct, but causes warning bc PYTHONPATH empty

# TODO: move to apt deps
RUN apt-get update && apt-get install -y nano tmux tmuxinator ros-jazzy-usb-cam ros-jazzy-image-proc ros-jazzy-camera-calibration
RUN apt-get update && apt-get install -y bluez libbluetooth-dev libdbus-1-dev
RUN apt-get update && apt-get install -y ros-jazzy-behaviortree-cpp ros-jazzy-generate-parameter-library

# TODO: Move up
# clone EdgeTAM_Streamer (no installation necessary as long as pythonpath is set right)
COPY ../git_access_token git_access_token
RUN git clone https://$(cat git_access_token)@github.com/RoboFetz-Perceptron/edgetam_streamer.git /home/$USERNAME/pyModules/edgetam_streamer
RUN rm git_access_token

# user management
ARG USER_ID
ARG GROUP_ID
RUN mv /home/ubuntu/.profile /home/ubuntu/.bashrc /home/$USERNAME && userdel ubuntu
RUN groupadd --gid $GROUP_ID $USERNAME
RUN useradd --uid $USER_ID --gid $GROUP_ID -m $USERNAME
RUN usermod -s /bin/bash $USERNAME
RUN chown -R $USER_ID:$GROUP_ID  /home/$USERNAME
RUN echo $USERNAME ALL=\(root\) NOPASSWD:ALL > /etc/sudoers.d/$USERNAME
RUN chmod 0440 /etc/sudoers.d/$USERNAME
RUN usermod -a -G dialout $USERNAME
RUN usermod -a -G tty $USERNAME
RUN usermod -a -G video $USERNAME
RUN usermod -a -G bluetooth $USERNAME
RUN usermod -a -G input $USERNAME

# automatically source ros2 installation as well as local workspaces (if available)
RUN echo 'source /opt/ros/jazzy/setup.bash'              >> .bashrc
RUN echo 'if [[ "$PWD"  == "$HOME/projects/robofetz" ]]' >> .bashrc
RUN echo 'then'                                          >> .bashrc
RUN echo '        source env.local'                      >> .bashrc
RUN echo 'fi'                                            >> .bashrc

# bluetooth passthrough
RUN rm -rf /var/lib/apt/lists/*
ENV DBUS_SYSTEM_BUS_ADDRESS="unix:path=/host/run/dbus/system_bus_socket"

# set up mouse support in tmux
RUN echo 'set -g mouse on' >> .tmux.conf

# supress excessive progress bars of edgeTAM as well as GTK warnings about nonexistant accessibility bus
ENV TQDM_DISABLE=True
ENV NO_AT_BRIDGE=1

# TODO: IMPLEMENT THIS FIX
# https://github.com/facebookresearch/EdgeTAM/issues/15

WORKDIR /home/$USERNAME/projects/robofetz
CMD ["/bin/bash", "-l"]