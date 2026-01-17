# MCP Servers Manager

A powerful desktop application designed to streamline the management of Model Context Protocol (MCP) server configurations across multiple JSON files. 

This tool allows you to maintain a central catalog of MCP server configurations and easily inject or remove them from multiple project configuration files simultaneously.

## Features

- **Centralized Server Catalog**: Maintain a library of your commonly used MCP server configurations (JSON snippets).
- **Multi-File Management**: Add and manage multiple target JSON files where you want to control `mcpServers` configurations.
- **One-Click Synchronization**: Toggle a server "On" or "Off" to automatically add or remove it from *all* managed files at once.
- **Visual Status Dashboard**: A clear table view showing exactly which servers are active in which files.
- **JSON Editor**: Built-in JSON editor to create, view, and modify server configurations directly within the app.
- **Automatic Backups**: Safely modifies your files by creating timestamped backups in a `backups/` directory before every change.
- **Project Persistence**: Automatically saves your workspace (managed files list and catalog) so you can pick up where you left off.

## Prerequisites

- **Python 3.8+**
- **PySide6** (Qt for Python)

## Installation

1.  **Clone or Download** this repository/folder.
2.  **Install Dependencies**:
    Open your terminal or command prompt in the project directory and run:
    ```bash
    pip install PySide6
    ```

## Usage

### Running the Application

To start the application from source:
```bash
python mcp_manager.py
```

### Workflow

1.  **Add Managed Files**:
    *   Click **"Add file(s)"** on the left panel.
    *   Select the JSON configuration files (e.g., VS Code settings, or specific MCP config files) you want to manage.

2.  **Build Your Catalog**:
    *   On the right panel, enter a name for a new server (e.g., `git-server`) in the text box.
    *   Click **"Add / Import"**.
    *   You can paste your JSON configuration for that server into the editor or import it from an existing file.

3.  **Toggle Servers**:
    *   Use the **"Toggle server across ALL managed files"** section.
    *   Check the box next to a server name to inject it into all managed files.
    *   Uncheck the box to remove it from all managed files.

4.  **Monitor Status**:
    *   Check the table at the bottom right to see a summary of which files currently contain which servers.

## Building a Standalone Executable (.exe)

You can package this application into a single `.exe` file for easy distribution on Windows without requiring Python to be installed on the target machine.

### 1. Install PyInstaller

```bash
pip install pyinstaller
```

### 2. Build the Executable

Run the following command in your terminal:

```bash
pyinstaller --noconsole --onefile --name "MCPManager" mcp_manager.py
```

**Options explained:**
*   `--noconsole`: Hides the black command prompt window when running the app (GUI only).
*   `--onefile`: Bundles everything into a single `.exe` file.
*   `--name "MCPManager"`: Names your output file `MCPManager.exe`.

### 3. Locate the Output

After the build completes successfully:
1.  Navigate to the **`dist`** folder created in your project directory.
2.  You will find **`MCPManager.exe`**.
3.  You can now move this file anywhere and run it.

**Note on Dependencies:**
The `mcp_manager_project.json` file (which stores your catalog and file list) will be created in the same directory where you run the `.exe`. Backups will also be stored in a `backups/` folder relative to the executable.
