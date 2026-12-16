# The two humanoid-inference builds share ROS, drivers and CPU placement.
FROM ros:jazzy-ros-base-noble

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        git ca-certificates build-essential cmake ccache \
        libboost-system-dev libeigen3-dev libfmt-dev libspdlog-dev libyaml-cpp-dev zlib1g-dev \
        pybind11-dev python3-dev python3-colcon-common-extensions \
        ros-jazzy-joy ros-jazzy-rmw-cyclonedds-cpp ros-jazzy-rmw-zenoh-cpp \
    && rm -rf /var/lib/apt/lists/*

# Use the IMU and motor revisions from the first walk on the Raspberry Pi.
WORKDIR /opt/roboto_ws
ARG DEPLOY_REVISION=c774a675bb5a65649bda98602aeb860fc9aa92f7
RUN git init -q \
    && git fetch --depth 1 https://github.com/Roboparty/roboparty_deploy.git "${DEPLOY_REVISION}" \
    && git checkout -q --detach FETCH_HEAD \
    && git submodule update --init --depth 1 src/imu src/motors

ARG INFERENCE_REVISION
RUN git init -q src/inference \
    && git -C src/inference fetch --depth 1 https://github.com/machinekind/humanoid-inference.git "${INFERENCE_REVISION}" \
    && git -C src/inference checkout -q --detach FETCH_HEAD \
    && git -C src/inference submodule update --init --depth 1

RUN . /opt/ros/jazzy/setup.sh \
    && MAKEFLAGS=-j4 colcon build --packages-up-to roboparty_inference --cmake-args -DCMAKE_BUILD_TYPE=Release

ENV ROBOT_CONTROL_ISOLATION=affinity ROBOT_INFERENCE_CPU=1 ROBOT_CONTROL_CPU=2 ROBOT_CAN_CPU=3
