import os
import re
import shutil
import sys
import ast
from dataclasses import dataclass
from pathlib import Path

from src.modes import CMode
from src.pandoc.runner import (
    SUPPORTED_OUTPUT_EXTENSIONS,
    execute_pandoc,
)
from src.utils import (
    convert_link_to_absolute,
    copy_dir_recursive,
    normalize_unc_path,
    remove_dir,
    safe_path,
    should_skip_dir,
    should_skip_file,
    write_file,
)

###############
# Description #
###############
"""
The contents of this file are all the functions
that interact with the filesystem.
"""

###########
# Defines #
###########
_PRJ_CONFIG_FILE = Path(__file__).resolve()  # /config.py
_PRJ_SRC_DIR = _PRJ_CONFIG_FILE.parent  # /src
_PRJ_ROOT_DIR = _PRJ_SRC_DIR.parent  # /DocScript
_PRJ_PARENT_DIR = _PRJ_ROOT_DIR.parent  # /MyPersonalDocs
_HOME_DIR = Path.home()
_APPL_NAME = "DocScript"

_VAULT_DIR = Path(os.path.join(_PRJ_ROOT_DIR, "..", "vault")).resolve()
_BANK_DIR = Path(os.path.join(_PRJ_ROOT_DIR, "..", "bank")).resolve()

_INITIALIZE_DIR = "initialization"
_INIT_V_DIR = "init-vault"
_INIT_B_DIR = "init-bank"
_SETUP_V_DIR = "setup-vault"
_CONFIG_DIR = "config"
_USR_CONF_DIR = "config-files"
_BUILD_DIR = "build"
_TEMPORARY_DIR = "rusco"
_ASSETS_DIR = "assets"
_DFLT_CONFIG_DIR = Path(os.path.join(_PRJ_ROOT_DIR, _CONFIG_DIR)).resolve()
_APPL_DIR = Path(os.path.join(_HOME_DIR, "Documents", _APPL_NAME)).resolve()

COLLAB_FILE_NAME = "collaborator.md"
COMB_FILE_NAME = "combined_notes.md"
NEW_NOTE_NAME = "default-note.md"  # Name of new note file
YAML_NAME = "default-yaml.yaml"  # Name of YAML file
TEMPLATE_NAME = "default-template.tex"  # Name of TEMPLATE file
LUA_FILTER_NAME = "default-graphic.lua"  # Name of LUA FILTER file
# Name of LUA FILTER specific for epub format
EPUB_LUAF_NAME = "default-epub-filter.lua"
PANDOC_OPT_NAME = "default-pandoc-opt.yaml"  # Name of PANDOC option file
EPUB_TEMPL_NAME = "default-epub-template.css"  # Name of epub template file
EPUB_COVER_NAME = "default-epub-cover.png"  # Name of epub cover file
CONFIG_FILE_NAME = ".conf"
MAIN_FILE_NAME = "main.md"
CUSTOM_FILE_NAME = "custom.md"

YAML_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, YAML_NAME)).resolve()
TEMPLATE_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, TEMPLATE_NAME)).resolve()
LUA_FILTER_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, LUA_FILTER_NAME)).resolve()
NEW_NOTE_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, NEW_NOTE_NAME)).resolve()
PANDOC_OPT_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, PANDOC_OPT_NAME)).resolve()
EPUB_TEMPL_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, EPUB_TEMPL_NAME)).resolve()
EPUB_COVER_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, EPUB_COVER_NAME)).resolve()
EPUB_LUAF_PATH = Path(os.path.join(_DFLT_CONFIG_DIR, EPUB_LUAF_NAME)).resolve()

# Vault path
CONFIG_DIR_VAULT_PATH = Path(
    os.path.join(_VAULT_DIR, _CONFIG_DIR, CONFIG_FILE_NAME)
).resolve()
CONFIG_USR_V_FILES_DIR = Path(
    os.path.join(_VAULT_DIR, _CONFIG_DIR, _USR_CONF_DIR)
).resolve()
INIT_V_PATH = Path(os.path.join(_PRJ_ROOT_DIR, _INITIALIZE_DIR, _INIT_V_DIR)).resolve()
SETUP_V_PATH = Path(
    os.path.join(_PRJ_ROOT_DIR, _INITIALIZE_DIR, _SETUP_V_DIR)
).resolve()
BUILD_V_PATH = Path(os.path.join(_VAULT_DIR, _BUILD_DIR)).resolve()

# Bank path
CONFIG_DIR_BANK_PATH = Path(
    os.path.join(_BANK_DIR, _CONFIG_DIR, CONFIG_FILE_NAME)
).resolve()
CONFIG_USR_B_FILES_DIR = Path(
    os.path.join(_BANK_DIR, _CONFIG_DIR, _USR_CONF_DIR)
).resolve()
INIT_B_PATH = Path(os.path.join(_PRJ_ROOT_DIR, _INITIALIZE_DIR, _INIT_B_DIR)).resolve()
BUILD_B_PATH = Path(os.path.join(_BANK_DIR, _BUILD_DIR)).resolve()

EXCLUDED_DIRS = [
    _ASSETS_DIR,
    _BUILD_DIR,
    _CONFIG_DIR,  # ,
    # _TEMPORARY_DIR
]

EXCLUDED_FILES = [COMB_FILE_NAME, NEW_NOTE_NAME, MAIN_FILE_NAME, CUSTOM_FILE_NAME]

ACCEPTED_ASSETS_EXT_DEFAULT = [
    ".png",
    ".jpg",
    ".jpeg",
    ".eps",
    ".pdf",
    ".tar",
    ".zip",
    ".7z",
]


# Manage all the non-default path if specified
@dataclass
class CustomPaths:
    custom_teml_path: str | None = None
    # Lua filters are lists: pandoc applies them in order (--lua-filter repeated)
    custom_luaf_paths: list[str] | None = None
    custom_yaml_path: str | None = None
    custom_new_note_path: str | None = None
    custom_pandoc_opt_path: str | None = None
    custom_epub_temp_path: str | None = None
    custom_epub_cover_path: str | None = None
    custom_epub_luaf_paths: list[str] | None = None

    def __post_init__(self) -> None:
        """
        Set Defaults if not initialized
        """
        if self.custom_teml_path is None:
            self.custom_teml_path = str(TEMPLATE_PATH)
        if self.custom_luaf_paths is None:
            self.custom_luaf_paths = [str(LUA_FILTER_PATH)]
        if self.custom_yaml_path is None:
            self.custom_yaml_path = str(YAML_PATH)
        if self.custom_new_note_path is None:
            self.custom_new_note_path = str(NEW_NOTE_PATH)
        if self.custom_pandoc_opt_path is None:
            self.custom_pandoc_opt_path = str(PANDOC_OPT_PATH)
        if self.custom_epub_temp_path is None:
            self.custom_epub_temp_path = str(EPUB_TEMPL_PATH)
        if self.custom_epub_cover_path is None:
            self.custom_epub_cover_path = str(EPUB_COVER_PATH)
        if self.custom_epub_luaf_paths is None:
            self.custom_epub_luaf_paths = [str(EPUB_LUAF_PATH)]


# Manage the list of ext of file in assets
@dataclass
class AssetsExtList:
    assets_accepted_ext: list[str] | None = None

    def __post_init__(self) -> None:
        """
        Set Defaults if not initialized
        """
        if self.assets_accepted_ext is None:
            self.assets_accepted_ext = ACCEPTED_ASSETS_EXT_DEFAULT


# Manage some variable usefull in conversion
@dataclass
class BuildOptions:
    title: str | None = None
    yaml: str | None = None
    template: str | None = None
    lua: list[str] | None = None
    epub_lua: list[str] | None = None
    pandoc: str | None = None
    epub_templ: str | None = None
    epub_cover: str | None = None


def is_bank() -> bool:
    """
    Check if the directory is initialized like a data bank
    """

    collab_file = safe_path(_BANK_DIR, COLLAB_FILE_NAME)
    return _BANK_DIR.exists() and collab_file.exists()


def is_vault() -> bool:
    """
    Check if the directory is initialized like a vault
    """
    if os.path.exists(_VAULT_DIR):
        # Read the content of the vault directory
        vault_contents = os.listdir(_VAULT_DIR)

        # Check of an alredy initialized repository
        # don't delete what already exists
        vault_contents = [item for item in vault_contents if item != "build"]

        return bool(vault_contents)
    return False


