FROM nvidia/cuda:12.4.1-cudnn-devel-ubuntu22.04

ARG TORCH_CUDA_ARCH_LIST
WORKDIR /home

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
COPY ../apt_deps.txt /home/shared/apt_deps.txt
COPY ../pip_deps.txt /home/shared/pip_deps.txt

# Install necessary apt packages and python packages
RUN export DEBIAN_FRONTEND=noninteractive && apt-get update && xargs apt-get install -y < /home/shared/apt_deps.txt
RUN pip install -r /home/shared/pip_deps.txt

# delete temporary files before volume gets mounted
RUN rm /home/shared/apt_deps.txt /home/shared/pip_deps.txt

# clone and build ROS2 Jazzy from source
RUN mkdir -p /opt/ros/jazzy/src
WORKDIR /opt/ros/jazzy
RUN vcs import --input https://raw.githubusercontent.com/ros2/ros2/jazzy/ros2.repos src
RUN apt upgrade -y && rosdep init && rosdep update
RUN rosdep install --from-paths src --ignore-src -y --skip-keys "fastcdr rti-connext-dds-6.0.1 urdfdom_headers"

# clone and install EdgeTAM
RUN git clone https://github.com/facebookresearch/EdgeTAM.git /home/pyModules/edgeTAM
RUN pip install -e /home/pyModules/edgeTAM

# TODO: Move this directly after rosdep install
# build ros2 source code
RUN colcon build --symlink-install

# TODO: add this to apt dependencies
RUN apt-get install -y libcanberra-gtk3-module


# TODO: get rid of /home/shared by adjusting paths in lines 22/23
ENV PYTHONPATH="/home/pyModules2"
# ENV PYTHONPATH="/home/pyModules2:${PYTHONPATH}" # appending more correct, but causes warning bc PYTHONPATH empty

# user management
ARG USER_ID
ARG GROUP_ID
ARG USERNAME
RUN groupadd --gid $GROUP_ID $USERNAME
RUN useradd --uid $USER_ID --gid $GROUP_ID -m $USERNAME
RUN echo $USERNAME ALL=\(root\) NOPASSWD:ALL > /etc/sudoers.d/$USERNAME
RUN chmod 0440 /etc/sudoers.d/$USERNAME
RUN usermod -a -G dialout $USERNAME
RUN usermod -a -G tty $USERNAME
RUN usermod -a -G video $USERNAME

# automatically source ros2 installation as well as local workspaces (if available)
RUN echo '\nsource /opt/ros/jazzy/install/setup.bash' >> /home/$USERNAME/.bashrc
#RUN echo '\nsource ./ws00/install/setup.bash ./ws01/install/setup.bash ./ws02/install/setup.bash 2> /dev/null' >> /home/$USERNAME/.bashrc # TODO: these need to be absolute paths!

# supress excessive progress bars of edgeTAM as well as GTK warnings about nonexistant accessibility bus
ENV TQDM_DISABLE=True
ENV NO_AT_BRIDGE=1

WORKDIR /home/$USERNAME/projects/robofetz
CMD ["/bin/bash", "-l"]