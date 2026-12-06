"""Notrice cosmetics demo: standalone Flask application.

Source snapshots are preserved in data/; only first-party links are rebased at runtime.
"""
import hashlib
import json
import os
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import qrcode
from flask import Flask, jsonify, request, send_file

ROOT = Path(__file__).resolve().parent
SOURCE_ORIGIN = 'https://xuatxu-web.onrender.com'
PUBLIC_BASE_URL = (os.environ.get('PUBLIC_BASE_URL') or os.environ.get('RENDER_EXTERNAL_URL') or 'https://caohuyen.work.gd').rstrip('/')
if urlparse(PUBLIC_BASE_URL).scheme != 'https':
    raise RuntimeError('PUBLIC_BASE_URL must use HTTPS')
FEEDBACK_DB = Path(os.environ.get('FEEDBACK_DB', str(ROOT / 'instance/feedback.sqlite3')))
app = Flask(__name__)
app.config.update(DEBUG=False, MAX_CONTENT_LENGTH=65536)
app.json.ensure_ascii = False
INIT = json.loads((ROOT / 'data/init.json').read_text(encoding='utf-8'))
PROFILES = {p.stem: json.loads(p.read_text(encoding='utf-8')) for p in (ROOT / 'data/profiles').glob('*.json')}
TECH = json.loads((ROOT / 'data/tech-demo.json').read_text(encoding='utf-8'))


def rebase(value):
    if isinstance(value, dict):
        return {k: rebase(v) for k, v in value.items()}
    if isinstance(value, list):
        return [rebase(v) for v in value]
    if isinstance(value, str):
        return value.replace(SOURCE_ORIGIN, PUBLIC_BASE_URL).replace('https://caohuyen.work.gd', PUBLIC_BASE_URL)
    return value


def resolve_product(value):
    if value in PROFILES:
        return value
    return next((pid for pid, detail in PROFILES.items() if detail['product'].get('slug') == value), None)


@app.get('/')
def index():
    return send_file(ROOT / 'templates/index.html', mimetype='text/html', max_age=0)


@app.get('/api/health')
def health():
    return jsonify(status='ok', service='notrice-site', products=len(PROFILES))


@app.get('/api/init')
def init():
    data = rebase(INIT)
    data['base_url'] = PUBLIC_BASE_URL
    return jsonify(data)


@app.get('/api/product-detail/<product_id>')
def detail(product_id):
    pid = resolve_product(product_id)
    if not pid:
        return jsonify(success=False, message='Không tìm thấy hồ sơ sản phẩm'), 404
    data = rebase(PROFILES[pid])
    data['qr_target_url'] = f'{PUBLIC_BASE_URL}/#detail/{pid}'
    return jsonify(data)


@app.get('/api/generate-qr')
def generate_qr():
    candidate = request.args.get('product_id', '')
    if not candidate:
        value = request.args.get('url', '')
        parsed = urlparse(value)
        if parsed.netloc and parsed.netloc not in {urlparse(PUBLIC_BASE_URL).netloc, urlparse(SOURCE_ORIGIN).netloc}:
            return jsonify(success=False, message='QR chỉ dùng cho hồ sơ Notrice.'), 400
        candidate = parsed.fragment.removeprefix('detail/') if parsed.fragment else value.removeprefix('#detail/')
    pid = resolve_product(candidate)
    if not pid:
        return jsonify(success=False, message='Không tìm thấy hồ sơ để tạo QR.'), 400
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=4)
    code.add_data(f'{PUBLIC_BASE_URL}/#detail/{pid}')
    code.make(fit=True)
    buffer = BytesIO()
    code.make_image(fill_color='black', back_color='white').save(buffer, 'PNG')
    buffer.seek(0)
    return send_file(buffer, mimetype='image/png', download_name=f'{pid}.png', as_attachment=request.args.get('download') == '1')


def normalize(text):
    text = text.lower().replace('đ', 'd')
    return ' '.join(re.sub(r'[^a-z0-9 ]', ' ', ''.join(c for c in unicodedata.normalize('NFD', text) if not unicodedata.combining(c))).split())


def body_json():
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


