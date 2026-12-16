# Tool reference

Open Vision ships **178 built-in tools** in 20 toolkits. This page is generated from the code (`python scripts/gen_tools_doc.py`).

Risk levels: 🟢 safe (runs directly) · 🟡 confirm (asks you first) · 🔴 dangerous (you must type *si*).

## Files (core) (3)

| Tool | Risk | What it does |
|---|:-:|---|
| `write_file` | 🟢 | Create a file in the user's workspace with the given content. |
| `read_file` | 🟢 | Read a text file from the workspace. |
| `list_files` | 🟢 | List files and folders inside a workspace directory. |

## Code & installs (core) (6)

| Tool | Risk | What it does |
|---|:-:|---|
| `check_python_file` | 🟢 | Check a Python file for syntax errors and imports that are not installed. |
| `install_python_packages` | 🟡 | Ask the user for permission, then pip-install packages into Vision's environment. |
| `install_system_tool` | 🟡 | Ask permission, then install a program (git, node, ffmpeg, ollama...) with the OS package manager (winget, Homebrew or apt). |
| `which` | 🟢 | Tell whether a command-line program is installed and where. |
| `run_python` | 🟡 | Run a Python file from the workspace after the user approves it. Missing imports are detected first and the user is asked whether to install them. |
| `run_shell` | 🔴 | Run a shell command. Disabled unless safety.allow_shell is true; every call needs explicit approval. |

## Screen (core) (2)

| Tool | Risk | What it does |
|---|:-:|---|
| `look_at_screen` | 🟢 | Take a screenshot of the user's screen and answer a question about what is visible (errors, code, documents, apps). Use whenever the user says "look at my screen", "what is this", or refers to something they are seeing. |
| `save_screenshot` | 🟢 | Save a screenshot of the primary screen into the workspace. |

## Desktop (core) (4)

| Tool | Risk | What it does |
|---|:-:|---|
| `current_datetime` | 🟢 | Get the current local date and time. |
| `system_status` | 🟢 | Report OS, CPU, RAM, disk and battery status. |
| `open_url` | 🟢 | Open a web page in the default browser. |
| `open_app` | 🟡 | Open a desktop application by name (asks the user first). |

## Web (core) (2)

| Tool | Risk | What it does |
|---|:-:|---|
| `web_search` | 🟢 | Search the web for current information. |
| `read_web_page` | 🟢 | Download a web page and return its readable text. |

## Memory & reminders (core) (4)

| Tool | Risk | What it does |
|---|:-:|---|
| `remember` | 🟢 | Save a durable fact about the user (preferences, projects, names) to local memory. |
| `recall` | 🟢 | Search local memory for facts about the user. |
| `forget` | 🟢 | Delete a fact from local memory. |
| `set_reminder` | 🟢 | Remind the user of something after a number of minutes. |

## Tool discovery (core) (2)

| Tool | Risk | What it does |
|---|:-:|---|
| `find_tools` | 🟢 | Search Vision's full toolbox (150+ tools: git, math, dates, files, network, images, notes, weather, translation...) and enable the matching tools for this task. Call this whenever you need a capability you don't currently see. |
| `list_toolkits` | 🟢 | List every toolkit and how many tools it has. |

## Text (15)

| Tool | Risk | What it does |
|---|:-:|---|
| `text_stats` | 🟢 | Count characters, words, sentences and lines, and estimate reading time. |
| `change_case` | 🟢 | Convert text to another letter case or naming style. |
| `slugify` | 🟢 | Make a URL/file-name friendly slug ("¡Hola Mundo!" -> "hola-mundo"). |
| `reverse_text` | 🟢 | Reverse a string. |
| `regex_find` | 🟢 | Find all matches of a regular expression in a text. |
| `regex_replace` | 🟢 | Replace every match of a regular expression. |
| `extract_emails` | 🟢 | Extract unique email addresses from a text. |
| `extract_urls` | 🟢 | Extract unique URLs from a text. |
| `extract_numbers` | 🟢 | Extract every number from a text and give their sum. |
| `dedupe_lines` | 🟢 | Remove duplicate lines, keeping the first occurrence order. |
| `sort_lines` | 🟢 | Sort lines alphabetically or numerically. |
| `wrap_text` | 🟢 | Re-wrap text to a maximum line width. |
| `text_diff` | 🟢 | Show a unified diff between two texts. |
| `word_frequency` | 🟢 | List the most frequent words (ignores words of 3 letters or fewer). |
| `lorem_ipsum` | 🟢 | Generate placeholder text. |

