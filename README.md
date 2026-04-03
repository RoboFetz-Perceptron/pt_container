# Root repository for autonomous operation of Perceptron

## Setup
Enter `.devcontainer`-directory and build container with `make build` or directly running `docker compose build interactive` (this will take a while)

After building the container for the first time, you will also have to [set up micro-ROS](https://github.com/micro-ROS/micro_ros_setup?tab=readme-ov-file#building) using the `micro_ros_setup`-package in ws00.

## Usage
`make attach` is available for both ways of launching a container (make sure there is only one robofetz container running at the same time!).

### VSCode Devcontainer
VSCode devcontainer configuration is available, use ctrl+shift+p to open in container.

### Standalone
Makefile target `create_container` creates an interactive container from the built image.
