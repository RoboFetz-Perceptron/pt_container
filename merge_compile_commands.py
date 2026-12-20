#!/usr/bin/env python3
import sys
import os
import json
from pathlib import Path

from setuptools.namespaces import flatten


def main():

    # merge all configured workspaces if no argument was passed
    all_ws_names = os.getenv("COLCON_WORKSPACES").strip("\"").split(" ")
    if len(sys.argv) > 1:
        ws_names = sys.argv[1:]
    else:
        ws_names = all_ws_names

    project_root = os.getenv("PROJECT_ROOT")

    # prepare workspaces
    ws_cmd_files = []
    all_ws_cmd_files = []
    for ws_name in all_ws_names:
        ws_cmd_file = os.path.join(project_root, ws_name, "compile_commands.json")
        check_file(ws_cmd_file)
        if ws_name in ws_names:
            ws_cmd_files.append(ws_cmd_file)
        all_ws_cmd_files.append(ws_cmd_file)

    # update workspace-specific command list
    for ws_name, ws_cmd_file in zip(ws_names, ws_cmd_files):
        ws_path = os.path.join(project_root, ws_name)
        print(f"\nProcessing {ws_name}...")

        if not os.path.exists(ws_path):
            print(f"    Workspace not found: {ws_path}")
            continue

        ws_cmds = find_compile_commands(ws_path)

        # Filter duplicates
        new_cmds = []
        seen_sources = read_seen_sources(ws_cmd_file)
        for cmd in ws_cmds:
            source_path = cmd.get('file', '')
            if source_path not in seen_sources:
                seen_sources.add(source_path)
                new_cmds.append(cmd)
        merge_cmds_into_file(new_cmds, ws_cmd_file)
        if len(new_cmds) > 0:
            print(f"    Added {len(new_cmds)} new compile commands to {ws_cmd_file}")

    # merge workspace-specific commands into project-wide compilation database
    project_cmd_file = os.path.join(project_root, "compile_commands.json")
    check_file(project_cmd_file, True)
    total = 0
    for ws_name, ws_cmd_file in zip(all_ws_names, all_ws_cmd_files):
        ws_cmds = read_cmds_from_file(ws_cmd_file)
        merge_cmds_into_file(ws_cmds, project_cmd_file)
        if ws_name in ws_names and len(ws_cmds) > 0:
            print(f"    Merged {len(ws_cmds)} workspace compile commands from workspace " +
                  f"\"{ws_name}\" into project compilation database")
        total += len(ws_cmds)
    print(f"Re-loaded {total} compile commands\n")


def check_file(file, clear: bool=False):
    if clear and os.path.exists(file):
        os.remove(file)
    if not os.path.exists(file):
        if not clear:
            print(f"Compile command file \"{file}\" not found, creating it")
        open(file, 'a').close()
    if os.path.getsize(file) == 0:
        with open(file, 'a') as f: # avoid crash when reading json from empty file
            f.write("[]")


# merge json by loading existing file and appending new cmds
def merge_cmds_into_file(cmds, file):
    with open(file, 'r') as f:
        merged = list(flatten([json.load(f), cmds]))
    with open(file, 'w') as f:
        json.dump(merged, f, indent=2)


def read_cmds_from_file(file):
    try:
        with open(file, 'r') as f:
            data = json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        print(f"Error reading {file}: {e}")
    return data


def read_seen_sources(path):
    seen = set()
    with open(path, 'r') as f:
        for cmd in json.load(f):
            seen.add(cmd["file"])
    return seen


def find_compile_commands(workspace_path: Path) -> list:
    build_dir = os.path.join(workspace_path, "build")
    commands = []

    if not os.path.exists(build_dir):
        print(f"    Build directory not found: {build_dir}")
        return commands

    # Colcon (with -DCMAKE_EXPORT_COMPILE_COMMANDS=ON) creates the compile_commands.json in the build root
    cmd_file = os.path.join(build_dir, "compile_commands.json")
    if os.path.exists(cmd_file):
        print(f"    Found compile commands: {cmd_file}")
        try:
            with open(cmd_file, 'r') as f:
                data = json.load(f)
                commands.extend(data)
                return commands
        except (json.JSONDecodeError, IOError) as e:
            print(f"    Error reading {cmd_file}: {e}")

    # If not, we look within each package
    for cc_file in Path(build_dir).glob("*/compile_commands.json"):
        print(f"  Found: {cc_file}")
        try:
            with open(cc_file, 'r') as f:
                data = json.load(f)
                commands.extend(data)
        except (json.JSONDecodeError, IOError) as e:
            print(f"    Error reading {cc_file}: {e}")
    return commands

if __name__ == "__main__":
    main()