def check_config_file(cfgCstmPath: CustomPaths, sstCstmXt=AssetsExtList) -> None:
    """
    Reads a configuration file and updates custom paths.
    It will use these paths to convert notes.
    If it finds lines in the format .flag="path/to/file".
    It will bypass any lines that don't start with `.`

    Note:   CustomPaths has default values ​​in the constructor.
            This function only overrides paths specified in the .conf file.
            Unspecified paths retain their default values.

            `.lua` and `.epub_lua` can be repeated: every line adds a filter
            and pandoc applies them in the same order they are written.
            The first line replaces the default filter.
            `.epub_templ` is accepted as an alias of `.epub_temp`
            (it is the key written by --init / --init-bank).
    """

    # check to see if you are in a database or personal vault
    config_path_to_use = CONFIG_DIR_BANK_PATH if is_bank() else CONFIG_DIR_VAULT_PATH

    if not os.path.exists(config_path_to_use):
        return

    pattern_path = re.compile(r'^\.(\w+)\s*=\s*"([^"]+)"$')
    pattern_assets = re.compile(r"^\.(\w+)\s*=\s*(\[.*?\])$")

    # Filters found in the .conf, in order (None = keep the default)
    conf_luaf: list[str] | None = None
    conf_epub_luaf: list[str] | None = None

    with open(config_path_to_use, encoding="utf-8") as conf_file:
        for line in conf_file:
            line = line.strip()

            if not line.startswith("."):
                continue

            match = pattern_path.match(line)
            if match:
                key, value = match.groups()
                # I need an absolute path: I use safe_path() with two arguments
                # this way it resolves and becomes an absolute path.
                if is_bank():
                    path = safe_path(_BANK_DIR, _CONFIG_DIR, value)
                else:
                    path = safe_path(_VAULT_DIR, _CONFIG_DIR, value)

                if key == "template":
                    cfgCstmPath.custom_teml_path = add_new_teml(path)
                elif key == "lua":
                    if conf_luaf is None:
                        conf_luaf = []
                    conf_luaf.append(add_new_luaf(path))
                elif key == "yaml":
                    cfgCstmPath.custom_yaml_path = add_new_yaml(path)
                elif key == "start":
                    cfgCstmPath.custom_new_note_path = add_new_start(path)
                elif key == "pandoc":
                    cfgCstmPath.custom_pandoc_opt_path = add_new_yaml(path)
                elif key in ("epub_temp", "epub_templ"):
                    cfgCstmPath.custom_epub_temp_path = add_new_css(path)
                elif key == "epub_cover":
                    cfgCstmPath.custom_epub_cover_path = add_new_image(path)
                elif key == "epub_lua":
                    if conf_epub_luaf is None:
                        conf_epub_luaf = []
                    conf_epub_luaf.append(add_new_luaf(path))
                continue

            match = pattern_assets.match(line)
            if match:
                key, value = match.groups()

                if key == "assets_ext":
                    try:
                        # ast.literal_eval moves '[".png", ".jpg"]' in [".png", ".jpg"]
                        parsed_list = ast.literal_eval(value)
                        if isinstance(parsed_list, list):
                            sstCstmXt.assets_accepted_ext = parsed_list
                    except (ValueError, SyntaxError):
                        # ignore some errors
                        pass
                continue

    if conf_luaf is not None:
        cfgCstmPath.custom_luaf_paths = conf_luaf
    if conf_epub_luaf is not None:
        cfgCstmPath.custom_epub_luaf_paths = conf_epub_luaf


def apply_build_overrides(
    cfgCstmPath: CustomPaths,
    buildOpts: BuildOptions,
) -> None:
    """
    Override configuration paths using CLI build options.

    CLI options always have higher priority than config file values.
    """

    if buildOpts.template:
        cfgCstmPath.custom_teml_path = add_new_teml(buildOpts.template)

    # -l / -el can be repeated: the CLI list replaces the .conf list
    if buildOpts.lua:
        cfgCstmPath.custom_luaf_paths = [add_new_luaf(f) for f in buildOpts.lua]

    if buildOpts.yaml:
        cfgCstmPath.custom_yaml_path = add_new_yaml(buildOpts.yaml)

    if buildOpts.pandoc:
        cfgCstmPath.custom_pandoc_opt_path = add_new_yaml(buildOpts.pandoc)

    if buildOpts.epub_templ:
        cfgCstmPath.custom_epub_temp_path = add_new_css(buildOpts.epub_templ)

    if buildOpts.epub_cover:
        cfgCstmPath.custom_epub_cover_path = add_new_image(buildOpts.epub_cover)

    if buildOpts.epub_lua:
        cfgCstmPath.custom_epub_luaf_paths = [
            add_new_luaf(f) for f in buildOpts.epub_lua
        ]

    # Epub cover priority: -ec > .conf > `cover` in the yaml > default image
    if cfgCstmPath.custom_epub_cover_path == str(EPUB_COVER_PATH):
        yaml_cover = read_yaml_cover(str(cfgCstmPath.custom_yaml_path))
        if yaml_cover:
            cfgCstmPath.custom_epub_cover_path = yaml_cover


def read_yaml_cover(yamlFile: str) -> str | None:
    """
    Return the absolute path of the image set as `cover` in the yaml,
    None if the key is missing, empty or commented out.
    The path is relative to the vault (or bank) folder.
    """

    if not os.path.exists(yamlFile):
        return None

    with open(yamlFile, encoding="utf-8") as f:
        match = re.search(
            r"""^cover:[ \t]*(?:'([^'\n]*)'|"([^"\n]*)"|([^\s#][^#\n]*))""",
            f.read(),
            re.MULTILINE,
        )

    value = next((g.strip() for g in match.groups() if g), "") if match else ""
    if not value:
        return None

    cover = safe_path(_BANK_DIR if is_bank() else _VAULT_DIR, value)
    if not cover.exists():
        print(f"Warning: cover '{cover}' not found, the default one will be used.")
        return None

    return add_new_image(cover)


def add_new_yaml(yamlFile: str | Path) -> str:
    """
    Update yaml file if the format is correct
    """

    yaml_file = str(yamlFile)
    ext = os.path.splitext(yaml_file)[1].lower()
    if ext not in [".yaml"]:
        print(f"Error: Input file '{yaml_file}' must be .yaml.")
        sys.exit(1)

    if not os.path.exists(yaml_file):
        print(f"Error: Infut file '{yaml_file}' not found.")
        sys.exit(1)

    return yaml_file


def add_new_css(cssFile: str | Path) -> str:
    """
    Update css file if the format is correct
    """

    css_file = str(cssFile)
    ext = os.path.splitext(css_file)[1].lower()
    if ext not in [".css"]:
        print(f"Error: Input file '{css_file}' must be .css.")
        sys.exit(1)

    if not os.path.exists(css_file):
        print(f"Error: Infut file '{css_file}' not found.")
        sys.exit(1)

    return css_file


def add_new_image(imageFile: str | Path) -> str:
    """
    Update images file if the format is correct
    """

    image_file = str(imageFile)
    ext = os.path.splitext(image_file)[1].lower()
    if ext not in [".jpeg", ".jpg", ".png", ".svg"]:
        print(f"Error: Input file '{image_file}' must be .jpg, .png ....")
        sys.exit(1)

    if not os.path.exists(image_file):
        print(f"Error: Infut file '{image_file}' not found.")
        sys.exit(1)

    return image_file


def add_new_teml(templateFile: str | Path) -> str:
    """
    Update template file if the format is correct
    """
    template_file = str(templateFile)
    ext = os.path.splitext(template_file)[1].lower()
    if ext not in [".tex"]:
        print(f"Error: Input file '{template_file}' must be .tex.")
        sys.exit(1)

    if not os.path.exists(template_file):
        print(f"Error: Input file '{template_file}' not found.")
        sys.exit(1)

    return template_file


