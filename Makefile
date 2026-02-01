
create_container:
	make -C .devcontainer run

attach:
	make -C .devcontainer attach


.PHONY: create_container attach