# Root repository for autonomous operation of Perceptron

## Setup
Enter `.devcontainer`-directory and build container with `make build` or directly running `docker compose build interactive` (this will take a while)

## Usage
`make attach` is available for both ways of launching a container (make sure there is only one robofetz container running at the same time!).

### VSCode Devcontainer
VSCode devcontainer configuration is available, use ctrl+shift+p to open in container.

### Standalone
Makefile target `create_container` creates an interactive container from the built image.

## TODOs
1. split edgeTAM_streamer and ROS path planner off into own packages
2. create docker compose service for actual match?