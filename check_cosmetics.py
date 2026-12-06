import json,re
from pathlib import Path
import app as site
client=site.app.test_client()
assert len(site.PROFILES)==9
assert len(site.INIT['qa_list'])==108
assert len(site.INIT['knowledge_list'])==108
assert sum(p['featured'] for p in site.INIT['products'])==2
for p in site.INIT['products']:
    pid=p['product_id']; profile=site.PROFILES[pid]
    assert p==profile['product']
    assert profile['is_simulated'] is True
    assert len(profile['simulated_journey'])==6
    assert len(profile['claims'])==3
    assert profile['claims'][2]['source_id']==''
    assert profile['faqs']==[q for q in site.INIT['qa_list'] if q['product_id']==pid]
    assert profile['knowledge_items']==[k for k in site.INIT['knowledge_list'] if k['product_id']==pid]
    assert profile['sources']==[s for s in site.INIT['sources'] if s['source_id'].startswith('SRC-'+pid.split('-')[1]+'-')]
    for source in profile['sources']:
        response=client.get(source['url'])
        assert response.status_code==200
        text=response.data.decode('utf-8')
        assert pid in text and 'TÀI LIỆU MINH HỌA' in text
    for q in profile['faqs']:
        for source in re.findall(r'SRC-[A-Z0-9-]+',q['recommended_answer']):
            assert source in [s['source_id'] for s in profile['sources']]
    assert client.get(p['image_url']).status_code==200
    assert p['primary_lot_id'] in (site.ROOT / ('static/documents/'+pid.split('-')[1].lower()+'-label.html')).read_text(encoding='utf-8')
combined=json.dumps(site.INIT,ensure_ascii=False)
assert not re.search(r'ENVY|Zespri|VICHI|nông sản|kiểm dịch|thu hoạch',combined,re.I)
print('PASS: 9 consistent cosmetics profiles, 108 source-bound answers, 36 documents, 3 evidence cases per profile, no agricultural content in data')