## Math & finance (14)

| Tool | Risk | What it does |
|---|:-:|---|
| `calculate` | 🟢 | Evaluate a math expression exactly (e.g. "sqrt(2)*3^4", "15% of" -> use percentage). |
| `unit_convert` | 🟢 | Convert between units: length, mass, volume, speed, data size, time, temperature (c, f, k). |
| `percentage` | 🟢 | Compute what percent ``part`` is of ``whole`` and the percent change between them. |
| `stats_summary` | 🟢 | Descriptive statistics: count, mean, median, mode, stdev, min, max. |
| `solve_quadratic` | 🟢 | Solve a·x² + b·x + c = 0 (real and complex roots). |
| `is_prime` | 🟢 | Check whether an integer is prime. |
| `factorize` | 🟢 | Prime factorisation of an integer. |
| `gcd_lcm` | 🟢 | Greatest common divisor and least common multiple. |
| `base_convert` | 🟢 | Convert an integer between bases 2-36 (binary, octal, hex...). |
| `roman_numeral` | 🟢 | Convert between Arabic and Roman numerals. |
| `random_number` | 🟢 | Generate random integers (dice, raffles, decisions). |
| `compound_interest` | 🟢 | Future value of savings with compound interest and optional monthly deposits. |
| `loan_payment` | 🟢 | Monthly payment, total paid and total interest of a fixed-rate loan. |
| `bmi` | 🟢 | Body-mass index with its WHO category. |

## Dates & time zones (10)

| Tool | Risk | What it does |
|---|:-:|---|
| `days_between` | 🟢 | Count days (and weeks) between two dates. |
| `add_to_date` | 🟢 | Add or subtract days/weeks/hours from a date. |
| `weekday_of` | 🟢 | Which day of the week a date falls on. |
| `time_in_zone` | 🟢 | Current time in a time zone. |
| `convert_timezone` | 🟢 | Convert a date-time from one time zone to another. |
| `unix_timestamp` | 🟢 | Unix timestamp of a date (or now). |
| `from_timestamp` | 🟢 | Human date for a Unix timestamp (seconds or milliseconds). |
| `countdown_to` | 🟢 | Time left until a date (birthdays, deadlines, holidays). |
| `age_from_birthdate` | 🟢 | Exact age and days until the next birthday. |
| `week_number` | 🟢 | ISO week number and day of the year. |

## Encoding & security (13)

| Tool | Risk | What it does |
|---|:-:|---|
| `base64_encode` | 🟢 | Encode text as Base64. |
| `base64_decode` | 🟢 | Decode Base64 into text. |
| `url_encode` | 🟢 | Percent-encode text for use in a URL. |
| `url_decode` | 🟢 | Decode a percent-encoded URL string. |
| `hash_text` | 🟢 | Hash a text. |
| `hash_file` | 🟢 | Checksum of a workspace file (verify downloads). |
| `generate_password` | 🟢 | Generate a cryptographically secure password. |
| `generate_passphrase` | 🟢 | Generate an easy-to-remember random passphrase. |
| `password_strength` | 🟢 | Estimate a password's strength (entropy in bits). The password is not stored. |
| `generate_uuid` | 🟢 | Generate random UUID v4 identifiers. |
| `jwt_decode` | 🟢 | Decode a JWT's header and payload (no signature verification) to inspect claims. |
| `hex_encode` | 🟢 | Convert text to hexadecimal, or hex back to text. |
| `html_escape` | 🟢 | Escape (or unescape) HTML special characters. |

## Data (JSON/CSV/TOML) (10)

| Tool | Risk | What it does |
|---|:-:|---|
| `format_json` | 🟢 | Pretty-print (or validate) JSON. |
| `json_query` | 🟢 | Extract a value from JSON with a path like "users[0].name". |
| `flatten_json` | 🟢 | Flatten nested JSON into "a.b[0].c = value" lines. |
| `compare_json` | 🟢 | List keys that were added, removed or changed between two JSON documents. |
| `csv_preview` | 🟢 | Show the columns and first rows of a CSV file in the workspace. |
| `csv_column_stats` | 🟢 | Statistics for one numeric CSV column (or value counts if it is text). |
| `csv_to_json` | 🟢 | Convert a CSV file to a JSON array of objects. |
| `json_to_csv` | 🟢 | Convert a JSON array of objects to CSV. |
| `toml_to_json` | 🟢 | Convert TOML text to JSON. |
| `sort_json_keys` | 🟢 | Recursively sort JSON object keys (stable diffs, tidy configs). |