@app.post('/api/ai/ask')
@app.post('/api/ai-ask')
def ask():
    body = body_json()
    pid, qa_id, question = body.get('product_id') or '', body.get('qa_id') or '', body.get('question') or body.get('user_q') or ''
    if not all(isinstance(v, str) for v in [pid, qa_id, question]) or len(question) > 1000:
        return jsonify(success=False, message='Vui lòng nhập câu hỏi tối đa 1.000 ký tự.'), 400
    if pid and not resolve_product(pid):
        return jsonify(success=False, message='Không tìm thấy hồ sơ sản phẩm.'), 404
    pid = resolve_product(pid) if pid else ''
    options = [q for q in INIT['qa_list'] if not pid or q['product_id'] == pid]
    match = next((q for q in options if q['qa_id'] == qa_id), None) if qa_id else None
    qnorm = normalize(question)
    if not match and qnorm:
        match = next((q for q in options if normalize(q['user_question']) == qnorm), None)
    # Conservative lexical match; do not infer missing facts or cross product contexts.
    if not match and qnorm and pid and not qa_id:
        words = set(qnorm.split())
        ranked = sorted(((len(words & set(normalize(q['user_question']).split())) / max(1, len(words | set(normalize(q['user_question']).split()))), q) for q in options), key=lambda item: item[0], reverse=True)
        if ranked and ranked[0][0] >= .82 and (len(ranked) < 2 or ranked[0][0] - ranked[1][0] >= .15):
            match = ranked[0][1]
    if not match:
        return jsonify(success=True, matched=False, answer='Chưa đủ thông tin để kết luận. Vui lòng chọn câu hỏi gợi ý của sản phẩm hoặc xem nguồn bằng chứng. Notrice không suy đoán thông tin chưa có trong hồ sơ.', source_ids='', sources=[])
    answer = match.get('recommended_answer') or match.get('official_answer') or match.get('answer', '')
    ids = list(dict.fromkeys(re.findall(r'SRC-[A-Z0-9-]+', answer)))
    sources = [s for s in INIT['sources'] if s.get('source_id') in ids]
    return jsonify(success=True, matched=True, answer=answer, qa_id=match['qa_id'], product_id=match['product_id'],
                   question=match['user_question'], source_ids=', '.join(ids) or match.get('source_policy', ''), sources=rebase(sources), source_nature='Kho tri thức chuẩn hóa Notrice')


@app.get('/api/tech-demo')
@app.get('/api/tech/demo-chain')
def tech_demo():
    return jsonify(TECH)


@app.post('/api/tech-demo/verify')
@app.post('/api/tech/verify')
def verify():
    chain = body_json().get('chain', TECH['hash_chain'])
    if not isinstance(chain, list) or len(chain) != len(TECH['hash_chain']) or any(not isinstance(r, dict) for r in chain):
        return jsonify(success=False, message='Chuỗi mô phỏng cần đủ 5 bản ghi.'), 400
    records = []
    prior = 'GENESIS_SHA256_SIM_ONLY'
    broken = None
    for step, row in enumerate(chain, 1):
        payload = row.get('canonical_payload', '')
        if not isinstance(payload, str) or len(payload) > 5000:
            return jsonify(success=False, message='Nội dung bản ghi không hợp lệ.'), 400
        digest = hashlib.sha256((prior + '|' + payload).encode()).hexdigest()
        valid = row.get('previous_hash') == prior and row.get('sha256') == digest
        if not valid and broken is None:
            broken = step
        records.append(dict(step=step, record_id=row.get('record_id'), event_id=row.get('event_id'), previous_hash=row.get('previous_hash'), expected_previous_hash=prior, canonical_payload=payload, sha256=row.get('sha256'), calculated_hash=digest, is_valid=valid, local_hash_verified=valid, onchain_verified=False))
        prior = row.get('sha256') or digest
    message = 'PASS: Toàn bộ 5 sự kiện giả định khớp chữ ký SHA-256. Chuỗi nhất quán cục bộ.' if broken is None else f'FAIL: Phát hiện sai lệch tại bước #{broken}! Dữ liệu bị thay đổi đã phá vỡ tính toàn vẹn của chuỗi băm.'
    return jsonify(success=True, is_valid=broken is None, chain_valid=broken is None, broken_step=broken, message=message, records=records)


@contextmanager
def feedback_connection():
    FEEDBACK_DB.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(FEEDBACK_DB, timeout=15)
    try:
        with connection:
            connection.execute('CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, product_id TEXT, name TEXT, amount TEXT, comment TEXT, created_at TEXT)')
            yield connection
    finally:
        connection.close()


@app.route('/api/feedback', methods=['GET', 'POST'])
def feedback():
    if request.method == 'GET':
        # The interface never needs a public export of personal feedback.
        return jsonify(success=True, feedbacks=[])
    body = body_json()
    fields = {k: str(body.get(k) or '').strip() for k in ['product_id', 'name', 'amount', 'comment']}
    if not resolve_product(fields['product_id']) or not fields['comment'] or len(fields['comment']) > 2000 or len(fields['name']) > 100 or len(fields['amount']) > 100:
        return jsonify(success=False, message='Vui lòng chọn sản phẩm và nhập góp ý hợp lệ (tối đa 2.000 ký tự).'), 400
    created = datetime.now(timezone(timedelta(hours=7))).strftime('%d/%m/%Y %H:%M')
    try:
        with feedback_connection() as connection:
            cursor = connection.execute('INSERT INTO feedback(product_id,name,amount,comment,created_at) VALUES(?,?,?,?,?)', (fields['product_id'], fields['name'] or 'Khách tham quan', fields['amount'], fields['comment'], created))
            receipt = cursor.lastrowid
    except (OSError, sqlite3.Error):
        return jsonify(success=False, message='Chưa lưu được góp ý. Vui lòng thử lại sau.'), 503
    return jsonify(success=True, message='Cảm ơn bạn đã đóng góp phản hồi thực tế!', feedback=dict(id=receipt, created_at=created, **fields))


@app.after_request
def headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    if request.path == '/' or request.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', '5057')), debug=False)