def add_new_luaf(luaFile: str | Path) -> str:
    """
    Update lua filter file if the format is correct
    """
    lua_file = str(luaFile)
    ext = os.path.splitext(lua_file)[1].lower()
    if ext not in [".lua"]:
        print(f"Error: Input file '{lua_file}' must be .lua.")
        sys.exit(1)

    if not os.path.exists(lua_file):
        print(f"Error: Input file '{lua_file}' not found.")
        sys.exit(1)

    # Absolute path: pandoc runs from the build dir, a relative -l would break
    return str(Path(lua_file).resolve())


def add_new_start(startFile: str | Path) -> str:
    """
    Update starting file if the format is correct
    """
    start_file = str(startFile)
    ext = os.path.splitext(start_file)[1].lower()
    if ext not in [".md"]:
        print(f"Error: Input file '{start_file}' must be .md.")
        sys.exit(1)

    if not os.path.exists(start_file):
        print(f"Error: Input file '{start_file}' not found.")
        sys.exit(1)

    return start_file


def chose_right_position(isBank: bool, file: str) -> Path:
    """
    Returns the path to the file, choosing the vault or bank directory
    """
    if not isBank:
        return safe_path(BUILD_V_PATH, file)
    return safe_path(BUILD_B_PATH, file)


def check_integrity() -> None:
    """
    Verify the integrity of the setup folder so you can initialize
    and use the architecture.
    """
    if not os.path.exists(INIT_V_PATH):
        print(f"Error: Template directory: '{INIT_V_PATH}' does not exists.")
        sys.exit(1)

    if not os.path.exists(_DFLT_CONFIG_DIR):
        print(f"Error: config directory: '{_DFLT_CONFIG_DIR}' does not exists.")
        sys.exit(1)

    if not os.path.exists(SETUP_V_PATH):
        print(f"Error: setup directory: '{SETUP_V_PATH}' does not exists.")
        sys.exit(1)


def create_vault_structure(BankFlag: bool = False) -> None:
    """
    Initialize the architecture starting from the initialization dir
    """
    if not BankFlag:
        # ===============================
        #           VAULT ELAB
        # ===============================
        copy_dir_recursive(INIT_V_PATH, _VAULT_DIR)
        # Write the main.md file with the first default references
        contenuto_main = """\
            # Argument 1

            - [ArgumentName1](main-arg1/main.main-arg1.first-note.md)
        """
        write_file(Path(os.path.join(_VAULT_DIR, "main.md")).resolve(), contenuto_main)

        # Write the custom.md file with the first default references
        contenuto_custom = """\
            <!--
                Copy here some of your file from the main.
                Pay attention to the order of notes!
            -->
            # Custom file for conversion order
        """
        write_file(
            Path(os.path.join(_VAULT_DIR, "custom.md")).resolve(), contenuto_custom
        )

        print("- Vault Dir : ok\n")

        # Create user directory for configuration files
        print("Copying the pandoc configuration files...")
        copy_dir_recursive(_DFLT_CONFIG_DIR, CONFIG_USR_V_FILES_DIR)

        # Write the .conf file with the default path
        # Use relative paths to ./config-files in the vault/config folder
        rel_yaml_path = Path(os.path.join("./", _USR_CONF_DIR, YAML_NAME))
        rel_template_path = Path(os.path.join("./", _USR_CONF_DIR, TEMPLATE_NAME))
        rel_lua_path = Path(os.path.join("./", _USR_CONF_DIR, LUA_FILTER_NAME))
        rel_start_path = Path(os.path.join("./", _USR_CONF_DIR, NEW_NOTE_NAME))
        rel_pandoc_path = Path(os.path.join("./", _USR_CONF_DIR, PANDOC_OPT_NAME))
        rel_epub_temp_path = Path(os.path.join("./", _USR_CONF_DIR, EPUB_TEMPL_NAME))
        rel_epub_cover_path = Path(os.path.join("./", _USR_CONF_DIR, EPUB_COVER_NAME))
        rel_epub_lua_path = Path(os.path.join("./", _USR_CONF_DIR, EPUB_LUAF_NAME))

        contenuto_conf = f"""\
            # default configuration - start path from config/
            .pandoc="{rel_pandoc_path}"
            .yaml="{rel_yaml_path}"
            .template="{rel_template_path}"
            .lua="{rel_lua_path}"
            .epub_templ="{rel_epub_temp_path}"
            .epub_cover="{rel_epub_cover_path}"
            .epub_lua="{rel_epub_lua_path}"
            .start="{rel_start_path}"
        """
        write_file(CONFIG_DIR_VAULT_PATH, contenuto_conf)

        print("- .config Dir : ok")

        # Copy some usefull files out of vault/ dir
        copy_dir_recursive(SETUP_V_PATH, _PRJ_PARENT_DIR)
        print("- VSCode Configuration files : ok\n")

    else:
        # ===============================
        #           BANK ELAB
        # ===============================
        copy_dir_recursive(INIT_B_PATH, _BANK_DIR)

        # Write the custom.md file with the first default references
        contenuto_custom = """\
            <!--
                Copy here some of your file from the main.
                Pay attention to the order of notes!
            -->
            # Custom file for conversion order
        """
        write_file(
            Path(os.path.join(_BANK_DIR, "custom.md")).resolve(), contenuto_custom
        )

        print("- Data Bank Structure : ok")

        # Create user directory for configuration files
        print("Copying the pandoc configuration files...")
        copy_dir_recursive(_DFLT_CONFIG_DIR, CONFIG_USR_B_FILES_DIR)

        # I write the references relating to the config-files folder inside the vault
        rel_yaml_path = Path(os.path.join("./", _USR_CONF_DIR, YAML_NAME))
        rel_template_path = Path(os.path.join("./", _USR_CONF_DIR, TEMPLATE_NAME))
        rel_lua_path = Path(os.path.join("./", _USR_CONF_DIR, LUA_FILTER_NAME))
        rel_pandoc_path = Path(os.path.join("./", _USR_CONF_DIR, PANDOC_OPT_NAME))
        rel_epub_temp_path = Path(os.path.join("./", _USR_CONF_DIR, EPUB_TEMPL_NAME))
        rel_epub_cover_path = Path(os.path.join("./", _USR_CONF_DIR, EPUB_COVER_NAME))
        rel_epub_lua_path = Path(os.path.join("./", _USR_CONF_DIR, EPUB_LUAF_NAME))

        contenuto_conf = f"""\
            # default configuration - start path from config/
            .pandoc="{rel_pandoc_path}"
            .yaml="{rel_yaml_path}"
            .template="{rel_template_path}"
            .lua="{rel_lua_path}"
            .epub_templ="{rel_epub_temp_path}"
            .epub_cover="{rel_epub_cover_path}"
            .epub_lua="{rel_epub_lua_path}"
        """
        write_file(CONFIG_DIR_BANK_PATH, contenuto_conf)

        print("- .config Dir : ok\n")

        print(
            "Tips: To get started, fill out the `collaborator` file "
            "with links to your collaborators' main.md files.\n"
            "Tips: Then run a -u (--update) "
            "and update the main.md file to see everyone's notes.\n"
        )


def create_new_note(ConfigPath: CustomPaths, noteName: str | Path) -> None:
    """
    Create a new documentation note, with a minimal content already indented
    """

    note_name = str(noteName)

    # Set the custom path, use the default instead
    starting_note = ConfigPath.custom_new_note_path

    if not os.path.exists(safe_path(str(starting_note))):
        print(f"Error: Template file '{starting_note}' does not exist.")
        sys.exit(1)

    new_note_path = safe_path(_VAULT_DIR, note_name)

    # Check name like macro-arg/note-name.md
    macro_argomento_dir = safe_path(_VAULT_DIR, note_name.split("/")[0])
    if not os.path.exists(macro_argomento_dir) or not os.path.isdir(
        macro_argomento_dir
    ):
        print(
            f"Error: The macro-arg '{note_name.split('/')[0]}' does not exist. "
            "Create it before adding a note"
        )
        sys.exit(1)

    # Check consistency name
    note_path = Path(note_name)
    macro_name = note_path.parts[0] if len(note_path.parts) > 1 else None
    note_base_name = note_path.name

    if macro_name is None or not re.fullmatch(
        rf"main\.{re.escape(macro_name)}(?:\..+)?\.md",
        note_base_name,
    ):
        print(
            f"Error: The note name '{note_name}' is invalid. "
            "Must follow 'folder/main.folder.<something>.md'."
        )
        sys.exit(1)

    if os.path.exists(new_note_path):
        print(
            f"Error: The note '{note_name}' already exists and cannot be overwritten."
        )
        sys.exit(1)

    # Copy template and rename
    try:
        with open(safe_path(str(starting_note)), encoding="utf-8") as template_file:
            content = template_file.read()

        with open(new_note_path, "w", encoding="utf-8") as new_note_file:
            new_note_file.write(content)

        print(f"Note created successfully: {new_note_path}")
    except Exception as e:
        print(f"Error creating note: {e}")
        sys.exit(1)


