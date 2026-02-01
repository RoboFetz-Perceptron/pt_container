BASE_DIR = $(shell pwd)/..

build:
	docker compose build interactive

run:
	@docker compose run --rm interactive

attach:
	@docker exec -it -w $(BASE_DIR) $$(docker ps -q --filter name=robofetz-* | head -n 1) bash


.PHONY: build run attach