# Root repository for autonomous operation of Perceptron

This repo provides a set of ROS2 workspaces as well as a CUDA-enabled reproducible development environment described by a nix flake.

## Setup

### 1. Install/Configure Nix
Install the Nix package manager with
```bash
curl --proto '=https' --tlsv1.2 -L https://nixos.org/nix/install | sh -s -- --daemon
```

Copy the following config to `/etc/nix/nix.conf`:
```
# nix builds run as any of a number of builder users
build-users-group = nixbld

# enable flakes
experimental-features = nix-command flakes

# BEWARE: security risk during nix builds
# alternative would be listing public key of every trusted 3rd party
trusted-users = <YOUR_USERNAME_HERE>

# Optional: Fancy CLI prompt indicator for ubuntu
bash-prompt = \[\033[1;36m\]❄ \[\e]0;\u@\h: \w\a\]${debian_chroot:+($debian_chroot)}\[\033[01;32m\]\u@\h\[\033[00m\]:\[\033[01;34m\]\w\[\033[00m\]\$ 
```

Finally, install some surprise tools that will help us later:
```bash
nix profile install github:guibou/nixGL --impure
nix profile add github:wentasah/ros2nix
```

You should now be able to start the development environment (the "devshell") as described in **Usage**.


### 2. Set up Nvidia driver workaround for CUDA support
If CUDA support is desired, check `config.nix` to verify that the corresponding option is set to `true` to include the required dependencies.

The GPU driver needs to be accessible to nix/the devshell for GPU acceleration to actually work.
This is problematic, because the GPU driver is managed by another package manager and therefore not (safely) accessible to nix.

For CUDA-enabled executables to find the diver at runtime, its directory has to be specified in the `LD_LIBRARY_PATH` enviroment variable.
However, that direcory may also contain a lot of other important libraries (like `libc`).
Setting the `LD_LIBRARY_PATH` to it may cause the hosts versions of these libraries to be loaded instead of the versions built by nix.
**This can cause incompatiblilities!**

To avoid this, create a symlink to your `libcuda.so.1` and place it in the `impure_ld_libs`-directory.
This directory will then be automatically added to the `LD_LIBRARY_PATH` of the dev shell when you run `nix develop`.


### 3. Initialize the Submodules
The ROS-Packages this container is ment to host are included as Git submodules tracking the most recent commit on appropriate branches.

After cloning this repository, you have to register the submodules via `git submodule init`.
This will register them with your local git database, you can now view the status of the submodules through `git submodule status`.

At this point, the submodules are tracking the locally available package commit hashes which were manually pushed to the `pt_container`-repo (These may not reflect the most recent state of development!).
To clone the submodules using these "stable" package versions, run git `submodule update`.
If you want to be up-to-date to the newest commits on the tracked branches, your local index needs to be updated: `submodule update --remote` does this for you.


### 4. Set up MicroROS?
`TODO: Ask Jakob if/why this is even neccessary`

After building the container for the first time, you will also have to [set up micro-ROS](https://github.com/micro-ROS/micro_ros_setup?tab=readme-ov-file#building) using the `micro_ros_setup`-package in ws00.

## Usage
To create a development environment according to `flake.nix`, run `nix develop` from the root of this repository.
When you do this for the first time, all the needed dependencies will be evaluated (and pulled from public nix caches).
This can take a while.

When inside your devshell, you may need to wrap GUI programs with `nixGL` to correctly communicate with the window manager of your host system.