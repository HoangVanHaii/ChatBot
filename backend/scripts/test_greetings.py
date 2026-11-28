import httpx

BASE_URL = 'http://localhost:8000/api/v1'
c_login = httpx.post(f'{BASE_URL}/auth/login', json={'email': 'customer@example.com', 'password': 'Customer@123456'}).json()
headers = {'Authorization': 'Bearer ' + c_login['access_token']}

test_cases = [
    'hi',
    'hello shop',
    'chào em',
    'bạn là ai?',
    'cảm ơn bạn nhiều nha',
    'tạm biệt shop',
    'Sản phẩm lỗi do nhà sản xuất thì được đổi trả trong bao nhiêu ngày?'
]

for msg in test_cases:
    print('=' * 65)
    print(f'KHÁCH HÀNG: "{msg}"')
    res = httpx.post(f'{BASE_URL}/chat', headers=headers, json={'message': msg}, timeout=30).json()
    print('AI:', res.get('answer'))
    print('Fallback:', res.get('is_fallback'))
    print('Nguồn:', [s['filename'] for s in res.get('sources', [])])

