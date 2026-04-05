#!/usr/bin/env python3
"""
Local Network Clipboard Server
Run: python3 server.py
Access from any device on WiFi: http://<phone-ip>:5000
"""

from flask import Flask, request, jsonify, render_template_string, session, redirect, url_for, send_from_directory
import json
import os
import time
import uuid
import mimetypes

app = Flask(__name__)
DATA_FILE = os.path.join(os.path.dirname(__file__), "data.json")
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# === ПАРОЛЬ — поменяй на свой ===
PASSWORD = "931205"
app.secret_key = "change-this-secret-key-123"
# ================================

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"history": [], "saved": [], "files": []}

def save_data(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def is_logged_in():
    return session.get("auth") == True

def fmt_size(n):
    if n < 1024: return f"{n} B"
    if n < 1024**2: return f"{n/1024:.1f} KB"
    if n < 1024**3: return f"{n/1024**2:.1f} MB"
    return f"{n/1024**3:.1f} GB"

LOGIN_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Clipboard — Вход</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f1117; color: #e0e0e0; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px; }
  .card { background: #1a1d27; border: 1px solid #2a2d3e; border-radius: 16px; padding: 32px; width: 100%; max-width: 340px; }
  h1 { font-size: 1.3rem; font-weight: 600; color: #fff; margin-bottom: 24px; text-align: center; }
  input { width: 100%; background: #0f1117; border: 1px solid #2a2d3e; border-radius: 8px; color: #e0e0e0; font-size: 1rem; padding: 10px 14px; outline: none; margin-bottom: 12px; }
  input:focus { border-color: #4f6ef7; }
  button { width: 100%; background: #4f6ef7; color: #fff; border: none; border-radius: 8px; font-size: 1rem; font-weight: 500; padding: 10px; cursor: pointer; }
  button:hover { background: #3d5be0; }
  .error { color: #f76f6f; font-size: 0.85rem; margin-bottom: 12px; text-align: center; }
</style>
</head>
<body>
<div class="card">
  <h1>📋 Clipboard</h1>
  {% if error %}<div class="error">Неверный пароль</div>{% endif %}
  <form method="POST" action="/login">
    <input type="password" name="password" placeholder="Пароль" autofocus>
    <button type="submit">Войти</button>
  </form>
</div>
</body>
</html>"""

HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Clipboard</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f1117; color: #e0e0e0; min-height: 100vh; }
  .container { max-width: 800px; margin: 0 auto; padding: 20px 16px; }
  h1 { font-size: 1.4rem; font-weight: 600; color: #fff; margin-bottom: 24px; display: flex; align-items: center; justify-content: space-between; }
  .h1-left { display: flex; align-items: center; gap: 10px; }
  h2 { font-size: 0.85rem; font-weight: 600; color: #888; text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 10px; }
  .input-area { background: #1a1d27; border: 1px solid #2a2d3e; border-radius: 12px; padding: 16px; margin-bottom: 28px; }
  textarea { width: 100%; background: transparent; border: none; outline: none; color: #e0e0e0; font-size: 0.95rem; resize: vertical; min-height: 80px; font-family: inherit; line-height: 1.5; }
  textarea::placeholder { color: #555; }
  .input-actions { display: flex; justify-content: flex-end; margin-top: 10px; }
  button { cursor: pointer; border: none; border-radius: 8px; font-size: 0.88rem; font-weight: 500; padding: 8px 16px; transition: all 0.15s; }
  .btn-primary { background: #4f6ef7; color: #fff; }
  .btn-primary:hover { background: #3d5be0; }
  .btn-ghost { background: transparent; color: #888; border: 1px solid #2a2d3e; }
  .btn-ghost:hover { color: #e0e0e0; border-color: #444; }
  .btn-danger { background: transparent; color: #f76f6f; border: 1px solid #3a2020; font-size: 0.8rem; padding: 5px 10px; }
  .btn-danger:hover { background: #3a2020; }
  .btn-icon { background: transparent; color: #555; padding: 4px 8px; font-size: 0.8rem; border-radius: 6px; }
  .btn-icon:hover { color: #e0e0e0; background: #2a2d3e; }
  .btn-logout { background: transparent; color: #555; border: 1px solid #2a2d3e; font-size: 0.78rem; padding: 4px 10px; border-radius: 6px; }
  .btn-logout:hover { color: #f76f6f; border-color: #3a2020; }
  .section { margin-bottom: 32px; }
  .section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
  .clip-item { background: #1a1d27; border: 1px solid #2a2d3e; border-radius: 10px; padding: 12px 14px; margin-bottom: 8px; display: flex; gap: 10px; align-items: flex-start; transition: border-color 0.15s; }
  .clip-item:hover { border-color: #3a3d5e; }
  .clip-text { flex: 1; font-size: 0.92rem; line-height: 1.5; color: #d0d0d0; word-break: break-word; white-space: pre-wrap; max-height: 120px; overflow: hidden; }
  .clip-text.expanded { max-height: none; }
  .clip-actions { display: flex; flex-direction: column; gap: 4px; flex-shrink: 0; }
  .clip-meta { font-size: 0.75rem; color: #555; margin-top: 4px; }
  .empty { text-align: center; color: #444; padding: 24px; font-size: 0.9rem; }
  .toast { position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%); background: #2a2d3e; color: #e0e0e0; padding: 10px 20px; border-radius: 8px; font-size: 0.88rem; opacity: 0; transition: opacity 0.2s; pointer-events: none; z-index: 999; border: 1px solid #4f6ef7; white-space: nowrap; }
  .toast.show { opacity: 1; }

  /* Drop zone */
  .drop-zone { border: 2px dashed #2a2d3e; border-radius: 12px; padding: 28px 16px; text-align: center; color: #555; font-size: 0.9rem; cursor: pointer; transition: all 0.15s; margin-bottom: 10px; }
  .drop-zone:hover, .drop-zone.drag-over { border-color: #4f6ef7; color: #4f6ef7; background: #1a1d27; }
  .drop-zone input[type=file] { display: none; }
  .drop-zone .drop-icon { font-size: 1.8rem; margin-bottom: 8px; }

  /* File items */
  .file-item { background: #1a1d27; border: 1px solid #2a2d3e; border-radius: 10px; padding: 10px 14px; margin-bottom: 8px; display: flex; align-items: center; gap: 12px; transition: border-color 0.15s; }
  .file-item:hover { border-color: #3a3d5e; }
  .file-icon { font-size: 1.4rem; flex-shrink: 0; }
  .file-info { flex: 1; min-width: 0; }
  .file-name { font-size: 0.92rem; color: #d0d0d0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .file-meta { font-size: 0.75rem; color: #555; margin-top: 2px; }
  .file-actions { display: flex; gap: 4px; flex-shrink: 0; }

  /* Progress bar */
  .progress-wrap { margin-top: 8px; display: none; }
  .progress-wrap.show { display: block; }
  .progress-bar-bg { background: #2a2d3e; border-radius: 4px; height: 4px; overflow: hidden; }
  .progress-bar { background: #4f6ef7; height: 4px; width: 0%; transition: width 0.1s; border-radius: 4px; }
  .progress-label { font-size: 0.78rem; color: #555; margin-top: 4px; }

  @media (max-width: 500px) { .clip-item { flex-direction: column; } .clip-actions { flex-direction: row; } }
</style>
</head>
<body>
<div class="container">
  <h1>
    <div class="h1-left"><span>📋</span> Clipboard</div>
    <a href="/logout"><button class="btn-logout">Выйти</button></a>
  </h1>

  <div class="input-area">
    <textarea id="input" placeholder="Вставьте или введите текст..."></textarea>
    <div class="input-actions">
      <button class="btn-primary" onclick="addClip()">Добавить</button>
    </div>
  </div>

  <div class="section">
    <div class="section-header">
      <h2>История</h2>
      <button class="btn-danger" onclick="clearHistory()">Очистить</button>
    </div>
    <div id="history-list"><div class="empty">Нет записей</div></div>
  </div>

  <div class="section">
    <div class="section-header">
      <h2>Сохранённые</h2>
    </div>
    <div id="saved-list"><div class="empty">Нет сохранённых</div></div>
  </div>

  <div class="section">
    <div class="section-header">
      <h2>Файлы</h2>
    </div>
    <div class="drop-zone" id="drop-zone" onclick="document.getElementById('file-input').click()">
      <input type="file" id="file-input" multiple onchange="uploadFiles(this.files)">
      <div class="drop-icon">📁</div>
      <div>Нажмите или перетащите файлы</div>
      <div style="font-size:0.78rem;margin-top:4px;color:#444">до 50 МБ</div>
    </div>
    <div class="progress-wrap" id="progress-wrap">
      <div class="progress-bar-bg"><div class="progress-bar" id="progress-bar"></div></div>
      <div class="progress-label" id="progress-label">Загрузка...</div>
    </div>
    <div id="files-list"><div class="empty">Нет файлов</div></div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
async function load() {
  const r = await fetch('/api/data');
  if (r.status === 401) { location.href = '/login'; return; }
  const d = await r.json();
  renderList('history-list', d.history, true);
  renderList('saved-list', d.saved, false);
  renderFiles(d.files || []);
}

function renderList(id, items, isHistory) {
  const el = document.getElementById(id);
  if (!items.length) { el.innerHTML = '<div class="empty">Нет записей</div>'; return; }
  el.innerHTML = items.slice().reverse().map((item, i) => {
    const realIndex = items.length - 1 - i;
    const time = new Date(item.ts * 1000).toLocaleString('ru', {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
    const needsExpand = item.text.length > 200;
    return `<div class="clip-item">
      <div style="flex:1">
        <div class="clip-text" id="text-${id}-${realIndex}">${escHtml(item.text)}</div>
        ${needsExpand ? `<button class="btn-icon" onclick="toggleExpand('${id}',${realIndex})">показать всё</button>` : ''}
        <div class="clip-meta">${time}</div>
      </div>
      <div class="clip-actions">
        ${isHistory ? `<button class="btn-icon" title="Сохранить" onclick="saveItem(${realIndex})">＋</button>` : ''}
        <button class="btn-icon" title="Удалить" onclick="deleteItem('${isHistory ? 'history' : 'saved'}', ${realIndex})">✕</button>
      </div>
    </div>`;
  }).join('');
}

function renderFiles(files) {
  const el = document.getElementById('files-list');
  if (!files.length) { el.innerHTML = '<div class="empty">Нет файлов</div>'; return; }
  el.innerHTML = files.slice().reverse().map((f, i) => {
    const realIndex = files.length - 1 - i;
    const time = new Date(f.ts * 1000).toLocaleString('ru', {day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'});
    return `<div class="file-item">
      <div class="file-icon">${fileIcon(f.name)}</div>
      <div class="file-info">
        <div class="file-name" title="${escHtml(f.name)}">${escHtml(f.name)}</div>
        <div class="file-meta">${f.size_str} · ${time}</div>
      </div>
      <div class="file-actions">
        <a href="/uploads/${encodeURIComponent(f.id + '_' + f.name)}" download="${escHtml(f.name)}">
          <button class="btn-icon" title="Скачать">↓</button>
        </a>
        <button class="btn-icon" title="Удалить" onclick="deleteFile(${realIndex})">✕</button>
      </div>
    </div>`;
  }).join('');
}

function fileIcon(name) {
  const ext = name.split('.').pop().toLowerCase();
  const map = {
    pdf:'📄', doc:'📝', docx:'📝', txt:'📝', md:'📝',
    jpg:'🖼️', jpeg:'🖼️', png:'🖼️', gif:'🖼️', webp:'🖼️', svg:'🖼️',
    mp4:'🎬', mov:'🎬', avi:'🎬', mkv:'🎬',
    mp3:'🎵', wav:'🎵', flac:'🎵', m4a:'🎵',
    zip:'🗜️', rar:'🗜️', gz:'🗜️', tar:'🗜️',
    xls:'📊', xlsx:'📊', csv:'📊',
    ppt:'📊', pptx:'📊',
  };
  return map[ext] || '📎';
}

function escHtml(t) {
  return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

function toggleExpand(listId, idx) {
  document.getElementById(`text-${listId}-${idx}`).classList.toggle('expanded');
}

async function addClip() {
  const text = document.getElementById('input').value.trim();
  if (!text) return;
  const r = await fetch('/api/history', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({text}) });
  if (r.status === 401) { location.href = '/login'; return; }
  document.getElementById('input').value = '';
  toast('Добавлено');
  load();
}

async function clearHistory() {
  if (!confirm('Очистить всю историю?')) return;
  await fetch('/api/history', { method: 'DELETE' });
  toast('История очищена');
  load();
}

async function deleteItem(type, index) {
  await fetch(`/api/${type}/${index}`, { method: 'DELETE' });
  toast('Удалено');
  load();
}

async function saveItem(index) {
  await fetch(`/api/save/${index}`, { method: 'POST' });
  toast('Сохранено');
  load();
}

async function deleteFile(index) {
  await fetch(`/api/files/${index}`, { method: 'DELETE' });
  toast('Файл удалён');
  load();
}

async function uploadFiles(files) {
  if (!files.length) return;
  const progressWrap = document.getElementById('progress-wrap');
  const progressBar = document.getElementById('progress-bar');
  const progressLabel = document.getElementById('progress-label');

  for (let i = 0; i < files.length; i++) {
    const file = files[i];
    progressWrap.classList.add('show');
    progressLabel.textContent = `Загрузка ${file.name}...`;
    progressBar.style.width = '0%';

    const formData = new FormData();
    formData.append('file', file);

    await new Promise((resolve) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', '/api/upload');
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) {
          const pct = Math.round(e.loaded / e.total * 100);
          progressBar.style.width = pct + '%';
          progressLabel.textContent = `${file.name} — ${pct}%`;
        }
      };
      xhr.onload = () => {
        if (xhr.status === 401) { location.href = '/login'; }
        resolve();
      };
      xhr.onerror = () => { toast('Ошибка загрузки'); resolve(); };
      xhr.send(formData);
    });
  }

  progressBar.style.width = '100%';
  progressLabel.textContent = 'Готово';
  setTimeout(() => progressWrap.classList.remove('show'), 1000);
  document.getElementById('file-input').value = '';
  toast(files.length > 1 ? `Загружено файлов: ${files.length}` : `Загружено: ${files[0].name}`);
  load();
}

// Drag & drop
const dz = document.getElementById('drop-zone');
dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('drag-over'); });
dz.addEventListener('dragleave', () => dz.classList.remove('drag-over'));
dz.addEventListener('drop', e => {
  e.preventDefault();
  dz.classList.remove('drag-over');
  uploadFiles(e.dataTransfer.files);
});

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove('show'), 2500);
}

document.getElementById('input').addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') addClip();
});

load();
</script>
</body>
</html>"""

def require_auth():
    if not is_logged_in():
        return redirect(url_for("login"))
    return None

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == PASSWORD:
            session["auth"] = True
            session.permanent = True
            return redirect("/")
        return render_template_string(LOGIN_HTML, error=True)
    return render_template_string(LOGIN_HTML, error=False)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/")
def index():
    if not is_logged_in():
        return redirect("/login")
    return render_template_string(HTML)

@app.route("/uploads/<filename>")
def serve_file(filename):
    if not is_logged_in():
        return redirect("/login")
    return send_from_directory(UPLOAD_DIR, filename)

@app.route("/api/data")
def get_data():
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    return jsonify(load_data())

@app.route("/api/history", methods=["POST"])
def add_history():
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    text = request.json.get("text", "").strip()
    if not text:
        return jsonify({"error": "empty"}), 400
    data = load_data()
    if data["history"] and data["history"][-1]["text"] == text:
        return jsonify({"ok": True})
    data["history"].append({"text": text, "ts": int(time.time())})
    data["history"] = data["history"][-100:]
    save_data(data)
    return jsonify({"ok": True})

@app.route("/api/history", methods=["DELETE"])
def clear_history():
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    data = load_data()
    data["history"] = []
    save_data(data)
    return jsonify({"ok": True})

@app.route("/api/history/<int:index>", methods=["DELETE"])
def delete_history(index):
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    data = load_data()
    if 0 <= index < len(data["history"]):
        data["history"].pop(index)
        save_data(data)
    return jsonify({"ok": True})

@app.route("/api/save/<int:index>", methods=["POST"])
def save_item(index):
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    data = load_data()
    if 0 <= index < len(data["history"]):
        item = data["history"][index]
        if not any(s["text"] == item["text"] for s in data["saved"]):
            data["saved"].append({"text": item["text"], "ts": int(time.time())})
            save_data(data)
    return jsonify({"ok": True})

@app.route("/api/saved/<int:index>", methods=["DELETE"])
def delete_saved(index):
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    data = load_data()
    if 0 <= index < len(data["saved"]):
        data["saved"].pop(index)
        save_data(data)
    return jsonify({"ok": True})

@app.route("/api/upload", methods=["POST"])
def upload_file():
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    if "file" not in request.files:
        return jsonify({"error": "no file"}), 400
    f = request.files["file"]
    if not f.filename:
        return jsonify({"error": "empty filename"}), 400

    # Sanitize filename
    original_name = os.path.basename(f.filename)
    file_id = uuid.uuid4().hex[:8]
    save_name = f"{file_id}_{original_name}"
    save_path = os.path.join(UPLOAD_DIR, save_name)
    f.save(save_path)

    size = os.path.getsize(save_path)
    data = load_data()
    if "files" not in data:
        data["files"] = []
    data["files"].append({
        "id": file_id,
        "name": original_name,
        "size": size,
        "size_str": fmt_size(size),
        "ts": int(time.time())
    })
    save_data(data)
    return jsonify({"ok": True})

@app.route("/api/files/<int:index>", methods=["DELETE"])
def delete_file(index):
    if not is_logged_in():
        return jsonify({"error": "unauthorized"}), 401
    data = load_data()
    if "files" not in data:
        data["files"] = []
    if 0 <= index < len(data["files"]):
        f = data["files"].pop(index)
        # Remove actual file
        save_name = f"{f['id']}_{f['name']}"
        path = os.path.join(UPLOAD_DIR, save_name)
        if os.path.exists(path):
            os.remove(path)
        save_data(data)
    return jsonify({"ok": True})

if __name__ == "__main__":
    print("Clipboard server starting...")
    print("Local:   http://localhost:5000")
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        print(f"Network: http://{ip}:5000")
    except Exception:
        print("Network: (could not detect IP)")
    app.run(host="0.0.0.0", port=5000, debug=False)
