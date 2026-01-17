# mcp_manager.py
import json, shutil, os, pathlib, datetime
from functools import partial

from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QListWidget, QPushButton, QFileDialog, QLineEdit,
    QLabel, QCheckBox, QMessageBox, QSplitter, QTextEdit,
    QListWidgetItem, QDialog, QPlainTextEdit, QTableWidget, QTableWidgetItem
)
from PySide6.QtCore import Qt, QSize

# ---------------- config ----------------
PROJECT_FILE = "mcp_manager_project.json"
BACKUP_DIR = "backups"

# ---------------- helpers ----------------
def backup_file(path):
    try:
        os.makedirs(BACKUP_DIR, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dst = os.path.join(BACKUP_DIR, f"{pathlib.Path(path).name}.{ts}.bak")
        shutil.copy2(path, dst)
        return dst
    except Exception as e:
        return None

def load_json_file(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json_file_atomic(path, data):
    # backup
    if os.path.exists(path):
        backup_file(path)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

# ---------------- persistence ----------------
def load_project():
    if not os.path.exists(PROJECT_FILE):
        return {"managed_files": [], "catalog": {}}
    try:
        with open(PROJECT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # basic validation
        if "managed_files" not in data or "catalog" not in data:
            return {"managed_files": [], "catalog": {}}
        return data
    except Exception:
        return {"managed_files": [], "catalog": {}}

def save_project(managed_files, catalog):
    data = {"managed_files": managed_files, "catalog": catalog}
    tmp = PROJECT_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, PROJECT_FILE)

# ---------------- small catalog wrapper ----------------
class ServerCatalog:
    def __init__(self, initial=None):
        self.catalog = initial or {}

    def add(self, name, data):
        self.catalog[name] = data

    def remove(self, name):
        if name in self.catalog:
            del self.catalog[name]

    def rename(self, old, new):
        if old in self.catalog:
            self.catalog[new] = self.catalog.pop(old)

    def get(self, name):
        return self.catalog.get(name)

    def list_names(self):
        return list(self.catalog.keys())

    def to_dict(self):
        return self.catalog

# ---------------- JSON edit dialog ----------------
class JSONEditDialog(QDialog):
    def __init__(self, title, data=None, readonly=False, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        v = QVBoxLayout(self)
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlainText(json.dumps(data, indent=2, ensure_ascii=False) if data is not None else "{\n\n}")
        self.text_edit.setReadOnly(readonly)
        v.addWidget(self.text_edit)
        h = QHBoxLayout()
        ok = QPushButton("OK")
        ok.clicked.connect(self.accept)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        h.addWidget(ok); h.addWidget(cancel)
        v.addLayout(h)

# ---------------- main app ----------------
class MCPManagerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MCP Servers Manager")
        self.setMinimumSize(QSize(920, 640))

        # load project
        proj = load_project()
        self.managed_files = proj.get("managed_files", [])
        self.catalog = ServerCatalog(initial=proj.get("catalog", {}))

        # UI
        root = QHBoxLayout(self)
        left_col = QVBoxLayout()
        right_col = QVBoxLayout()

        # Left: files management
        left_col.addWidget(QLabel("<b>Managed JSON files</b>"))
        self.files_list = QListWidget()
        left_col.addWidget(self.files_list)
        fh = QHBoxLayout()
        add_file_btn = QPushButton("Add file(s)")
        add_file_btn.clicked.connect(self.add_file)
        remove_file_btn = QPushButton("Remove selected file")
        remove_file_btn.clicked.connect(self.remove_selected_file)
        fh.addWidget(add_file_btn); fh.addWidget(remove_file_btn)
        left_col.addLayout(fh)

        # Right: servers catalogue
        right_col.addWidget(QLabel("<b>Server catalogue</b>"))
        self.servers_list = QListWidget()
        self.servers_list.itemClicked.connect(self.on_server_selected)
        right_col.addWidget(self.servers_list)

        # Controls under catalogue
        controls = QHBoxLayout()
        self.new_name_edit = QLineEdit()
        self.new_name_edit.setPlaceholderText("server key name (e.g. taskmaster-ai)")
        controls.addWidget(self.new_name_edit)
        add_server_btn = QPushButton("Add / Import")
        add_server_btn.clicked.connect(self.add_server_dialog)
        controls.addWidget(add_server_btn)
        right_col.addLayout(controls)

        # Buttons row
        btn_row = QHBoxLayout()
        edit_btn = QPushButton("Edit selected")
        edit_btn.clicked.connect(self.edit_selected_server)
        delete_btn = QPushButton("Delete selected")
        delete_btn.clicked.connect(self.delete_selected_server)
        btn_row.addWidget(edit_btn); btn_row.addWidget(delete_btn)
        right_col.addLayout(btn_row)

        # Bottom area: server toggles + status
        right_col.addWidget(QLabel("<b>Toggle server across ALL managed files</b>"))
        self.toggle_container = QVBoxLayout()
        right_col.addLayout(self.toggle_container)

        # --- Status Table: which files contain which servers ---
        right_col.addWidget(QLabel("<b>Files & Current MCP Servers</b>"))
        self.status_table = QTableWidget()
        self.status_table.setColumnCount(2)
        self.status_table.setHorizontalHeaderLabels(["File Name", "Servers in mcpServers"])
        self.status_table.horizontalHeader().setStretchLastSection(True)
        right_col.addWidget(self.status_table)

        # Layout placement
        left_widget = QWidget(); left_widget.setLayout(left_col)
        right_widget = QWidget(); right_widget.setLayout(right_col)
        splitter = QSplitter()
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        root.addWidget(splitter)

        # initial UI refresh
        self.refresh_files_list()
        self.refresh_catalog_list()
        self.refresh_status_table()
        self.refresh_toggle_states()

    # ---------------- files ----------------
    def add_file(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Select JSON files", os.getcwd(), "JSON Files (*.json);;All Files (*)")
        added = 0
        for p in paths:
            if p and p not in self.managed_files:
                try:
                    data = load_json_file(p)
                    if not isinstance(data, dict):
                        raise ValueError("root JSON is not an object")
                except Exception as e:
                    QMessageBox.warning(self, "Bad JSON", f"Skipping {p} — {e}")
                    continue
                self.managed_files.append(p)
                added += 1
        if added:
            save_project(self.managed_files, self.catalog.to_dict())
        self.refresh_files_list()
        self.refresh_status_table()
        self.refresh_toggle_states()

    def remove_selected_file(self):
        it = self.files_list.currentItem()
        if not it: return
        path = it.data(Qt.UserRole)
        if path in self.managed_files:
            self.managed_files.remove(path)
            save_project(self.managed_files, self.catalog.to_dict())
        self.refresh_files_list()
        self.refresh_status_table()
        self.refresh_toggle_states()

    def refresh_files_list(self):
        self.files_list.clear()
        for p in self.managed_files:
            item = QListWidgetItem(pathlib.Path(p).name)
            item.setData(Qt.UserRole, p)
            item.setToolTip(p)
            self.files_list.addItem(item)

    # ---------------- catalog ----------------
    def add_server_dialog(self):
        name = self.new_name_edit.text().strip()
        # If a name provided -> open editor to paste JSON
        if name:
            if name in self.catalog.catalog:
                choice = QMessageBox.question(self, "Exists", f"'{name}' exists. Overwrite?", QMessageBox.Yes | QMessageBox.No)
                if choice != QMessageBox.Yes:
                    return
            dlg = JSONEditDialog(f"Create / Edit JSON for key '{name}'", data=None, parent=self)
            if dlg.exec():
                text = dlg.text_edit.toPlainText().strip()
                try:
                    parsed = json.loads(text)
                except Exception as e:
                    QMessageBox.warning(self, "Invalid JSON", f"Not saved: {e}")
                    return
                self.catalog.add(name, parsed)
                save_project(self.managed_files, self.catalog.to_dict())
                self.new_name_edit.clear()
                self.refresh_catalog_list()
                self.refresh_toggle_states()
            return

        # else: allow importing JSON file to auto-name by filename
        path, _ = QFileDialog.getOpenFileName(self, "Import server JSON", os.getcwd(), "JSON Files (*.json);;All Files (*)")
        if path:
            try:
                data = load_json_file(path)
            except Exception as e:
                QMessageBox.warning(self, "Bad JSON", f"Cannot import: {e}")
                return
            keyname = pathlib.Path(path).stem
            if keyname in self.catalog.catalog:
                choice = QMessageBox.question(self, "Exists", f"'{keyname}' exists. Overwrite?", QMessageBox.Yes | QMessageBox.No)
                if choice != QMessageBox.Yes:
                    # ask for a different name
                    keyname, ok = QInputDialog.getText(self, "Name", "Provide new key name:")
                    if not ok or not keyname:
                        return
            self.catalog.add(keyname, data)
            save_project(self.managed_files, self.catalog.to_dict())
            self.refresh_catalog_list()
            self.refresh_status_table()
            self.refresh_toggle_states()

    def refresh_catalog_list(self):
        self.servers_list.clear()
        for name in self.catalog.list_names():
            item = QListWidgetItem(name)
            self.servers_list.addItem(item)
        self.rebuild_toggle_ui()

    def delete_selected_server(self):
        it = self.servers_list.currentItem()
        if not it: return
        name = it.text()
        confirm = QMessageBox.question(self, "Delete", f"Delete server '{name}' from catalog? This does not change files.", QMessageBox.Yes | QMessageBox.No)
        if confirm != QMessageBox.Yes:
            return
        self.catalog.remove(name)
        save_project(self.managed_files, self.catalog.to_dict())
        self.refresh_catalog_list()
        self.refresh_status_table()
        self.refresh_toggle_states()

    def edit_selected_server(self):
        it = self.servers_list.currentItem()
        if not it:
            QMessageBox.information(self, "Select", "Select a server to edit.")
            return
        name = it.text()
        data = self.catalog.get(name)
        dlg = JSONEditDialog(f"Edit server JSON — {name}", data=data, parent=self)
        if dlg.exec():
            try:
                newdata = json.loads(dlg.text_edit.toPlainText())
            except Exception as e:
                QMessageBox.warning(self, "Invalid JSON", f"Not saved: {e}")
                return
            self.catalog.add(name, newdata)
            save_project(self.managed_files, self.catalog.to_dict())
            self.refresh_catalog_list()
            self.refresh_status_table()
            self.refresh_toggle_states()

    def on_server_selected(self, item):
        # preview content in read-only dialog
        name = item.text()
        data = self.catalog.get(name)
        dlg = JSONEditDialog(f"Preview — {name}", data=data, readonly=True, parent=self)
        dlg.exec()

    # ---------------- toggles ----------------
    def rebuild_toggle_ui(self):
        # clear layout widgets
        while self.toggle_container.count():
            at = self.toggle_container.takeAt(0)
            w = at.widget()
            if w:
                w.deleteLater()

        for name in self.catalog.list_names():
            row = QHBoxLayout()
            label = QLabel(name)
            check = QCheckBox("Present in ALL files")
            # authoritative check
            check.setChecked(self.server_present_in_all(name))
            check.stateChanged.connect(partial(self.on_toggle, name, check))
            edit_btn = QPushButton("Edit")
            edit_btn.setMaximumWidth(60)
            edit_btn.clicked.connect(partial(self.open_edit_dialog_by_name, name))
            row.addWidget(label)
            row.addWidget(check)
            row.addWidget(edit_btn)
            container = QWidget()
            container.setLayout(row)
            self.toggle_container.addWidget(container)

    def open_edit_dialog_by_name(self, name):
        data = self.catalog.get(name)
        dlg = JSONEditDialog(f"Edit server JSON — {name}", data=data, parent=self)
        if dlg.exec():
            try:
                newdata = json.loads(dlg.text_edit.toPlainText())
            except Exception as e:
                QMessageBox.warning(self, "Invalid JSON", f"Not saved: {e}")
                return
            self.catalog.add(name, newdata)
            save_project(self.managed_files, self.catalog.to_dict())
            self.refresh_catalog_list()
            self.refresh_toggle_states()

    def server_present_in_all(self, name):
        if not self.managed_files:
            return False
        for p in self.managed_files:
            try:
                data = load_json_file(p)
                if "mcpServers" not in data or not isinstance(data["mcpServers"], dict):
                    return False
                if name not in data["mcpServers"]:
                    return False
            except Exception:
                return False
        return True

    def on_toggle(self, name, checkbox, state):
        """
        Handler for checkbox.stateChanged. Qt passes `state` (int),
        but we prefer to query checkbox.isChecked() for the authoritative boolean.
        """
        checked = checkbox.isChecked()
        failures = []
        successes = 0
        for p in list(self.managed_files):
            try:
                # reload file each time (authoritative)
                data = load_json_file(p)
                if not isinstance(data, dict):
                    raise ValueError("root JSON is not an object")
                # Ensure root-level mcpServers exists for injection
                if "mcpServers" not in data or not isinstance(data["mcpServers"], dict):
                    if checked:
                        data["mcpServers"] = {}
                    else:
                        # nothing to remove
                        continue
                if checked:
                    server_json = self.catalog.get(name)
                    if server_json is None:
                        raise ValueError("server missing from catalog")
                    data["mcpServers"][name] = server_json
                else:
                    if name in data["mcpServers"]:
                        del data["mcpServers"][name]
                save_json_file_atomic(p, data)
                successes += 1
            except Exception as e:
                failures.append((p, str(e)))
        # save project state
        save_project(self.managed_files, self.catalog.to_dict())
        if failures:
            msg = f"Completed on {successes} files. Failed on {len(failures)}:\n" + "\n".join(f"{path}: {err}" for path, err in failures)
            QMessageBox.warning(self, "Partial failure", msg)
        else:
            # keep this non-spammy but visible
            QMessageBox.information(self, "Done", f"Operation applied to {successes} file(s).")
        # Rebuild toggles to reflect authoritative state
        self.refresh_status_table()
        self.refresh_toggle_states()

    def refresh_toggle_states(self):
        # rebuild toggles to update checked state
        self.rebuild_toggle_ui()

    def refresh_status_table(self):
        """Rebuilds the table showing each managed file and which MCP servers exist in it."""
        files = list(self.managed_files)
        self.status_table.setRowCount(len(files))

        for i, path in enumerate(files):
            file_name = os.path.basename(path)
            item_name = QTableWidgetItem(file_name)
            item_name.setFlags(Qt.ItemIsEnabled)

            # Parse file
            servers_list = []
            try:
                data = load_json_file(path)
                if isinstance(data, dict) and isinstance(data.get("mcpServers"), dict):
                    servers_list = list(data["mcpServers"].keys())
            except Exception as e:
                servers_list = [f"Error: {e}"]

            item_servers = QTableWidgetItem(", ".join(servers_list) if servers_list else "-")
            item_servers.setFlags(Qt.ItemIsEnabled)

            self.status_table.setItem(i, 0, item_name)
            self.status_table.setItem(i, 1, item_servers)



    # ---------------- shutdown save ----------------
    def closeEvent(self, event):
        try:
            save_project(self.managed_files, self.catalog.to_dict())
        except Exception:
            pass
        super().closeEvent(event)

if __name__ == "__main__":
    import sys
    app = QApplication(sys.argv)
    w = MCPManagerApp()
    w.show()
    sys.exit(app.exec())