## File management (15)

| Tool | Risk | What it does |
|---|:-:|---|
| `copy_file` | 🟢 | Copy a file or folder inside the workspace. |
| `move_file` | 🟢 | Move or rename a file or folder inside the workspace. |
| `delete_file` | 🟡 | Move a workspace file or folder to the recoverable .trash folder (asks first). |
| `make_folder` | 🟢 | Create a folder (and parents) in the workspace. |
| `file_info` | 🟢 | Size, type and modification date of a workspace file or folder. |
| `find_files` | 🟢 | Find workspace files by name pattern, e.g. "*.py" or "*report*". |
| `search_in_files` | 🟢 | Search for text inside workspace files (like grep), showing file:line. |
| `file_tree` | 🟢 | Draw a folder as a tree. |
| `zip_folder` | 🟢 | Compress a workspace folder into a .zip. |
| `unzip` | 🟢 | Extract a .zip inside the workspace (rejects entries that would escape it). |
| `count_lines_of_code` | 🟢 | Count files and lines of code per language in a workspace folder. |
| `find_duplicates` | 🟢 | Find duplicate files (same content) in a workspace folder. |
| `largest_files` | 🟢 | List the biggest files in a workspace folder. |
| `append_to_file` | 🟢 | Append text to the end of a workspace file (creates it if needed). |
| `replace_in_file` | 🟢 | Replace an exact snippet in a workspace file (it must appear exactly once). |

## Developer & git (16)

| Tool | Risk | What it does |
|---|:-:|---|
| `git_status` | 🟢 | Show branch and changed files of a git repository in the workspace. |
| `git_init` | 🟢 | Initialise a git repository in a workspace folder (adds a .gitignore if missing). |
| `git_commit` | 🟡 | Stage every change and commit it (asks the user first). |
| `git_log` | 🟢 | Recent commits of a repository. |
| `git_diff` | 🟢 | Show uncommitted changes. |
| `git_branches` | 🟢 | List branches of a repository. |
| `git_new_branch` | 🟢 | Create and switch to a new branch. |
| `create_venv` | 🟡 | Create a Python virtual environment (.venv) in a project folder (asks first). |
| `pip_list` | 🟢 | List installed Python packages in Vision's environment. |
| `python_outline` | 🟢 | Outline of a Python file: classes, functions, their arguments and docstrings. |
| `run_tests` | 🟡 | Run a project's pytest suite (asks first, installs pytest with permission). |
| `create_gitignore` | 🟢 | Write a sensible .gitignore for a project. |
| `scaffold_python_project` | 🟢 | Create a professional Python project skeleton: src layout, tests, pyproject, README, .gitignore and MIT license. |
| `find_todos` | 🟢 | Find TODO / FIXME / HACK comments in a project. |
| `generate_requirements` | 🟢 | Write requirements.txt from the third-party imports used in a project. |
| `add_license` | 🟢 | Add an MIT LICENSE file to a project. |

## Network (10)

| Tool | Risk | What it does |
|---|:-:|---|
| `check_website` | 🟢 | Check whether a website is up: status code, response time, final URL. |
| `ping_host` | 🟢 | Ping a host to test connectivity and latency. |
| `dns_lookup` | 🟢 | Resolve a host name to its IP addresses. |
| `local_ip` | 🟢 | This computer's local network IP address and host name. |
| `public_ip` | 🟢 | This connection's public IP address (asks api.ipify.org). |
| `port_check` | 🟢 | Check whether a TCP port is open (e.g. is my local server running?). |
| `parse_url` | 🟢 | Split a URL into scheme, host, path and query parameters. |
| `download_file` | 🟡 | Download a file into the workspace (asks first, 200 MB limit). |
| `ssl_certificate` | 🟢 | Check a website's TLS certificate issuer and expiry date. |
| `http_headers` | 🟢 | Fetch the HTTP response headers of a URL. |

## System monitor (13)

