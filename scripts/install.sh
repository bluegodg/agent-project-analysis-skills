#!/usr/bin/env sh
set -eu

force=0
if [ "${1:-}" = "--force" ]; then
  force=1
elif [ "$#" -gt 0 ]; then
  echo "Usage: $0 [--force]" >&2
  exit 2
fi

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo_root=$(CDPATH= cd -- "$script_dir/.." && pwd)
source_root="$repo_root/skills"
checker="$repo_root/scripts/check_repository.py"
python_cmd=${PYTHON:-python3}
codex_root=${CODEX_HOME:-"$HOME/.codex"}
destination_root="$codex_root/skills"
timestamp=$(date -u +%Y%m%dT%H%M%SZ)

mkdir -p "$destination_root"

if ! command -v "$python_cmd" >/dev/null 2>&1; then
  echo "Python 3 is required to validate the declared Skill package manifest." >&2
  exit 1
fi
"$python_cmd" "$checker"

for skill_name in analyze-agent-project compare-agent-projects; do
  source_dir="$source_root/$skill_name"
  target_dir="$destination_root/$skill_name"

  if [ ! -f "$source_dir/SKILL.md" ]; then
    echo "Skill package is incomplete: $source_dir" >&2
    exit 1
  fi

  if [ -e "$target_dir" ]; then
    if [ "$force" -ne 1 ]; then
      echo "Target already exists: $target_dir. Re-run with --force to create a timestamped backup." >&2
      exit 1
    fi
    backup_dir="$target_dir.backup-$timestamp"
    if [ -e "$backup_dir" ]; then
      echo "Backup target already exists: $backup_dir" >&2
      exit 1
    fi
    mv -- "$target_dir" "$backup_dir"
    echo "Backed up $target_dir -> $backup_dir"
  fi

  mkdir -p "$target_dir"
  "$python_cmd" "$checker" --list-skill-files "$skill_name" | while IFS= read -r relative; do
    source_file="$source_dir/$relative"
    if [ ! -f "$source_file" ]; then
      echo "Declared Skill file is missing: $source_file" >&2
      exit 1
    fi
    destination_file="$target_dir/$relative"
    mkdir -p "$(dirname -- "$destination_file")"
    cp -- "$source_file" "$destination_file"
  done
  echo "Installed $skill_name -> $target_dir"
done
