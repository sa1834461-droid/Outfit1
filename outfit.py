from flask import Flask, request, Response, jsonify
import requests
import os
import sys

# Add the parent directory to path to import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Now we can import the Flask app
try:
    from app import app
except ImportError:
    # Fallback if running directly
    app = Flask(__name__)
    
    @app.route('/')
    def home():
        return jsonify({
            'message': 'CODEX Outfit API',
            'status': 'running',
            'api_key': 'CODEX_OUTFIT'
        })
    
    @app.route('/outfit', methods=['GET'])
    def get_outfit():
        # Simple fallback implementation
        uid = request.args.get('uid')
        key = request.args.get('key')
        
        if key != 'CODEX_OUTFIT':
            return jsonify({'error': 'Invalid API key'}), 401
        
        if not uid:
            return jsonify({'error': 'UID required'}), 400
        
        try:
            source_url = f'http://danger-info-alpha.vercel.app/outfit-image?uid={uid}&key=DANGER-OUTFIT'
            response = requests.get(source_url, timeout=30)
            response.raise_for_status()
            
            return Response(
                response.content,
                content_type=response.headers.get('Content-Type', 'image/gif'),
                headers={
                    'Cache-Control': 'public, max-age=3600',
                    'Access-Control-Allow-Origin': '*'
                }
            )
        except Exception as e:
            return jsonify({'error': str(e)}), 500

# Vercel serverless handler
def handler(req, context):
    """Vercel serverless function handler"""
    from werkzeug.wrappers import Request, Response as WerkzeugResponse
    from werkzeug.datastructures import Headers
    
    # Convert Vercel request to Werkzeug request
    environ = {
        'REQUEST_METHOD': req.get('method', 'GET'),
        'PATH_INFO': req.get('path', '/'),
        'QUERY_STRING': req.get('query', ''),
        'SERVER_NAME': 'vercel',
        'SERVER_PORT': '443',
        'wsgi.url_scheme': 'https',
        'wsgi.input': req.get('body', ''),
        'wsgi.errors': sys.stderr,
        'wsgi.multithread': False,
        'wsgi.multiprocess': False,
        'wsgi.run_once': False,
    }
    
    # Add headers
    for key, value in (req.get('headers') or {}).items():
        environ[f'HTTP_{key.upper().replace("-", "_")}'] = value
    
    # Create Werkzeug request
    werkzeug_request = Request(environ)
    
    # Process with Flask app
    with app.request_context(werkzeug_request.environ):
        try:
            response = app.full_dispatch_request()
        except Exception as e:
            response = app.make_response(app.handle_exception(e))
        
        # Convert Flask response to Vercel response
        return {
            'statusCode': response.status_code,
            'headers': dict(response.headers),
            'body': response.get_data(as_text=False).decode('latin-1')
        }

# For local development
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=3000, debug=True)