| Tool | Risk | What it does |
|---|:-:|---|
| `top_processes` | 🟢 | List the processes using the most memory or CPU. |
| `kill_process` | 🔴 | Terminate a process by PID (requires typed confirmation). |
| `cpu_info` | 🟢 | CPU model, cores and current load. |
| `memory_info` | 🟢 | RAM and swap usage. |
| `disk_usage` | 🟢 | Free and used space of a drive (defaults to the home drive). |
| `battery_status` | 🟢 | Battery level, charging state and estimated time left. |
| `uptime` | 🟢 | How long the computer has been on. |
| `get_env_var` | 🟢 | Read an environment variable (secret-looking values are masked). |
| `python_info` | 🟢 | Python version, executable and platform Vision runs on. |
| `open_folder` | 🟢 | Open a workspace folder in the system file manager. |
| `clipboard_read` | 🟢 | Read the text currently in the clipboard. |
| `clipboard_write` | 🟢 | Copy text to the clipboard. |
| `notify` | 🟢 | Show a desktop notification. |

## Productivity (14)

| Tool | Risk | What it does |
|---|:-:|---|
| `task_add` | 🟢 | Add a task to the to-do list. |
| `task_list` | 🟢 | Show the to-do list, highest priority and earliest due first. |
| `task_done` | 🟢 | Mark a task as completed. |
| `task_remove` | 🟢 | Delete a task. |
| `note_save` | 🟢 | Save a note. |
| `note_search` | 🟢 | Search notes by words in the title, body or tags (empty = latest notes). |
| `list_add` | 🟢 | Add items to a named list (shopping, movies, ideas...). |
| `list_show` | 🟢 | Show a named list, or all list names. |
| `list_remove` | 🟢 | Remove an item from a named list. |
| `habit_log` | 🟢 | Mark a habit as done today and show the streak. |
| `habit_report` | 🟢 | Current streak and total days for every habit. |
| `journal_entry` | 🟢 | Write a private journal entry. |
| `start_timer` | 🟢 | Start a countdown timer that alerts when it ends. |
| `pomodoro` | 🟢 | Schedule a Pomodoro session (focus blocks with short breaks). |

## Live knowledge (8)

| Tool | Risk | What it does |
|---|:-:|---|
| `weather` | 🟢 | Current weather and forecast for a city (Open-Meteo, no key needed). |
| `wikipedia_summary` | 🟢 | Short Wikipedia summary of a topic. |
| `currency_convert` | 🟢 | Convert money using European Central Bank rates (frankfurter.app). |
| `define_word` | 🟢 | Dictionary definition of a word (English by default). |
| `hacker_news_top` | 🟢 | Top stories on Hacker News right now (tech news). |
| `github_repo_info` | 🟢 | Stars, forks, language and description of a public GitHub repository. |
| `country_info` | 🟢 | Capital, population, currency and languages of a country. |
| `public_holidays` | 🟢 | Public holidays of a country (Nager.Date). |

## AI writing & code (9)

| Tool | Risk | What it does |
|---|:-:|---|
| `translate` | 🟢 | Translate text into another language, keeping tone and formatting. |
| `summarize` | 🟢 | Summarise a long text. |
| `summarize_file` | 🟢 | Summarise a text or code file from the workspace. |
| `explain_code` | 🟢 | Explain what a piece of code does, step by step. |
| `proofread` | 🟢 | Fix spelling, grammar and punctuation without changing the meaning. |
| `rewrite_tone` | 🟢 | Rewrite text in a different tone. |
| `brainstorm` | 🟢 | Generate a list of creative ideas about a topic. |
| `write_commit_message` | 🟢 | Write a conventional commit message for the current uncommitted git changes. |
| `add_docstrings` | 🟢 | Return a version of a Python file with docstrings added to undocumented functions (does not modify the file; write it back with write_file if the user agrees). |

## Images & media (8)

| Tool | Risk | What it does |
|---|:-:|---|
| `image_info` | 🟢 | Dimensions, format, colour mode and size of an image. |
| `resize_image` | 🟢 | Resize an image to a width, keeping the aspect ratio. |
| `convert_image` | 🟢 | Convert an image to another format. |
| `grayscale_image` | 🟢 | Make a black-and-white copy of an image. |
| `make_thumbnail` | 🟢 | Create a square-bounded thumbnail. |
| `image_palette` | 🟢 | Extract the dominant colours of an image as hex codes. |
| `color_convert` | 🟢 | Convert a colour between HEX, RGB and HSL ("#1e90ff" or "30,144,255"). |
| `audio_info` | 🟢 | Duration, sample rate and channels of a WAV file. |

