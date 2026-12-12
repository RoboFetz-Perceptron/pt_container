SHELL = /usr/bin/env bash
RED = \033[0;31m
GREEN = \033[0;32m
ORANGE = \033[0;33m
NC = \033[0m # No Color

# use project configuration
PROJECT_ROOT = $(shell dirname $(realpath $(firstword $(MAKEFILE_LIST))))
include ${PROJECT_ROOT}/.env


# get rid of quotation marks of workspace list
WS_LIST = $(subst ",,${COLCON_WORKSPACES}) #") # << trailing #") to fix syntax highlighting

# split workspace directories into index and name
get_idx  = $(word 1, $(subst _, ,$1))
get_name = $(word 2, $(subst _, ,$1))
SHORT_WS_LIST = $(foreach WS,$(WS_LIST),$(call get_idx,${WS}))
NAMED_WS_LIST = $(foreach WS,$(WS_LIST),$(call get_name,${WS}))

# create lists of target patterns
SHORT_BUILD_TARGETS = $(addprefix build-, ${SHORT_WS_LIST})
NAMED_BUILD_TARGETS = $(addprefix build-, ${NAMED_WS_LIST})
SHORT_CLEAN_TARGETS = $(addprefix clean-, ${SHORT_WS_LIST})
NAMED_CLEAN_TARGETS = $(addprefix clean-, ${NAMED_WS_LIST})


#outside_devshell:
#	@if [ -z ${IN_NIX_SHELL+some_string} ]; then \
#		printf "$(ORANGE)WARNING: This target must be run outside the devshell!\n"; \
#		printf " --> use $(NC) ^D (Ctrl+D) $(ORANGE) to exit$(NC)"; \
#		kill -INT $$PPID; \
#	fi

inside_devshell:
	@if [ ! -z ${IN_NIX_SHELL+some_string} ]; then \
		printf "$(ORANGE)WARNING: This target must be run inside the devshell!\n"; \
		printf " --> excute:$(NC) nix develop"; \
		kill -INT $$PPID; \
	fi


#rtsp_start:
#	docker run --rm -d --name rtsp_stream -v ${BASE_DIR}/fisheye_testing/rtsp-simple-server.yml:/rtsp-simple-server.yml -p 8554:8554 aler9/rtsp-simple-server:v1.3.0
#	ffmpeg -f v4l2 -input_format yuyv422 -timestamps abs -video_size 1920x1080 -i /dev/video2 -c:v libx264 -c:a none -vf format=yuv420p -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/vid
#
#rtsp_stop:
#	pkill ffmpeg || true
#	docker container stop $$(docker ps -q --filter name=rtsp_stream | head -n 1)

access_point:
	nmcli dev wifi hotspot ifname wlo1 ssid PERCEPTRON password WunderFlunder
	nmcli dev wifi show-password

bluetooth-clear:
	for device in $$(bt-device -l | grep -o "[[:xdigit:]:]\{11,17\}"); do \
		echo removing bluetooth device: $$device; \
		bt-device -r $$device; \
	done



build: $(NAMED_BUILD_TARGETS)

# Template to be called and eval'd for each indexed and named workspace identifier
# $1 ... target postfix for "build-"
# $2 ... corresponding full workspace directory name
define BUILD_TEMPLATE
build-$1: inside_devshell
	@cd ${PROJECT_ROOT}/$2; \
	source /opt/ros/${ROS_DISTRO}/setup.bash; \
	for SOURCE_WS in $(value WS_LIST); do \
	    test $$$$SOURCE_WS == $2 && break; \
        source ${PROJECT_ROOT}/$$$${SOURCE_WS}/install/setup.bash; \
	done; \
	colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=${BUILD_TYPE} -DCMAKE_EXPORT_COMPILE_COMMANDS=ON; \
	python3 ${PROJECT_ROOT}/.devcontainer/merge_compile_commands.py $2
endef

# Instantiate templates
$(foreach SHORT_WS,${SHORT_WS_LIST},$(eval $(call BUILD_TEMPLATE,${SHORT_WS},$(filter ${SHORT_WS}_%,${WS_LIST}))))
$(foreach NAMED_WS,${NAMED_WS_LIST},$(eval $(call BUILD_TEMPLATE,${NAMED_WS},$(filter %_${NAMED_WS},${WS_LIST}))))


clean: $(NAMED_CLEAN_TARGETS)
	rm -rf ./install ./build ./log ./compile_commands.json

# Template to be called and eval'd for each indexed and named workspace identifier
# $1 ... target postfix for "clean-"
# $2 ... corresponding full workspace directory name
define CLEAN_TEMPLATE
clean-$1: inside_devshell
	cd $2; \
	rm -rf ./install ./build  ./log compile_commands.json
endef

# Instantiate templates
$(foreach SHORT_WS,${SHORT_WS_LIST},$(eval $(call CLEAN_TEMPLATE,${SHORT_WS},$(filter ${SHORT_WS}_%,${WS_LIST}))))
$(foreach NAMED_WS,${NAMED_WS_LIST},$(eval $(call CLEAN_TEMPLATE,${NAMED_WS},$(filter %_${NAMED_WS},${WS_LIST}))))