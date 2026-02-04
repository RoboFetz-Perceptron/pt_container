SHELL := /bin/bash # needed for source built-in
BASE_DIR = $(shell pwd)
BUILD_TYPE = Debug

create_container:
	make -C .devcontainer run

# TODO: automatically source ros packages in workspace
attach:
	make -C .devcontainer attach

build: build-ws00 build-ws01 build-ws02

build-ws00: /.dockerenv
	source /opt/ros/jazzy/install/setup.bash; \
	cd ${BASE_DIR}/ws00; \
	colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=${BUILD_TYPE};

build-ws01: /.dockerenv
	source /opt/ros/jazzy/install/setup.bash; \
	source ${BASE_DIR}/ws00/install/setup.bash; \
	cd ${BASE_DIR}/ws01; \
	colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=${BUILD_TYPE}

build-ws02: /.dockerenv
	source /opt/ros/jazzy/install/setup.bash; \
	source ${BASE_DIR}/ws00/install/setup.bash; \
	source ${BASE_DIR}/ws01/install/setup.bash; \
	cd ${BASE_DIR}/ws02; \
	colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=${BUILD_TYPE}


clean-all: clean-ws00 clean-ws01 clean-ws02
	rm -rf ./install ./build  ./log

clean-ws00:
	rm -rf ./ws00/install ./ws00/build  ./ws00/log

clean-ws01:
	rm -rf ./ws01/install ./ws01/build  ./ws01/log

clean-ws02:
	rm -rf ./ws02/install ./ws02/build  ./ws02/log


.PHONY: create_container attach build build-ws00 build-ws01 build-ws02 clean-all clean-ws00 clean-ws01 clean-ws02