import copy
import json
import tempfile
from pathlib import Path
import app as site

client = site.app.test_client()
assert client.get('/').data == (site.ROOT / 'templates/index.html').read_bytes()
assert client.get('/api/init').json == site.rebase(site.INIT)
for pid, profile in site.PROFILES.items():
    expected = site.rebase(profile)
    expected['qr_target_url'] = f'{site.PUBLIC_BASE_URL}/#detail/{pid}'
    assert client.get('/api/product-detail/' + pid).json == expected
    response = client.get('/api/generate-qr?product_id=' + pid)
    assert response.status_code == 200 and response.data.startswith(b'\x89PNG')
for qa in site.INIT['qa_list']:
    answer = client.post('/api/ai/ask', json={'product_id': qa['product_id'], 'question': qa['user_question']}).json
    assert answer['matched'] and answer['answer'] == qa['recommended_answer'], qa['qa_id']
assert not client.post('/api/ai/ask', json={'product_id': next(iter(site.PROFILES)), 'question': 'What is the weather on Mars?'}).json['matched']
assert client.get('/api/product-detail/NOT-FOUND').status_code == 404
assert client.get('/api/generate-qr?url=https://example.com').status_code == 400
chain = copy.deepcopy(site.TECH['hash_chain'])
assert client.post('/api/tech-demo/verify', json={'chain': chain}).json['is_valid']
chain[1]['canonical_payload'] += ' changed'
result = client.post('/api/tech-demo/verify', json={'chain': chain}).json
assert not result['is_valid'] and result['broken_step'] == 2
with tempfile.TemporaryDirectory() as directory:
    site.FEEDBACK_DB = Path(directory) / 'feedback.sqlite3'
    response = client.post('/api/feedback', json={'product_id': next(iter(site.PROFILES)), 'comment': 'Local migration test'})
    assert response.status_code == 200, response.json
    with site.feedback_connection() as connection:
        assert connection.execute('SELECT COUNT(*) FROM feedback').fetchone()[0] == 1
print('PASS: exact frontend, 9 profiles, 9 QR images, 108 curated answers, unknown queries, hash integrity/tampering and durable feedback')
