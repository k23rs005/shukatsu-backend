import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import Blueprint, jsonify, request, session

dify_bp = Blueprint('dify', __name__)


@dify_bp.route('/api/chat', methods=['POST'])
def chat():
    """Proxy authenticated student chat requests to Dify without exposing its API key."""
    account_id = session.get('account_id')
    if not account_id:
        return jsonify({'error': 'ログインしてください'}), 401

    api_key = os.getenv('DIFY_API_KEY')
    if not api_key:
        return jsonify({'error': 'チャット機能の設定が完了していません'}), 503

    data = request.get_json(silent=True) or {}
    query = (data.get('query') or '').strip()
    if not query:
        return jsonify({'error': '相談内容を入力してください'}), 400
    if len(query) > 4000:
        return jsonify({'error': '相談内容は4000文字以内で入力してください'}), 413

    inputs = data.get('inputs') if isinstance(data.get('inputs'), dict) else {}
    user_type = inputs.get('user_type')
    if user_type not in {'avoid', 'comm', 'lost'}:
        user_type = 'unknown'
    profile = inputs.get('student_profile')
    if not isinstance(profile, str):
        profile = 'プロフィール情報は登録されていません。'
    profile = profile[:5000]

    body = {
        'inputs': {'user_type': user_type, 'student_profile': profile},
        'query': query,
        'response_mode': 'blocking',
        'conversation_id': data.get('conversation_id') or '',
        'user': f"student-{account_id}",
    }
    req = Request(
        'https://api.dify.ai/v1/chat-messages',
        data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        },
        method='POST',
    )

    try:
        with urlopen(req, timeout=60) as response:
            result = json.loads(response.read().decode('utf-8'))
    except HTTPError:
        # Do not return upstream response details that could reveal configuration.
        return jsonify({'error': 'AIへの接続に失敗しました。少し待ってから再度お試しください。'}), 502
    except (URLError, TimeoutError, json.JSONDecodeError):
        return jsonify({'error': 'AIへの接続に失敗しました。少し待ってから再度お試しください。'}), 502

    answer = result.get('answer')
    if not isinstance(answer, str) or not answer:
        return jsonify({'error': 'AIから回答を取得できませんでした。'}), 502
    return jsonify({
        'answer': answer,
        'conversation_id': result.get('conversation_id') or '',
    })
