import os
import subprocess
import sys


def setup_hooks():
    current_script_dir = os.path.dirname(os.path.abspath(__file__))

    # Define the source of hook files (the 'hooks' folder inside 'dev/')
    hooks_source_dir = os.path.join(current_script_dir, "hooks")

    # Ask git for the hooks folder: it works both for the submodule and for a
    # standalone clone of DocScript
    result = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks"],
        cwd=current_script_dir,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        print(f"Error: git repository not found:\n   {result.stderr.strip()}")
        sys.exit(1)
    git_hooks_dest = os.path.abspath(
        os.path.join(current_script_dir, result.stdout.strip())
    )

    print("--- Git Hooks configuration for DocScript submodule ---")
    print(f"Hooks source: {hooks_source_dir}")
    print(f"Git destination: {git_hooks_dest}\n")

    # Verify that the source 'hooks/' folder exists
    if not os.path.exists(hooks_source_dir):
        print(f"Error: Hooks source folder not found at:\n   {hooks_source_dir}")
        sys.exit(1)

    os.makedirs(git_hooks_dest, exist_ok=True)

    # Find all files in the source hooks/ folder
    hooks_to_install = [
        f
        for f in os.listdir(hooks_source_dir)
        if os.path.isfile(os.path.join(hooks_source_dir, f))
    ]

    if not hooks_to_install:
        print("No hook files found to install in the source folder.")
        sys.exit(0)

    # Copy files and set permissions
    for hook_name in hooks_to_install:
        source_path = os.path.join(hooks_source_dir, hook_name)
        dest_path = os.path.join(git_hooks_dest, hook_name)

        try:
            # Copy the file, overwriting previous versions. Always with LF line
            # endings: bash can't run a hook checked out with CRLF on Windows
            with open(source_path, "rb") as source:
                content = source.read().replace(b"\r\n", b"\n")
            with open(dest_path, "wb") as dest:
                dest.write(content)
            print(f"Copied: {hook_name}")

            # On Unix systems (Linux/macOS), Git requires hooks to be executable
            if os.name != "nt":
                current_permissions = os.stat(dest_path).st_mode
                os.chmod(dest_path, current_permissions | 0o111)
                print(f"   -> Execution permissions set for {hook_name}")

        except Exception as e:
            print(f"Error copying {hook_name}: {e}")

    print("\nSetup complete! Submodule hooks are ready.")


if __name__ == "__main__":
    setup_hooks()
