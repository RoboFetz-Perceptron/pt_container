{
  # References: https://danieldk.eu/software/nix/nix-cuda-on-non-nixos-systems
  #             https://flox.dev/docs/concepts/cuda-catalog-and-cache
  #             https://github.com/lopsided98/nix-ros-overlay
  #             https://stackoverflow.com/questions/40667313/how-to-get-opencv-to-work-in-nix

  inputs = {
    nix-ros-overlay.url = "github:lopsided98/nix-ros-overlay/master";
    nixpkgs.follows = "nix-ros-overlay/nixpkgs";  # IMPORTANT!!!
  };
  outputs = { self, nix-ros-overlay, nixpkgs }:
    nix-ros-overlay.inputs.flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs {
          inherit system;
          overlays = [ nix-ros-overlay.overlays.default ];
          config = { allowUnfree = true;
                     cudaSupport = true;
                   };
        };
      in {
        devShells.default = pkgs.mkShell {
          name = "Robofetz Devshell";
          packages = [

            # system packages
            pkgs.gnumake
            pkgs.tmux
            pkgs.tmuxinator
            pkgs.yaml-cpp
            pkgs.boost
            pkgs.bluez

            # python packages
            (pkgs.python314.withPackages (p:
              with p; [
              torch
              torchvision
              #opencv4Full # very large (~4GiB), but includes GUI functions, HOWEVER: libtiff fails to load on import of cv2
              (opencv4.override { enableTIFF = false; # disable TIFF support
                                  enableGtk3 = true;  # enable GUI functions
                                  runAccuracyTests = false;}) # speeds up build significantly
            ]))

            # ros packages
            (pkgs.colcon.withExtensions [ pkgs.python3Packages.colcon-alias ])
            (with pkgs.rosPackages.lyrical; buildEnv {
              underlay = true;
              paths = [
                ros-core
                rviz2
                #rqt
                behaviortree-cpp
              ];
            })
          ];
          shellHook = ''
            # add path to *directory of* nvidia GPU driver on host system (needed for non-nixOS systems)
            LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu/:$LD_LIBRARY_PATH

            source .envrc
          '';
        };
      });
  nixConfig = {
    extra-substituters = [ "https://ros.cachix.org"
                           "https://attic.iid.ciirc.cvut.cz/ros"
                           "https://cache.flox.dev" ];
    extra-trusted-public-keys = [ "ros.cachix.org-1:dSyZxI8geDCJrwgvCOHDoAfOm5sV1wCPjBkKL+38Rvo=" 
                                  "ros:JR95vUYsShSqfA1VTYoFt1Nz6uXasm5QrcOsGry9f6Q="
                                  "flox-cache-public-1:7F4OyH7ZCnFhcze3fJdfyXYLQw/aV7GEed86nQ7IsOs" ];
  };
}