def create_build_dir() -> None:
    """
    Create a build dir in the correct location
    """
    if not is_bank():
        if not os.path.exists(BUILD_V_PATH):
            os.makedirs(BUILD_V_PATH)
    else:
        if not os.path.exists(BUILD_B_PATH):
            os.makedirs(BUILD_B_PATH)


def get_all_files_from_root() -> list[str]:
    """
    Read all the files .md in the vault
    """
    matched_files = []

    for root, dirs, files in os.walk(_VAULT_DIR):
        dirs[:] = [d for d in dirs if not should_skip_dir(d, EXCLUDED_DIRS)]

        for file in files:
            if not file.endswith(".md"):
                continue
            if should_skip_file(file, EXCLUDED_FILES):
                continue

            full_path = os.path.join(root, file)
            matched_files.append(str(full_path))

    return matched_files


def _is_sub_main(filePath: str) -> bool:
    """
    Check if a file is a sub-main.md file.
    Pattern: folder/main.folder.*.md
    """
    filename = filePath.split("/")[-1]

    pattern = r"^main\.[^.]+\.[^.]+(?:\.[^.]+)*\.main\.md$"

    return re.match(pattern, filename) is not None


def _extract_markdown_links(line: str) -> list[str]:
    """
    Extract markdown links from a line.

    Example:
        [Title](path/file.md)
    """

    matches = re.findall(r"\[[^\]]*\]\(([^)]+\.md)\)", line)

    return matches


def _read_main_files_recursive(
    mainMdPath: Path, vaultBase: Path, visited: set[str] | None = None
) -> list[str]:
    """
    Recursively expands sub-main markdown files inline.

    Supports:
        - legacy flat structure
        - recursive sub-main structure

    Prevents:
        - directory opening
        - invalid recursion
        - infinite loops
    """

    if visited is None:
        visited = set()

    # Prevent infinite recursion
    abs_path = str(safe_path(mainMdPath))

    if abs_path in visited:
        return []

    visited.add(abs_path)

    # Must exist
    if not mainMdPath.exists():
        return []

    # MUST be a file
    if not mainMdPath.is_file():
        return []

    # MUST be markdown
    if mainMdPath.suffix != ".md":
        return []

    # Read markdown safely
    with open(mainMdPath, encoding="utf-8") as main_md_file:
        main_md_content = main_md_file.readlines()

    matching_files: list[str] = []

    main_dir = mainMdPath.parent

    for line in main_md_content:

        markdown_links = _extract_markdown_links(line)

        for file_path in markdown_links:

            # Resolve relative path
            resolved_path = safe_path(
                normalize_unc_path(str(safe_path(main_dir, str(file_path)).resolve()))
            )

            # Skip invalid paths
            if not resolved_path.exists():
                continue

            # Prevent opening directories
            if not resolved_path.is_file():
                continue

            # Skip non-markdown
            if resolved_path.suffix != ".md":
                continue

            # Expand recursively if sub-main
            if _is_sub_main(resolved_path.name):

                sub_files = _read_main_files_recursive(
                    resolved_path, vaultBase, visited
                )

                matching_files.extend(sub_files)

            else:
                matching_files.append(str(resolved_path))

    return matching_files


def get_all_files_from_main(mode: CMode) -> list[str]:
    """
    Read the main.md file (or custom.md)
    and return a list of all .md files specified.
    Recursively expands sub-main.md files while maintaining order.
    """

    modality = mode.name
    custom = False
    if modality == CMode.CUSTOM.name:
        main_md_path = _VAULT_DIR / CUSTOM_FILE_NAME
        custom = True
    else:
        main_md_path = _VAULT_DIR / MAIN_FILE_NAME

    # Check if exists
    if not os.path.exists(main_md_path):
        if custom:
            print(
                "Error: The custom.md file was not found "
                f"in {os.path.dirname(main_md_path)}."
            )
        else:
            print(
                "Error: The main.md file was not found "
                f"in {os.path.dirname(main_md_path)} ."
            )
        sys.exit(1)

    # Read files recursively, expanding sub-mains
    matching_files = _read_main_files_recursive(main_md_path, _VAULT_DIR)

    return matching_files


