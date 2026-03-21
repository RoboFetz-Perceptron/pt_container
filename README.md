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
1. add libgeographic-dev to apt dependency file (for tuw_geometry)
2. create docker compose service for actual match?


### Commands

#### Map through new device to container
capabilities must be set!
`docker exec <container id> sudo mknod /dev/video2 c 81 2`
ownership of device in container must be set afterwards