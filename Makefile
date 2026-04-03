SHELL := /bin/bash # bash needed for "source" built-in
BASE_DIR = $(shell pwd)
BUILD_TYPE = Debug

# Host targets:

create_container:
	make -C .devcontainer run

attach:
	make -C .devcontainer attach

rtsp_start:
	printf "protocols: [tcp, udp]\npaths:\n  all:\n    source: publisher\n" > rtsp_params
	docker run -d --rm --name rtsp_stream -v ${BASE_DIR}/rtsp_params:/rtsp-simple-server.yml -p 8554:8554 aler9/rtsp-simple-server:v1.3.0
	ffmpeg -f v4l2 -input_format yuyv422 -timestamps abs -video_size 1920x1080 -i /dev/video2 -c:v libx264 -c:a none -vf format=yuv420p -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/vid

rtsp_stop:
	pkill ffmpeg || true
	docker container stop $$(docker ps -q --filter name=rtsp_stream | head -n 1)
	rm rtsp_params

access_point:
	nmcli d wifi hotspot ifname wlo1 ssid PERCEPTRON password WunderFlunder
	nmcli dev wifi show-password

bluetooth-clear:
	for device in $$(bt-device -l | grep -o "[[:xdigit:]:]\{11,17\}"); do \
		echo removing bluetooth device: $$device; \
		bt-device -r $$device; \
	done


# Container targets:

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