def get_all_files_from_bank(mode: CMode) -> tuple[list[str], dict[str, str]]:
    """
    Reads collaborator.md to build a map  name → collaborator main.md path.
    Then reads the bank main.md (or custom.md) to know which notes to include
    and in which order.
    Returns a list of absolute paths resolved inside each collaborator's vault
    and a dictionary of active collaborators.
    """

    collab_file = safe_path(_BANK_DIR, COLLAB_FILE_NAME)
    if not collab_file.exists():
        print(f"Error: '{collab_file}' not found.")
        sys.exit(1)

    # 1. collaborator.md  →  { name: absolute path of their main.md }
    all_collaborators: dict[str, str] = {}
    current_name: str | None = None

    with open(collab_file, encoding="utf-8") as cf:
        for line in cf:
            line = line.strip()
            if line.startswith("##"):
                current_name = line[2:].strip()
            match = re.search(r"\[.*?\]\((.*?\.md)\)", line)
            if match and current_name:
                raw = match.group(1)
                abs_main = safe_path(_BANK_DIR, raw)
                if not abs_main.exists():
                    print(
                        f"Error: main.md of '{current_name}' "
                        f"not found in '{abs_main}'."
                    )
                    sys.exit(1)
                all_collaborators[current_name] = str(abs_main)

    # 2. bank main.md / custom.md  →  sections and note links
    if mode == CMode.CUSTOM:
        index_file = safe_path(_BANK_DIR, CUSTOM_FILE_NAME)
    else:
        index_file = safe_path(_BANK_DIR, MAIN_FILE_NAME)

    if not index_file.exists():
        print(f"Error: '{index_file}' not found.")
        sys.exit(1)

    # Collect only the collaborators actually listed in the index file
    active_collaborators: list[str] = []
    with open(index_file, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("##") or line.startswith("#"):
                name = line.lstrip("#").strip()
                if name in all_collaborators and name not in active_collaborators:
                    active_collaborators.append(name)

    active_collaborators_map = {
        name: all_collaborators[name] for name in active_collaborators
    }

    # 3. Resolve each note to an absolute path in the collaborator vault
    matching_files: list[str] = []
    current_collab: str | None = None

    with open(index_file, encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()

            if stripped.startswith("##") or stripped.startswith("#"):
                current_collab = stripped.lstrip("#").strip()
                continue

            note_match = re.search(r"\[.*?\]\(([^)]+\.md)\)", stripped)
            if note_match and current_collab in active_collaborators_map:
                note_rel = note_match.group(1)
                collab_main = active_collaborators_map.get(current_collab)

                if not collab_main:
                    print(f"Warning: '{current_collab}' not in collaborator.md, skip.")
                    continue

                note_abs = safe_path(os.path.dirname(collab_main), note_rel)

                if note_abs.exists():
                    note_path = Path(note_abs)

                    if _is_sub_main(note_path.name):
                        matching_files.extend(
                            _read_main_files_recursive(
                                note_path,
                                Path(os.path.dirname(collab_main)),
                            )
                        )
                    else:
                        matching_files.append(str(note_path))
                else:
                    print(
                        f"Warning: Note '{note_rel}' from '{current_collab}'"
                        f"not found in '{note_abs}', skip."
                    )

    if not matching_files:
        label = CUSTOM_FILE_NAME if mode == CMode.CUSTOM else MAIN_FILE_NAME
        print(f"Error: No file found in '{label}'.")
        sys.exit(1)

    return matching_files, active_collaborators_map


def find_main_inconsistency(
    matchingFileMain: list[str], matchingFileRoot: list[str]
) -> set[str]:
    # Filter “root” files (all .md files in the vault)
    filtered_matching_files_root = [
        Path(path).name
        for path in matchingFileRoot
        if not path.startswith(f"{_TEMPORARY_DIR}/")
        and not Path(path).name.startswith(f"main.{_TEMPORARY_DIR}.")
    ]

    # Normalize lists (file names only)
    normalized_actual_list = [Path(path).name for path in filtered_matching_files_root]

    normalized_main_list: list[str] = [Path(path).name for path in matchingFileMain]

    main_set = set(normalized_main_list)
    actual_set = set(normalized_actual_list)

    missing_in_main = actual_set - main_set

    missing_in_main = {f for f in missing_in_main if not _is_sub_main(f)}

    return missing_in_main


def check_inconsistency(
    matchingFileMain: list[str], matchingFileRoot: list[str], bypassFlag: bool
) -> None:
    """
    Check that all actual files are referenced in main.
    If any notes are missing from main, print an error with the missing files.
    Paths are normalized for comparison.
    """

    if not bypassFlag:

        missing_in_main = find_main_inconsistency(matchingFileMain, matchingFileRoot)

        if missing_in_main:
            print("Error: The following .md files are NOT included in main:")
            for f in sorted(missing_in_main):
                print(f"- {f}")
            sys.exit(1)
    else:
        # Check only the existence of files (file names only)

        # root is the entire vault (_TEMPORARY_DIR included)
        normalized_actual_list = [str(Path(path)) for path in matchingFileRoot]
        normalized_main_list = [Path(path).name for path in matchingFileMain]
        path_by_name = {Path(p).name: p for p in normalized_actual_list}

        for filename in normalized_main_list:
            # check the file name if found in root
            if filename not in path_by_name:
                print(f"Error: File: {filename} does not exist in the vault")
                sys.exit(1)

            full_path = path_by_name[filename]

            # check if exists in root
            if not Path(full_path).exists():
                print(f"Error: File {full_path} not found in the filesystem")
                sys.exit(1)


def _is_in_comment(pos: int, commentedRanges: list[tuple[int, int]]) -> bool:
    """
    Return True if character position *pos* falls inside a comment block.
    """
    return any(start <= pos < end for start, end in commentedRanges)


def _extract_markdown_link_targets(content: str) -> list[str]:
    """
    Extract markdown link targets from both regular links and image links.
    """

    pattern = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
    matches = pattern.findall(content)
    return [match.strip() for match in matches]


def find_unused_assets(
    fileFoundMain: list[str],
) -> list[Path]:
    """
    Return all asset files present under assetD that are never
    referenced by any markdown note.

    Links inside HTML comments are ignored.
    External URLs, anchors and .md links are ignored.
    """

    vault_dir = str(_BANK_DIR) if is_bank() else str(_VAULT_DIR)
    assets_dir = str(safe_path(vault_dir, _ASSETS_DIR))
    a_D = safe_path(assets_dir)
    # -----------------------------
    # 1. Collect ALL assets
    # -----------------------------
    all_assets: dict[str, Path] = {}

    for asset in a_D.rglob("*"):
        if asset.is_file():
            rel = asset.relative_to(a_D).as_posix()

            # Skip assets/docfiles/ folder
            if rel.startswith("docfiles/"):
                continue

            all_assets[rel] = asset

    # -----------------------------
    # 2. Collect referenced assets
    # -----------------------------
    referenced: set[str] = set()

    external_pattern = re.compile(
        r"^(?:[a-z][a-z0-9+.-]*:|#)",
        re.IGNORECASE,
    )

    for file_path in fileFoundMain:
        note_path = Path(file_path)

        if not note_path.exists() or not note_path.is_file():
            continue

        content = note_path.read_text(encoding="utf-8")

        # Ignore comment blocks
        content = re.sub(
            r"<!--.*?-->",
            "",
            content,
            flags=re.DOTALL,
        )

        links = _extract_markdown_link_targets(content)

        for target in links:
            target = target.strip()

            if not target:
                continue

            if external_pattern.match(target):
                continue

            path_part = target.split("#", 1)[0].split("?", 1)[0]

            if not path_part:
                continue

            suffix = Path(path_part)

            # Ignore note-to-note links
            if suffix.suffix.lower() == ".md":
                continue

            parts = suffix.parts

            if "assets" in parts:
                rel_asset = Path(*parts[parts.index("assets") + 1 :]).as_posix()

                referenced.add(rel_asset)
            else:
                # Fallback for legacy links that only specify filename
                referenced.add(suffix.name)

    # -----------------------------
    # 3. Determine unused assets
    # -----------------------------
    unused_assets: list[Path] = []

    for rel_path, abs_path in all_assets.items():

        if rel_path in referenced:
            continue

        # Handle filename-only references
        filename = Path(rel_path).name

        if filename in referenced:
            continue

        unused_assets.append(abs_path)

    return sorted(unused_assets)


def find_broken_links(matchingFilesMain: list[str]) -> dict[str, list[str]]:
    """
    Parse all .md notes found in the main directory.
    Return, for each note, the broken local links that do not resolve to
    an existing file.
    """

    broken_by_note: dict[str, list[str]] = {}
    external_pattern = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#)", re.IGNORECASE)

    for file_path in matchingFilesMain:
        note_path = Path(file_path)

        if not note_path.exists() or not note_path.is_file():
            continue

        with open(note_path, encoding="utf-8") as note_file:
            content = note_file.read()

        # exclude comments
        content_without_comments = re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL)
        local_links = _extract_markdown_link_targets(content_without_comments)
        broken_links: list[str] = []
        seen_links: set[str] = set()

        for link_target in local_links:
            target = link_target.strip()

            if not target:
                continue

            if external_pattern.match(target):
                continue

            if target in seen_links:
                continue

            seen_links.add(target)

            # exlude chapter into links
            path_part = target.split("#", 1)[0].split("?", 1)[0]
            if not path_part:
                continue

            resolved_path = safe_path(note_path.parent, path_part).resolve()
            if not resolved_path.exists():
                broken_links.append(target)

        if broken_links:
            broken_by_note[str(note_path)] = broken_links

    return broken_by_note


def _find_asset_candidate(
    notePath: Path, linkTarget: str, searchRoot: Path
) -> Path | None:
    """Try to resolve a broken local asset link by looking under the vault
    assets folder using the link target path as a hint.

    The function intentionally ignores URL fragments (#...) and query strings
    (?...) when building the candidate path on disk, because those parts only
    make sense inside the document, not as filesystem components.

    Resolution strategy (in order):
    1. Resolve the raw path relative to the note's parent directory.
    2. If the path contains an "assets" segment, use everything after it as a
       suffix and search recursively under *assets_dir*.
    3. Fall back to matching by file name only.
    """
    raw_target = linkTarget.strip()
    if not raw_target:
        return None

    # Strip fragment and query-string — irrelevant for disk look-up.
    path_part = raw_target.split("#", 1)[0].split("?", 1)[0]

    # --- Strategy 1: direct relative resolution ---
    candidate = safe_path(notePath.parent, path_part)
    if candidate.exists() and candidate.is_file():
        return candidate

    # --- Strategies 2 & 3: search under the assets directory ---
    # Build a "suffix" path: either everything after the "assets" segment (so
    # we preserve sub-directory structure) or just the bare file name.
    parts = [part for part in Path(path_part).parts if part not in (".", "")]

    if "assets" in parts:
        # Keep the sub-path that comes after the assets directory name so that
        # files in nested sub-folders are still matched correctly.
        suffix = Path(*parts[parts.index("assets") + 1 :])
    else:
        suffix = Path(parts[-1]) if parts else Path(path_part)

    if suffix.name == "":
        return None

    for file_path in searchRoot.rglob("*"):
        if not file_path.is_file():
            continue

        relative = file_path.relative_to(searchRoot).as_posix()

        # Accept the file if its relative path ends with the expected suffix or
        # if its name alone matches (the "by name" fallback).
        if relative.endswith(suffix.as_posix()) or file_path.name == suffix.name:
            return file_path

    return None


def _replace_target_outside_comments(text: str, target: str, replacement: str) -> str:
    """
    Replace all occurrences of *target* in *text* while preserving every
    HTML comment block exactly as-is.
    """
    result: list[str] = []
    i = 0
    length = len(text)

    while i < length:
        comment_start = text.find("<!--", i)
        if comment_start == -1:
            comment_start = length

        # Copy text before the next comment block as-is, replacing the target.
        segment = text[i:comment_start]
        if target in segment:
            segment = segment.replace(target, replacement)
        result.append(segment)

        if comment_start >= length:
            break

        comment_end = text.find("-->", comment_start + 4)
        if comment_end == -1:
            comment_end = length

        result.append(text[comment_start : comment_end + 3])
        i = comment_end + 3

    return "".join(result)


def fix_links_return_errors(
    dictFileLinks: dict[str, list[str]],
) -> dict[str, list[str]]:
    """
    Update broken local asset links in Markdown notes so they point to the
    correct relative path from the note to the real asset file under the vault
    assets directory.

    The function rewrites each note's content in place and returns a mapping of
    note path -> list of links that could *not* be resolved.

    Special cases handled:
    * Links that live inside HTML comment blocks (<!-- … -->) are skipped
        entirely — they are intentionally hidden and should not be rewritten.
    """
    vault_dir = _BANK_DIR if is_bank() else _VAULT_DIR
    unresolved_links: dict[str, list[str]] = {}

    for note_path_str, broken_links in dictFileLinks.items():
        note_path = safe_path(note_path_str)

        if not note_path.exists() or not note_path.is_file():
            continue
        if _is_sub_main(note_path.name):
            continue

        original_content = note_path.read_text(encoding="utf-8")
        updated_content = original_content
        broken_for_note: list[str] = []

        for link_target in broken_links:
            target = link_target.strip()

            # --- Skip empty or absolute/protocol links ---
            if not target:
                continue
            if re.match(r"^(?:[a-z][a-z0-9+.-]*:|#)", target, re.IGNORECASE):
                continue

            # Keep comments untouched; only rewrite real links.
            path_part = target.split("#", 1)[0].split("?", 1)[0]

            # --- Resolve the file on disk ---
            candidate = _find_asset_candidate(note_path, path_part, vault_dir)

            candidate = safe_path(normalize_unc_path(str(candidate)))

            if candidate is None:
                # File not found anywhere under the vault.
                broken_for_note.append(target)
                continue

            rel_target = safe_path(
                os.path.relpath(candidate, note_path.parent)
            ).as_posix()
            if not rel_target.startswith("."):
                rel_target = f"./{rel_target}"

            corrected_target = rel_target
            if "#" in target:
                corrected_target += "#" + target.split("#", 1)[1]

            updated_content = _replace_target_outside_comments(
                updated_content,
                target,
                corrected_target,
            )

        # Write back only when something actually changed.
        if updated_content != original_content:
            note_path.write_text(updated_content, encoding="utf-8")

        if broken_for_note:
            unresolved_links[str(note_path)] = broken_for_note

    return unresolved_links


def copy_assets(outputDir: str, collaborators: dict[str, str]) -> None:
    """
    Copy the assets directories of all collaborators into outputDir.
    If multiple collaborators use the same asset subfolders, the contents are
    merged without overwriting unchanged files.
    """
    for name, main_md_path in collaborators.items():
        collab_assets_dir = os.path.join(os.path.dirname(main_md_path), "assets")
        if os.path.exists(collab_assets_dir):
            copy_dir_recursive(collab_assets_dir, outputDir)
            print(f"Assets copied for {name} into {outputDir}")
        else:
            print(f"Warning: assets not found for {name} in {collab_assets_dir}")


def normalize_links_after_merge(
    CombinedPath: Path,
    vaultD: Path,
    assetD: Path,
) -> None:
    """
    Normalize asset links inside a merged markdown document.

    RULES:
    - asset existing              -> fix
    - asset missing               -> error
    - link to other markdown     -> leave untouched
    - markdown + anchor (#x)     -> leave untouched
    - internal anchors (#x)      -> leave untouched
    - links in comments          -> ignored
    - assets resolved by full path under assets/ (not filename)
    """

    if not CombinedPath.exists():
        raise FileNotFoundError(CombinedPath)

    content = CombinedPath.read_text(encoding="utf-8")
    updated_content = content

    # -----------------------------
    # Build asset index by REL PATH
    # -----------------------------
    asset_index: dict[str, Path] = {}

    for asset in assetD.rglob("*"):
        if asset.is_file():
            rel = asset.relative_to(assetD).as_posix()
            asset_index[rel] = asset

    # -----------------------------
    # Remove comments for parsing
    # -----------------------------
    content_without_comments = re.sub(
        r"<!--.*?-->",
        "",
        content,
        flags=re.DOTALL,
    )

    local_links = _extract_markdown_link_targets(content_without_comments)

    processed: set[str] = set()

    for target in local_links:
        target = target.strip()

        if not target or target in processed:
            continue

        processed.add(target)

        # -----------------------------
        # skip external URLs
        # -----------------------------
        if re.match(r"^(?:[a-z][a-z0-9+.-]*:)", target, re.IGNORECASE):
            continue

        # -----------------------------
        # skip internal anchors
        # -----------------------------
        if target.startswith("#"):
            continue

        # split anchor/query
        path_part = target.split("#", 1)[0].split("?", 1)[0]

        if not path_part:
            continue

        suffix = Path(path_part)

        # -----------------------------
        # skip markdown links entirely
        # -----------------------------
        if suffix.suffix.lower() == ".md":
            continue

        # -----------------------------
        # normalize asset path under assets/
        # -----------------------------
        parts = Path(path_part).parts

        if "assets" in parts:
            suffix_key = Path(*parts[parts.index("assets") + 1 :]).as_posix()
        else:
            suffix_key = suffix.as_posix()

        # -----------------------------
        # resolve asset
        # -----------------------------
        asset_path = asset_index.get(suffix_key)

        # fallback: try filename only
        if asset_path is None:
            matches = [
                p for rel, p in asset_index.items() if Path(rel).name == suffix.name
            ]

            if len(matches) == 0:
                raise FileNotFoundError(
                    f"Missing asset referenced in merged file: {target}"
                )

            if len(matches) > 1:
                raise ValueError(
                    f"Ambiguous asset reference '{target}'. "
                    f"Multiple candidates found."
                )

            asset_path = matches[0]

        # -----------------------------
        # build relative path from combined file
        # -----------------------------
        rel_target = Path(os.path.relpath(asset_path, CombinedPath.parent)).as_posix()

        if not rel_target.startswith("."):
            rel_target = "./" + rel_target

        corrected_target = rel_target

        # preserve anchor if present (even though we usually skip md anchors)
        if "#" in target:
            corrected_target += "#" + target.split("#", 1)[1]

        # -----------------------------
        # replace only outside comments
        # -----------------------------
        updated_content = _replace_target_outside_comments(
            updated_content,
            target,
            corrected_target,
        )

    # -----------------------------
    # write only if changed
    # -----------------------------
    if updated_content != content:
        CombinedPath.write_text(updated_content, encoding="utf-8")


def combine_and_execute(
    matchingFiles: list[str],
    collaborators: dict[str, str],
    cfgCstmPath: CustomPaths,
    buildOpts: BuildOptions,
    dst: str,
) -> None:
    """
    Combines all notes into a single .md file, removes the standard header
    from each, prepends the YAML block, then runs the pandoc conversion.

    Vault:  conversion runs directly in the vault build folder.
    Bank:   files are staged in _APPL_DIR (local), converted there,
            the result is copied back to the bank build folder,
            then _APPL_DIR is deleted entirely.

    In both cases the build folder is cleaned afterwards,
    keeping only .md / .tex / .pdf files.
    """

    # 1. Combine notes
    unified = chose_right_position(is_bank(), COMB_FILE_NAME)
    dst_path = chose_right_position(is_bank(), dst)

    with open(unified, "w", encoding="utf-8") as out:
        for file in matchingFiles:
            if os.path.exists(file):
                out.writelines(remove_std_header(Path(file)))
                out.write("\n")
            else:
                print(f"Warning: '{file}' not found, will be ignored.")

    # 1.1. Attach the yaml from config files
    copy_config_yaml(unified, cfgCstmPath, buildOpts.title)
    print(f"File combinato creato: {normalize_unc_path(str(unified))}")

    # 2. Resolve base paths
    vault_dir = str(_BANK_DIR) if is_bank() else str(_VAULT_DIR)
    assets_dir = str(safe_path(vault_dir, _ASSETS_DIR))
    build_dir = BUILD_B_PATH if is_bank() else BUILD_V_PATH

    # 3a. Vault: direct conversion
    if not is_bank():
        normalize_links_after_merge(
            unified, safe_path(vault_dir), safe_path(assets_dir)
        )
        # ===============================
        #           VAULT ELAB
        # ===============================
        execute_pandoc(
            str(normalize_unc_path(str(cfgCstmPath.custom_teml_path))),
            [str(normalize_unc_path(str(f))) for f in cfgCstmPath.custom_luaf_paths],
            str(normalize_unc_path(str(cfgCstmPath.custom_pandoc_opt_path))),
            safe_path(normalize_unc_path(str(unified))),
            safe_path(normalize_unc_path(str(dst_path))),
            str(normalize_unc_path(vault_dir)),
            str(normalize_unc_path(assets_dir)),
            str(normalize_unc_path(str(build_dir))),
            str(normalize_unc_path(str(cfgCstmPath.custom_epub_temp_path))),
            str(normalize_unc_path(str(cfgCstmPath.custom_epub_cover_path))),
            [
                str(normalize_unc_path(str(f)))
                for f in cfgCstmPath.custom_epub_luaf_paths
            ],
        )

    # 3b. Bank: stage → convert locally → copy back → cleanup
    else:
        # ===============================
        #           BANK ELAB
        # ===============================
        app_dir = safe_path(_APPL_DIR)
        app_build = app_dir / _BUILD_DIR
        app_config = app_dir / _CONFIG_DIR
        app_assets = app_dir / _ASSETS_DIR

        app_build.mkdir(parents=True, exist_ok=True)
        app_config.mkdir(parents=True, exist_ok=True)

        # -- Copy combined note --
        print(f"1 - Moving combined note... to {app_build}")
        local_unified = app_build / unified.name
        shutil.copy2(unified, local_unified)

        # -- Copy assets --
        print(f"2 - Copying assets... to {app_assets}")
        if app_assets.exists():
            shutil.rmtree(app_assets)
        app_assets.mkdir(parents=True, exist_ok=True)
        copy_assets(str(app_assets), collaborators)

        # -- Copy config files (renamed to default names so execute_pandoc
        #    doesn't need to know which custom file is in use) --
        print(f"3 - Copying config files... to {app_config}")
        shutil.copy2(str(cfgCstmPath.custom_teml_path), app_config / TEMPLATE_NAME)
        # Lua filters keep their order with a numeric prefix
        local_luaf = []
        for i, luaf in enumerate(cfgCstmPath.custom_luaf_paths):
            local_path = app_config / f"{i:02d}-{Path(luaf).name}"
            shutil.copy2(str(luaf), local_path)
            local_luaf.append(str(local_path))
        shutil.copy2(
            str(cfgCstmPath.custom_pandoc_opt_path), app_config / PANDOC_OPT_NAME
        )

        # -- Convert locally --
        local_dst = app_build / Path(dst_path).name

        normalize_links_after_merge(
            local_unified, safe_path(app_build), safe_path(app_assets)
        )

        execute_pandoc(
            str(app_config / TEMPLATE_NAME),
            local_luaf,
            str(app_config / PANDOC_OPT_NAME),
            local_unified,
            local_dst,
            str(app_dir),
            str(app_assets),
            str(app_build),
            str(app_config / EPUB_TEMPL_NAME),
            str(app_config / EPUB_COVER_NAME),
            [str(app_config / EPUB_LUAF_NAME)],
        )

        # -- Copy result back to bank build --
        print(f"4 - Copying result... to {dst_path}")
        if local_dst.exists():
            shutil.copy2(local_dst, dst_path)
        else:
            print(f"Warning: Output '{local_dst}' not found after the conversion.")

        # -- Delete _APPL_DIR entirely --
        remove_dir(app_assets)

    # Remove temp files
    clean_build_dir(build_dir)


def remove_std_header(filePath: Path) -> list[str]:
    """
    Reads a md file, return the content without the specified header.
    Do not modify any other rows.
    """
    if not os.path.exists(filePath):
        print(f"Error: The file: '{filePath}' does not exist.")
        sys.exit(1)

    # Read all the file
    with open(filePath, encoding="utf-8") as file:
        lines = file.readlines()

    # Remove header rows
    content_started = False
    filtered_lines = []
    for line in lines:
        if "<!-- /code_chunk_output -->" in line:
            content_started = True
            continue
        if content_started:
            filtered_lines.append(line)

    # If the header does not exists, return the entire content
    if not content_started:
        return lines

    return filtered_lines


def inject_title_into_yaml(yamlBlock: str, title: str) -> str:
    """
    Insert or override CompanyStudyTitle
    inside a YAML frontmatter block.
    """

    yaml_block = yamlBlock

    safe_title = title.replace('"', '\\"')

    if re.search(
        r"^CompanyStudyTitle\s*:",
        yaml_block,
        flags=re.MULTILINE,
    ):
        return re.sub(
            r"^CompanyStudyTitle\s*:.*$",
            f'CompanyStudyTitle: "{safe_title}"',
            yaml_block,
            flags=re.MULTILINE,
        )

    # insert before closing marker
    closing_match = re.search(
        r"\n(---|\.\.\.)\s*$",
        yaml_block,
    )

    if closing_match:
        idx = closing_match.start()

        return (
            yaml_block[:idx] + f'\nCompanyStudyTitle: "{safe_title}"' + yaml_block[idx:]
        )

    return yaml_block


def copy_config_yaml(
    CombinedPath: Path, cfgCstmPath: CustomPaths, cstmTitle: str | None
) -> None:
    """
    Copy the YAML from the config/.conf file in the specified file
    Paste this YAML to the top of combined_notes_path
    """

    try:
        # Read the contents of the config/my_yaml.yaml file
        with open(str(cfgCstmPath.custom_yaml_path), encoding="utf-8") as f:
            content = f.read()

        yaml_block = None
        # If the file starts with '---' I look for the closing marker ('---' or '...')
        if content.lstrip().startswith("---"):
            # Find the first closing marker that appears on a separate line
            m = re.search(r"\n(---|\.\.\.)(?:\r?\n)", content)
            if m:
                yaml_block = content[: m.end()]

        if yaml_block and cstmTitle:
            yaml_block = inject_title_into_yaml(yaml_block, cstmTitle)

        if yaml_block:
            # Read the current contents of the combined_notes.md file
            with open(CombinedPath, encoding="utf-8") as f:
                combined_content = f.read()

            # If the combined_notes.md file already has a YAML block I remove it
            if combined_content.lstrip().startswith("---"):
                m2 = re.search(r"\n(---|\.\.\.)(?:\r?\n)", combined_content)
                if m2:
                    combined_content = combined_content[m2.end() :].lstrip()

            # Add the new YAML block at the beginning
            new_content = f"{yaml_block}\n\n{combined_content}"

            # Write the new content to the combined_notes.md file
            with open(CombinedPath, "w", encoding="utf-8") as f:
                f.write(new_content)

        else:
            print(f"No YAML block found in {cfgCstmPath.custom_yaml_path}")

    except Exception as e:
        print(f"Error during the copy of the YAML block: {str(e)}")


def clean_build_dir(buildDir: Path) -> None:
    """
    Removes from buildDir every file whose extension is not
    .md, .tex, .pdf, .docx or .odt (e.g. latexmk artefacts: .aux, .log, .fls, …).
    Subdirectories are left untouched.
    """
    allowed = {".md", *SUPPORTED_OUTPUT_EXTENSIONS}

    if not buildDir.exists():
        return

    for item in buildDir.iterdir():
        if item.is_file() and item.suffix.lower() not in allowed:
            try:
                item.unlink()
                print(f"Revove some artifact: {item.name}")
            except Exception as exc:
                print(f"Warning: Impossible remove '{item.name}': {exc}")


def update_bank_files() -> None:
    """
    Update the collaborative bank by validating collaborator links to their
    `main.md` files and composing a combined `main.md` in the bank root.
    """

    print("Updating collaborative bank...")

    bank_dir = safe_path(_BANK_DIR)
    collab_file = safe_path(bank_dir, COLLAB_FILE_NAME)
    main_bank_path = safe_path(bank_dir, MAIN_FILE_NAME)

    if not collab_file.exists():
        print(f"Error: the file '{collab_file}' does not exist.")
        sys.exit(1)

    # Read collaborator file
    with open(normalize_unc_path(str(collab_file)), encoding="utf-8") as f:
        lines = f.readlines()

    collaborator = None
    errors: list[str] = []
    # list of (name, path_to_main.md)
    collab_mainmd: list[tuple[str, Path]] = []

    for line in lines:
        line = line.strip()
        if line.startswith("##"):
            collaborator = line[2:].strip()

        # Search for markdown link to main.md
        match = re.search(r"\[.*?\]\((.*?main\.md)\)", line)
        if match:
            main_md_path = safe_path("..", match.group(1))

            if not Path(main_md_path).exists():
                errors.append(
                    f"Collaborator '{collaborator}': "
                    f"main.md not found at '{main_md_path}'"
                )
            else:
                print(
                    f"Collaborator '{collaborator}': "
                    f"main.md found at '{main_md_path}'"
                )
                collab_mainmd.append((collaborator or "", Path(main_md_path)))

    if errors:
        print("The following errors were found in collaborator main.md links:")
        for err in errors:
            print(f"- {err}")
        sys.exit(1)
    else:
        print("All collaborator main.md links are valid.")

    # Read each collaborator's main.md and compose the combined main.md
    with open(normalize_unc_path(str(main_bank_path)), "w", encoding="utf-8") as out:
        out.write("# Combined Index\n\n")
        for collaborator, main_md_path in collab_mainmd:
            out.write(f"## {collaborator}\n\n")
            with open(str(main_md_path), encoding="utf-8") as mf:
                for line in mf:
                    # Skip single # titles
                    if re.match(r"^#(?!#)", line):
                        continue
                    # Convert ## to ###
                    if line.startswith("##"):
                        line = "#" + line
                    # Convert relative links to absolute ones
                    newline = convert_link_to_absolute(line, str(main_md_path))
                    out.write(newline)
                out.write("\n")

    print(f"Combined main.md updated at {main_bank_path}")


def add_files_to_main(missingFiles: set[str], fileFromRoot: list[str]) -> None:
    """
    Add the missing markdown files found in the Vault to `main.md`.

    The function groups files by their section (derived from the file name),
    inserts them under an existing `##` section when possible, or creates a new
    section otherwise. Every inserted line is written as a commented markdown
    link so the user can review and enable it manually.
    """

    if not missingFiles:
        print("No missing files to add in main.md.")
        return

    main_path = safe_path(_VAULT_DIR, MAIN_FILE_NAME)

    if not main_path.exists():
        print(f"Error: cannot update {main_path}; main.md does not exist.")
        return

    with open(normalize_unc_path(str(main_path)), encoding="utf-8") as f:
        content = f.read()

    if not content:
        content = ""

    def _find_full_relative_path(file_name: str) -> str:
        """
        Resolve a missing file into its real relative path inside the vault.
        """

        normalized_name = file_name.strip()
        matches = [p for p in fileFromRoot if Path(p).name == normalized_name]

        if not matches:
            return normalized_name

        best_match = sorted(
            matches,
            key=lambda p: (
                len(Path(os.path.relpath(p, _VAULT_DIR)).parts),
                p,
            ),
        )[0]

        return Path(os.path.relpath(best_match, _VAULT_DIR)).as_posix()

    def _extract_target_and_label(
        file_name: str,
    ) -> tuple[str, str | None, str, str]:
        """
        Infer section, optional subsection, link label and relative target
        path from a file name.

        For files that are actually inside a first-level subfolder under the
        section root (for example `sviluppo/miscellaneous/...` or
        `official/released/...`), the subsection is taken from the real folder
        name (`miscellaneous`, `released`) rather than from the markdown stem.
        """

        normalized_name = file_name.strip()
        relative_target = _find_full_relative_path(normalized_name)
        stem = Path(relative_target).stem
        parts = stem.split(".")

        if len(parts) >= 3 and parts[0] == "main":
            section = parts[1]
            label = parts[-1]

            target_parts = Path(relative_target).parts
            subsection = None

            if len(target_parts) > 2:
                subsection = target_parts[1]
        else:
            section = Path(relative_target).parts[0]
            label = stem
            subsection = None

        return section.lower(), subsection, label, relative_target

    existing_sections: dict[str, tuple[int, int]] = {}
    lines = content.splitlines(keepends=True)

    # Collect existing sections in main.md and keep their ranges.
    section_ranges: list[tuple[str, int, int]] = []
    section_start = None
    current_section = None

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("## "):
            if section_start is not None and current_section is not None:
                section_ranges.append((current_section, section_start, idx))
            current_section = stripped[3:].strip()
            section_start = idx

    if section_start is not None and current_section is not None:
        section_ranges.append((current_section, section_start, len(lines)))

    for section_name, start, end in section_ranges:
        existing_sections[section_name.lower()] = (start, end)

    # Detect already-present links so we do not insert duplicates.
    link_targets = set(re.findall(r"\[[^\]]+\]\(([^)]+)\)", content))
    existing_file_names = {Path(target).name for target in link_targets}

    existing_subsections: dict[str, set[str]] = {}
    current_section_for_subsections: str | None = None

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            current_section_for_subsections = stripped[3:].strip().lower()
            existing_subsections.setdefault(current_section_for_subsections, set())
            continue

        if stripped.startswith("### ") and current_section_for_subsections is not None:
            existing_subsections.setdefault(
                current_section_for_subsections,
                set(),
            ).add(stripped[4:].strip().lower())

    grouped_entries: dict[str, dict[str, list[tuple[str, str]]]] = {}

    for file_name in sorted(missingFiles):
        normalized_name = file_name.strip()
        if not normalized_name or not normalized_name.lower().endswith(".md"):
            continue

        section, subsection, label, target = _extract_target_and_label(normalized_name)

        if Path(target).name in existing_file_names:
            continue

        section_bucket = grouped_entries.setdefault(section, {})
        section_bucket.setdefault(subsection or "", []).append((label, target))

    if not grouped_entries:
        print("No missing files were added because they already exist in main.md.")
        return

    # Build insertion blocks.
    insertions: list[tuple[int, list[str]]] = []
    current_file_lines = lines

    for section_key, subsection_map in grouped_entries.items():
        if section_key in existing_sections:
            _, section_end = existing_sections[section_key]
            insert_at = section_end
            inserted_lines: list[str] = []

            for subsection, entries in subsection_map.items():
                if subsection:
                    subsection_name = subsection.lower()
                    if subsection_name not in existing_subsections.get(
                        section_key, set()
                    ):
                        inserted_lines.append(f"### {subsection}\n\n")

                inserted_lines.extend(
                    f"<!-- - [{entry_label}]({entry_target}) -->\n"
                    for entry_label, entry_target in entries
                )
                inserted_lines.append("\n")

            if insert_at < len(current_file_lines) and current_file_lines[
                insert_at
            ].startswith("## "):
                inserted_lines.append("\n")

            insertions.append((insert_at, inserted_lines))
        else:
            section_lines: list[str] = [f"## {section_key}\n\n"]

            for subsection, entries in subsection_map.items():
                if subsection:
                    section_lines.append(f"### {subsection}\n\n")

                section_lines.extend(
                    f"<!-- - [{entry_label}]({entry_target}) -->\n"
                    for entry_label, entry_target in entries
                )
                section_lines.append("\n")

            section_lines.append("\n")
            insertions.append((len(current_file_lines), section_lines))

    # Apply insertions from bottom to top to preserve stable positions.
    insertions.sort(key=lambda item: item[0], reverse=True)

    for insert_at, chunk in insertions:
        current_file_lines[insert_at:insert_at] = chunk

    updated_content = "".join(current_file_lines)

    if updated_content != content:
        with open(normalize_unc_path(str(main_path)), "w", encoding="utf-8") as out:
            out.write(updated_content)

        print(f"Updated {main_path} with missing files grouped by section.")
    else:
        print("No changes were necessary in main.md.")
