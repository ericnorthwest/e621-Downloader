from flask import Flask, render_template, request, jsonify
import threading
import requests

from sync.config import (
    DOWNLOADS_DIR, TMP_DIR,
    DEFAULT_E621_ORIG_USER, DEFAULT_E621_ORIG_KEY,
    DEFAULT_E621_PROXY, DEFAULT_E621_PROXY_ENABLED,
    DEFAULT_LOCAL_E621_URL, DEFAULT_LOCAL_E621_USER, DEFAULT_LOCAL_E621_KEY
)
from sync.status import get_status
from sync.prepare import background_prepare
from sync.importer import background_import, scan_archives, check_archives_status
from sync.e621_client import E621Client
from sync.utils import ensure_dirs

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True


@app.route('/')
def index():
    return render_template(
        'index.html',
        default_orig_user=DEFAULT_E621_ORIG_USER,
        default_orig_key=DEFAULT_E621_ORIG_KEY,
        default_proxy=DEFAULT_E621_PROXY,
        default_proxy_enabled=DEFAULT_E621_PROXY_ENABLED,
        default_local_url=DEFAULT_LOCAL_E621_URL,
        default_local_user=DEFAULT_LOCAL_E621_USER,
        default_local_key=DEFAULT_LOCAL_E621_KEY
    )


@app.route('/api/calculate', methods=['POST'])
def calculate():
    data = request.json
    try:
        client = E621Client(data.get('orig_user'), data.get('orig_key'), data.get('proxy'))
        total_count, total_bytes = client.calculate_stats(data.get('tags'))
        return jsonify({
            "total_count": total_count,
            "total_size_mb": total_bytes / (1024 * 1024),
            "total_size_gb": total_bytes / (1024 * 1024 * 1024)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/prepare', methods=['POST'])
def prepare():
    if get_status()["running"]:
        return jsonify({"error": "Уже запущено"}), 400
    
    data = request.json
    proxy_url = data.get('proxy') if data.get('proxy_enabled') else None
    
    threading.Thread(
        target=background_prepare,
        args=(data['tags'], data['orig_user'], data['orig_key'], proxy_url),
        daemon=True
    ).start()
    return jsonify({"success": True})


@app.route('/api/archives', methods=['GET'])
def archives():
    return jsonify({"archives": scan_archives()})


@app.route('/api/check_archives', methods=['POST'])
def check_archives():
    data = request.json
    archive_paths = data.get('archives', [])
    local_key = data.get('local_key')
    local_user = data.get('local_user', 'admin')
    dest_url = data.get('dest_url')
    
    if not archive_paths:
        return jsonify({"statuses": {}})
    if not local_key or not dest_url:
        return jsonify({"error": "Укажите локальный ключ и адрес сервера"}), 400
    
    try:
        all_archives = scan_archives()
        md5_map = {arc["path"]: arc.get("md5") for arc in all_archives}
        to_check = [{"path": path, "md5": md5_map.get(path)} for path in archive_paths]
        statuses = check_archives_status(to_check, local_key, dest_url, local_user)
        return jsonify({"statuses": statuses})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/api/import', methods=['POST'])
def import_archives():
    if get_status()["running"]:
        return jsonify({"error": "Уже запущено"}), 400
    
    data = request.json
    archive_paths = data.get('archives', [])
    if not archive_paths:
        return jsonify({"error": "Не выбрано ни одного архива"}), 400
    
    threading.Thread(
        target=background_import,
        args=(archive_paths, data.get('local_key'), data.get('dest_url'), data.get('local_user', 'admin')),
        daemon=True
    ).start()
    return jsonify({"success": True})


@app.route('/api/status')
def status_route():
    return jsonify(get_status())


if __name__ == '__main__':
    ensure_dirs()
    app.run(host='0.0.0.0', port=5000, debug=True, use_reloader=False)