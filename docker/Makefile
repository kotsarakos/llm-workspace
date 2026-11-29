# Works from any folder: make -C docker <target>
COMPOSE_FILE := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))compose/docker-compose.yaml

ifneq ($(shell which docker-compose 2>/dev/null),)
    DOCKER_COMPOSE := docker-compose -f $(COMPOSE_FILE)
else
    DOCKER_COMPOSE := docker compose -f $(COMPOSE_FILE)
endif

.PHONY: install start startAndBuild stop

install:
	$(DOCKER_COMPOSE) up -d

start:
	$(DOCKER_COMPOSE) start
startAndBuild: 
	$(DOCKER_COMPOSE) up -d --build

stop:
	$(DOCKER_COMPOSE) stop
